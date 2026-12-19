"""Sensibilidad de las valoraciones, con el caso de referencia y contra fuerza bruta."""

import json
from pathlib import Path

import numpy as np
import pytest

from kriteria.core import Analisis, cargar_proyecto, notas_criticas, sintetizar

RUTA = Path(__file__).resolve().parent / "datos" / "referencia.json"
PLAN = RUTA.with_name("plan_municipal.json")
ESCALA = (1, 9)


def test_notas_a_las_que_pierde_la_alternativa_2():
    an = Analisis(cargar_proyecto(RUTA))
    ganadora, r = notas_criticas(an.locales, an.pesos_base, "distributivo", ESCALA)
    assert ganadora == 2
    assert [c.entera for c in r[2]] == [4, 3, None, 1, None, None, None]
    # Siempre pasaría a ganar la alternativa 1.
    assert {c.nueva_ganadora for c in r[2] if c.entera} == {1}


def _gana(notas, pesos, modo, a):
    s = sintetizar(notas, pesos, modo)
    return all(s[a] > s[b] + 1e-9 for b in range(len(s)) if b != a)


def _comprobar(notas, pesos, modo):
    ganadora, r = notas_criticas(notas, pesos, modo, ESCALA)
    for a, fila in enumerate(r):
        for j, c in enumerate(fila):
            def con(nota, a=a, j=j):
                v = notas.copy()
                v[a, j] = nota
                return _gana(v, pesos, modo, a)

            if a == ganadora:
                pierde = [n for n in range(1, int(notas[a, j]) + 1) if not con(n)]
                esperado = max(pierde, default=None)
            else:
                esperado = min((n for n in range(int(notas[a, j]), 10) if con(n)), default=None)
            assert c.entera == esperado, (modo, a, j)
            if c.exacta is not None:
                v = notas.copy()
                v[a, j] = c.exacta
                s = sintetizar(v, pesos, modo)
                assert s[a] == pytest.approx(np.delete(s, a).max(), abs=1e-9)


@pytest.mark.parametrize("modo", ["distributivo", "ideal"])
def test_referencia_frente_a_fuerza_bruta(modo):
    an = Analisis(cargar_proyecto(RUTA))
    _comprobar(an.locales, an.pesos_base, modo)


@pytest.mark.parametrize("modo", ["distributivo", "ideal"])
def test_casos_aleatorios_frente_a_fuerza_bruta(modo):
    azar = np.random.default_rng(7)
    probados = 0
    while probados < 60:
        notas = azar.integers(1, 10, size=(4, 3)).astype(float)
        pesos = azar.dirichlet(np.ones(3))
        s = np.sort(sintetizar(notas, pesos, modo))
        if s[-1] - s[-2] < 1e-6:  # sin ganadora única no hay nada que medir
            continue
        _comprobar(notas, pesos, modo)
        probados += 1


def test_datos_para_la_interfaz():
    an = Analisis(cargar_proyecto(RUTA))
    d = an.a_dict()
    json.dumps(d, allow_nan=False)
    assert d["notas"]["ganadora"] == "alt2" and d["notas"]["escala"] == [1, 9]
    # Solo depende de los pesos del proyecto, no del peso que se esté explorando.
    an.fijar_peso(0.9)
    assert an.a_dict()["notas"] == d["notas"]
    # Con comparaciones por pares no hay notas que variar.
    assert Analisis(cargar_proyecto(PLAN)).a_dict()["notas"] is None


def test_rechaza_notas_fuera_de_la_escala(tmp_path):
    datos = json.loads(RUTA.read_text(encoding="utf-8"))
    datos["valoraciones"]["vs"] = [2, 7, 10]
    ruta = tmp_path / "p.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    with pytest.raises(ValueError):
        cargar_proyecto(ruta)
    datos["escala"] = [0, 10]
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    assert cargar_proyecto(ruta).nodo("vs")["valoracion"]["rango"] == [0, 10]
