"""Sensibilidad de las valoraciones: cambiar una sola nota y dejar fijo el resto."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from .sintesis import normalizar_locales

TOLERANCIA = 1e-9


@dataclass(frozen=True)
class NotaCritica:
    """Nota a la que una alternativa pierde (si es la ganadora) o gana (si es rival)."""

    alternativa: int
    criterio: int
    actual: float
    exacta: float | None  # nota del empate, dentro de la escala
    entera: float | None  # primera nota posible que cambia el resultado; None si no la hay
    nueva_ganadora: int | None  # quién gana (o empata) con esa nota
    margen_extremo: float  # ventaja sobre la mejor de las demás con la nota extrema


@dataclass(frozen=True)
class Notas:
    """Notas de un criterio y cómo se convierten en valores «más es mejor»."""

    valores: np.ndarray  # una por alternativa
    a_local: Callable[[np.ndarray], np.ndarray]
    peor: float
    mejor: float
    posibles: tuple[float, ...] | None = None  # None: cualquier valor entre peor y mejor


def _entre(candidatas: Sequence[float], actual: float, extremo: float) -> list[float]:
    """Notas posibles desde la actual hasta el extremo, en el orden en que se alcanzan."""
    bajo, alto = sorted((actual, extremo))
    dentro = [c for c in candidatas if bajo - 1e-12 <= c <= alto + 1e-12]
    return sorted(dentro, key=lambda c: abs(c - actual))


def notas_criticas_columnas(
        locales: np.ndarray, columnas: Sequence[Notas | None], pesos: np.ndarray,
        modo: str) -> tuple[int, list[list[NotaCritica | None]]]:
    """Devuelve la ganadora y, por alternativa y criterio, su nota crítica.

    Mejorar una nota propia nunca empeora la ventaja propia, así que hay como
    mucho un cambio y se puede acotar por bisección en ambos modos de síntesis.
    Empatar no cuenta como ganar. Los criterios sin notas (``None``) se saltan.
    """
    locales = np.asarray(locales, dtype=float)
    p = normalizar_locales(locales, modo)
    total = p @ pesos
    ganadora = int(np.argmax(total))
    resultado: list[list[NotaCritica | None]] = []
    for a in range(len(locales)):
        fila: list[NotaCritica | None] = []
        for j, columna in enumerate(columnas):
            if columna is None:
                fila.append(None)
                continue
            actual = float(columna.valores[a])
            gana = a == ganadora
            extremo = float(columna.peor if gana else columna.mejor)
            resto = total - p[:, j] * pesos[j]

            def margen(nota, a=a, j=j, columna=columna, resto=resto) -> tuple[float, int]:
                """Ventaja sobre la mejor de las demás, y cuál es esa."""
                v = columna.valores.copy()
                v[a] = nota
                nueva = normalizar_locales(columna.a_local(v)[:, None], modo)[:, 0]
                s = resto + nueva * pesos[j]
                s = s / s.sum() if s.sum() > 0 else s
                propia = s[a]
                s[a] = -np.inf
                rival = int(np.argmax(s))
                return float(propia - s[rival]), rival

            final = margen(extremo)[0]
            exacta = posible = nueva = None
            if final <= TOLERANCIA if gana else final >= -TOLERANCIA:
                antes, despues = actual, extremo  # el empate queda siempre entre las dos
                for _ in range(50):
                    medio = (antes + despues) / 2
                    if (margen(medio)[0] < 0) == gana:
                        despues = medio
                    else:
                        antes = medio
                exacta = (antes + despues) / 2
                if columna.posibles is None:
                    posible = exacta
                else:
                    for c in _entre(columna.posibles, actual, extremo):
                        m = margen(c)[0]
                        if m <= TOLERANCIA if gana else m > TOLERANCIA:
                            posible = c
                            break
                if posible is not None:
                    nueva = margen(posible)[1] if gana else a
            fila.append(NotaCritica(a, j, actual, exacta, posible, nueva, final))
        resultado.append(fila)
    return ganadora, resultado


def notas_criticas(notas: np.ndarray, pesos: np.ndarray, modo: str,
                   escala: tuple[int, int]) -> tuple[int, list[list[NotaCritica]]]:
    """Caso habitual: todas las notas en la misma escala de enteros, más es mejor."""
    notas = np.asarray(notas, dtype=float)
    minimo, maximo = escala
    enteras = tuple(range(minimo, maximo + 1))
    columnas = [Notas(notas[:, j], lambda v: v, minimo, maximo, enteras)
                for j in range(notas.shape[1])]
    return notas_criticas_columnas(notas, columnas, pesos, modo)
