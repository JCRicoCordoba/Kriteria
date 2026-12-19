"""Caso de referencia (un caso real, sin nombres): las cifras deben coincidir con las de su memoria."""

import json
from pathlib import Path

import numpy as np
import pytest

from kriteria.core import Analisis, cargar_proyecto, curva_gradiente, peso_critico
from kriteria.core.modelo import EJEMPLO_02

RUTA = Path(__file__).resolve().parent / "datos" / "referencia.json"
PLAN = RUTA.with_name("plan_municipal.json")


@pytest.fixture
def analisis():
    return Analisis(cargar_proyecto(RUTA))


def test_cifras_de_la_memoria(analisis):
    d = analisis.a_dict()
    json.dumps(d, allow_nan=False)
    assert d["consistencia"]["cr"] * 100 == pytest.approx(2.34, abs=0.01)
    assert analisis.pesos_base * 100 == pytest.approx(
        [26.46, 30.61, 9.92, 14.53, 4.90, 8.94, 4.64], abs=0.01)
    assert [a["prioridad"] * 100 for a in d["alternativas"]] == pytest.approx(
        [17.71, 36.88, 45.40], abs=0.01)


@pytest.mark.parametrize("modo", ["distributivo", "ideal"])
def test_la_ganadora_no_cambia_con_ningun_peso(analisis, modo):
    for j in range(7):
        r = peso_critico(analisis.locales, analisis.pesos_base, j, modo)
        assert r.ganadora == 2 and r.sin_cambio and r.critico is None
        # Solo en Gobernanza, y solo en el 100 %, empatan las alternativas 1 y 2.
        assert r.empates == ([(1.0, 1)] if j == 6 else [])


def test_peso_critico_frente_a_fuerza_bruta():
    """En el plan municipal sí hay cambios; se contrastan con la curva muestreada."""
    an = Analisis(cargar_proyecto(PLAN))
    for modo in ("distributivo", "ideal"):
        an.fijar_modo(modo)
        for j in range(4):
            r = peso_critico(an.locales, an.pesos_base, j, modo)
            x, y = curva_gradiente(an.locales, an.pesos_base, j, modo, puntos=10001)
            lider = np.argmax(y, axis=0)
            base = np.searchsorted(x, an.pesos_base[j])
            assert r.ganadora == lider[base]
            esperados = []
            abajo = np.nonzero(lider[:base] != r.ganadora)[0]
            arriba = np.nonzero(lider[base:] != r.ganadora)[0]
            if len(abajo):
                esperados.append((x[abajo[-1]], lider[abajo[-1]]))
            if len(arriba):
                esperados.append((x[base + arriba[0]], lider[base + arriba[0]]))
            assert len(r.cambios) == len(esperados) > 0
            for (peso, alt), (xe, ae) in zip(r.cambios, esperados):
                assert peso == pytest.approx(xe, abs=2e-4) and alt == ae


def test_empate_exacto_en_el_peso_actual():
    locales = np.array([[.8, .2], [.2, .8]])
    r = peso_critico(locales, np.array([.5, .5]), 0, "distributivo")
    assert r.critico == pytest.approx(.5)


def test_proyecto_exige_una_sola_forma_de_valorar(tmp_path):
    datos = json.loads(RUTA.read_text(encoding="utf-8"))
    datos["valoraciones"]["vs"] = [2, 7]
    ruta = tmp_path / "p.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_proyecto(ruta)


def test_ejemplo_01_es_el_proyecto_por_defecto():
    """Kriteria se abre con el caso didáctico de 1492, y gana Colón con las Capitulaciones de Santa Fe."""
    an = Analisis(cargar_proyecto())
    d = an.a_dict()
    assert d["modelo"]["nombre"].startswith("Ejemplo 01")
    assert d["consistencia"]["cr"] * 100 == pytest.approx(1.56, abs=0.01)
    assert [100 * a["prioridad"] for a in d["alternativas"]] == pytest.approx(
        [22.69, 24.01, 23.62, 29.69], abs=0.01)


def test_ejemplo_02_annual():
    """Segundo ejemplo: seguir avanzando hacia Alhucemas, lo que se hizo, es la peor alternativa."""
    d = Analisis(cargar_proyecto(EJEMPLO_02)).a_dict()
    assert d["modelo"]["nombre"].startswith("Ejemplo 02")
    assert all(m["cr"] < 0.1 for m in d["matrices"])
    prioridades = [100 * a["prioridad"] for a in d["alternativas"]]
    assert prioridades == pytest.approx([5.09, 28.31, 33.89, 32.70], abs=0.01)
    assert min(prioridades) == prioridades[0]
