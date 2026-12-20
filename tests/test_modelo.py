"""Modelo editable: operaciones, historial, archivo y evaluación de la jerarquía."""

import json
from pathlib import Path

import numpy as np
import pytest

from kriteria.core import (Analisis, ErrorModelo, EvaluacionModelo, Modelo, calcular_prioridades,
                           cargar_proyecto, matriz_desde_triangulo, sintetizar, sugerir_juicios)
from kriteria.core.modelo import RAIZ, juicio_entre, leer_juicio, normalizar

RUTA = Path(__file__).resolve().parent / "datos" / "referencia.json"
PLAN = RUTA.with_name("plan_municipal.json")


class Reloj:
    t = 0.0

    def __call__(self):
        return self.t


def crear_jerarquico() -> Modelo:
    """Coche (3 criterios, uno con 2 subcriterios) con los tres métodos de valoración."""
    m = Modelo()
    m.editar_criterio(RAIZ, "nombre", "Elegir coche")
    coste, seguridad, confort = (m.anadir_criterio(RAIZ, n) for n in ("Coste", "Seguridad", "Confort"))
    compra, uso = m.anadir_criterio(coste, "Compra"), m.anadir_criterio(coste, "Uso")
    a, b, c = (m.anadir_alternativa(n) for n in "ABC")
    m.juzgar_criterios(RAIZ, coste, seguridad, 2)
    m.juzgar_criterios(RAIZ, coste, confort, 4)
    m.juzgar_criterios(RAIZ, seguridad, confort, 2)
    m.metodo_pesos(coste, "directo")
    m.peso_directo(coste, compra, 60)
    m.peso_directo(coste, uso, 20)
    for hoja, valores in ((compra, (20000, 25000, 40000)), (uso, (8, 5, 4))):
        m.metodo_valoracion(hoja, "directa")
        m.ajustar_valoracion(hoja, "direccion", "min")
        for alt, v in zip((a, b, c), valores):
            m.valorar(hoja, alt, v)
    escala = m.anadir_escala("Calidad", [{"nombre": "Alta", "valor": 1}, {"nombre": "Media", "valor": 0.5},
                                        {"nombre": "Baja", "valor": 0.1}])
    m.metodo_valoracion(seguridad, "rating")
    m.ajustar_valoracion(seguridad, "escala", escala)
    for alt, v in zip((a, b, c), ("n3", "n2", "n1")):
        m.puntuar(seguridad, alt, v)
    m.juzgar_alternativas(confort, a, b, "1/2")
    m.juzgar_alternativas(confort, a, c, "1/4")
    m.juzgar_alternativas(confort, b, c, "1/2")
    return m


def test_jerarquia_a_mano():
    m = crear_jerarquico()
    an = Analisis(m)
    assert an.completo
    g = an._ev.pesos_globales()
    assert [g[c] for c in ("c1", "c2", "c3")] == pytest.approx([4 / 7, 2 / 7, 1 / 7])
    assert (g["c4"], g["c5"]) == pytest.approx((4 / 7 * .75, 4 / 7 * .25))
    inv = np.array([1 / 20000, 1 / 25000, 1 / 40000])
    uso = np.array([1 / 8, 1 / 5, 1 / 4])
    rating = np.array([.1, .5, 1])
    esperado = (3 / 7 * inv / inv.sum() + 1 / 7 * uso / uso.sum() + 2 / 7 * rating / rating.sum()
                + 1 / 7 * np.array([1, 2, 4]) / 7)
    d = an.a_dict()
    json.dumps(d, allow_nan=False)
    assert [a["distributivo"] for a in d["alternativas"]] == pytest.approx(esperado)
    ideal = (3 / 7 * inv / inv.max() + 1 / 7 * uso / uso.max() + 2 / 7 * rating
             + 1 / 7 * np.array([1, 2, 4]) / 4)
    assert [a["rendimiento"] for a in d["alternativas"]] == pytest.approx(ideal)
    assert [a["ideal"] for a in d["alternativas"]] == pytest.approx(ideal / ideal.sum())
    assert sum(d["alternativas"][0]["aportes"]) == pytest.approx(esperado[0])


@pytest.mark.parametrize("modo", ["distributivo", "ideal"])
def test_sensibilidad_de_un_subcriterio(modo):
    """Variar «Compra» solo reparte el peso de «Coste»; el resto del árbol no se mueve."""
    an = Analisis(crear_jerarquico(), modo)
    assert an.explorables == ["c1", "c2", "c3", "c4", "c5"]
    an.elegir_criterio("c4")
    assert an.peso == pytest.approx(.75)
    an.fijar_peso(.2)
    w = dict(zip([h["id"] for h in an._ev.hojas], an.pesos))
    assert (w["c4"], w["c5"], w["c2"], w["c3"]) == pytest.approx((4 / 35, 16 / 35, 2 / 7, 1 / 7))
    datos = an.a_dict()
    curva = next(c for c in an._por_criterio() if c["criterio"] == "c4")
    assert [a["prioridad"] for a in datos["alternativas"]] == pytest.approx(
        [s["valores"][20] for s in curva["series"]])
    for c in curva["cambios"]:  # en el peso crítico, la ganadora empata con la nueva
        an.fijar_peso(c["peso"])
        s = sintetizar(an.locales, an.pesos, modo)
        ids = [a["id"] for a in an._ev.alternativas]
        assert s[ids.index(c["alternativa"])] == pytest.approx(s.max())


def test_dinamica_acumula_cambios_y_recupera_la_proporcion():
    an = Analisis(crear_jerarquico())
    an.fijar_dinamico("c1", .4)
    an.fijar_dinamico("c2", .5)
    pesos = [c["peso"] for c in an.a_dict()["dinamica"]["criterios"]]
    assert pesos == pytest.approx([.5 * .4 / .6, .5, .5 * .2 / .6])
    an.fijar_dinamico("c1", 1)
    an.fijar_dinamico("c1", .4)
    pesos = [c["peso"] for c in an.a_dict()["dinamica"]["criterios"]]
    assert pesos == pytest.approx([.4, .4, .2])  # 2:1, como en el proyecto
    an.restablecer_dinamica()
    assert not an.a_dict()["dinamica"]["movida"]


def test_notas_criticas_con_direccion_y_niveles():
    """Contra fuerza bruta, con «menos es mejor» y con niveles de una escala."""
    m = crear_jerarquico()
    m.ajustar_valoracion("c5", "rango", [1, 10])
    an = Analisis(m)
    d = an.a_dict()
    hojas = [h["id"] for h in d["hojas"]]
    assert hojas == ["c4", "c5", "c2", "c3"]
    ganadora = d["notas"]["ganadora"]
    assert all(a["criterios"][0] is None and a["criterios"][3] is None
               for a in d["notas"]["alternativas"])  # sin rango o por pares no hay nota

    def gana(op, hoja, alt, valor):
        copia = Modelo(m.datos)
        getattr(copia, op)(hoja, alt, valor)
        s = Analisis(copia).a_dict()["alternativas"]
        mejor = max(a["prioridad"] for a in s if a["id"] != alt)
        return next(a["prioridad"] for a in s if a["id"] == alt) > mejor + 1e-9

    niveles = {1: "n1", .5: "n2", .1: "n3"}
    for a in d["notas"]["alternativas"]:
        es = a["id"] == ganadora
        uso, seg = a["criterios"][1], a["criterios"][2]
        camino = range(int(uso["actual"]), 11) if es else range(int(uso["actual"]), 0, -1)
        assert uso["entera"] == next(
            (v for v in camino if gana("valorar", "c5", a["id"], v) != es), None)
        camino = sorted((v for v in niveles if (v <= seg["actual"] if es else v >= seg["actual"])),
                        reverse=es)
        assert seg["entera"] == next(
            (v for v in camino if gana("puntuar", "c2", a["id"], niveles[v]) != es), None)
        assert seg["textoActual"] in ("Alta", "Media", "Baja")


def test_juicios_canonicos():
    assert leer_juicio("0,5") == "1/2" and leer_juicio(1 / 3) == "1/3" and leer_juicio("4/2") == 2
    for malo in ("x", "1/0", 0, -2, None):
        with pytest.raises(ErrorModelo):
            leer_juicio(malo)
    juicios = {"a": {"b": 3}}
    assert juicio_entre(juicios, "b", "a") == "1/3" and juicio_entre(juicios, "a", "c") is None


def test_los_juicios_sobreviven_a_reordenar_y_desactivar():
    m = cargar_proyecto(PLAN)
    antes = {a["id"]: a["prioridad"] for a in Analisis(m).a_dict()["alternativas"]}
    m.desplazar_alternativa("parque", 3)
    m.desplazar_criterio("social", 2)
    d = Analisis(m).a_dict()
    assert {a["id"]: a["prioridad"] for a in d["alternativas"]} == pytest.approx(antes)
    m.activar_alternativa("parque", False)
    d = Analisis(m).a_dict()
    assert d["completo"] and len(d["alternativas"]) == 4
    m.activar_alternativa("parque", True)
    assert {a["id"]: a["prioridad"] for a in Analisis(m).a_dict()["alternativas"]} == pytest.approx(antes)


def test_pendientes_y_resultados():
    m = crear_jerarquico()
    an = Analisis(m)
    nueva = m.anadir_criterio(RAIZ, "Estética")
    d = an.a_dict()
    json.dumps(d, allow_nan=False)
    assert not d["completo"] and "alternativas" not in d
    pendientes = {p["nodo"]: p for p in d["evaluacion"]["pendientes"]}
    assert set(pendientes) == {RAIZ, nueva}
    assert pendientes[RAIZ]["params"] == {"n": 3}
    # Lo demás sigue evaluado.
    assert d["evaluacion"]["nodos"]["c1"]["completa"]
    m.eliminar_criterio(nueva)
    assert an.completo
    vacio = Analisis(Modelo()).a_dict()
    assert {p["nodo"] for p in vacio["evaluacion"]["pendientes"]} == {RAIZ, "alternativas"}


def test_errores_de_valoracion():
    m = crear_jerarquico()

    def error():
        return EvaluacionModelo(m).nodos["c4"].error

    m.valorar("c4", "a1", 0)
    assert "mayores" in error()["clave"]
    m.ajustar_valoracion("c4", "transformacion", "lineal")
    assert error() is None
    assert EvaluacionModelo(m).nodos["c4"].vector == pytest.approx([1, 15 / 40, 0])
    m.ajustar_valoracion("c4", "rango", [0, 100])
    assert "fuera del rango" in error()["clave"]
    with pytest.raises(ErrorModelo):
        m.valorar("c4", "a1", 101)
    with pytest.raises(ErrorModelo):
        m.ajustar_valoracion("c4", "rango", [5, 5])


def test_borrar_limpia_las_referencias():
    m = crear_jerarquico()
    m.eliminar_alternativa("a2")
    m.eliminar_criterio("c2")
    texto = json.dumps(m.datos)
    assert '"a2"' not in texto and '"c2"' not in texto
    assert Analisis(m).completo
    normalizar(m.datos)


def test_mover_de_rama():
    m = crear_jerarquico()
    with pytest.raises(ErrorModelo):
        m.mover_criterio("c1", "c4")
    m.mover_criterio("c3", "c1", 0)
    assert [h["id"] for h in m.nodo("c1")["hijos"]] == ["c3", "c4", "c5"]
    assert m.padre("c3")["id"] == "c1"
    assert juicio_entre(m.raiz["pesos"]["juicios"], "c1", "c3") is None
    m.deshacer()
    assert m.padre("c3")["id"] == RAIZ and Analisis(m).completo


def test_deshacer_rehacer_y_fusion():
    reloj = Reloj()
    m = Modelo(reloj=reloj)
    assert not m.modificado and not m.puede_deshacer
    for texto in ("P", "Pl", "Plan"):  # escribir seguido es un solo paso
        m.editar_proyecto("nombre", texto, clave="nombre")
        reloj.t += .2
    reloj.t += 5
    m.editar_proyecto("nombre", "Plan B", clave="nombre")
    assert m.deshacer() and m.nombre == "Plan"
    assert m.deshacer() and m.nombre == "" and not m.modificado
    assert not m.deshacer()
    assert m.rehacer() and m.rehacer() and m.nombre == "Plan B" and not m.rehacer()
    m.deshacer()
    m.editar_proyecto("nombre", "Otro")
    assert not m.puede_rehacer


def test_una_operacion_fallida_no_cambia_nada():
    m = crear_jerarquico()
    antes, version = json.dumps(m.datos), m.version
    with pytest.raises(ErrorModelo):
        m.importar_alternativas([{"nombre": "D"}, {"nombre": "E", "valores": {"nada": 1}}])
    with pytest.raises(ErrorModelo):
        m.juzgar_criterios(RAIZ, "c1", "c2", 12)
    assert json.dumps(m.datos) == antes and m.version == version
    m.editar_criterio("c1", "nombre", "Coste")  # sin cambio real no hay paso en el historial
    assert m.version == version


def test_guardar_y_volver_a_abrir(tmp_path):
    m = cargar_proyecto(RUTA)
    prioridades = [a["prioridad"] for a in Analisis(m).a_dict()["alternativas"]]
    m.justificar("vs", "alt2", "Regenera el barrio «histórico».")
    assert m.modificado
    ruta = tmp_path / "p.json"
    m.guardar(ruta)
    assert not m.modificado and m.ruta == ruta and [p.name for p in tmp_path.iterdir()] == ["p.json"]
    otro = cargar_proyecto(ruta)
    assert otro.datos == m.datos and not otro.modificado
    assert [a["prioridad"] for a in Analisis(otro).a_dict()["alternativas"]] == prioridades
    m.deshacer()
    assert m.modificado


def test_archivos_no_validos(tmp_path):
    ruta = tmp_path / "x.json"
    for contenido in ("no es json", "[]", "{}", '{"formato": 99}', '{"formato": 2, "raiz": 3}',
                      '{"formato": 2, "alternativas": [{"id": "a"}, {"id": "a"}]}'):
        ruta.write_text(contenido, encoding="utf-8")
        with pytest.raises(ErrorModelo):
            cargar_proyecto(ruta)


def test_escala_por_pares_y_cambio_de_escala():
    m = crear_jerarquico()
    m.editar_escala("e1", "metodo", "pares")
    assert not Analisis(m).completo
    m.juzgar_niveles("e1", "n1", "n2", 3)
    m.juzgar_niveles("e1", "n1", "n3", 9)
    m.juzgar_niveles("e1", "n2", "n3", 3)
    assert EvaluacionModelo(m).escalas["e1"].valores == pytest.approx({"n1": 1, "n2": 1 / 3, "n3": 1 / 9})
    otra = m.anadir_escala("Otra", [{"nombre": "Sí", "valor": 1}])
    m.ajustar_valoracion("c2", "escala", otra)
    assert m.nodo("c2")["valoracion"]["ratings"] == {}


def test_sugerencia_que_mas_mejora_la_consistencia():
    # Consistente salvo un juicio al revés: la sugerencia debe señalarlo.
    a = matriz_desde_triangulo([[2, 4, 8], [2, "1/4"], [2]])
    mejor = sugerir_juicios(a)[0]
    assert (mejor.i, mejor.j, mejor.propuesto) == (1, 3, 4)
    assert mejor.cr == pytest.approx(0, abs=1e-9)
    # La CR anunciada es la que se obtiene al aplicarla.
    h = matriz_desde_triangulo([[1, 3, 2, 4, 3, 6], [6, 2, 4, 3, 6], [1, 3, 1, 2], [4, 2, 3],
                                ["1/2", 1], [2]])
    for s in sugerir_juicios(h):
        b = h.copy()
        b[s.i, s.j], b[s.j, s.i] = s.propuesto, 1 / s.propuesto
        assert calcular_prioridades(b).cr == pytest.approx(s.cr) and s.cr < 0.0234
    assert sugerir_juicios(np.ones((2, 2))) == []


def test_demasiados_elementos_por_pares():
    m = Modelo()
    for k in range(11):
        m.anadir_criterio(RAIZ, f"C{k}")
    assert EvaluacionModelo(m).nodos[RAIZ].error["params"] == {"n": 10}


MEMORIA = Path(__file__).resolve().parent.parent / "ejemplos" / "hornachuelos_memoria.json"


@pytest.mark.skipif(not MEMORIA.exists(), reason="caso real: solo en el equipo del autor")
def test_caso_real_con_los_textos_de_la_memoria():
    """Las cifras son las de las tablas y figuras de la memoria, no las de Kriteria."""
    m = cargar_proyecto(MEMORIA)
    d = Analisis(m).a_dict()
    assert [round(100 * c["peso"], 2) for c in d["criterios"]] == pytest.approx(
        [26.46, 30.60, 9.92, 14.53, 4.90, 8.94, 4.64], abs=0.011)
    assert [100 * a["prioridad"] for a in d["alternativas"]] == pytest.approx([17.71, 36.88, 45.40], abs=0.006)
    memoria = {"vs": (11.11, 38.89, 50), "amb": (21.05, 36.84, 42.11), "oss": (15.79, 36.84, 47.37),
               "urr": (17.65, 35.30, 47.06), "res": (16.67, 38.89, 44.45), "eco": (26.32, 31.58, 42.10),
               "gob": (22.22, 38.89, 38.89)}
    for c, esperado in memoria.items():
        valores = m.nodo(c)["valoracion"]["valores"]
        total = sum(valores.values())
        assert [100 * valores[f"alt{i}"] / total for i in range(3)] == pytest.approx(esperado, abs=0.011)
        assert m.nodo(c)["descripcion"] and len(m.nodo(c)["justificaciones"]) == 3


def test_la_cartera_de_proyectos_antiguos_se_conserva():
    """Kriteria ya no la usa, pero abrir y guardar no debe borrar datos."""
    datos = json.loads(PLAN.read_text(encoding="utf-8")) | {"cartera": [{"id": "p1", "coste": 2}]}
    m = Modelo(datos)
    assert m.datos["cartera"] == [{"id": "p1", "coste": 2}]
    assert normalizar(json.loads(json.dumps(m.datos)))["cartera"] == m.datos["cartera"]


def test_nombre_corto_para_las_figuras(tmp_path):
    """Opcional: los archivos sin él se abren igual y no cambia ningún resultado."""
    m = cargar_proyecto(RUTA)
    antes = Analisis(m).a_dict()
    assert all(a["corto"] == "" for a in antes["alternativas"])
    m.editar_alternativa("alt2", "corto", "ALTERNATIVA 2")
    m.editar_criterio("vs", "corto", " VS ")
    d = Analisis(m).a_dict()
    alt2 = next(a for a in d["alternativas"] if a["id"] == "alt2")
    assert alt2["corto"] == "ALTERNATIVA 2" and alt2["nombre"] == m.alternativa("alt2")["nombre"]
    assert next(c for c in d["criterios"] if c["id"] == "vs")["corto"] == "VS"
    assert next(c for c in d["explorables"] if c["id"] == "vs")["corto"] == "VS"
    assert any(e["corto"] == "VS" for x in d["matrices"] for e in x["elementos"])
    assert [a["prioridad"] for a in d["alternativas"]] == [a["prioridad"] for a in antes["alternativas"]]
    ruta = tmp_path / "p.json"
    m.guardar(ruta)
    assert cargar_proyecto(ruta).alternativa("alt2")["corto"] == "ALTERNATIVA 2"
    with pytest.raises(ErrorModelo):
        m.editar_alternativa("alt2", "corto", 3)
