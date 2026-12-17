"""Síntesis aditiva en los modos distributivo e ideal."""

from __future__ import annotations

import numpy as np

MODOS = ("distributivo", "ideal")


def normalizar_locales(locales: np.ndarray, modo: str) -> np.ndarray:
    """Normaliza cada columna (criterio): suma 1 en distributivo, máximo 1 en ideal."""
    p = np.asarray(locales, dtype=float)
    if modo == "distributivo":
        divisor = p.sum(axis=0)
    elif modo == "ideal":
        divisor = p.max(axis=0)
    else:
        raise ValueError(f"Modo desconocido: {modo!r}")
    # Una columna nula (al explorar notas) no aporta nada, en lugar de dar NaN.
    return np.divide(p, divisor, out=np.zeros_like(p), where=divisor > 0)


def contribuciones(locales: np.ndarray, pesos: np.ndarray, modo: str) -> np.ndarray:
    """Aporte de cada criterio (columnas) a la prioridad global de cada alternativa (filas).

    El total de la matriz es 1, también en modo ideal, para que ambos modos se
    puedan leer en la misma escala.
    """
    aportes = normalizar_locales(locales, modo) * np.asarray(pesos, dtype=float)
    return aportes / aportes.sum()


def sintetizar(locales: np.ndarray, pesos: np.ndarray, modo: str) -> np.ndarray:
    """Prioridad global de cada alternativa; suma 1."""
    return contribuciones(locales, pesos, modo).sum(axis=1)


def rendimiento(locales: np.ndarray, pesos: np.ndarray) -> np.ndarray:
    """Puntuación ideal sin normalizar: 1 es una alternativa que es la mejor en todo."""
    return normalizar_locales(locales, "ideal") @ np.asarray(pesos, dtype=float)
