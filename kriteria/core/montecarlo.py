"""Monte Carlo: ¿se mantiene el resultado si pesos y valoraciones son inciertos?

Cada simulación sortea a la vez todos los datos inciertos (véase ``muestreo``).
La semilla es fija: el mismo proyecto da siempre el mismo resultado.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .evaluacion import EvaluacionModelo
from .muestreo import Muestreo, puestos_de

SIMULACIONES = 10_000
MAXIMO = 0.5  # variación máxima admitida
_BLOQUE = 2_000_000  # valores por bloque, para acotar la memoria


@dataclass(frozen=True)
class Simulacion:
    """Todo por alternativa, en el orden de la evaluación."""

    simulaciones: int
    gana: np.ndarray  # fracción de simulaciones en que queda primera; los empates se reparten
    puestos: np.ndarray  # alternativa x puesto
    media: np.ndarray
    p5: np.ndarray
    p95: np.ndarray


def simular(ev: EvaluacionModelo, modo: str, pesos: float, notas: float,
            simulaciones: int = SIMULACIONES, semilla: int = 1) -> Simulacion:
    azar = np.random.default_rng(semilla)
    m = Muestreo(ev, modo, pesos, notas)
    bloque = max(1, min(simulaciones, _BLOQUE // (len(ev.alternativas) * len(ev.hojas))))
    s = np.concatenate([
        m.prioridades(m.datos(azar.random((min(bloque, simulaciones - i), len(m.entradas)))))
        for i in range(0, simulaciones, bloque)])
    return Simulacion(simulaciones, *puestos_de(s), s.mean(axis=0), *np.percentile(s, (5, 95), axis=0))
