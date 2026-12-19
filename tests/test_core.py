import json

import numpy as np
import pytest

from test_modelo import PLAN

from kriteria.core import (Analisis, calcular_prioridades, cargar_proyecto, cruces,
                           curva_gradiente, matriz_desde_triangulo, repartir_pesos, sintetizar)

# Compra de una vivienda, T. L. Saaty (1990), «How to make a decision».
CASA = matriz_desde_triangulo([
    [5, 3, 7, 6, 6, "1/3", "1/4"],
    ["1/3", 5, 3, 3, "1/5", "1/7"],
    [6, 3, 4, 6, "1/5"],
    ["1/3", "1/4", "1/7", "1/8"],
    ["1/2", "1/5", "1/6"],
    ["1/5", "1/6"],
    ["1/2"],
])


def test_ejemplo_clasico_de_saaty():
    r = calcular_prioridades(CASA)
    assert r.vector == pytest.approx([.173, .054, .188, .018, .031, .036, .167, .333], abs=6e-4)
    assert r.lambda_max == pytest.approx(9.669, abs=1e-3)
    assert r.ci == pytest.approx(0.238, abs=1e-3)
    assert r.cr == pytest.approx(0.169, abs=1e-3)
    assert not r.consistente


@pytest.mark.parametrize("metodo", ["autovector", "media_geometrica"])
def test_matriz_consistente_recupera_los_pesos(metodo):
    w = np.array([.5, .3, .15, .05])
    r = calcular_prioridades(w[:, None] / w, metodo)
    assert r.vector == pytest.approx(w)
    assert r.cr == pytest.approx(0, abs=1e-9)


def test_media_geometrica_a_mano():
    a = matriz_desde_triangulo([[2, 4], [3]])
    esperado = np.array([8, 1.5, 1 / 12]) ** (1 / 3)
    assert calcular_prioridades(a, "media_geometrica").vector == pytest.approx(
        esperado / esperado.sum())


def test_rechaza_matrices_no_validas():
    with pytest.raises(ValueError):
        calcular_prioridades(np.array([[1, 2], [2, 1]]))
    with pytest.raises(ValueError):
        calcular_prioridades(np.ones((2, 3)))
    with pytest.raises(ValueError):
        matriz_desde_triangulo([[2], [3]])


def test_inversion_de_rango_de_belton_y_gear():
    """Añadir una copia de B invierte A y B en distributivo, pero no en ideal."""
    abc = np.array([[1, 9, 8], [9, 1, 9], [1, 1, 1]], dtype=float)
    abcd = np.vstack([abc, abc[1]])
    w = np.full(3, 1 / 3)
    antes, despues = sintetizar(abc, w, "distributivo"), sintetizar(abcd, w, "distributivo")
    assert antes == pytest.approx([.45, .47, .08], abs=5e-3)
    assert antes[1] > antes[0] and despues[0] > despues[1]
    antes, despues = sintetizar(abc, w, "ideal"), sintetizar(abcd, w, "ideal")
    assert antes[1] > antes[0] and despues[1] > despues[0]


def test_reparto_proporcional():
    w = np.array([.4, .3, .2, .1])
    assert repartir_pesos(w, 0, .7) == pytest.approx([.7, .15, .1, .05])
    assert repartir_pesos(w, 0, .4) == pytest.approx(w)
    assert repartir_pesos(np.array([1., 0, 0]), 0, .5) == pytest.approx([.5, .25, .25])
    with pytest.raises(ValueError):
        repartir_pesos(w, 0, 1.2)


@pytest.mark.parametrize("modo", ["distributivo", "ideal"])
def test_gradiente_y_cruces(modo):
    an = Analisis(cargar_proyecto(PLAN), modo)
    for j in range(4):
        x, y = curva_gradiente(an.locales, an.pesos_base, j, modo)
        assert y.sum(axis=0) == pytest.approx(np.ones_like(x))
        encontrados = {(c.a, c.b): c for c in cruces(an.locales, an.pesos_base, j, modo)}
        # Comprobación independiente: cambios de signo en la curva muestreada.
        for a in range(5):
            for b in range(a + 1, 5):
                signo = np.sign(y[a] - y[b])
                cambia = signo[0] * signo[-1] < 0
                assert cambia == ((a, b) in encontrados)
        for c in encontrados.values():
            p = sintetizar(an.locales, repartir_pesos(an.pesos_base, j, c.peso), modo)
            assert p[c.a] == pytest.approx(p[c.b])
            assert c.cambia_lider == (p[c.a] == pytest.approx(p.max()))


def test_proyecto_de_ejemplo():
    proyecto = cargar_proyecto(PLAN)
    assert len(proyecto.hojas()) == 4 and len(proyecto.alternativas) == 5
    matrices = Analisis(proyecto).a_dict()["matrices"]
    assert len(matrices) == 5 and all(m["cr"] <= 0.10 for m in matrices)


def test_analisis_serializable_y_restablecer():
    an = Analisis(cargar_proyecto(PLAN))
    inicial = an.a_dict()
    json.dumps(inicial, allow_nan=False)
    an.fijar_peso(0.9)
    d = an.a_dict()
    assert sum(c["peso"] for c in d["criterios"]) == pytest.approx(1)
    assert sum(a["prioridad"] for a in d["alternativas"]) == pytest.approx(1)
    assert d["alternativas"][0]["prioridad"] != inicial["alternativas"][0]["prioridad"]
    an.elegir_criterio("economica")
    assert an.pesos == pytest.approx(an.pesos_base)
    an.fijar_metodo("media_geometrica")
    assert an.pesos == pytest.approx(an.pesos_base)
