"""Ventana principal: menús, archivos, historial, idioma y tema."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence, QPalette
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QFileDialog, QLabel, QMainWindow, QMenu, QMessageBox, QToolBar, QToolButton

from kriteria import AUTORIA, REPOSITORIO, __version__
from kriteria.core import Analisis, ErrorModelo, Modelo, cargar_proyecto
from kriteria.core.modelo import EJEMPLO, EJEMPLO_02
from kriteria.core.tablas import exportar_excel
from kriteria.i18n import IDIOMAS, Traductor

from .biblioteca import Biblioteca
from .exportacion import FORMATOS, MARGENES, Exportador
from .importar import DialogoImportar
from .puente import Puente
from .recuperacion import Recuperacion

INDICE = Path(__file__).resolve().parent / "web" / "index.html"
TEMAS = [("sistema", "Como el sistema", Qt.ColorScheme.Unknown), ("claro", "Claro", Qt.ColorScheme.Light),
         ("oscuro", "Oscuro", Qt.ColorScheme.Dark)]
SECCIONES = [("modelo", "Modelo"), ("resultados", "Resultados"), ("sensibilidad", "Sensibilidad"),
             ("relaciones", "Relaciones")]
RECIENTES = 8
EXTENSION = ".json"
ENLACE = f'<a href="{REPOSITORIO}">{REPOSITORIO.removeprefix("https://")}</a>'


class Pagina(QWebEnginePage):
    """Página que deja los mensajes de JavaScript a la vista para depurar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.errores: list[str] = []

    def javaScriptConsoleMessage(self, nivel, mensaje, linea, origen):
        print(f"[js] {origen}:{linea} {mensaje}", flush=True)
        if nivel == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.errores.append(mensaje)


class VentanaPrincipal(QMainWindow):
    """``ajustes=None`` no lee ni escribe nada en el perfil del usuario (pruebas y herramientas)."""

    def __init__(self, analisis: Analisis, tema: str | None = None, idioma: str | None = None,
                 ajustes: QSettings | None = None, vista_inicial: str = "ranking"):
        super().__init__()
        self._ajustes = ajustes
        self.t = Traductor(idioma or self._ajuste("idioma", "es"))
        self._tema = tema or self._ajuste("tema", "sistema")
        if self._tema not in [c for c, *_ in TEMAS]:
            self._tema = "sistema"
        self._lista = False
        self._tras_confirmar: Callable[[], None] | None = None
        self._cerrando = False
        self._vista_inicial = vista_inicial
        self.margen = self._ajuste("figuras/margen", "normal")
        if self.margen not in MARGENES:
            self.margen = "normal"
        self.leyenda = str(self._ajuste("figuras/leyenda", False)).lower() in ("true", "1")
        self.figura = "modelo"
        self.disponibles: list[str] = []

        self.resize(1180, 920)
        geometria = self._ajuste("geometria", None)
        if geometria is not None:
            self.restoreGeometry(geometria)

        self.vista = QWebEngineView(self)
        self.pagina = Pagina(self.vista)
        self.vista.setPage(self.pagina)
        self.vista.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.vista.setAcceptDrops(False)  # soltar un archivo navegaría fuera de la aplicación
        # La página es local: no necesita salir a la red.
        self.pagina.settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        self.setCentralWidget(self.vista)

        self.autoria = QLabel()
        self.autoria.setOpenExternalLinks(True)
        self.autoria.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        letra = self.autoria.font()
        letra.setPointSizeF(letra.pointSizeF() * 0.85)
        self.autoria.setFont(letra)
        self.statusBar().addPermanentWidget(self.autoria)

        carpeta = None
        if ajustes is not None:
            carpeta = Path(QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.AppDataLocation)) / "escalas.json"
        self.puente = Puente(analisis, self.t, Biblioteca(carpeta, self.t), self)
        canal = QWebChannel(self)
        canal.registerObject("puente", self.puente)
        self.pagina.setWebChannel(canal)
        self.exportador = Exportador(self.pagina, self.puente, self)

        self.recuperacion = Recuperacion(carpeta.with_name("recuperacion") if carpeta else None)
        self._copiar = QTimer(self, singleShot=True, interval=1500)
        self._copiar.timeout.connect(lambda: self.recuperacion.actualizar(self.modelo))

        self._crear_acciones()
        self._construir_menus()
        self.puente.preparado.connect(self._al_preparar)
        self.puente.cambiado.connect(self._actualizar_estado)
        self.puente.vista.connect(self._al_cambiar_vista)
        self.puente.importacion.connect(self.importar)
        self.puente.edicion_confirmada.connect(self._seguir)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._aplicar_tema)
        self.fijar_tema(self._tema)
        self._actualizar_estado()
        self.vista.load(QUrl.fromLocalFile(str(INDICE)))

    # --- Ajustes del usuario ---
    def _ajuste(self, clave: str, defecto):
        return defecto if self._ajustes is None else self._ajustes.value(clave, defecto)

    def _recordar(self, clave: str, valor) -> None:
        if self._ajustes is not None:
            self._ajustes.setValue(clave, valor)

    @property
    def analisis(self) -> Analisis:
        return self.puente.analisis

    @property
    def modelo(self) -> Modelo:
        return self.analisis.modelo

    # --- Menús ---
    def _crear_acciones(self) -> None:
        def accion(clave: str, texto: str, hacer, *atajos) -> None:
            a = QAction(self)
            a.setData(texto)
            a.triggered.connect(lambda _=False: hacer())
            if atajos:
                a.setShortcuts([QKeySequence(x) for x in atajos])
            self.acciones[clave] = a

        self.acciones: dict[str, QAction] = {}
        accion("nuevo", "Nuevo", self.nuevo, "Ctrl+N")
        accion("abrir", "Abrir…", self.abrir, "Ctrl+O")
        accion("ejemplo", "La empresa de 1492", self.abrir_ejemplo)
        accion("ejemplo_02", "Evitar el desastre de Annual", lambda: self.abrir_ejemplo(EJEMPLO_02))
        accion("guardar", "Guardar", self.guardar, "Ctrl+S")
        accion("guardar_como", "Guardar como…", self.guardar_como, "Ctrl+Shift+S")
        accion("importar", "Importar alternativas…", self.importar, "Ctrl+I")
        accion("excel", "Tablas a Excel…", self.exportar_tablas, "Ctrl+E")
        accion("salir", "Salir", self.close, "Ctrl+Q")
        accion("deshacer", "Deshacer", self.puente.deshacer, "Ctrl+Z")
        accion("rehacer", "Rehacer", self.puente.rehacer, "Ctrl+Y", "Ctrl+Shift+Z")
        accion("acercar", "Acercar", lambda: self._zoom(0.1), "Ctrl++", "Ctrl+=")
        accion("alejar", "Alejar", lambda: self._zoom(-0.1), "Ctrl+-")
        accion("tamano", "Tamaño normal", lambda: self.vista.setZoomFactor(1), "Ctrl+0")
        accion("atajos", "Atajos de teclado", self._ver_atajos, "F1")
        accion("acerca", "Acerca de Kriteria", self._acerca_de)
        for n, (clave, texto) in enumerate(SECCIONES, 1):
            accion(f"ir_{clave}", texto, lambda c=clave: self._js("irASeccion", c), f"Ctrl+{n}")
        for formato, (titulo, *_) in FORMATOS.items():
            accion(f"figura_{formato}", f"Figura a {titulo}…", lambda f=formato: self._pedir_exportacion(f))
        self.addActions(list(self.acciones.values()))

    def _construir_menus(self) -> None:
        t, ac = self.t, self.acciones
        for a in ac.values():
            a.setText(t(a.data()))
        barra = self.menuBar()
        barra.clear()

        archivo = barra.addMenu(t("&Archivo"))
        archivo.addActions([ac["nuevo"], ac["abrir"]])
        self.menu_recientes = archivo.addMenu(t("Recientes"))
        self._llenar_recientes()
        ejemplos = archivo.addMenu(t("Ejemplos"))
        ejemplos.addActions([ac["ejemplo"], ac["ejemplo_02"]])
        archivo.addSeparator()
        archivo.addActions([ac["guardar"], ac["guardar_como"]])
        archivo.addSeparator()
        archivo.addAction(ac["importar"])
        self.menu_exportar = QMenu(t("Exportar"), self)
        self.menu_exportar.addActions([ac["excel"]])
        self.menu_exportar.addSeparator()
        self.menu_exportar.addActions([ac[f"figura_{f}"] for f in FORMATOS])
        margen = self.menu_exportar.addMenu(t("Margen de las figuras"))
        for clave, titulo in MARGENES.items():
            self._opcion(margen, t(titulo), clave == self.margen, lambda c=clave: self.fijar_margen(c))
        self._opcion(self.menu_exportar, t("Leyenda de nombres cortos bajo la figura"), self.leyenda,
                     lambda: self.fijar_leyenda(not self.leyenda))
        archivo.addMenu(self.menu_exportar)
        archivo.addSeparator()
        archivo.addAction(ac["salir"])

        barra.addMenu(t("&Editar")).addActions([ac["deshacer"], ac["rehacer"]])

        ver = barra.addMenu(t("&Ver"))
        ver.addActions([ac[f"ir_{c}"] for c, _ in SECCIONES])
        ver.addSeparator()
        tema = ver.addMenu(t("Tema"))
        for clave, titulo, _ in TEMAS:
            self._opcion(tema, t(titulo), clave == self._tema, lambda c=clave: self.fijar_tema(c))
        idioma = ver.addMenu(t("Idioma"))
        for clave, titulo in IDIOMAS.items():
            self._opcion(idioma, titulo, clave == self.t.idioma, lambda c=clave: self.fijar_idioma(c))
        ver.addSeparator()
        ver.addActions([ac["acercar"], ac["alejar"], ac["tamano"]])
        barra.addMenu(t("A&yuda")).addActions([ac["atajos"], ac["acerca"]])

        if not hasattr(self, "herramientas"):
            self.herramientas = QToolBar(self)
            self.herramientas.setMovable(False)
            self.herramientas.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
            self.addToolBar(self.herramientas)
        self.herramientas.clear()
        self.herramientas.setWindowTitle(t("Herramientas"))
        self.herramientas.addActions([ac["nuevo"], ac["abrir"], ac["guardar"]])
        self.herramientas.addSeparator()
        self.herramientas.addActions([ac["deshacer"], ac["rehacer"]])
        self.herramientas.addSeparator()
        self.herramientas.addAction(ac["importar"])
        boton = QToolButton()
        boton.setText(t("Exportar"))
        boton.setMenu(self.menu_exportar)
        boton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.herramientas.addWidget(boton)

    @staticmethod
    def _opcion(menu: QMenu, texto: str, marcada: bool, hacer) -> None:
        a = menu.addAction(texto)
        a.setCheckable(True)
        a.setChecked(marcada)
        # Rehacer los menús borra esta acción: se espera a que termine de ejecutarse.
        a.triggered.connect(lambda _=False: QTimer.singleShot(0, hacer))

    def _actualizar_estado(self) -> None:
        self._copiar.start()
        m = self.modelo
        archivo = m.ruta.name if m.ruta else self.t("Sin guardar")
        self.setWindowTitle(f"{m.nombre or self.t('Proyecto nuevo')}[*] · {archivo} · Kriteria")
        self.setWindowModified(m.modificado)
        self.acciones["deshacer"].setEnabled(m.puede_deshacer)
        self.acciones["rehacer"].setEnabled(m.puede_rehacer)
        completo = self.analisis.completo
        self.acciones["excel"].setEnabled(completo)
        for f in FORMATOS:
            self.acciones[f"figura_{f}"].setEnabled(self._lista and self.figura in self.disponibles)

    def _al_cambiar_vista(self, vista: str, disponibles: list) -> None:
        self.figura, self.disponibles = vista, disponibles
        self._actualizar_estado()

    def _zoom(self, paso: float) -> None:
        self.vista.setZoomFactor(min(2.5, max(0.6, self.vista.zoomFactor() + paso)))

    # --- Página ---
    def _js(self, funcion: str, *argumentos) -> None:
        lista = ", ".join(json.dumps(a) for a in argumentos)
        self.pagina.runJavaScript(f"window.Kriteria?.{funcion}?.({lista})")

    def mostrar(self, vista: str) -> None:
        self._js("fijarVista", vista)

    def _al_preparar(self) -> None:
        self._lista = True
        self._aplicar_tema()
        self._js("fijarIdioma", self.t.idioma, self.t.textos)
        self._js("empezar", self._vista_inicial)
        self._actualizar_estado()

    def fijar_tema(self, clave: str) -> None:
        self._tema = clave
        self._recordar("tema", clave)
        QGuiApplication.styleHints().setColorScheme({c: q for c, _, q in TEMAS}[clave])
        self._aplicar_tema()
        self._construir_menus()

    def _aplicar_tema(self, *_) -> None:
        oscuro = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        self.pagina.setBackgroundColor(Qt.GlobalColor.black if oscuro else Qt.GlobalColor.white)
        self._js("fijarTema", "dark" if oscuro else "light")
        # Color propio: Qt no actualiza el de los enlaces al cambiar de tema.
        enlace = ENLACE.replace("<a ", f'<a style="color:{"#b0b0b0" if oscuro else "#5f5f5f"}" ')
        self.autoria.setText(f"Kriteria · {AUTORIA} · {enlace}")

    def fijar_idioma(self, idioma: str) -> None:
        self.t.fijar(idioma)
        self._recordar("idioma", idioma)
        self._construir_menus()
        self._actualizar_estado()
        self._js("fijarIdioma", self.t.idioma, self.t.textos)
        self.puente.emitir()  # la biblioteca también se traduce

    # --- Confirmar lo que se está escribiendo antes de guardar, abrir o cerrar ---
    def _con_lo_escrito(self, hacer: Callable[[], None]) -> None:
        if not self._lista:
            hacer()
            return
        self._tras_confirmar = hacer
        self._js("confirmar")
        QTimer.singleShot(1500, lambda: self._seguir(hacer))  # si la página no responde

    def _seguir(self, solo: Callable[[], None] | None = None) -> None:
        hacer = self._tras_confirmar
        if hacer is None or (solo is not None and hacer is not solo):
            return
        self._tras_confirmar = None
        hacer()

    # --- Archivo ---
    def avisar_error(self, texto: str, error: Exception | None = None) -> None:
        detalle = ""
        if isinstance(error, ErrorModelo):
            detalle = "\n\n" + self.t(error.clave, **error.params)
        elif error is not None:
            detalle = f"\n\n{error}"
        QMessageBox.warning(self, "Kriteria", texto + detalle)

    def preguntar_guardar(self) -> str:
        """``guardar``, ``descartar`` o ``cancelar``."""
        t = self.t
        caja = QMessageBox(QMessageBox.Icon.Question, "Kriteria",
                           t("¿Guardar los cambios de «{nombre}»?",
                             nombre=self.modelo.nombre or t("Proyecto nuevo")), parent=self)
        caja.setInformativeText(t("Si no los guardas, se perderán."))
        guardar = caja.addButton(t("Guardar"), QMessageBox.ButtonRole.AcceptRole)
        descartar = caja.addButton(t("No guardar"), QMessageBox.ButtonRole.DestructiveRole)
        cancelar = caja.addButton(t("Cancelar"), QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(guardar)
        caja.setEscapeButton(cancelar)
        caja.exec()
        return {guardar: "guardar", descartar: "descartar"}.get(caja.clickedButton(), "cancelar")

    def _se_puede_dejar(self) -> bool:
        if not self.modelo.modificado:
            return True
        respuesta = self.preguntar_guardar()
        return respuesta == "descartar" or (respuesta == "guardar" and self._guardar_ya())

    def _estrenar(self, modelo: Modelo, vista: str) -> None:
        self.puente.fijar_analisis(Analisis(modelo))
        self._js("empezar", vista)
        self._actualizar_estado()

    def nuevo(self) -> None:
        def hacer() -> None:
            if self._se_puede_dejar():
                self._estrenar(Modelo(), "modelo")
        self._con_lo_escrito(hacer)

    def abrir(self) -> None:
        def hacer() -> None:
            if not self._se_puede_dejar():
                return
            ruta, _ = QFileDialog.getOpenFileName(
                self, self.t("Abrir proyecto"), self._carpeta(),
                self.t("Proyectos de Kriteria (*{ext})", ext=EXTENSION))
            if ruta:
                self.abrir_ruta(Path(ruta))
        self._con_lo_escrito(hacer)

    def abrir_ejemplo(self, ruta: Path = EJEMPLO) -> None:
        def hacer() -> None:
            if self._se_puede_dejar():
                modelo = cargar_proyecto(ruta)
                modelo.ruta = None  # guardar no debe modificar el ejemplo instalado
                self._estrenar(modelo, "ranking")
        self._con_lo_escrito(hacer)

    def ofrecer_recuperacion(self) -> None:
        """Al empezar: ofrece los cambios que dejó una sesión interrumpida."""
        pendiente = self.recuperacion.buscar()
        if pendiente is None:
            return
        respuesta = self.preguntar_recuperar(pendiente)
        if respuesta == "recuperar":
            self._estrenar(pendiente.modelo, "modelo")
            self.recuperacion.actualizar(pendiente.modelo)  # la copia nueva, antes de quitar la vieja
        if respuesta in ("recuperar", "eliminar"):
            self.recuperacion.descartar(pendiente)

    def preguntar_recuperar(self, pendiente) -> str:
        """``recuperar``, ``eliminar`` o ``despues``."""
        t = self.t
        caja = QMessageBox(QMessageBox.Icon.Question, "Kriteria",
                           t("Kriteria se cerró con cambios sin guardar en «{nombre}».",
                             nombre=pendiente.modelo.nombre or t("Proyecto nuevo")), parent=self)
        caja.setInformativeText(t("Son del {fecha}. ¿Quieres recuperarlos?",
                                  fecha=f"{pendiente.fecha:%d/%m/%Y %H:%M}"))
        si = caja.addButton(t("Recuperar"), QMessageBox.ButtonRole.AcceptRole)
        no = caja.addButton(t("Eliminar la copia"), QMessageBox.ButtonRole.DestructiveRole)
        luego = caja.addButton(t("Ahora no"), QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(si)
        caja.setEscapeButton(luego)
        caja.exec()
        return {si: "recuperar", no: "eliminar"}.get(caja.clickedButton(), "despues")

    def abrir_ruta(self, ruta: Path) -> bool:
        """Abre sin preguntar por los cambios del proyecto actual."""
        try:
            modelo = cargar_proyecto(ruta)
        except (OSError, ErrorModelo) as e:
            self.avisar_error(self.t("No se pudo abrir {archivo}", archivo=ruta.name), e)
            return False
        self._estrenar(modelo, "ranking" if Analisis(modelo).completo else "modelo")
        self._anotar_reciente(ruta)
        return True

    def guardar(self) -> None:
        self._con_lo_escrito(self._guardar_ya)

    def guardar_como(self) -> None:
        self._con_lo_escrito(lambda: self._guardar_ya(pedir_nombre=True))

    def _guardar_ya(self, pedir_nombre: bool = False) -> bool:
        ruta = self.modelo.ruta
        if ruta is None or pedir_nombre:
            elegido = self._pedir_destino(self.t("Guardar proyecto"), self._nombre_de_archivo(), EXTENSION,
                                          self.t("Proyectos de Kriteria (*{ext})", ext=EXTENSION))
            if elegido is None:
                return False
            ruta = elegido
        try:
            self.modelo.guardar(ruta)
        except OSError as e:
            self.avisar_error(self.t("No se pudo guardar {archivo}", archivo=ruta.name), e)
            return False
        self._anotar_reciente(ruta)
        self._actualizar_estado()
        self.statusBar().showMessage(self.t("Proyecto guardado en {ruta}", ruta=ruta), 5000)
        return True

    def _nombre_de_archivo(self) -> str:
        limpio = "".join(c if c.isalnum() or c in " -_" else " " for c in self.modelo.nombre)
        return "_".join(limpio.split()) or "proyecto"

    def _carpeta(self) -> str:
        if self.modelo.ruta:
            return str(self.modelo.ruta.parent)
        recientes = self._recientes()
        if recientes and Path(recientes[0]).parent.is_dir():
            return str(Path(recientes[0]).parent)
        return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)

    def _pedir_destino(self, titulo: str, nombre: str, extension: str, filtro: str) -> Path | None:
        ruta, _ = QFileDialog.getSaveFileName(
            self, titulo, str(Path(self._carpeta()) / f"{nombre}{extension}"), filtro)
        if not ruta:
            return None
        destino = Path(ruta)
        if destino.suffix.lower() != extension:
            destino = destino.with_name(destino.name + extension)
            if destino.exists():  # el diálogo solo avisó del nombre sin extensión
                self.avisar_error(self.t("Ya existe {archivo}. Elige otro nombre.", archivo=destino.name))
                return None
        return destino

    def _recientes(self) -> list[str]:
        valor = self._ajuste("recientes", [])
        return [valor] if isinstance(valor, str) else list(valor or [])

    def _anotar_reciente(self, ruta: Path) -> None:
        texto = str(ruta.resolve())
        self._recordar("recientes", [texto, *(r for r in self._recientes() if r != texto)][:RECIENTES])
        self._llenar_recientes()

    def _llenar_recientes(self) -> None:
        self.menu_recientes.clear()
        rutas = self._recientes()
        self.menu_recientes.setEnabled(bool(rutas))
        for ruta in rutas:
            a = self.menu_recientes.addAction(ruta.replace("&", "&&"))
            a.triggered.connect(lambda _=False, r=ruta: QTimer.singleShot(0, lambda: self._abrir_reciente(r)))

    def _abrir_reciente(self, ruta: str) -> None:
        def hacer() -> None:
            if self._se_puede_dejar():
                self.abrir_ruta(Path(ruta))
        self._con_lo_escrito(hacer)

    def closeEvent(self, evento) -> None:
        if not self._cerrando and self._lista:
            evento.ignore()

            def hacer() -> None:
                if self._se_puede_dejar():
                    self._cerrando = True
                    self.close()
            self._con_lo_escrito(hacer)
            return
        self._copiar.stop()
        self.recuperacion.terminar()
        self._recordar("geometria", self.saveGeometry())
        super().closeEvent(evento)

    # --- Importar y exportar ---
    def importar(self) -> None:
        def hacer() -> None:
            ruta, _ = QFileDialog.getOpenFileName(
                self, self.t("Importar alternativas"), self._carpeta(),
                self.t("Excel y CSV") + " (*.xlsx *.xlsm *.csv *.tsv *.txt)")
            if not ruta:
                return
            try:
                dialogo = DialogoImportar(Path(ruta), self.modelo, self.t, self)
            except (ErrorModelo, OSError) as e:
                self.avisar_error(self.t("No se pudo abrir {archivo}", archivo=Path(ruta).name), e)
                return
            if dialogo.exec():
                self.puente.emitir(forzar=True)
                self._actualizar_estado()
                self._js("fijarVista", "modelo")
                self._js("elegirEnEditor", "alternativas")
                self.statusBar().showMessage(
                    self.t("Alternativas importadas: {n}", n=dialogo.importadas), 6000)
        self._con_lo_escrito(hacer)

    def exportar_tablas(self) -> None:
        def hacer() -> None:
            destino = self._pedir_destino(self.t("Exportar tablas a Excel"), self._nombre_de_archivo(),
                                          ".xlsx", "Excel (*.xlsx)")
            if destino is None:
                return
            try:
                exportar_excel(self.analisis, destino, self.t)
            except (OSError, ErrorModelo) as e:
                self.avisar_error(self.t("No se pudo guardar {archivo}", archivo=destino.name), e)
                return
            self.statusBar().showMessage(self.t("Tablas guardadas en {ruta}", ruta=destino), 6000)
        self._con_lo_escrito(hacer)

    def _pedir_exportacion(self, formato: str) -> None:
        titulo, sufijo, extension, _ = FORMATOS[formato]
        destino = self._pedir_destino(
            self.t("Exportar figura a {formato}", formato=titulo),
            f"{self._nombre_de_archivo()}-{self.figura}{sufijo}", extension, f"{titulo} (*{extension})")
        if destino is None:
            return

        def al_terminar(error: str) -> None:
            if error:
                self.avisar_error(self.t("No se pudo exportar la figura."), OSError(error))
            else:
                self.statusBar().showMessage(self.t("Figura guardada en {ruta}", ruta=destino), 6000)

        self.exportador.exportar(formato, destino, al_terminar, self.margen, self.leyenda)

    def fijar_margen(self, margen: str) -> None:
        self.margen = margen if margen in MARGENES else "normal"
        self._recordar("figuras/margen", self.margen)
        self._construir_menus()

    def fijar_leyenda(self, leyenda: bool) -> None:
        self.leyenda = bool(leyenda)
        self._recordar("figuras/leyenda", self.leyenda)
        self._construir_menus()

    # --- Ayuda ---
    def _ver_atajos(self) -> None:
        t = self.t
        propios = [(a.text().replace("&", "").rstrip("…"),
                    " / ".join(s.toString(QKeySequence.SequenceFormat.NativeText) for s in a.shortcuts()))
                   for a in self.acciones.values() if a.shortcuts()]
        arbol = [(t("Recorrer el árbol"), "↑ ↓"), (t("Añadir subcriterio"), "Ins"),
                 (t("Añadir otro criterio a este nivel"), t("Intro")), (t("Renombrar"), "F2"),
                 (t("Reordenar"), "Alt+↑ / Alt+↓"), (t("Eliminar"), t("Supr")),
                 (t("En el deslizador: cambiar el juicio"), "← →"),
                 (t("En el deslizador: siguiente par pendiente"), t("Intro"))]

        def filas(pares) -> str:
            return "".join(f"<tr><td>{a}&nbsp;&nbsp;&nbsp;</td><td><b>{b}</b></td></tr>" for a, b in pares)

        QMessageBox.information(
            self, t("Atajos de teclado"),
            f"<table>{filas(propios)}</table><p><b>{t('En el modelo')}</b></p><table>{filas(arbol)}</table>")

    def _acerca_de(self) -> None:
        QMessageBox.about(self, "Kriteria", "<h3>Kriteria " + __version__ + "</h3><p>"
                          + self.t("Decisión multicriterio con el método AHP.") + f"</p><p>{AUTORIA}<br>{ENLACE}</p><p>"
                          + self.t("Incluye d3 (ISC), Qt y PySide6 (LGPLv3), numpy (BSD) y openpyxl (MIT).")
                          + "</p>")
