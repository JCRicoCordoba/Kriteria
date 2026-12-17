"""Árbol de decisión pequeño (CART) para explicar simulaciones con reglas legibles.

Se entrena con una mitad de las simulaciones; las frecuencias que se enseñan se miden en
la otra mitad, para no presumir de más acierto del que tiene.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PROFUNDIDAD = 3
MINIMO_CASOS = 0.01  # fracción de simulaciones con cambio para que merezca la pena explicarlo
MINIMO_HOJA = 0.01
CORTES = 40


@dataclass(frozen=True)
class Regla:
    condiciones: dict[int, tuple[float | None, float | None]]  # columna -> (mayor que, hasta)
    ocurre: float  # fracción de las simulaciones que cumplen las condiciones
    cambia: float  # de ellas, fracción en que cambia el resultado
    recoge: float  # fracción de todos los cambios que caen aquí


def _mejor_corte(x: np.ndarray, y: np.ndarray, minimo: int) -> tuple[int, float] | None:
    """Columna y umbral que más reducen la impureza de Gini."""
    n, positivos = len(y), y.sum()
    mejor, elegido = positivos * (n - positivos) / n - 1e-9, None
    if mejor <= 0:
        return None
    for j in range(x.shape[1]):
        for corte in np.unique(np.quantile(x[:, j], np.linspace(0, 1, CORTES + 2)[1:-1])):
            izquierda = x[:, j] <= corte
            ni = int(izquierda.sum())
            if ni < minimo or n - ni < minimo:
                continue
            pi = y[izquierda].sum()
            pd = positivos - pi
            impureza = pi * (ni - pi) / ni + pd * (n - ni - pd) / (n - ni)
            if impureza < mejor:
                mejor, elegido = impureza, (j, float(corte))
    return elegido


def reglas(x: np.ndarray, y: np.ndarray, x_prueba: np.ndarray, y_prueba: np.ndarray) -> list[Regla]:
    """Reglas del árbol, de mayor a menor frecuencia de cambio. Vacía si casi nunca cambia."""
    if not x.shape[1] or not MINIMO_CASOS <= y.mean() <= 1 - MINIMO_CASOS:
        return []
    minimo = max(1, int(MINIMO_HOJA * len(y)))
    salida: list[Regla] = []

    def crecer(x, y, xp, yp, condiciones: dict, nivel: int) -> None:
        corte = _mejor_corte(x, y, minimo) if nivel < PROFUNDIDAD else None
        if corte is None:
            if condiciones and len(yp):
                salida.append(Regla(condiciones, len(yp) / len(y_prueba), float(yp.mean()),
                                    float(yp.sum() / max(1, y_prueba.sum()))))
            return
        j, umbral = corte
        mayor, hasta = condiciones.get(j, (None, None))
        a, b = x[:, j] <= umbral, xp[:, j] <= umbral
        crecer(x[a], y[a], xp[b], yp[b], {**condiciones, j: (mayor, umbral)}, nivel + 1)
        crecer(x[~a], y[~a], xp[~b], yp[~b], {**condiciones, j: (umbral, hasta)}, nivel + 1)

    crecer(x, y, x_prueba, y_prueba, {}, 0)
    return sorted(salida, key=lambda r: -r.cambia)
