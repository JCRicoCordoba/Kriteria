"""Escalas de rating disponibles en todos los proyectos."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path

from kriteria.core import ErrorModelo

INCORPORADAS = [
    ("Cinco niveles", [("Muy alto", 1.0), ("Alto", 0.75), ("Medio", 0.5), ("Bajo", 0.25), ("Muy bajo", 0.0)]),
    ("Cumplimiento", [("Cumple", 1.0), ("Cumple en parte", 0.5), ("No cumple", 0.0)]),
    ("Impacto (menos es mejor)", [("Nulo", 1.0), ("Leve", 0.7), ("Moderado", 0.4), ("Grave", 0.1)]),
]


class Biblioteca:
    """``ruta=None`` la deja solo en memoria (pruebas)."""

    def __init__(self, ruta: Path | None, t: Callable[..., str]):
        self._ruta = ruta
        self._t = t
        self._propias: list[dict] = []
        if ruta is not None and ruta.exists():
            try:
                leidas = json.loads(ruta.read_text(encoding="utf-8"))
                self._propias = [e for e in leidas if isinstance(e, dict) and e.get("niveles")]
            except (OSError, ValueError, TypeError):
                # Un archivo dañado no impide trabajar; se aparta para no perderlo al guardar.
                try:
                    ruta.replace(ruta.with_suffix(".danado.json"))
                except OSError:
                    pass

    def _escalas(self) -> list[dict]:
        t = self._t
        return [{"nombre": t(n), "metodo": "directo", "juicios": {},
                 "niveles": [{"nombre": t(x), "valor": v} for x, v in niveles]}
                for n, niveles in INCORPORADAS] + self._propias

    def resumen(self) -> list[dict]:
        return [{"nombre": e["nombre"], "niveles": [n["nombre"] for n in e["niveles"]],
                 "incorporada": i < len(INCORPORADAS)} for i, e in enumerate(self._escalas())]

    def escala(self, i: int) -> dict:
        return copy.deepcopy(self._escalas()[i])

    def guardar(self, escala: dict) -> None:
        """Añade la escala, o sustituye a la propia del mismo nombre."""
        if not escala["nombre"].strip():
            raise ErrorModelo("Pon nombre a la escala antes de guardarla")
        nueva = {k: copy.deepcopy(escala[k]) for k in ("nombre", "metodo", "niveles", "juicios")}
        self._escribir([e for e in self._propias if e["nombre"] != escala["nombre"]] + [nueva])

    def quitar(self, i: int) -> None:
        k = i - len(INCORPORADAS)
        if not 0 <= k < len(self._propias):
            raise ErrorModelo("Las escalas incorporadas no se pueden quitar")
        self._escribir(self._propias[:k] + self._propias[k + 1:])

    def _escribir(self, propias: list[dict]) -> None:
        if self._ruta is not None:
            try:
                self._ruta.parent.mkdir(parents=True, exist_ok=True)
                self._ruta.write_text(json.dumps(propias, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError as e:
                raise ErrorModelo("No se pudo guardar la biblioteca: {error}", error=str(e)) from e
        self._propias = propias
