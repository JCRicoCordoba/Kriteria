"""Genera las capturas de docs/capturas con la aplicación real.

Uso: python tools/capturas.py
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kriteria.core import Analisis, cargar_proyecto  # noqa: E402
from kriteria.ui.ventana import VentanaPrincipal  # noqa: E402

DESTINO = RAIZ / "docs" / "capturas"


def pausa(ms: int) -> None:
    bucle = QEventLoop()
    QTimer.singleShot(ms, bucle.quit)
    bucle.exec()


def main() -> int:
    DESTINO.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    v = VentanaPrincipal(Analisis(cargar_proyecto()), "claro")
    v.show()
    pausa(4000)
    errores, hechas = [], []
    for tema in ("claro", "oscuro"):
        v.fijar_tema(tema)
        v.mostrar("modelo")
        pausa(700)
        v.grab().save(str(DESTINO / f"ventana-modelo-{tema}.png"))
        for figura in list(v.disponibles):
            v.mostrar(figura)
            pausa(900)
            v.grab().save(str(DESTINO / f"ventana-{figura}-{tema}.png"))

            def fin(error, figura=figura):
                hechas.append(figura)
                if error:
                    errores.append(f"{figura}: {error}")

            previas = len(hechas)
            v.exportador.exportar("png2", DESTINO / f"{figura}-{tema}.png", fin)
            for _ in range(100):
                if len(hechas) > previas:
                    break
                pausa(100)
            else:
                errores.append(f"{figura}: tiempo agotado")
    errores += v.pagina.errores
    print("\n".join(errores) or f"Capturas guardadas en {DESTINO}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
