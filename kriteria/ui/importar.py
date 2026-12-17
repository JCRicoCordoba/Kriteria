"""Diálogo para importar alternativas de Excel o CSV."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from kriteria.core import ErrorModelo, Modelo
from kriteria.core.tablas import (CODIGO, DESCRIPCION, IGNORAR, NOMBRE, hojas_de, leer_tabla,
                                  preparar_alternativas, reconocer_columnas)
from kriteria.i18n import Traductor

FILAS_VISIBLES = 50


class DialogoImportar(QDialog):
    """Enseña la tabla y deja elegir a qué corresponde cada columna."""

    def __init__(self, ruta: Path, modelo: Modelo, t: Traductor, parent: QWidget | None = None):
        super().__init__(parent)
        self._ruta, self._modelo, self._t = ruta, modelo, t
        self.setWindowTitle(t("Importar alternativas de {archivo}", archivo=ruta.name))
        self.resize(820, 480)

        self.hoja = QComboBox()
        hojas = hojas_de(ruta)
        self.hoja.addItems(hojas)
        self.cabecera = QCheckBox(t("La primera fila son los títulos"))
        self.cabecera.setChecked(True)
        self.reemplazar = QCheckBox(t("Sustituir las alternativas actuales"))
        self.reemplazar.setEnabled(bool(modelo.datos["alternativas"]))
        opciones = QHBoxLayout()
        if len(hojas) > 1:
            opciones.addWidget(QLabel(t("Hoja")))
            opciones.addWidget(self.hoja)
            opciones.addSpacing(16)
        opciones.addWidget(self.cabecera)
        opciones.addSpacing(16)
        opciones.addWidget(self.reemplazar)
        opciones.addStretch(1)

        ayuda = QLabel(t("Elige en la primera fila qué contiene cada columna. Los números de un criterio "
                         "se guardan como valor directo. Una alternativa con el mismo nombre que otra ya "
                         "existente la actualiza."))
        ayuda.setWordWrap(True)
        self.tabla = QTableWidget()
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setVisible(False)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #c0392b")
        self.botones = QDialogButtonBox()
        self.boton_importar = self.botones.addButton(t("Importar"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.botones.addButton(t("Cancelar"), QDialogButtonBox.ButtonRole.RejectRole)
        self.botones.accepted.connect(self._aceptar)
        self.botones.rejected.connect(self.reject)

        caja = QVBoxLayout(self)
        caja.addLayout(opciones)
        caja.addWidget(ayuda)
        caja.addWidget(self.tabla, 1)
        caja.addWidget(self.error)
        caja.addWidget(self.botones)

        self.filas: list[list[str]] = []
        self.destinos: list[QComboBox] = []
        self.hoja.currentIndexChanged.connect(self._leer)
        self.cabecera.toggled.connect(self._mostrar)
        self._leer()

    def _leer(self, *_) -> None:
        try:
            self.filas = leer_tabla(self._ruta, self.hoja.currentText() or None)
            self.error.clear()
        except (ErrorModelo, OSError) as e:
            self.filas = []
            self.error.setText(self._traducir(e))
        self.boton_importar.setEnabled(bool(self.filas))
        self._mostrar()

    def _traducir(self, e: Exception) -> str:
        return self._t(e.clave, **e.params) if isinstance(e, ErrorModelo) else str(e)

    def _mostrar(self, *_) -> None:
        t = self._t
        self.tabla.clear()
        self.destinos = []
        columnas = len(self.filas[0]) if self.filas else 0
        visibles = self.filas[:FILAS_VISIBLES]
        self.tabla.setColumnCount(columnas)
        self.tabla.setRowCount(len(visibles) + 1 if columnas else 0)
        if not columnas:
            return
        opciones = [(IGNORAR, t("(no importar)")), (NOMBRE, t("Nombre")), (CODIGO, t("Código")),
                    (DESCRIPCION, t("Descripción"))]
        opciones += [(f"criterio:{h['id']}", t("Criterio: {nombre}", nombre=h["nombre"] or h["codigo"]))
                     for h in self._modelo.hojas()]
        titulos = self.filas[0] if self.cabecera.isChecked() else [""] * columnas
        for j, destino in enumerate(reconocer_columnas(titulos, self._modelo)):
            selector = QComboBox()
            for clave, texto in opciones:
                selector.addItem(texto, clave)
            selector.setCurrentIndex(max(0, selector.findData(destino)))
            self.destinos.append(selector)
            self.tabla.setCellWidget(0, j, selector)
        for i, fila in enumerate(visibles, 1):
            for j, texto in enumerate(fila):
                celda = QTableWidgetItem(texto)
                if i == 1 and self.cabecera.isChecked():
                    fuente = celda.font()
                    fuente.setBold(True)
                    celda.setFont(fuente)
                self.tabla.setItem(i, j, celda)
        for j in range(columnas):
            self.tabla.setColumnWidth(j, 170)

    def _aceptar(self) -> None:
        filas = self.filas[1:] if self.cabecera.isChecked() else self.filas
        try:
            datos = preparar_alternativas(filas, [s.currentData() for s in self.destinos])
            self.importadas = self._modelo.importar_alternativas(
                datos, reemplazar=self.reemplazar.isChecked())
        except ErrorModelo as e:
            self.error.setText(self._traducir(e))
            return
        self.accept()
