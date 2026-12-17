"""Prioridades a partir de matrices de comparación por pares (AHP)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

# Índice aleatorio de Saaty para matrices de orden 1 a 10.
INDICE_ALEATORIO = {1: 0.0, 2: 0.0, 3: 0.58, 4: 0.90, 5: 1.12,
                    6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}

METODOS = ("autovector", "media_geometrica")


@dataclass(frozen=True)
class Prioridades:
    vector: np.ndarray
    lambda_max: float
    ci: float
    cr: float

    @property
    def consistente(self) -> bool:
        """Regla habitual de Saaty: CR no superior a 0,10."""
        return self.cr <= 0.10


def matriz_desde_triangulo(filas: Sequence[Sequence[float | int | str]]) -> np.ndarray:
    """Construye la matriz recíproca a partir del triángulo superior.

    ``[[3, "1/2"], [5]]`` son los juicios a12, a13 y a23 de una matriz 3x3.
    """
    n = len(filas) + 1
    matriz = np.eye(n)
    for i, fila in enumerate(filas):
        if len(fila) != n - 1 - i:
            raise ValueError(f"La fila {i + 1} debe tener {n - 1 - i} juicios y tiene {len(fila)}")
        for k, juicio in enumerate(fila):
            valor = float(Fraction(juicio))
            if valor <= 0:
                raise ValueError("Los juicios deben ser positivos")
            j = i + 1 + k
            matriz[i, j] = valor
            matriz[j, i] = 1 / valor
    return matriz


def _validar(matriz: np.ndarray) -> np.ndarray:
    a = np.asarray(matriz, dtype=float)
    if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
        raise ValueError("La matriz de comparación debe ser cuadrada")
    if not np.all(np.isfinite(a)) or np.any(a <= 0):
        raise ValueError("Los juicios deben ser positivos y finitos")
    if not np.allclose(a * a.T, 1.0, rtol=1e-6):
        raise ValueError("La matriz no es recíproca (a_ij · a_ji debe valer 1)")
    if a.shape[0] > max(INDICE_ALEATORIO):
        raise ValueError("Se admiten como máximo 10 elementos por matriz")
    return a


def calcular_prioridades(matriz: np.ndarray, metodo: str = "autovector") -> Prioridades:
    """Vector de prioridades (suma 1) y medidas de consistencia."""
    a = _validar(matriz)
    n = a.shape[0]
    if metodo == "autovector":
        valores, vectores = np.linalg.eig(a)
        k = int(np.argmax(valores.real))
        vector = np.abs(vectores[:, k].real)
        vector = vector / vector.sum()
        lambda_max = float(valores[k].real)
    elif metodo == "media_geometrica":
        vector = np.exp(np.log(a).mean(axis=1))
        vector = vector / vector.sum()
        lambda_max = float(np.mean(a @ vector / vector))
    else:
        raise ValueError(f"Método desconocido: {metodo!r}")

    if n <= 2:  # una matriz recíproca de orden 1 o 2 siempre es consistente
        return Prioridades(vector, float(n), 0.0, 0.0)
    ci = max(0.0, (lambda_max - n) / (n - 1))
    return Prioridades(vector, lambda_max, ci, ci / INDICE_ALEATORIO[n])


@dataclass(frozen=True)
class Sugerencia:
    """Juicio que, cambiado él solo, más reduce la razón de consistencia."""

    i: int
    j: int
    actual: float
    propuesto: float
    cr: float  # la que quedaría


ESCALA_SAATY = np.array([1 / k for k in range(9, 1, -1)] + [float(k) for k in range(1, 10)])


def sugerir_juicios(matriz: np.ndarray, cuantos: int = 3) -> list[Sugerencia]:
    """Prueba cada juicio con todos los valores de 1/9 a 9 y ordena por la CR resultante.

    Solo propone cambios que mejoran la consistencia; es una ayuda para revisar, no
    para sustituir el criterio de quien decide.
    """
    a = _validar(matriz)
    n = len(a)
    if n < 3:
        return []
    base = float(np.linalg.eigvals(a).real.max())
    pares = [(i, j) for i in range(n) for j in range(i + 1, n)]
    pruebas = np.repeat(a[None], len(pares) * len(ESCALA_SAATY), axis=0)
    for k, (i, j) in enumerate(pares):
        tramo = slice(k * len(ESCALA_SAATY), (k + 1) * len(ESCALA_SAATY))
        pruebas[tramo, i, j] = ESCALA_SAATY
        pruebas[tramo, j, i] = 1 / ESCALA_SAATY
    lambdas = np.linalg.eigvals(pruebas).real.max(axis=1).reshape(len(pares), -1)
    salida = []
    for (i, j), fila in zip(pares, lambdas):
        k = int(np.argmin(fila))
        if fila[k] < base - 1e-9:
            cr = max(0.0, (fila[k] - n) / (n - 1)) / INDICE_ALEATORIO[n]
            salida.append(Sugerencia(i, j, float(a[i, j]), float(ESCALA_SAATY[k]), float(cr)))
    return sorted(salida, key=lambda s: s.cr)[:cuantos]