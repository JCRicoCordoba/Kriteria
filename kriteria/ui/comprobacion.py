"""Autocomprobación del programa instalado: ``Kriteria --comprobar CARPETA``.

Recorre todas las vistas, guarda una figura en cada formato y las tablas, y anota el
resultado en ``resultado.json``. Sirve donde no hay Python ni consola.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer

from kriteria import __version__
from kriteria.core.tablas import exportar_excel

from .exportacion import FORMATOS
from .ventana import VentanaPrincipal


def _pausa(ms: int) -> None:
    bucle = QEventLoop()
    QTimer.singleShot(ms, bucle.quit)
    bucle.exec()


def comprobar(ventana: VentanaPrincipal, carpeta: Path) -> int:
    carpeta.mkdir(parents=True, exist_ok=True)
    errores: list[str] = []
    lista: list[bool] = []
    ventana.puente.preparado.connect(lambda: lista.append(True))
    for _ in range(300):
        if lista:
            break
        _pausa(100)
    else:
        errores.append("La página no ha respondido en 30 segundos")
    _pausa(500)
    vistas = list(ventana.disponibles) if lista else []
    for vista in vistas:
        ventana.mostrar(vista)
        _pausa(300)
    if vistas:
        ventana.mostrar("ranking")
        _pausa(300)
    for formato, (_, sufijo, extension, _) in FORMATOS.items() if vistas else ():
        fin: list[str] = []
        ventana.exportador.exportar(formato, carpeta / f"ranking{sufijo}{extension}", fin.append)
        for _ in range(150):
            if fin:
                break
            _pausa(100)
        if fin != [""]:
            errores.append(f"{formato}: {fin or 'tiempo agotado'}")
    if ventana.analisis.completo:
        exportar_excel(ventana.analisis, carpeta / "tablas.xlsx", ventana.t)
    errores += ventana.pagina.errores
    resultado = {"version": __version__, "vistas": vistas, "errores": errores, "alternativas": {
        a["nombre"]: round(a["prioridad"], 4) for a in ventana.analisis.a_dict().get("alternativas", [])}}
    (carpeta / "resultado.json").write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if errores or not vistas else 0
