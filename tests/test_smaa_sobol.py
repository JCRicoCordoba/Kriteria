"""SMAA, Sobol, árbol de reglas e intervalos propios: casos con solución conocida."""

import json

import numpy as np
import pytest

from kriteria.core import Analisis, ErrorModelo, Modelo, cargar_proyecto
from kriteria.core.arbol import reglas
from kriteria.core.evaluacion import EvaluacionModelo
from kriteria.core.modelo import normalizar
from kriteria.core.montecarlo import simular
from kriteria.core.muestreo import Muestreo, triangular
from kriteria.core.smaa import aceptabilidad
from kriteria.core.sobol import influencia
from test_modelo import RUTA, crear_jerarquico


def directo(valores, pesos=None, rango=(0, 10)):
    """Alternativas x criterios, todo con valor directo."""
    m = Modelo()
    cs = [m.anadir_criterio(nombre=f"C{j}") for j in range(len(valores[0]))]
    m.metodo_pesos("objetivo", "directo")
    for j, c in enumerate(cs):
        m.peso_directo("objetivo", c, (pesos or [1] * len(cs))[j])
        m.metodo_valoracion(c, "directa")
        m.ajustar_valoracion(c, "rango", rango and list(rango))
    for i, fila in enumerate(valores):
        a = m.anadir_alternativa(f"A{i}")
        for c, x in zip(cs, fila):
            m.valorar(c, a, x)
    return m


# --- SMAA ---
def test_smaa_con_dos_criterios():
    # A0 gana si w0 > 0,5 (valores simétricos): la mitad de los repartos; w0 medio = 0,75.
    r = aceptabilidad(EvaluacionModelo(directo([[8, 2], [2, 8]])), "distributivo")
    assert r.gana == pytest.approx([0.5, 0.5], abs=0.01) and r.domina is None
    assert r.pesos[0] == pytest.approx([0.75, 0.25], abs=0.01)
    # Con 6-3 y 4-7: gana A0 si w0*(2/10) > (1-w0)*(4/10), es decir w0 > 2/3.
    r = aceptabilidad(EvaluacionModelo(directo([[6, 3], [4, 7]])), "distributivo")
    assert r.gana[0] == pytest.approx(1 / 3, abs=0.01)


def test_smaa_respetando_el_orden():
    m = directo([[8, 2], [2, 8]], pesos=[3, 1])
    assert aceptabilidad(EvaluacionModelo(m), "distributivo", orden=True).gana[0] == 1
    m = directo([[8, 2], [2, 8]])  # pesos iguales: no hay orden que respetar
    assert aceptabilidad(EvaluacionModelo(m), "ideal", orden=True).gana == pytest.approx([.5, .5], abs=0.02)


def test_smaa_hornachuelos_domina():
    for modo in ("distributivo", "ideal"):
        r = aceptabilidad(EvaluacionModelo(cargar_proyecto(RUTA)), modo)
        assert r.domina == 2 and r.gana[2] == 1 and r.pesos[0] is None


# --- Sobol ---
def test_sobol_caso_lineal():
    """Con un criterio, dos alternativas y conversión lineal en el modo distributivo hay simetría."""
    r = influencia(EvaluacionModelo(directo([[5], [5]])), "distributivo", 0, 0.1)
    assert [i.entrada.tipo for i in r.indices] == ["nota", "nota"] and r.pierde == pytest.approx(0.5, abs=0.02)
    for i in r.indices:
        assert i.total == pytest.approx(0.5, abs=0.04) and i.primero == pytest.approx(0.5, abs=0.04)
    assert r.pesos == 0 and r.notas == pytest.approx(1, abs=0.05)


def test_sobol_contra_calculo_directo():
    """El atajo por columnas da lo mismo que recalcularlo todo."""
    ev = EvaluacionModelo(crear_jerarquico())
    for modo in ("distributivo", "ideal"):
        r = influencia(ev, modo, 0.3, 0.2, simulaciones=2000)
        m = Muestreo(ev, modo, 0.3, 0.2)
        azar = np.random.default_rng(1)
        xa, xb = (m.datos(azar.random((2000, len(m.entradas)))) for _ in range(2))
        y = lambda x: (lambda s: s[:, r.ganadora] - np.delete(s, r.ganadora, 1).max(1))(m.prioridades(x))
        ya, yb = y(xa), y(xb)
        v = np.var(np.concatenate([ya, yb]))
        for i in r.indices:
            k = m.entradas.index(i.entrada)
            x = xa.copy()
            x[:, k] = xb[:, k]
            assert i.total == pytest.approx(np.mean((ya - y(x)) ** 2) / (2 * v))


def test_sobol_sin_variacion():
    r = influencia(EvaluacionModelo(cargar_proyecto(RUTA)), "distributivo", 0, 0)
    assert r.indices == [] and r.reglas == [] and r.pierde == 0


def test_sobol_hornachuelos():
    r = influencia(EvaluacionModelo(cargar_proyecto(RUTA)), "distributivo", 0.5, 0.5)
    assert r.ganadora == 2 and r.notas > 0.9 > 0.1 > r.pesos
    assert [(i.entrada.alternativa, i.entrada.criterio) for i in r.indices[:2]] == [("alt1", "amb"), ("alt1", "vs")]
    assert 0.05 < r.pierde < 0.12 and r.reglas
    assert sum(g.ocurre for g in r.reglas) == pytest.approx(1)
    assert sum(g.recoge for g in r.reglas) == pytest.approx(1)
    assert r.reglas[0].cambia > 3 * r.pierde


def test_arbol_recupera_una_regla():
    azar = np.random.default_rng(3)
    x, xp = azar.random((2, 5000, 4))
    f = lambda z: (z[:, 1] > 0.7) & (z[:, 3] <= 0.4)
    r = reglas(x, f(x), xp, f(xp))[0]
    assert set(r.condiciones) == {1, 3} and r.cambia > 0.9 and r.recoge > 0.9
    assert r.condiciones[1][0] == pytest.approx(0.7, abs=0.03) and r.condiciones[3][1] == pytest.approx(0.4, abs=0.03)


# --- Intervalos propios ---
def test_triangular():
    u = np.random.default_rng(0).random((200_000, 1))
    x = triangular(u, np.array([2.]), np.array([3.]), np.array([7.]))
    assert x.min() >= 2 and x.max() <= 7 and x.mean() == pytest.approx(4, abs=0.01)
    assert (triangular(u, *[np.array([3.])] * 3) == 3).all()


def test_intervalos_en_la_simulacion():
    m = directo([[5, 5], [5, 5]])
    r = simular(EvaluacionModelo(m), "distributivo", 0, 0)
    assert r.p5[0] == r.p95[0]
    m.acotar("c1", "a1", "minimo", 4)
    m.acotar("c1", "a1", "maximo", "9,5")
    r = simular(EvaluacionModelo(m), "distributivo", 0, 0)
    assert r.gana[0] > 0.8 and r.p95[0] > r.p5[0]
    s = Muestreo(EvaluacionModelo(m), "distributivo", 0, 0)
    assert len(s.variables) == 1
    m.valorar("c1", "a1", 2)  # fuera del intervalo: se amplía
    e = [x for x in Muestreo(EvaluacionModelo(m), "distributivo", 0, 0).entradas if x.alternativa == "a1"][0]
    assert (e.minimo, e.probable, e.maximo) == (2, 2, 9.5)


def test_intervalos_se_validan_y_se_limpian():
    m = directo([[5, 5], [5, 5]])
    m.acotar("c1", "a1", "maximo", 6)
    for malo in (("minimo", 7), ("minimo", -1), ("maximo", "x"), ("otro", 1)):
        with pytest.raises(ErrorModelo):
            m.acotar("c1", "a1", *malo)
    assert normalizar(json.loads(json.dumps(m.datos))) == m.datos
    m.acotar("c1", "a1", "maximo", None)
    assert m.nodo("c1")["valoracion"]["intervalos"]["directa"] == {}
    m.acotar("c1", "a1", "maximo", 6)
    m.eliminar_alternativa("a1")
    assert m.nodo("c1")["valoracion"]["intervalos"]["directa"] == {}

    m = crear_jerarquico()
    rating = next(h for h in m.hojas() if h["valoracion"]["metodo"] == "rating")
    v, e = rating["valoracion"], m.escala(rating["valoracion"]["escala"])
    alto, bajo = e["niveles"][0]["id"], e["niveles"][-1]["id"]
    m.acotar(rating["id"], "a1", "minimo", alto)  # al revés: se ordenan por su valor
    m.acotar(rating["id"], "a1", "maximo", bajo)
    a, b = EvaluacionModelo(m).nodos[rating["id"]].intervalos["a1"]
    assert a < b
    m.eliminar_nivel(e["id"], alto)
    assert v["intervalos"]["rating"]["a1"] == [None, bajo]
    m.eliminar_escala(e["id"])
    assert v["intervalos"]["rating"] == {}
    pares = next(h for h in m.hojas() if h["valoracion"]["metodo"] == "pares")
    with pytest.raises(ErrorModelo):
        m.acotar(pares["id"], "a1", "minimo", 1)


def test_calculos_aparte_solo_cuando_hacen_falta():
    a = Analisis(cargar_proyecto(RUTA))
    d = a.a_dict()
    assert d["smaa"] is d["sobol"] is d["montecarlo"] is None
    a.vista = "sobol"
    primero = a.a_dict()["sobol"]
    assert primero is a.a_dict()["sobol"]
    a.modelo.acotar("vs", "alt1", "maximo", 9)
    assert a.a_dict()["sobol"] is not primero and a.a_dict()["variacion"]["propios"] == 1
    json.dumps([a.calcular(n) for n in ("smaa", "sobol", "montecarlo")], allow_nan=False)
