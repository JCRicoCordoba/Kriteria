"""Qué datos del proyecto son inciertos y cuánto: base común de Monte Carlo y Sobol.

Cada dato incierto (``Entrada``) sigue una distribución triangular cuyo valor más probable
es el del proyecto. Sus extremos son:

- pesos: ±``pesos`` del propio peso local; después el grupo se normaliza;
- valoraciones con mínimo o máximo propio: los que haya puesto el usuario;
- valoraciones con rango o escala: ±``notas`` de la amplitud, sin salirse del rango;
- valoraciones sin rango y prioridades por pares: ±``notas`` de su valor.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .evaluacion import Evaluacion, EvaluacionModelo


@dataclass(frozen=True)
class Entrada:
    tipo: str  # "peso" o "nota"
    criterio: str
    alternativa: str | None
    minimo: float
    probable: float
    maximo: float
    en_pct: bool = False  # prioridad por pares: se enseña como porcentaje


@dataclass(frozen=True)
class _Grupo:
    hijos: list[dict]
    vector: np.ndarray
    columnas: slice | None  # None: un solo hijo, su peso es siempre 1


@dataclass(frozen=True)
class _Hoja:
    columnas: slice
    evaluacion: Evaluacion
    limites: tuple[float, float]


def triangular(u: np.ndarray, a: np.ndarray, c: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Inversa de la distribución triangular; con ``a == b`` devuelve la constante."""
    amplitud = b - a
    corte = np.divide(c - a, amplitud, out=np.zeros_like(amplitud), where=amplitud > 0)
    return np.where(u < corte, a + np.sqrt(u * amplitud * (c - a)),
                    b - np.sqrt((1 - u) * amplitud * (b - c)))


def ventaja(s: np.ndarray, ganadora: int) -> np.ndarray:
    """Cuánto saca la ganadora del proyecto a la mejor de las demás, en cada simulación."""
    return s[:, ganadora] - np.delete(s, ganadora, axis=1).max(axis=1)


class Muestreo:
    def __init__(self, ev: EvaluacionModelo, modo: str, pesos: float, notas: float):
        self.ev, self.modo = ev, modo
        self.entradas: list[Entrada] = []
        self._grupos: dict[str, _Grupo] = {}
        self._hojas: list[_Hoja] = []
        self._preparar_pesos(ev.raiz, pesos)
        for h in ev.hojas:
            self._preparar_hoja(h, notas)
        self._a, self._c, self._b = (np.array([getattr(e, k) for e in self.entradas], dtype=float)
                                     for k in ("minimo", "probable", "maximo"))
        self.variables = np.flatnonzero(self._b > self._a)

    def _preparar_pesos(self, nodo: dict, variacion: float) -> None:
        if not nodo["hijos"]:
            return
        vector = self.ev.nodos[nodo["id"]].vector
        columnas = None
        if len(vector) > 1:
            inicio = len(self.entradas)
            self.entradas += [Entrada("peso", h["id"], None, w * (1 - variacion), w, w * (1 + variacion))
                              for h, w in zip(nodo["hijos"], vector.tolist())]
            columnas = slice(inicio, len(self.entradas))
        self._grupos[nodo["id"]] = _Grupo(nodo["hijos"], vector, columnas)
        for h in nodo["hijos"]:
            self._preparar_pesos(h, variacion)

    def _preparar_hoja(self, hoja: dict, variacion: float) -> None:
        e = self.ev.nodos[hoja["id"]]
        base = e.cruda.valores if e.cruda is not None else e.vector
        limites = (0.0, np.inf) if e.cruda is None else tuple(sorted((e.cruda.peor, e.cruda.mejor)))
        inicio = len(self.entradas)
        for id_, x in zip(e.ids, base.tolist()):
            margen = variacion * (limites[1] - limites[0] if e.notas is not None else abs(x))
            bajo, alto = e.intervalos.get(id_, (None, None))
            # Si el valor se ha cambiado después, el intervalo se amplía hasta incluirlo.
            self.entradas.append(Entrada(
                "nota", hoja["id"], id_,
                x - margen if bajo is None else min(bajo, x), x,
                x + margen if alto is None else max(alto, x), e.cruda is None))
        self._hojas.append(_Hoja(slice(inicio, len(self.entradas)), e, limites))

    # --- De números al azar entre 0 y 1 a prioridades ---
    def datos(self, u: np.ndarray) -> np.ndarray:
        """Simulaciones x entradas, cada una en su unidad."""
        x = triangular(u, self._a, self._c, self._b)
        for h in self._hojas:
            np.clip(x[:, h.columnas], *h.limites, out=x[:, h.columnas])
        return x

    def pesos_locales(self, x: np.ndarray) -> np.ndarray:
        """Copia de ``x`` con los pesos de cada grupo normalizados."""
        x = x.copy()
        for g in self._grupos.values():
            if g.columnas is not None:
                w = x[:, g.columnas]
                w /= w.sum(axis=1, keepdims=True)
        return x

    def visibles(self, x: np.ndarray) -> np.ndarray:
        """Los datos como los enseña la aplicación: pesos y prioridades por pares suman 1."""
        x = self.pesos_locales(x)
        for h in self._hojas:
            if h.evaluacion.cruda is None:
                v = x[:, h.columnas]
                v /= np.maximum(v.sum(axis=1, keepdims=True), 1e-300)
        return x

    def pesos(self, x: np.ndarray) -> np.ndarray:
        """Pesos globales de las hojas (n x hojas)."""
        x = self.pesos_locales(x)
        globales: dict[str, np.ndarray] = {}

        def bajar(nodo: dict, peso: np.ndarray) -> None:
            if not nodo["hijos"]:
                globales[nodo["id"]] = peso
                return
            g = self._grupos[nodo["id"]]
            for k, h in enumerate(g.hijos):
                bajar(h, peso if g.columnas is None else peso * x[:, g.columnas.start + k])

        bajar(self.ev.raiz, np.ones(len(x)))
        return np.column_stack([globales[h["id"]] for h in self.ev.hojas])

    def columna(self, j: int, crudos: np.ndarray) -> np.ndarray:
        """Valores normalizados de las alternativas en la hoja ``j`` (n x alternativas)."""
        e = self._hojas[j].evaluacion
        v = crudos if e.cruda is None else np.maximum(0.0, e.cruda.a_local(crudos))
        base = v.max(axis=1, keepdims=True) if self.modo == "ideal" else v.sum(axis=1, keepdims=True)
        return np.divide(v, base, out=np.zeros_like(v), where=base > 0)

    def crudos(self, j: int, x: np.ndarray) -> np.ndarray:
        return x[:, self._hojas[j].columnas]

    def valores(self, x: np.ndarray) -> np.ndarray:
        """n x alternativas x hojas."""
        return np.stack([self.columna(j, self.crudos(j, x)) for j in range(len(self._hojas))], axis=2)

    def hoja_de(self, k: int) -> tuple[int, int]:
        """Hoja y alternativa de la entrada ``k``, que debe ser una nota."""
        j = next(j for j, h in enumerate(self._hojas) if h.columnas.start <= k < h.columnas.stop)
        return j, k - self._hojas[j].columnas.start

    @staticmethod
    def normalizar(s: np.ndarray) -> np.ndarray:
        total = s.sum(axis=1, keepdims=True)
        return np.divide(s, total, out=np.full_like(s, 1 / s.shape[1]), where=total > 0)

    def prioridades(self, x: np.ndarray) -> np.ndarray:
        return self.normalizar(np.einsum("naj,nj->na", self.valores(x), self.pesos(x)))


def puestos_de(s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(fracción en que gana cada una, alternativa x puesto). Las empatadas comparten puesto."""
    orden = -np.sort(-s, axis=1)
    puesto = np.stack([(orden > s[:, [a]] + 1e-12).sum(axis=1) for a in range(s.shape[1])], axis=1)
    primeras = puesto == 0
    gana = (primeras / primeras.sum(axis=1, keepdims=True)).mean(axis=0)
    return gana, np.stack([(puesto == k).mean(axis=0) for k in range(s.shape[1])], axis=1)
