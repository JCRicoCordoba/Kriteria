"""SMAA: quién gana con todos los repartos de pesos posibles.

Stochastic Multicriteria Acceptability Analysis (Lahdelma, Hokkanen y Salminen, 1998).
Las valoraciones son las del proyecto; los pesos de cada grupo de criterios se sortean de
manera uniforme entre todos los que suman 1, sin partir de los del proyecto. Con
``orden=True`` solo se admiten los que conservan el orden de importancia del proyecto.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .evaluacion import EvaluacionModelo
from .muestreo import puestos_de
from .sintesis import normalizar_locales

REPARTOS = 20_000


@dataclass(frozen=True)
class Aceptabilidad:
    repartos: int
    gana: np.ndarray
    puestos: np.ndarray  # alternativa x puesto
    pesos: list[np.ndarray | None]  # reparto medio de los criterios principales cuando gana cada una
    domina: int | None  # alternativa que iguala o supera a todas en todos los criterios


def _sortear(azar: np.random.Generator, n: int, vector: np.ndarray, orden: bool) -> np.ndarray:
    w = azar.dirichlet(np.ones(len(vector)), n)
    if not orden:
        return w
    w = -np.sort(-w, axis=1)
    # Los criterios que pesan igual en el proyecto no tienen orden entre sí: se sortea.
    grupo = np.unique(np.round(-vector, 9), return_inverse=True)[1]
    sitio = np.argsort(grupo + azar.random((n, len(vector))) * 0.5, axis=1)
    salida = np.empty_like(w)
    np.put_along_axis(salida, sitio, w, axis=1)
    return salida


def aceptabilidad(ev: EvaluacionModelo, modo: str, orden: bool = False,
                  repartos: int = REPARTOS, semilla: int = 1) -> Aceptabilidad:
    azar = np.random.default_rng(semilla)
    globales: dict[str, np.ndarray] = {}

    def bajar(nodo: dict, peso: np.ndarray) -> None:
        globales[nodo["id"]] = peso
        if nodo["hijos"]:
            w = _sortear(azar, repartos, ev.nodos[nodo["id"]].vector, orden)
            for k, h in enumerate(nodo["hijos"]):
                bajar(h, peso * w[:, k])

    bajar(ev.raiz, np.ones(repartos))
    p = normalizar_locales(ev.locales(), modo)
    s = np.column_stack([globales[h["id"]] for h in ev.hojas]) @ p.T
    principales = np.column_stack([globales[h["id"]] for h in ev.raiz["hijos"]])
    primera = s >= s.max(axis=1, keepdims=True) - 1e-12
    dominantes = [i for i in range(len(p))
                  if (p[i] >= np.delete(p, i, axis=0) - 1e-12).all()
                  and (p[i] > np.delete(p, i, axis=0) + 1e-12).any(axis=1).all()]
    return Aceptabilidad(
        repartos, *puestos_de(s),
        [principales[f].mean(axis=0) if f.any() else None for f in primera.T],
        dominantes[0] if dominantes else None)
