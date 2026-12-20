"""Exporta todas las figuras de un proyecto a SVG y PNG 2x.

Uso: python tools/figuras.py kriteria/ejemplos/ejemplo_01.json docs/ejemplo_01 [--tema oscuro]
     [--margen normal|pequeno|ninguno] [--leyenda]
"""

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kriteria.core import Analisis, cargar_proyecto  # noqa: E402
from kriteria.ui.exportacion import FORMATOS, MARGENES  # noqa: E402
from kriteria.ui.ventana import VentanaPrincipal  # noqa: E402

NOMBRES = {
    "ranking": "a-ranking",
    "contribuciones": "b-contribuciones",
    "pesos": "c-pesos",
    "matriz": "d-matriz-de-pares",
    "comparada": "e-sensibilidad",
    "perfil": "f-perfil",
    "notas": "g-valoraciones",
    "sintesis": "h-sintesis",
    "jerarquia": "i-jerarquia",
    "consistencia": "j-consistencia",
    "montecarlo": "k-montecarlo",
    "smaa": "l-smaa",
    "sobol": "m-sobol",
    "flujo": "n-flujo",
    "anillos": "o-anillos",
    "ventajas": "p-ventajas-cruzadas",
    "paralelas": "q-coordenadas-paralelas",
}


def pausa(ms: int) -> None:
    bucle = QEventLoop()
    QTimer.singleShot(ms, bucle.quit)
    bucle.exec()


def main() -> int:
    opciones = argparse.ArgumentParser()
    opciones.add_argument("proyecto", type=Path)
    opciones.add_argument("destino", type=Path)
    opciones.add_argument("--tema", choices=["claro", "oscuro"], default="claro")
    opciones.add_argument("--margen", choices=list(MARGENES), default="normal")
    opciones.add_argument("--leyenda", action="store_true", help="añade el significado de los nombres cortos")
    args = opciones.parse_args()
    args.destino.mkdir(parents=True, exist_ok=True)

    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    v = VentanaPrincipal(Analisis(cargar_proyecto(args.proyecto)), args.tema)
    listo = []
    v.puente.preparado.connect(lambda: listo.append(True))
    v.show()
    for _ in range(200):
        if listo:
            break
        pausa(100)
    pausa(500)
    errores = []
    if not v.disponibles:
        errores.append("El proyecto está incompleto: no hay figuras que exportar")
    for figura in (f for f in NOMBRES if f in v.disponibles):
        v.mostrar(figura)
        pausa(300)
        for formato in ("svg", "png2"):
            _, sufijo, extension, _ = FORMATOS[formato]
            ruta = args.destino / f"{NOMBRES[figura]}{sufijo}{extension}"
            fin = []
            v.exportador.exportar(formato, ruta, fin.append, args.margen, args.leyenda)
            for _ in range(100):
                if fin:
                    break
                pausa(100)
            if fin != [""]:
                errores.append(f"{ruta.name}: {fin or 'tiempo agotado'}")
    errores += v.pagina.errores
    print("\n".join(errores) or f"Figuras guardadas en {args.destino}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
