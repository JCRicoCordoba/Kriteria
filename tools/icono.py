"""Dibuja el icono de Kriteria: ``kriteria/ui/icono.png`` y ``kriteria/ui/icono.ico``.

Uso: python tools/icono.py
"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

DESTINO = Path(__file__).resolve().parent.parent / "kriteria" / "ui"
TAMANOS = (16, 24, 32, 48, 64, 128, 256)
# Un ranking: la primera barra, destacada. Medidas sobre un lado de 16.
BARRAS = ((3, 10, "#00b493"), (7, 7, "#ffffff"), (11, 4, "#ffffff"))


def dibujar(lado: int) -> QImage:
    imagen = QImage(lado, lado, QImage.Format.Format_ARGB32)
    imagen.fill(Qt.GlobalColor.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.scale(lado / 16, lado / 16)
    p.setBrush(QColor("#46566e"))
    p.drawRoundedRect(QRectF(0, 0, 16, 16), 3, 3)
    for y, ancho, color in BARRAS:
        p.setBrush(QColor(color))
        p.drawRect(QRectF(3, y, ancho, 2))
    p.end()
    return imagen


def png(imagen: QImage) -> bytes:
    memoria = QBuffer()
    memoria.open(QIODevice.OpenModeFlag.WriteOnly)
    imagen.save(memoria, "PNG")
    return bytes(memoria.data())


def main() -> int:
    app = QGuiApplication(sys.argv[:1])  # noqa: F841
    datos = [png(dibujar(n)) for n in TAMANOS]
    (DESTINO / "icono.png").write_bytes(datos[-1])
    cabecera, posicion = struct.pack("<HHH", 0, 1, len(datos)), 6 + 16 * len(datos)
    for n, d in zip(TAMANOS, datos):
        cabecera += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(d), posicion)
        posicion += len(d)
    (DESTINO / "icono.ico").write_bytes(cabecera + b"".join(datos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
