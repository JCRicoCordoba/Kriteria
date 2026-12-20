"""El editor, de extremo a extremo: se pulsa y se escribe como lo haría una persona."""

import json
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")
from PySide6.QtCore import QSettings, QStandardPaths, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402

from kriteria.core import Analisis, Modelo, cargar_proyecto  # noqa: E402
from kriteria.ui import ventana as modulo  # noqa: E402
from kriteria.ui.importar import DialogoImportar  # noqa: E402
from test_modelo import RUTA, crear_jerarquico  # noqa: E402
from test_smaa_sobol import directo  # noqa: E402
from test_ui import abrir_ventana, cerrar, exportar, js, pausa  # noqa: E402

T = Qt.Key


@pytest.fixture
def abrir():
    abiertas = []

    def crear(modelo, **opciones):
        v = abrir_ventana(Analisis(modelo), **{"vista_inicial": "modelo", **opciones})
        abiertas.append(v)
        return v

    yield crear
    for v in abiertas:
        if v.isVisible():
            errores = list(v.pagina.errores)
            cerrar(v)
            assert errores == []


def pulsar(v, texto, dentro="body"):
    """Clic en el botón visible con ese texto o etiqueta."""
    r = js(v, f"""(() => {{ const b = [...document.querySelectorAll('{dentro} button, {dentro} [role=treeitem]')]
        .find(n => n.offsetParent && (n.textContent.trim() === {json.dumps(texto)}
            || n.querySelector('.nombre')?.textContent === {json.dumps(texto)}));
        if (!b) return false; b.focus(); b.click(); return true; }})()""")
    assert r, f"No hay ningún botón «{texto}»"
    pausa(150)


def teclear(v, texto="", tecla=None, modificador=Qt.KeyboardModifier.NoModifier):
    destino = v.vista.focusProxy()
    if texto:
        QTest.keyClicks(destino, texto)
    if tecla is not None:
        QTest.keyClick(destino, tecla, modificador)
    pausa(150)


def enfocar(v, selector, indice=0):
    js(v, f"""(() => {{ const n = document.querySelectorAll({json.dumps(selector)})[{indice}];
        n.focus(); n.select?.(); return 1; }})()""")
    v.vista.setFocus()
    pausa(80)


def test_proyecto_completo_desde_cero(abrir, tmp_path, monkeypatch):
    v = abrir(Modelo())
    assert js(v, "document.querySelectorAll('.pendientes li').length") == 2
    enfocar(v, "#campo-nombre")
    teclear(v, "Elegir sede")
    for nombre in ("Precio", "Acceso", "Luz"):
        pulsar(v, "Elegir sede", "#arbol")
        pulsar(v, "Añadir criterio", "#panel")
        teclear(v, nombre)  # el foco ya está en el nombre
    assert [h["nombre"] for h in v.modelo.raiz["hijos"]] == ["Precio", "Acceso", "Luz"]
    pulsar(v, "Alternativas", "#arbol")
    for nombre in ("Centro", "Norte"):
        pulsar(v, "Añadir alternativa", "#panel")
        teclear(v, nombre)
    assert [a["nombre"] for a in v.modelo.alternativas] == ["Centro", "Norte"]

    # Juicios con el teclado sobre el deslizador; Intro pasa al siguiente pendiente.
    pulsar(v, "Elegir sede", "#arbol")
    enfocar(v, ".balanza input")
    for pasos in (2, 4, 1):
        for _ in range(pasos):
            teclear(v, tecla=T.Key_Left)
        teclear(v, tecla=T.Key_Return)
        enfocar(v, ".balanza input")
    assert v.modelo.raiz["pesos"]["juicios"] == {"c1": {"c2": 3, "c3": 5}, "c2": {"c3": 2}}
    assert js(v, "document.querySelector('.ficha').textContent").startswith("RC 0,3")

    # Valoraciones: por pares, directa y con una escala de la biblioteca.
    pulsar(v, "Precio", "#arbol")
    pulsar(v, "Valor directo", "#panel")
    enfocar(v, "table.valores input")
    teclear(v, "1200", T.Key_Return)  # Intro baja a la siguiente
    teclear(v, "900,5", T.Key_Return)
    assert v.modelo.nodo("c1")["valoracion"]["valores"] == {"a1": 1200, "a2": 900.5}
    pulsar(v, "Acceso", "#arbol")
    pulsar(v, "Iguales", "#panel")
    pulsar(v, "Escalas de valoración", "#arbol")
    pulsar(v, "Añadir al proyecto", ".biblioteca")
    pulsar(v, "Luz", "#arbol")
    pulsar(v, "Rating", "#panel")
    js(v, """(() => { const p = (n, v) => { n.value = v; n.dispatchEvent(new Event('change')); };
        p(document.querySelector('#panel .fila-campos:not(.x) select[value], #panel section:nth-child(2) select'), 'e1');
        return 1; })()""")
    pausa(200)
    for i, nivel in enumerate(("n1", "n3")):
        js(v, f"""(() => {{ const s = document.querySelectorAll('table.valores select')[{i}];
            s.value = '{nivel}'; s.dispatchEvent(new Event('change')); return 1; }})()""")
        pausa(150)
    assert v.modelo.nodo("c3")["valoracion"]["ratings"] == {"a1": "n1", "a2": "n3"}
    assert v.analisis.completo
    pulsar(v, "Ver resultados", "#arbol")
    pausa(500)
    assert v.figura == "ranking" and js(v, "document.querySelectorAll('#fig-ranking .fila').length") == 2

    # Guardar pide nombre, añade la extensión y deja el proyecto limpio.
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(tmp_path / "sede"), ""))
    assert v.isWindowModified()
    v.guardar()
    pausa(300)
    assert not v.isWindowModified()
    otra = cargar_proyecto(tmp_path / "sede.json")
    assert Analisis(otra).a_dict()["alternativas"] == v.analisis.a_dict()["alternativas"]


def test_guardar_incluye_la_casilla_a_medio_escribir(abrir, tmp_path):
    m = cargar_proyecto(RUTA)
    m.guardar(tmp_path / "p.json")
    v = abrir(m)
    pulsar(v, "Viabilidad social", "#arbol")
    enfocar(v, "table.valores input", 1)
    QTest.keyClicks(v.vista.focusProxy(), "6")
    pausa(30)  # la tecla tarda unos milisegundos en llegar a la página
    v.guardar()
    pausa(500)
    assert cargar_proyecto(tmp_path / "p.json").nodo("vs")["valoracion"]["valores"]["alt1"] == 6


def test_valor_no_valido_avisa_y_recupera_el_anterior(abrir):
    v = abrir(cargar_proyecto(RUTA))
    pulsar(v, "Viabilidad social", "#arbol")
    for malo in ("12", "abc"):
        enfocar(v, "table.valores input")
        teclear(v, malo, T.Key_Return)
        assert js(v, "document.getElementById('aviso').className") == "error"
        assert js(v, "document.querySelector('table.valores input').value") == "2"
    assert not v.modelo.modificado


def test_deshacer_rehacer_y_borrar(abrir):
    v = abrir(crear_jerarquico())
    antes = json.dumps(v.modelo.datos)
    pulsar(v, "Coste", "#arbol")
    js(v, "(document.querySelector('#arbol .elegida').focus(), 1)")
    v.vista.setFocus()
    teclear(v, tecla=T.Key_Delete)
    assert [h["id"] for h in v.modelo.raiz["hijos"]] == ["c2", "c3"]
    assert js(v, "document.querySelector('#arbol .elegida').dataset.id") == "objetivo"
    v.acciones["deshacer"].trigger()
    pausa(200)
    assert json.dumps(v.modelo.datos) == antes
    v.acciones["rehacer"].trigger()
    pausa(200)
    assert js(v, "document.querySelectorAll('#arbol [aria-level]').length") == 6
    # Deshacer sustituye también la casilla que tiene el foco.
    pulsar(v, "Seguridad", "#arbol")
    enfocar(v, "#campo-nombre")
    teclear(v, "Otro")
    v.acciones["deshacer"].trigger()
    pausa(200)
    assert js(v, "document.getElementById('campo-nombre').value") == "Seguridad"


def test_las_figuras_siguen_al_modelo(abrir):
    v = abrir(crear_jerarquico(), vista_inicial="ranking")
    v.puente.editar(json.dumps({"op": "editar_alternativa", "args": ["a1", "nombre", "Nombre nuevo"]}))
    v.puente.editar(json.dumps({"op": "activar_alternativa", "args": ["a2", False]}))
    pausa(900)
    nombres = js(v, "[...document.querySelectorAll('#fig-ranking .nombre')].map(n => n.textContent)")
    assert sorted(nombres) == ["C", "Nombre nuevo"]
    v.puente.editar(json.dumps({"op": "anadir_criterio", "args": ["objetivo"]}))
    pausa(300)
    assert js(v, "!document.getElementById('pendientes').hidden") and v.disponibles == []
    v.puente.deshacer()
    pausa(300)
    assert js(v, "document.getElementById('pendientes').hidden")


def test_la_pagina_solo_puede_usar_operaciones(abrir):
    v = abrir(Modelo())
    for op in ("guardar", "__init__", "_saltar", "nada"):
        assert not json.loads(v.puente.editar(json.dumps({"op": op, "args": ["x"]})))["ok"]


def test_sensibilidad_dinamica_con_el_raton(abrir):
    v = abrir(cargar_proyecto(RUTA), vista_inicial="dinamica")
    js(v, "(document.querySelector('#fig-dinamica .ajustable').focus(), 1)")
    v.vista.setFocus()
    for _ in range(3):
        teclear(v, tecla=T.Key_PageUp)
    d = v.analisis.a_dict()["dinamica"]
    assert d["movida"] and d["criterios"][0]["peso"] == pytest.approx(d["criterios"][0]["base"] + .3)
    assert not v.modelo.modificado
    pulsar(v, "Restablecer pesos")
    assert not v.analisis.a_dict()["dinamica"]["movida"]


def test_cerrar_con_cambios(abrir):
    v = abrir(crear_jerarquico())
    v.puente.editar(json.dumps({"op": "editar_proyecto", "args": ["nombre", "X"]}))
    preguntas = []

    def cancelar():
        preguntas.append(1)
        return "cancelar"

    v.preguntar_guardar = cancelar
    v.close()
    pausa(400)
    assert v.isVisible() and preguntas == [1]
    v.nuevo()
    pausa(400)
    assert v.modelo.nombre == "X" and preguntas == [1, 1]


def test_importar_desde_la_ventana(abrir, tmp_path, monkeypatch):
    ruta = tmp_path / "t.csv"
    ruta.write_text("Nombre;Compra;Uso\nD;30000;7\nA;21000;6\n", encoding="utf-8")
    v = abrir(crear_jerarquico())
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(ruta), ""))

    class Dialogo(DialogoImportar):
        def exec(self):
            assert [s.currentData() for s in self.destinos] == ["nombre", "criterio:c4", "criterio:c5"]
            self._aceptar()
            return self.result()

    monkeypatch.setattr(modulo, "DialogoImportar", Dialogo)
    v.importar()
    pausa(500)
    assert [a["nombre"] for a in v.modelo.alternativas] == ["A", "B", "C", "D"]
    assert v.modelo.nodo("c4")["valoracion"]["valores"]["a1"] == 21000
    assert js(v, "document.querySelectorAll('article.alternativa').length") == 4


def test_ingles_sin_textos_pendientes(abrir, tmp_path):
    m = crear_jerarquico()
    m.ajustar_valoracion("c5", "rango", [1, 10])
    v = abrir(m, idioma="en")
    for nodo in ("objetivo", "c1", "c2", "c3", "c4", "alternativas", "escalas", "proyecto"):
        v._js("elegirEnEditor", nodo)
        pausa(80)
    for figura in list(v.disponibles):
        v.mostrar(figura)
        pausa(150)
        js(v, "(Kriteria.figuras[document.documentElement.dataset.vista].tabla, 1)")
    assert len(v.disponibles) == 19
    v.mostrar("ranking")
    pausa(900)
    assert js(v, "[...Kriteria.sinTraducir]") == []
    assert "%" in js(v, "document.querySelector('#fig-ranking .valor').textContent")
    assert "," not in js(v, "document.querySelector('#fig-ranking .valor').textContent")
    exportar(v, "png2", tmp_path / "f.png")
    v.fijar_idioma("es")
    pausa(900)
    assert "," in js(v, "document.querySelector('#fig-ranking .valor').textContent")
    assert v.acciones["guardar"].text() == "Guardar"


def test_nombres_vacios_larguisimos_o_con_html(abrir):
    """Los nombres los escribe el usuario: no rompen la página ni se salen de las figuras."""
    m = crear_jerarquico()
    m.ajustar_valoracion("c5", "rango", [1, 10])
    m.editar_criterio("c1", "nombre", "<img src=x onerror=alert(1)> " + "Muy largo " * 20)
    m.editar_criterio("c2", "codigo", "CODIGOLARGUISIMO" * 4)
    m.editar_criterio("c5", "nombre", "")
    m.editar_alternativa("a1", "nombre", "")
    m.editar_alternativa("a2", "nombre", "Alternativa de nombre interminable " * 8)
    v = abrir(m)
    assert js(v, "document.querySelectorAll('img').length") == 0
    fuera = """(n => { const s = Kriteria.figuras[n].svg(), L = s.getBoundingClientRect();
        return [...s.querySelectorAll('text')].filter(t => t.textContent.trim()).filter(t => {
            const r = t.getBoundingClientRect(); return r.left < L.left - 9 || r.right > L.right + 9; })
            .map(t => t.textContent); })"""
    for figura in list(v.disponibles):
        v.mostrar(figura)
        pausa(900 if figura in ("ranking", "pesos", "contribuciones") else 400)
        assert js(v, f"{fuera}('{figura}')") == [], figura


def test_editar_es_fluido(abrir):
    """Un juicio en un modelo grande debe verse casi al instante."""
    m = Modelo()
    for i in range(8):
        c = m.anadir_criterio(nombre=f"Criterio {i}")
        m.metodo_valoracion(c, "directa")
        m.ajustar_valoracion(c, "rango", [1, 9])
    for k in range(10):
        a = m.anadir_alternativa(f"Alternativa {k}")
        for i in range(8):
            m.valorar(f"c{i + 1}", a, 1 + (3 * k + 5 * i + k * i) % 9)
    for i in range(8):
        for j in range(i + 1, 8):
            m.juzgar_criterios("objetivo", f"c{i + 1}", f"c{j + 1}", min(9, 1 + j - i))
    v = abrir(m)
    tiempos = []
    for valor in (2, 3, 4, 5, 6):
        t0 = time.perf_counter()
        r = v.puente.editar(json.dumps(
            {"op": "juzgar_criterios", "args": ["objetivo", "c1", "c8", valor], "clave": "x"}))
        js(v, "document.body.offsetHeight")
        tiempos.append(time.perf_counter() - t0)
        assert json.loads(r)["ok"]
    print("ms por edición:", [round(t * 1000) for t in tiempos])
    assert sorted(tiempos)[2] < 0.4


def test_ajustes_recientes_y_biblioteca_se_conservan(abrir, tmp_path, monkeypatch):
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda *a: str(tmp_path))
    ajustes = QSettings(str(tmp_path / "ajustes.ini"), QSettings.Format.IniFormat)
    m = crear_jerarquico()
    v = abrir(m, ajustes=ajustes)
    v.fijar_idioma("en")
    antes = len(v.puente._biblioteca.resumen())
    assert json.loads(v.puente.guardarEnBiblioteca(m.datos["escalas"][0]["id"]))["ok"]
    m.guardar(tmp_path / "uno.json")
    assert v.abrir_ruta(tmp_path / "uno.json")
    pausa(300)
    cerrar(v)

    otra = abrir(Modelo(), ajustes=ajustes)
    assert otra.t.idioma == "en" and len(otra.puente._biblioteca.resumen()) == antes + 1
    assert [Path(r).name for r in otra._recientes()] == ["uno.json"]
    otra._abrir_reciente(otra._recientes()[0])
    pausa(600)
    assert otra.modelo.nombre == m.nombre and not otra.modelo.modificado


def test_abrir_un_archivo_roto_avisa_y_conserva_el_proyecto(abrir, tmp_path):
    v = abrir(crear_jerarquico())
    avisos = []
    v.avisar_error = lambda texto, error=None: avisos.append(texto)
    for i, contenido in enumerate(("esto no es json", "[]", '{"formato": 99}')):
        ruta = tmp_path / f"{i}.json"
        ruta.write_text(contenido, encoding="utf-8")
        assert not v.abrir_ruta(ruta)
    assert not v.abrir_ruta(tmp_path / "no-existe.json")
    assert len(avisos) == 4 and v.modelo.nombre == crear_jerarquico().nombre


def test_recuperar_tras_un_cierre_brusco(abrir, tmp_path, monkeypatch):
    """Otro proceso edita, escribe su copia y muere sin cerrar; la siguiente sesión la ofrece."""
    import os
    import subprocess
    import sys
    raiz = Path(__file__).resolve().parent.parent
    codigo = """
import os, sys
from pathlib import Path
from kriteria.core import cargar_proyecto
from kriteria.ui.recuperacion import Recuperacion
m = cargar_proyecto(Path(sys.argv[1])); m.editar_proyecto("nombre", "Interrumpido")
Recuperacion(Path(sys.argv[2])).actualizar(m)
os._exit(1)
"""
    subprocess.run([sys.executable, "-X", "utf8", "-c", codigo, str(RUTA), str(tmp_path / "recuperacion")],
                   cwd=raiz, env=os.environ, check=False)
    monkeypatch.setattr(QStandardPaths, "writableLocation", lambda *a: str(tmp_path))
    ajustes = QSettings(str(tmp_path / "a.ini"), QSettings.Format.IniFormat)
    v = abrir(Modelo(), ajustes=ajustes)
    v.preguntar_recuperar = lambda p: "despues"
    v.ofrecer_recuperacion()
    assert v.modelo.nombre == ""
    v.preguntar_recuperar = lambda p: "recuperar"
    v.ofrecer_recuperacion()
    assert v.modelo.nombre == "Interrumpido" and v.modelo.modificado and v.modelo.ruta == RUTA
    copias = list((tmp_path / "recuperacion").glob("*.json"))
    assert len(copias) == 1  # solo la de esta ventana
    # Otra ventana no debe ofrecer lo que esta tiene abierto.
    otra = abrir(Modelo(), ajustes=ajustes)
    assert otra.recuperacion.buscar() is None
    cerrar(otra)
    cerrar(v)
    assert list((tmp_path / "recuperacion").glob("*.json")) == []


def test_minimo_y_maximo_propios_y_calculos_aparte(abrir):
    """Se escriben en el editor y cambian Monte Carlo y Sobol, que se calculan al abrir su vista."""
    v = abrir(directo([[6, 5], [5, 5]]))
    v._js("elegirEnEditor", "c1")
    pausa(150)
    assert js(v, "(document.querySelector('details.intervalos').open = true)")
    enfocar(v, "details.intervalos input[aria-label='Máximo: A1']")
    teclear(v, "9,5", T.Key_Tab)
    pausa(200)
    assert v.analisis.modelo.nodo("c1")["valoracion"]["intervalos"]["directa"] == {"a2": [None, 9.5]}
    assert v.analisis._cache.keys().isdisjoint({"montecarlo"}) and v.analisis.vista == "modelo"
    for figura in ("montecarlo", "sobol", "smaa"):
        v.mostrar(figura)
        pausa(400)
        assert js(v, "document.getElementById('calculando').hidden")
        assert js(v, f"document.getElementById('fig-{figura}').classList.contains('visible')")
    assert "1" in js(v, "(Kriteria.irA('montecarlo'), Kriteria.figuras.montecarlo.svg().querySelector('.subtitulo').textContent)").split(":")[-1]
    v.mostrar("smaa")
    pausa(300)
    js(v, "document.getElementById('respetar-orden').click() ?? 1")
    pausa(300)
    assert v.analisis.respetar_orden and "orden" in js(v, "Kriteria.figuras.smaa.svg().textContent")
    v.mostrar("modelo")
    pausa(150)
    v.puente.deshacer()
    pausa(150)
    assert v.analisis.modelo.nodo("c1")["valoracion"]["intervalos"]["directa"] == {}
    assert v.pagina.errores == []
