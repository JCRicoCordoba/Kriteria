"""Copia de los cambios sin guardar, por si la aplicación se cierra de golpe.

Cada ventana escribe su propia copia y la protege con un bloqueo. Al empezar, una copia
cuyo bloqueo está libre pertenece a una sesión que no terminó bien.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QLockFile

from kriteria.core import ErrorModelo, Modelo


@dataclass
class Pendiente:
    archivo: Path
    modelo: Modelo
    fecha: datetime


class Recuperacion:
    """``carpeta=None`` no hace nada (pruebas y herramientas)."""

    def __init__(self, carpeta: Path | None):
        self._carpeta = carpeta
        self._archivo: Path | None = None
        self._bloqueo: QLockFile | None = None
        if carpeta is None:
            return
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
        except OSError:
            return
        archivo = carpeta / f"{uuid.uuid4().hex}.json"
        bloqueo = QLockFile(str(archivo.with_suffix(".lock")))
        bloqueo.setStaleLockTime(0)  # solo caduca si su proceso ya no existe
        if bloqueo.tryLock(0):
            self._archivo, self._bloqueo = archivo, bloqueo

    def actualizar(self, modelo: Modelo) -> None:
        """Escribe la copia si hay cambios sin guardar y la quita si no los hay."""
        if self._archivo is None:
            return
        try:
            if not modelo.modificado:
                self._archivo.unlink(missing_ok=True)
                return
            texto = json.dumps({"ruta": str(modelo.ruta) if modelo.ruta else None, "datos": modelo.datos},
                               ensure_ascii=False)
            temporal = self._archivo.with_suffix(".tmp")
            temporal.write_text(texto, encoding="utf-8")
            os.replace(temporal, self._archivo)
        except OSError:
            pass  # es una red de seguridad: si falla, no debe estorbar

    def terminar(self) -> None:
        """Cierre normal: la copia ya no hace falta."""
        if self._archivo is not None:
            try:
                self._archivo.unlink(missing_ok=True)
            except OSError:
                pass
            self._bloqueo.unlock()
            self._archivo = None

    def buscar(self) -> Pendiente | None:
        """La copia más reciente que dejó una sesión interrumpida."""
        if self._archivo is None:
            return None
        halladas = []
        for archivo in self._carpeta.glob("*.json"):
            if archivo == self._archivo:
                continue
            bloqueo = QLockFile(str(archivo.with_suffix(".lock")))
            bloqueo.setStaleLockTime(0)
            if not bloqueo.tryLock(0):
                continue  # es de otra ventana abierta
            try:
                d = json.loads(archivo.read_text(encoding="utf-8"))
                modelo = Modelo(d["datos"], Path(d["ruta"]) if d["ruta"] else None)
                modelo.marcar_sin_guardar()
                halladas.append(Pendiente(archivo, modelo, datetime.fromtimestamp(archivo.stat().st_mtime)))
            except (OSError, ValueError, KeyError, TypeError, ErrorModelo):
                pass  # ilegible: se deja donde está
            finally:
                bloqueo.unlock()
        return max(halladas, key=lambda p: p.fecha, default=None)

    @staticmethod
    def descartar(pendiente: Pendiente) -> None:
        try:
            pendiente.archivo.unlink(missing_ok=True)
        except OSError:
            pass
