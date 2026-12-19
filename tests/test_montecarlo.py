"""Monte Carlo: casos con solución conocida y el caso de referencia."""

import numpy as np
import pytest

from kriteria.core import Analisis, Modelo, cargar_proyecto, sintetizar
from kriteria.core.evaluacion import EvaluacionModelo
from kriteria.core.montecarlo import simular
from test_modelo import RUTA, crear_jerarquico


def dos_alternativas(a, b, rango=None):
    m = Modelo()
    c = m.anadir_criterio(nombre="C")
    m.metodo_valoracion(c, "directa")
    if rango:
        m.ajustar_valoracion(c, "rango", rango)
    for nombre, valor in (("A", a), ("B", b)):
        m.valorar(c, m.anadir_alternativa(nombre), valor)
    return EvaluacionModelo(m)


@pytest.mark.parametrize("modo", ["distributivo", "ideal"])
def test_sin_variacion_repite_el_proyecto(modo):
    for m in (crear_jerarquico(), cargar_proyecto(RUTA)):
        ev = EvaluacionModelo(m)
        r = simular(ev, modo, 0, 0, 50)
        esperado = sintetizar(ev.locales(), ev.pesos_hojas(), modo)
        for x in (r.media, r.p5, r.p95):
            assert x == pytest.approx(esperado)
        assert r.gana[np.argmax(esperado)] == 1


def test_probabilidades_conocidas():
    r = simular(dos_alternativas(5, 5, [1, 9]), "distributivo", 0, 0.2)
    assert r.gana == pytest.approx([0.5, 0.5], abs=0.02)
    # Diferencia de dos triangulares en +-1 (en unidades de 0,8): P(B gana) con 1 punto de ventaja.
    x = np.random.default_rng(7).triangular(-0.8, 0, 0.8, (2, 400_000))
    r = simular(dos_alternativas(5, 4, [1, 9]), "distributivo", 0, 0.1)
    assert r.gana[1] == pytest.approx((x[1] - x[0] > 1).mean(), abs=0.005)
    assert simular(dos_alternativas(5, 5), "distributivo", 0.5, 0).gana == pytest.approx([0.5, 0.5])


def test_coherencia_y_semilla():
    ev = EvaluacionModelo(crear_jerarquico())
    r, igual = simular(ev, "ideal", 0.3, 0.3), simular(ev, "ideal", 0.3, 0.3)
    assert r.gana.sum() == pytest.approx(1) and r.puestos.sum(axis=1) == pytest.approx(np.ones(3))
    assert (r.p5 <= r.media).all() and (r.media <= r.p95).all() and r.media.sum() == pytest.approx(1)
    assert (r.puestos == igual.puestos).all()


def test_menos_es_mejor_sin_salirse_del_rango():
    m = Modelo()
    c = m.anadir_criterio(nombre="Coste")
    m.metodo_valoracion(c, "directa")
    m.ajustar_valoracion(c, "direccion", "min")
    m.ajustar_valoracion(c, "rango", [1, 10])
    for nombre, valor in (("A", 1), ("B", 10)):
        m.valorar(c, m.anadir_alternativa(nombre), valor)
    r = simular(EvaluacionModelo(m), "distributivo", 0.5, 0.5)
    assert np.isfinite(r.media).all() and r.gana[0] > 0.9


def test_referencia_es_robusto():
    a = Analisis(cargar_proyecto(RUTA))
    d = a.calcular("montecarlo")
    assert d["alternativas"][2]["gana"] > 0.95 and d["simulaciones"] == 10_000
    a.fijar_variacion(0.5, 9)
    d = a.calcular("montecarlo")
    assert a.variacion == {"pesos": 0.5, "notas": 0.5} and not a.modelo.modificado
