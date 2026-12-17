"""Sensibilidad por gradiente: variar el peso de un criterio de 0 a 1."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .sintesis import normalizar_locales, sintetizar


TOLERANCIA = 1e-12  # diferencias menores son un empate


@dataclass(frozen=True)
class Cruce:
    """Peso del criterio en el que dos alternativas empatan."""

    a: int
    b: int
    peso: float
    prioridad: float
    cambia_lider: bool


@dataclass(frozen=True)
class PesoCritico:
    """Pesos de un criterio en los que deja de ganar la alternativa ganadora."""

    ganadora: int
    cambios: list[tuple[float, int]]  # (peso, nueva ganadora): uno por debajo y otro por encima
    empates: list[tuple[float, int]]  # alternativas que solo empatan en el 0 % o en el 100 %
    critico: float | None  # el cambio más cercano al peso actual

    @property
    def sin_cambio(self) -> bool:
        return not self.cambios


def repartir_pesos(pesos: np.ndarray, criterio: int, valor: float) -> np.ndarray:
    """Fija el peso de un criterio y reparte el resto en proporción a los pesos dados."""
    w = np.asarray(pesos, dtype=float)
    if not 0 <= criterio < len(w):
        raise IndexError("Criterio fuera de rango")
    if not 0 <= valor <= 1:
        raise ValueError("El peso debe estar entre 0 y 1")
    if len(w) == 1:
        return np.ones(1)
    otros = w.copy()
    otros[criterio] = 0
    suma = otros.sum()
    if suma > 0:
        otros /= suma
    else:  # sin proporción de referencia: reparto a partes iguales
        otros[:] = 1 / (len(w) - 1)
        otros[criterio] = 0
    resultado = otros * (1 - valor)
    resultado[criterio] = valor
    return resultado


def _recta(pesos: np.ndarray, criterio: int) -> tuple[np.ndarray, np.ndarray]:
    return repartir_pesos(pesos, criterio, 0.0), repartir_pesos(pesos, criterio, 1.0)


# Los pesos de las hojas varían en línea recta entre los que tienen con el criterio al
# 0 % (``en_cero``) y al 100 % (``en_uno``). Vale para un criterio de cualquier nivel.

def curva_recta(locales: np.ndarray, en_cero: np.ndarray, en_uno: np.ndarray, modo: str,
                puntos: int = 101) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve ``(x, y)``: pesos de 0 a 1 y prioridades (alternativas x puntos)."""
    x = np.linspace(0, 1, puntos)
    y = normalizar_locales(locales, modo) @ (np.outer(en_cero, 1 - x) + np.outer(en_uno, x))
    return x, y / y.sum(axis=0)


def curva_gradiente(locales: np.ndarray, pesos: np.ndarray, criterio: int,
                    modo: str, puntos: int = 101) -> tuple[np.ndarray, np.ndarray]:
    return curva_recta(locales, *_recta(pesos, criterio), modo, puntos)


def _diferencia(a: float, b: float) -> float:
    d = float(a - b)
    return 0.0 if abs(d) < TOLERANCIA else d


def peso_critico_recta(locales: np.ndarray, en_cero: np.ndarray, en_uno: np.ndarray,
                       actual: float, modo: str) -> PesoCritico:
    """Hasta dónde puede variar el peso de un criterio sin que cambie la ganadora.

    La ventaja de la ganadora sobre cada rival es lineal en el peso, así que
    pierde el primer puesto en la raíz más cercana al peso actual por cada lado.
    """
    p = normalizar_locales(locales, modo)
    s0, s1 = p @ en_cero, p @ en_uno
    ganadora = int(np.argmax(s0 * (1 - actual) + s1 * actual))
    abajo, arriba, empates = [], [], []
    for rival in range(len(p)):
        if rival == ganadora:
            continue
        d0 = _diferencia(s0[ganadora], s0[rival])
        d1 = _diferencia(s1[ganadora], s1[rival])
        if d0 * d1 < 0:
            w = d0 / (d0 - d1)
            (abajo if w < actual else arriba).append((w, rival))
        elif d0 != d1:  # ventaja nula solo en un extremo
            if d0 == 0:
                empates.append((0.0, rival))
            elif d1 == 0:
                empates.append((1.0, rival))
    cambios = ([max(abajo)] if abajo else []) + ([min(arriba)] if arriba else [])
    critico = min((w for w, _ in cambios), key=lambda w: abs(w - actual), default=None)
    return PesoCritico(ganadora, cambios, empates, critico)


def peso_critico(locales: np.ndarray, pesos: np.ndarray, criterio: int,
                 modo: str) -> PesoCritico:
    return peso_critico_recta(locales, *_recta(pesos, criterio), float(pesos[criterio]), modo)


def cruces_recta(locales: np.ndarray, en_cero: np.ndarray, en_uno: np.ndarray,
                 modo: str) -> list[Cruce]:
    """Cruces exactos entre pares de alternativas, ordenados por peso.

    Antes de renormalizar, cada puntuación es lineal en el peso, y dividir todas
    por el mismo total no mueve los empates; por eso la solución es cerrada
    también en modo ideal.
    """
    p = normalizar_locales(locales, modo)
    s0, s1 = p @ en_cero, p @ en_uno
    encontrados = []
    for a, b in combinations(range(len(p)), 2):
        d0 = _diferencia(s0[a], s0[b])
        d1 = _diferencia(s1[a], s1[b])
        if d0 * d1 >= 0:  # no se cortan dentro de (0, 1), o coinciden
            continue
        w = float(d0 / (d0 - d1))
        y = sintetizar(locales, en_cero * (1 - w) + en_uno * w, modo)
        encontrados.append(Cruce(a, b, w, float(y[a]), bool(np.isclose(y[a], y.max()))))
    return sorted(encontrados, key=lambda c: c.peso)


def cruces(locales: np.ndarray, pesos: np.ndarray, criterio: int, modo: str) -> list[Cruce]:
    return cruces_recta(locales, *_recta(pesos, criterio), modo)
