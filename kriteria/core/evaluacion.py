"""Evalúa las piezas de un ``Modelo``: pesos de cada grupo, escalas y valoraciones.

Cada pieza se evalúa por separado, también si el modelo está a medias: así la interfaz
puede enseñar lo que ya se sabe y lo que falta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from functools import lru_cache

import numpy as np

from .ahp import INDICE_ALEATORIO, Sugerencia, calcular_prioridades, sugerir_juicios
from .modelo import Modelo, juicio_entre
from .valoraciones import Notas

MAXIMO_PARES = max(INDICE_ALEATORIO)


def mensaje(clave: str, **params) -> dict:
    """Texto para la interfaz: la clave se traduce y después se sustituyen los datos."""
    return {"clave": clave, "params": params}


@dataclass
class Evaluacion:
    ids: list[str]
    metodo: str
    total: int = 0  # juicios o valores necesarios
    hechos: int = 0
    vector: np.ndarray | None = None  # en el orden de ``ids``; None si falta algo
    matriz: np.ndarray | None = None  # solo por pares y completa
    textos: list[list[str | None]] | None = None  # juicios tal como se muestran
    lambda_max: float | None = None
    ci: float | None = None
    cr: float | None = None
    error: dict | None = None
    notas: Notas | None = None  # para la sensibilidad de las valoraciones
    cruda: Notas | None = None  # valores en su unidad, aunque no tengan rango
    intervalos: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    valores: dict[str, float] = field(default_factory=dict)  # escalas: nivel -> valor

    @property
    def completa(self) -> bool:
        return self.vector is not None


@lru_cache(maxsize=256)
def _prioridades(bytes_: bytes, n: int, metodo: str):
    return calcular_prioridades(np.frombuffer(bytes_).reshape(n, n), metodo)


@lru_cache(maxsize=64)
def _sugerencias(bytes_: bytes, n: int) -> list[Sugerencia]:
    return sugerir_juicios(np.frombuffer(bytes_).reshape(n, n))


def sugerencias(e: Evaluacion) -> list[Sugerencia]:
    if e.matriz is None or not e.cr:
        return []
    return _sugerencias(e.matriz.tobytes(), len(e.matriz))


def por_pares(ids: list[str], juicios: dict, metodo: str) -> Evaluacion:
    n = len(ids)
    e = Evaluacion(ids, "pares", total=n * (n - 1) // 2)
    e.textos = [["1" if a == b else (None if (v := juicio_entre(juicios, a, b)) is None else str(v))
                 for b in ids] for a in ids]
    e.hechos = sum(e.textos[i][j] is not None for i in range(n) for j in range(i + 1, n))
    if n > MAXIMO_PARES:
        e.error = mensaje("Se pueden comparar por pares hasta {n} elementos: agrúpalos o usa otro método",
                          n=MAXIMO_PARES)
        return e
    if e.hechos < e.total or n == 0:
        return e
    e.matriz = np.array([[float(Fraction(t)) for t in fila] for fila in e.textos])
    p = _prioridades(e.matriz.tobytes(), n, metodo)
    e.vector, e.lambda_max, e.ci, e.cr = p.vector, p.lambda_max, p.ci, p.cr
    return e


def evaluar_pesos(nodo: dict, metodo: str) -> Evaluacion:
    """Pesos locales de los hijos de un nodo."""
    ids = [h["id"] for h in nodo["hijos"]]
    if nodo["pesos"]["metodo"] == "pares":
        return por_pares(ids, nodo["pesos"]["juicios"], metodo)
    directos = nodo["pesos"]["directos"]
    e = Evaluacion(ids, "directo", total=len(ids), hechos=sum(i in directos for i in ids))
    if ids and e.hechos == e.total:
        v = np.array([directos[i] for i in ids], dtype=float)
        if v.sum() > 0:
            e.vector = v / v.sum()
        else:
            e.error = mensaje("Algún peso debe ser mayor que cero")
    return e


def evaluar_escala(escala: dict, metodo: str) -> Evaluacion:
    """Valor de cada nivel, de 0 a 1."""
    ids = [n["id"] for n in escala["niveles"]]
    if escala["metodo"] == "pares":
        e = por_pares(ids, escala["juicios"], metodo)
        if e.completa:
            e.valores = dict(zip(ids, (e.vector / e.vector.max()).tolist()))
        return e
    valores = [n["valor"] for n in escala["niveles"]]
    e = Evaluacion(ids, "directo", total=len(ids), hechos=sum(v is not None for v in valores))
    e.valores = {i: float(v) for i, v in zip(ids, valores) if v is not None}
    if ids and e.hechos == e.total:
        e.vector = np.array(valores, dtype=float)
    return e


def _transformar(x: np.ndarray, direccion: str, transformacion: str, rango) -> np.ndarray:
    if transformacion == "lineal":
        a, b = rango
        return (x - a) / (b - a) if direccion == "max" else (b - x) / (b - a)
    if direccion == "max":
        return x
    return np.divide(1.0, x, out=np.full_like(x, np.inf), where=x > 0)


def _directa(v: dict, ids: list[str]) -> Evaluacion:
    e = Evaluacion(ids, "directa", total=len(ids), hechos=sum(i in v["valores"] for i in ids))
    if not ids or e.hechos < e.total:
        return e
    x = np.array([v["valores"][i] for i in ids], dtype=float)
    direccion, transformacion, rango = v["direccion"], v["transformacion"], v["rango"]
    if rango and (x.min() < rango[0] or x.max() > rango[1]):
        e.error = mensaje("Hay valores fuera del rango de {a} a {b}", a=rango[0], b=rango[1])
        return e
    if transformacion == "lineal":
        usado = rango or ([float(x.min()), float(x.max())] if x.max() > x.min() else None)
        if usado is None:  # todas iguales y sin rango: empatan
            e.vector = np.ones(len(ids))
            return e
    else:
        usado = None
        if direccion == "min" and x.min() <= 0:
            e.error = mensaje("Con «menos es mejor», la conversión proporcional exige valores mayores "
                              "que cero: usa la lineal")
            return e
        if x.min() < 0:
            e.error = mensaje("La conversión proporcional no admite valores negativos: usa la lineal")
            return e

    def a_local(y: np.ndarray) -> np.ndarray:
        return _transformar(y, direccion, transformacion, usado)

    local = a_local(x)
    if local.sum() <= 0:
        e.error = mensaje("Alguna alternativa debe valer más que cero")
        return e
    e.vector = local
    peor, mejor = (rango if direccion == "max" else rango[::-1]) if rango else (-np.inf, np.inf)
    e.cruda = Notas(x, a_local, peor, mejor)
    positivo = transformacion == "proporcional" and direccion == "min"
    e.intervalos = {i: tuple(None if b is None or (positivo and b <= 0) else float(b) for b in par)
                    for i, par in v["intervalos"]["directa"].items() if i in ids}
    # Sin rango no se sabe hasta dónde puede llegar una nota: no hay nota crítica.
    if rango and not (transformacion == "proporcional" and direccion == "min" and rango[0] <= 0):
        enteros = all(isinstance(r, int) for r in rango) and rango[1] - rango[0] <= 20
        peor, mejor = rango if direccion == "max" else rango[::-1]
        e.notas = Notas(x, a_local, peor, mejor,
                        tuple(range(rango[0], rango[1] + 1)) if enteros else None)
    return e


def _rating(v: dict, ids: list[str], escalas: dict[str, Evaluacion]) -> Evaluacion:
    escala = escalas.get(v["escala"])
    e = Evaluacion(ids, "rating", total=len(ids), hechos=sum(i in v["ratings"] for i in ids))
    if not ids or e.hechos < e.total:
        return e
    notas = []
    for i in ids:
        r = v["ratings"][i]
        if isinstance(r, str):
            if escala is None or r not in escala.valores:
                e.error = mensaje("La escala tiene niveles sin valor")
                return e
            r = escala.valores[r]
        notas.append(r)
    x = np.array(notas, dtype=float)
    if x.sum() <= 0:
        e.error = mensaje("Alguna alternativa debe valer más que cero")
        return e
    e.vector = x
    posibles = None
    peor, mejor = 0.0, 1.0
    if escala is not None and escala.valores and all(isinstance(v["ratings"][i], str) for i in ids):
        posibles = tuple(sorted(set(escala.valores.values())))
        peor, mejor = posibles[0], posibles[-1]
    e.notas = e.cruda = Notas(x, lambda y: y, peor, mejor, posibles)
    niveles = escala.valores if escala is not None else {}
    for i, par in v["intervalos"]["rating"].items():
        if i in ids:
            a, b = (niveles.get(y) if isinstance(y, str) else y for y in par)
            e.intervalos[i] = (b, a) if a is not None and b is not None and a > b else (a, b)
    return e


def evaluar_hoja(hoja: dict, ids: list[str], metodo: str, escalas: dict[str, Evaluacion]) -> Evaluacion:
    """Valores «más es mejor», sin normalizar, de las alternativas activas en un criterio."""
    v = hoja["valoracion"]
    if v["metodo"] == "pares":
        return por_pares(ids, v["juicios"], metodo)
    if v["metodo"] == "directa":
        return _directa(v, ids)
    return _rating(v, ids, escalas)


class EvaluacionModelo:
    """Fotografía de un modelo: todas sus piezas evaluadas y lo que falta por hacer."""

    def __init__(self, modelo: Modelo):
        metodo = modelo.datos["metodo"]
        self.alternativas = modelo.alternativas
        ids = [a["id"] for a in self.alternativas]
        self.escalas = {e["id"]: evaluar_escala(e, metodo) for e in modelo.datos["escalas"]}
        self.hojas = modelo.hojas()
        self.nodos: dict[str, Evaluacion] = {}
        for n in modelo.recorrer():
            if n["hijos"]:
                self.nodos[n["id"]] = evaluar_pesos(n, metodo)
            elif n is not modelo.raiz:
                self.nodos[n["id"]] = evaluar_hoja(n, ids, metodo, self.escalas)
        self.raiz = modelo.raiz
        self.pendientes = self._pendientes(modelo)

    @property
    def completa(self) -> bool:
        return not self.pendientes

    def _pendientes(self, modelo: Modelo) -> list[dict]:
        salida = []
        if not modelo.raiz["hijos"]:
            salida.append({"nodo": modelo.raiz["id"], **mensaje("Añade al menos un criterio")})
        if len(self.alternativas) < 2:
            salida.append({"nodo": "alternativas", **mensaje("Añade al menos dos alternativas activas")})
        for n in modelo.recorrer():
            e = self.nodos.get(n["id"])
            if e is None or e.completa or (not n["hijos"] and not self.alternativas):
                continue
            if e.error:
                aviso = e.error
            elif e.metodo == "pares":
                aviso = mensaje("Juicios pendientes: {n}", n=e.total - e.hechos)
            elif e.metodo == "directo":
                aviso = mensaje("Pesos pendientes: {n}", n=e.total - e.hechos)
            else:
                aviso = mensaje("Valoraciones pendientes: {n}", n=e.total - e.hechos)
            salida.append({"nodo": n["id"], **aviso})
        return salida

    def pesos_globales(self, cambios: dict[str, np.ndarray] | None = None) -> dict[str, float]:
        """Peso global de cada nodo; ``cambios`` sustituye los pesos locales de algún grupo."""
        globales = {self.raiz["id"]: 1.0}

        def bajar(nodo: dict) -> None:
            if not nodo["hijos"]:
                return
            locales = (cambios or {}).get(nodo["id"], self.nodos[nodo["id"]].vector)
            if locales is None:
                return
            for h, w in zip(nodo["hijos"], locales):
                globales[h["id"]] = globales[nodo["id"]] * float(w)
                bajar(h)

        bajar(self.raiz)
        return globales

    def pesos_hojas(self, cambios: dict[str, np.ndarray] | None = None) -> np.ndarray:
        g = self.pesos_globales(cambios)
        return np.array([g[h["id"]] for h in self.hojas])

    def locales(self) -> np.ndarray:
        """Alternativas x hojas."""
        return np.column_stack([self.nodos[h["id"]].vector for h in self.hojas])
