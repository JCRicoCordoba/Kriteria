"""Puente QWebChannel entre el núcleo y la página (editor y figuras d3)."""

from __future__ import annotations

import json
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal, Slot

from kriteria.core import Analisis, ErrorModelo
from kriteria.core.analisis import APARTE
from kriteria.i18n import Traductor

from .biblioteca import Biblioteca


class Puente(QObject):
    datos = Signal(str)  # Python -> JS: estado completo en JSON
    preparado = Signal()
    cambiado = Signal()  # el modelo o su historial han cambiado
    exportacion = Signal(int, str, str)  # id, contenido, error
    vista = Signal(str, list)  # vista actual y figuras disponibles
    importacion = Signal()
    edicion_confirmada = Signal()

    def __init__(self, analisis: Analisis, t: Traductor, biblioteca: Biblioteca,
                 parent: QObject | None = None):
        super().__init__(parent)
        self._analisis = analisis
        self._t = t
        self._biblioteca = biblioteca

    @property
    def analisis(self) -> Analisis:
        return self._analisis

    def fijar_analisis(self, analisis: Analisis) -> None:
        self._analisis = analisis
        self.emitir(forzar=True)
        self.cambiado.emit()

    def emitir(self, forzar: bool = False) -> None:
        """``forzar`` sustituye también lo que haya en la casilla que tiene el foco."""
        estado = self._analisis.a_dict()
        estado |= {"biblioteca": self._biblioteca.resumen(), "forzar": forzar}
        self.datos.emit(json.dumps(estado, allow_nan=False))

    # --- Edición ---
    def _responder(self, hacer: Callable[[], object]) -> str:
        """Ejecuta una orden. El estado nuevo sale antes que la respuesta."""
        version = self._analisis.modelo.version
        try:
            valor = hacer()
        except ErrorModelo as e:
            return json.dumps({"ok": False, "clave": e.clave, "params": e.params}, default=str)
        self.emitir()
        if self._analisis.modelo.version != version:
            self.cambiado.emit()
        return json.dumps({"ok": True, "valor": valor}, default=str)

    @Slot(str, result=str)
    def editar(self, orden: str) -> str:
        o = json.loads(orden)
        metodo = getattr(type(self._analisis.modelo), o["op"], None)
        if not getattr(metodo, "es_operacion", False):  # la página solo puede usar operaciones
            return json.dumps({"ok": False, "clave": "Orden desconocida: {op}", "params": {"op": o["op"]}})
        return self._responder(
            lambda: metodo(self._analisis.modelo, *o["args"], clave=o.get("clave")))

    def _historial(self, hecho: bool) -> None:
        if hecho:
            self.emitir(forzar=True)
            self.cambiado.emit()

    @Slot()
    def deshacer(self) -> None:
        self._historial(self._analisis.modelo.deshacer())

    @Slot()
    def rehacer(self) -> None:
        self._historial(self._analisis.modelo.rehacer())

    @Slot()
    def importar(self) -> None:
        self.importacion.emit()

    @Slot()
    def edicionConfirmada(self) -> None:
        self.edicion_confirmada.emit()

    # --- Biblioteca de escalas ---
    @Slot(int, result=str)
    def anadirDeBiblioteca(self, i: int) -> str:
        return self._responder(lambda: self._analisis.modelo.anadir_escala(**self._biblioteca.escala(i)))

    @Slot(str, result=str)
    def guardarEnBiblioteca(self, id_: str) -> str:
        return self._responder(lambda: self._biblioteca.guardar(self._analisis.modelo.escala(id_)))

    @Slot(int, result=str)
    def quitarDeBiblioteca(self, i: int) -> str:
        return self._responder(lambda: self._biblioteca.quitar(i))

    # --- Exploración ---
    @Slot()
    def listo(self) -> None:
        self.emitir()
        self.preparado.emit()

    @Slot(float)
    def fijarPeso(self, peso: float) -> None:
        self._analisis.fijar_peso(peso)
        self.emitir()

    @Slot(str)
    def elegirCriterio(self, criterio_id: str) -> None:
        self._analisis.elegir_criterio(criterio_id)
        self.emitir()

    @Slot(str, float)
    def fijarDinamico(self, criterio_id: str, peso: float) -> None:
        self._analisis.fijar_dinamico(criterio_id, peso)
        self.emitir()

    @Slot(float, float)
    def fijarVariacion(self, pesos: float, notas: float) -> None:
        self._analisis.fijar_variacion(pesos, notas)
        self.emitir()

    @Slot(bool)
    def respetarOrden(self, respetar: bool) -> None:
        self._analisis.respetar_orden = respetar
        self.emitir()

    @Slot()
    def restablecerDinamica(self) -> None:
        self._analisis.restablecer_dinamica()
        self.emitir()

    @Slot()
    def restablecer(self) -> None:
        self._analisis.restablecer()
        self.emitir()

    @Slot(str, str)
    def vistaCambiada(self, vista: str, disponibles: str) -> None:
        self.vista.emit(vista, json.loads(disponibles))
        cambia = vista != self._analisis.vista
        self._analisis.vista = vista
        if cambia and vista in APARTE and self._analisis.completo:
            self.emitir()

    @Slot(int, str, str)
    def entregarExportacion(self, id_: int, contenido: str, error: str) -> None:
        self.exportacion.emit(id_, contenido, error)
