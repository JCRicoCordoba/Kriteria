"""Sobol: qué datos inciertos deciden el resultado, y en qué casos cambiaría.

Los índices de Sobol reparten la varianza de la ventaja de la ganadora entre los datos
inciertos (véase ``muestreo``):

- primer orden: lo que explica un dato por sí solo;
- total: lo que explica contando sus interacciones con los demás.

Se estiman con las fórmulas de Saltelli (2010) y de Jansen (1999). Con las mismas
simulaciones se entrena un árbol de decisión que resume cuándo dejaría de ganar.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .arbol import Regla, reglas
from .evaluacion import EvaluacionModelo
from .muestreo import Entrada, Muestreo, ventaja

SIMULACIONES = 8192  # como máximo; menos en los modelos grandes
MINIMO = 1024
_TRABAJO = 12_000_000  # simulaciones x datos x alternativas: 1 o 2 segundos


@dataclass(frozen=True)
class Indice:
    entrada: Entrada
    primero: float
    total: float


@dataclass(frozen=True)
class Influencia:
    simulaciones: int
    ganadora: int
    pierde: float  # fracción de simulaciones en que la ganadora deja de serlo
    indices: list[Indice]  # de más a menos influyente
    pesos: float  # índice total de todos los pesos a la vez
    notas: float
    entradas: list[Entrada]
    reglas: list[Regla]  # vacía si casi nunca pierde


def influencia(ev: EvaluacionModelo, modo: str, pesos: float, notas: float,
               simulaciones: int | None = None, semilla: int = 1) -> Influencia:
    azar = np.random.default_rng(semilla)
    m = Muestreo(ev, modo, pesos, notas)
    k = len(m.entradas)
    if simulaciones is None:
        simulaciones = min(SIMULACIONES, max(MINIMO, _TRABAJO // (k * len(ev.alternativas))))
    base = m.prioridades(np.array([[e.probable for e in m.entradas]]))
    ganadora = int(np.argmax(base[0]))

    xa, xb = (m.datos(azar.random((simulaciones, k))) for _ in range(2))
    va, vb = m.valores(xa), m.valores(xb)
    wa, wb = m.pesos(xa), m.pesos(xb)

    def salida(s: np.ndarray) -> np.ndarray:
        return ventaja(m.normalizar(s), ganadora)

    def mezclar(v, w) -> np.ndarray:
        return np.einsum("naj,nj->na", v, w)

    sa = mezclar(va, wa)
    ya, yb = salida(sa), salida(mezclar(vb, wb))
    varianza = float(np.var(np.concatenate([ya, yb])))
    indices: list[Indice] = []
    de_pesos = de_notas = 0.0
    if varianza > 1e-18:
        centrada = yb - np.concatenate([ya, yb]).mean()

        def total(y: np.ndarray) -> float:
            return float(np.mean((ya - y) ** 2) / (2 * varianza))

        for i in m.variables:
            e = m.entradas[i]
            if e.tipo == "peso":
                x = xa.copy()
                x[:, i] = xb[:, i]
                y = salida(mezclar(va, m.pesos(x)))
            else:  # solo cambia una columna: basta con sustituir su aporte
                j, a = m.hoja_de(i)
                c = m.crudos(j, xa).copy()
                c[:, a] = xb[:, i]
                y = salida(sa + (m.columna(j, c) - va[:, :, j]) * wa[:, [j]])
            st = total(y)
            s1 = float(np.mean(centrada * (y - ya)) / varianza)
            indices.append(Indice(e, min(max(s1, 0.0), st), st))
        indices.sort(key=lambda x: -x.total)
        de_pesos, de_notas = total(salida(mezclar(va, wb))), total(salida(mezclar(vb, wa)))

    nombres = m.variables
    encontradas = reglas(m.visibles(xa)[:, nombres], ya <= 0, m.visibles(xb)[:, nombres], yb <= 0)
    return Influencia(simulaciones, ganadora, float(np.mean(np.concatenate([ya, yb]) <= 0)), indices,
                      de_pesos, de_notas, [m.entradas[i] for i in nombres], encontradas)
