"""Exportación de la figura visible a SVG, PNG y PDF."""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QMarginsF, QObject, QSizeF
from PySide6.QtGui import QPageLayout, QPageRanges, QPageSize
from PySide6.QtWebEngineCore import QWebEnginePage

from .puente import Puente

# formato: (etiqueta, sufijo del nombre, extensión, escala del PNG o 0)
FORMATOS = {
    "svg": ("SVG", "", ".svg", 0),
    "png2": ("PNG 2x", "@2x", ".png", 2),
    "png3": ("PNG 3x", "@3x", ".png", 3),
    "pdf": ("PDF", "", ".pdf", 0),
}

# margen: (etiqueta). normal deja el lienzo entero; los otros se ajustan a lo dibujado.
MARGENES = {
    "normal": "Normal",
    "pequeno": "Pequeño (4 px)",
    "ninguno": "Sin margen",
}

AlTerminar = Callable[[str], None]  # recibe el error, o "" si todo fue bien


class Exportador(QObject):
    def __init__(self, pagina: QWebEnginePage, puente: Puente, parent: QObject | None = None):
        super().__init__(parent)
        self._pagina = pagina
        self._pendientes: dict[int, tuple[str, Path, AlTerminar]] = {}
        self._siguiente = 0
        puente.exportacion.connect(self._recibir)

    def exportar(self, formato: str, ruta: Path, al_terminar: AlTerminar,
                 margen: str = "normal", leyenda: bool = False) -> None:
        escala = FORMATOS[formato][3]
        opciones = json.dumps({"margen": margen if margen in MARGENES else "normal", "leyenda": bool(leyenda)})
        self._siguiente += 1
        self._pendientes[self._siguiente] = (formato, Path(ruta), al_terminar)
        self._pagina.runJavaScript(f"void Kriteria.exportar({self._siguiente}, {escala}, {opciones})")

    def _recibir(self, id_: int, contenido: str, error: str) -> None:
        pendiente = self._pendientes.pop(id_, None)
        if pendiente is None:
            return
        formato, ruta, al_terminar = pendiente
        if error:
            al_terminar(error)
            return
        try:
            if formato == "pdf":
                self._a_pdf(contenido, ruta, al_terminar)
                return
            if formato == "svg":
                cabecera = '<?xml version="1.0" encoding="UTF-8"?>\n'
                ruta.write_text(cabecera + contenido, encoding="utf-8", newline="\n")
            else:
                ruta.write_bytes(base64.b64decode(contenido.split(",", 1)[1]))
        except OSError as e:
            al_terminar(str(e))
            return
        al_terminar("")

    def _a_pdf(self, svg: str, ruta: Path, al_terminar: AlTerminar) -> None:
        """Imprime el SVG en una página de su mismo tamaño; el PDF queda vectorial."""
        ancho, alto = (float(v) for v in
                       re.search(r'viewBox="\S+ \S+ ([\d.]+) ([\d.]+)"', svg).groups())
        pagina = QWebEnginePage(self._pagina.profile(), self)
        puntos = QSizeF(ancho * 0.75, alto * 0.75)  # px CSS (96 ppp) a puntos (72 ppp)
        hoja = QPageLayout(
            QPageSize(puntos, QPageSize.Unit.Point, "Figura", QPageSize.SizeMatchPolicy.ExactMatch),
            QPageLayout.Orientation.Portrait, QMarginsF())

        def escribir(datos) -> None:
            pagina.deleteLater()
            contenido = bytes(datos)
            if not contenido:
                al_terminar("No se pudo generar el PDF")
                return
            try:
                ruta.write_bytes(contenido)
            except OSError as e:
                al_terminar(str(e))
                return
            al_terminar("")

        def imprimir(ok: bool) -> None:
            if ok:
                # El tamaño se redondea y el borde del margen puede saltar de página.
                pagina.printToPdf(escribir, hoja, QPageRanges.fromString("1"))
            else:
                escribir(b"")

        pagina.loadFinished.connect(imprimir)
        pagina.setHtml(
            '<!DOCTYPE html><meta charset="utf-8"><style>@page{margin:0}'
            "html,body{margin:0;-webkit-print-color-adjust:exact}"
            f"svg{{display:block;width:{ancho}px;height:{alto}px}}</style>{svg}")
