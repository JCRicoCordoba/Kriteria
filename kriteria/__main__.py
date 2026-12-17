"""Punto de entrada: ``python -m kriteria``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def main() -> int:
    opciones = argparse.ArgumentParser(prog="kriteria", description="Decisión multicriterio (AHP)")
    opciones.add_argument("archivo", nargs="?", type=Path, help="proyecto que se abre al empezar")
    opciones.add_argument("--proyecto", type=Path, help="lo mismo que ARCHIVO")
    opciones.add_argument("--nuevo", action="store_true", help="empieza con un proyecto vacío")
    opciones.add_argument("--tema", choices=["sistema", "claro", "oscuro"])
    opciones.add_argument("--idioma", choices=["es", "en"])
    opciones.add_argument("--comprobar", type=Path, metavar="CARPETA",
                          help="prueba el programa, guarda el resultado en CARPETA y sale")
    args = opciones.parse_args()

    if getattr(sys, "frozen", False) and sys.platform == "linux":
        # El navegador que abre los enlaces no debe cargar las bibliotecas del programa.
        original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        os.environ.pop("LD_LIBRARY_PATH", None)
        if original:
            os.environ["LD_LIBRARY_PATH"] = original

    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox

    from kriteria.core import Analisis, Modelo, cargar_proyecto
    from kriteria.ui.ventana import VentanaPrincipal  # WebEngine antes de crear QApplication

    if sys.platform == "win32":  # icono propio en la barra de tareas, no el de Python
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kriteria")
    app = QApplication(sys.argv[:1])
    app.setOrganizationName("Kriteria")
    app.setApplicationName("Kriteria")
    app.setStyle("Fusion")  # mismo aspecto en Windows y Linux
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "ui" / "icono.png")))

    ruta = args.proyecto or args.archivo
    try:
        modelo = Modelo() if args.nuevo else cargar_proyecto(ruta) if ruta else cargar_proyecto()
    except (OSError, ValueError) as e:
        mensaje = f"No se pudo abrir el proyecto: {e}"
        if sys.stderr is None:  # el ejecutable no tiene consola
            QMessageBox.warning(None, "Kriteria", mensaje)
        else:
            print(mensaje, file=sys.stderr)
        return 1
    if ruta is None:
        modelo.ruta = None  # guardar no debe modificar el ejemplo instalado

    analisis = Analisis(modelo)
    inicial = "ranking" if analisis.completo else "modelo"
    if args.comprobar:
        from kriteria.ui.comprobacion import comprobar
        ventana = VentanaPrincipal(analisis, args.tema, args.idioma, vista_inicial=inicial)
        ventana.show()
        return comprobar(ventana, args.comprobar)
    ventana = VentanaPrincipal(analisis, args.tema, args.idioma, QSettings(), inicial)
    ventana.show()
    ventana.puente.preparado.connect(lambda: QTimer.singleShot(0, ventana.ofrecer_recuperacion))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
