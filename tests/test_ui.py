"""Prueba de extremo a extremo: ventana real, figuras d3 y exportación."""

import json
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")
from PySide6.QtCore import QEventLoop, QPoint, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from kriteria.core import Analisis, cargar_proyecto  # noqa: E402
from kriteria.ui.ventana import VentanaPrincipal  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
RUTA = Path(__file__).resolve().parent / "datos" / "referencia.json"
PLAN = RUTA.with_name("plan_municipal.json")


def esperar(iniciar, ms=15000):
    """Arranca una operación asíncrona y espera a que llame a su retorno."""
    bucle, salida = QEventLoop(), []

    def retorno(*args):
        salida.append(args)
        bucle.quit()

    limite = QTimer()
    limite.setSingleShot(True)
    limite.timeout.connect(bucle.quit)
    limite.start(ms)
    iniciar(retorno)
    if not salida:
        bucle.exec()
    assert salida, "Tiempo de espera agotado"
    return salida[0]


def pausa(ms):
    esperar(lambda r: QTimer.singleShot(ms, r))


@pytest.fixture(scope="module")
def ventana():
    v = abrir_ventana(Analisis(cargar_proyecto(PLAN)))
    yield v
    cerrar(v)


def abrir_ventana(analisis, **opciones):
    global APP
    APP = QApplication.instance() or QApplication([])
    APP.setStyle("Fusion")
    v = VentanaPrincipal(analisis, "claro", **opciones)
    v.show()
    esperar(lambda r: v.puente.preparado.connect(lambda: r()))
    pausa(1200)
    return v


def cerrar(v):
    v.preguntar_guardar = lambda: "descartar"
    v.close()
    pausa(200)
    assert not v.isVisible()


def js(v, codigo):
    texto = esperar(lambda r: v.pagina.runJavaScript(f"JSON.stringify({codigo})", r))[0]
    return json.loads(texto)


def exportar(v, formato, ruta):
    error = esperar(lambda r: v.exportador.exportar(formato, ruta, r))[0]
    assert error == ""
    return ruta.read_bytes()


def test_ranking_ordenado(ventana):
    ventana.mostrar("ranking")
    pausa(300)
    filas = js(ventana, """[...document.querySelectorAll('#fig-ranking .fila')]
        .map(f => [f.transform.baseVal[0].matrix.f, f.querySelector('.valor').textContent])""")
    valores = [float(re.match(r"[\d,]+", t)[0].replace(",", ".")) for _, t in sorted(filas)]
    assert len(valores) == 5 and valores == sorted(valores, reverse=True)
    assert sum(valores) == pytest.approx(100, abs=0.3)


def test_deslizador_mueve_figura_y_ranking(ventana):
    ventana.mostrar("sensibilidad")
    pausa(300)
    leer = """({lider: d3.least(document.querySelectorAll('#fig-ranking .fila'),
        f => f.transform.baseVal[0].matrix.f).querySelector('.nombre').textContent,
        peso: document.querySelector('#fig-sensibilidad .valor.halo').textContent})"""
    assert js(ventana, leer)["lider"] == "Rehabilitar viviendas"
    js(ventana, """(() => { const p = document.getElementById('peso'); p.value = 0.1;
        p.dispatchEvent(new Event('input')); p.dispatchEvent(new Event('change')); return 1 })()""")
    pausa(1300)
    r = js(ventana, leer)
    assert r["lider"] == "Red ciclista" and r["peso"].startswith("Peso 10,0")
    js(ventana, "(document.getElementById('restablecer').click(), 1)")
    pausa(1300)
    assert js(ventana, leer)["lider"] == "Rehabilitar viviendas"


def test_arrastre_real_sobre_la_figura(ventana):
    ventana.mostrar("sensibilidad")
    pausa(400)
    punto = """(w => { const s = document.querySelector('#fig-sensibilidad svg'), r = s.getBoundingClientRect(),
        k = r.width / 928; return [r.x + (44 + w * 706) * k, r.y + 250 * k] })"""
    a, b = (QPoint(*map(round, js(ventana, f"{punto}({w})"))) for w in (0.42, 0.8))
    destino = ventana.vista.focusProxy()
    izquierdo = Qt.MouseButton.LeftButton
    QTest.mousePress(destino, izquierdo, pos=a)
    for i in range(1, 11):
        QTest.mouseMove(destino, a + (b - a) * (i / 10))
        pausa(30)
    QTest.mouseRelease(destino, izquierdo, pos=b)
    pausa(1000)
    assert ventana.puente._analisis.peso == pytest.approx(0.8, abs=0.01)
    assert js(ventana, "+document.getElementById('peso').value") == pytest.approx(0.8, abs=0.01)
    ventana.puente.restablecer()
    pausa(900)


def test_transicion_al_cambiar_modo(ventana):
    ventana.mostrar("ranking")
    pausa(300)
    js(ventana, """(() => {
        const leer = () => document.querySelector('#fig-ranking .barra').getAttribute('d');
        window.muestras = [leer()];
        const modo = document.getElementById('modo');
        modo.value = 'ideal';
        modo.dispatchEvent(new Event('change'));
        const t = setInterval(() => window.muestras.push(leer()), 50);
        setTimeout(() => clearInterval(t), 1200);
        return 1;
    })()""")
    pausa(1400)
    muestras = js(ventana, "window.muestras")
    distintas = len(set(muestras))
    assert distintas >= 6, f"solo {distintas} estados: no hubo animación"
    ventana.puente.deshacer()
    pausa(900)


@pytest.mark.parametrize("figura,alto", [
    ("ranking", 240), ("sensibilidad", 380), ("contribuciones", None),
    ("pesos", None), ("matriz", None), ("perfil", None), ("comparada", None), ("sintesis", None),
    ("consistencia", None), ("dinamica", None), ("montecarlo", None), ("smaa", None), ("sobol", None),
    ("flujo", None), ("anillos", None), ("ventajas", None), ("paralelas", None)])
def test_exportacion(ventana, tmp_path, figura, alto):
    ventana.mostrar(figura)
    pausa(200)
    svg = exportar(ventana, "svg", tmp_path / "f.svg").decode("utf-8")
    alto = alto or js(ventana, f"Kriteria.figuras.{figura}.svg().viewBox.baseVal.height")
    ancho, alto = 928 + 32, alto + 32  # margen de 16 px a cada lado
    raiz = ET.fromstring(svg)
    assert raiz.get("viewBox") == f"-16 -16 {ancho} {alto}"
    assert "var(--" not in svg and "class=" not in svg
    for formato, escala in (("png2", 2), ("png3", 3)):
        png = exportar(ventana, formato, tmp_path / "f.png")
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", png[16:24]) == (ancho * escala, alto * escala)
    exportar(ventana, "pdf", tmp_path / "f.pdf")
    pypdf = pytest.importorskip("pypdf")
    paginas = pypdf.PdfReader(tmp_path / "f.pdf").pages
    assert len(paginas) == 1
    caja = paginas[0].mediabox
    assert (float(caja.width), float(caja.height)) == pytest.approx((ancho * 0.75, alto * 0.75), abs=1.5)
    assert len(paginas[0].extract_text()) > 50


# Textos que se salen del lienzo o se pisan en una figura.
SOLAPES = """(n => { const s = Kriteria.figuras[n].svg(), L = s.getBoundingClientRect(), k = L.width / 928;
    const c = [...s.querySelectorAll('text')].filter(t => t.textContent.trim()).map(t => {
        const r = t.getBoundingClientRect(), h = r.height * 0.2;
        return {t: t.textContent, x0: r.left, x1: r.right, y0: r.top + h, y1: r.bottom - h}; });
    const malos = c.filter(a => a.x0 < L.left - 8 * k || a.x1 > L.right + 8 * k || a.y0 < L.top - 4
        || a.y1 > L.bottom + 4).map(a => 'corte: ' + a.t);
    for (const [a, b] of c.flatMap((a, i) => c.slice(i + 1).map(b => [a, b])))
        if (a.x0 < b.x1 - 1 && b.x0 < a.x1 - 1 && a.y0 < b.y1 && b.y0 < a.y1) malos.push(a.t + ' | ' + b.t);
    return malos; })"""


def test_textos_sin_cortes_ni_solapes(ventana):
    """En cada figura, ningún texto se sale del lienzo ni pisa a otro."""
    codigo = SOLAPES
    for proyecto in (None, RUTA):
        v = ventana
        if proyecto:
            v = abrir_ventana(Analisis(cargar_proyecto(proyecto)))
            assert "notas" in v.disponibles
        for figura in ("ranking", "contribuciones", "pesos", "matriz", "perfil", "sensibilidad",
                       "comparada", "sintesis", "consistencia", "dinamica", "montecarlo", "smaa", "sobol",
                       "flujo", "anillos", "ventajas", "paralelas") + (("notas",) if proyecto else ()):
            v.mostrar(figura)
            pausa(400)
            assert js(v, f"{codigo}('{figura}')") == [], (proyecto, figura)
        if proyecto:
            assert v.pagina.errores == []
            cerrar(v)


def test_autoria_y_enlace(ventana, monkeypatch):
    enlace = 'href="https://github.com/JCRicoCordoba/Kriteria"'
    textos = []
    monkeypatch.setattr(QMessageBox, "about", lambda _padre, _titulo, texto: textos.append(texto))
    ventana.acciones["acerca"].trigger()
    for texto in (ventana.autoria.text(), *textos):
        assert "© 2026 José Carlos Rico Córdoba" in texto and enlace in texto
    assert len(textos) == 1
    assert ventana.autoria.isVisible() and ventana.autoria.openExternalLinks()


def test_sin_errores_de_javascript(ventana):
    assert ventana.pagina.errores == []


def test_menu_de_ejemplos():
    """Archivo › Ejemplos abre los dos casos didácticos, sin ruta para no sobrescribirlos al guardar."""
    v = abrir_ventana(Analisis(cargar_proyecto()))
    try:
        archivo = v.menuBar().actions()[0].menu()
        ejemplos = next(a.menu() for a in archivo.actions() if a.menu() and a.text() == "Ejemplos")
        assert [a.text() for a in ejemplos.actions()] == ["La empresa de 1492", "Evitar el desastre de Annual"]
        for accion, nombre in zip(ejemplos.actions()[::-1], ("Ejemplo 02", "Ejemplo 01")):
            accion.trigger()
            pausa(2000)
            assert v.modelo.datos["nombre"].startswith(nombre) and v.modelo.ruta is None
    finally:
        cerrar(v)


def test_relaciones_cuadran_con_la_referencia():
    """Flujo, anillos, ventajas cruzadas y paralelas reproducen las prioridades del caso de referencia."""
    v = abrir_ventana(Analisis(cargar_proyecto(RUTA)))
    try:
        assert {"flujo", "anillos", "ventajas", "paralelas"} <= set(v.disponibles)
        v.acciones["ir_relaciones"].trigger()
        pausa(400)
        assert js(v, "document.documentElement.dataset.vista") == "flujo"
        # En el flujo, lo que llega a cada alternativa es su prioridad (17,71 / 36,88 / 45,40 %).
        v.mostrar("flujo")
        pausa(400)
        llegadas = js(v, """[...document.querySelectorAll('#fig-flujo path.banda')].map(p => p.__data__)
            .filter(b => b.tipo === 'aporte').reduce((m, b) => (m[b.a.a.codigo] = (m[b.a.a.codigo] || 0) + b.valor, m), {})""")
        assert sorted(round(x * 100, 2) for x in llegadas.values()) == [17.71, 36.88, 45.40]
        assert "45,4\xa0%" in js(v, "Kriteria.figuras.flujo.svg().querySelector('.titulo').textContent")
        # Con la síntesis distributiva, cada hoja recibe del objetivo exactamente su peso.
        pesos = js(v, """(() => { const d = [...document.querySelectorAll('#fig-flujo path.banda')].map(p => p.__data__)
            .filter(b => b.tipo === 'arbol'); return d.map(b => [b.valor, b.a.pesoBase]) })()""")
        assert pesos and all(abs(a - b) < 1e-9 for a, b in pesos)
        assert sum(a for a, _ in pesos) == pytest.approx(1)

        # Ventajas cruzadas: la ida menos la vuelta es la diferencia de prioridad.
        v.mostrar("ventajas")
        pausa(400)
        cuerdas = js(v, "[...document.querySelectorAll('#fig-ventajas path.cuerda')].length")
        # En la referencia cada alternativa iguala o supera en todo a las que tiene detrás: una banda por par.
        assert cuerdas == 3
        assert js(v, "Kriteria.figuras.ventajas.svg().querySelector('.titulo').textContent").startswith("Ninguna alternativa")
        tabla = js(v, "Kriteria.figuras.ventajas.tabla(Kriteria.datos())")
        filas = {f[0]: [x for x in f[1:]] for f in tabla["filas"]}
        assert len(filas) == 3
        numero = lambda t: float(t.replace("\xa0%", "").replace(",", ".")) / 100  # noqa: E731
        prioridad = {a["nombre"]: a["prioridad"] for a in js(v, "Kriteria.datos().alternativas")}
        nombres = list(filas)
        for i, a in enumerate(nombres):
            for j, b in enumerate(nombres):
                if i < j:
                    neto = numero(filas[a][j]) - numero(filas[b][i])
                    assert neto == pytest.approx(prioridad[a] - prioridad[b], abs=2e-4)

        # Anillos: pulsar un criterio lo amplía y pulsar el centro vuelve.
        v.mostrar("anillos")
        pausa(400)
        titulo = "Kriteria.figuras.anillos.svg().querySelector('.titulo').textContent"
        inicial = js(v, titulo)
        js(v, """(() => { const s = [...document.querySelectorAll('#fig-anillos g.fila')]
            .find(g => g.__data__ && g.__data__.n && !g.__data__.alt); s.dispatchEvent(new MouseEvent('click')); return 1 })()""")
        pausa(200)
        ampliado = js(v, titulo)
        assert ampliado != inicial and "del resultado" in ampliado
        js(v, "(document.querySelector('#fig-anillos circle.centro').parentNode.dispatchEvent(new MouseEvent('click')), 1)")
        pausa(200)
        assert js(v, titulo) == inicial

        # Paralelas: un eje por criterio y uno más para la prioridad global.
        v.mostrar("paralelas")
        pausa(400)
        ejes = js(v, "document.querySelectorAll('#fig-paralelas line.eje-paralelo').length")
        hojas = js(v, "Kriteria.datos().hojas.length")
        assert ejes == hojas + 1
        assert v.pagina.errores == []
    finally:
        cerrar(v)


def proyecto_con_subcriterios(destino):
    """El ejemplo de 1492 con dos niveles más bajo «riq» y «seg»: hojas a profundidades distintas."""
    import copy
    datos = json.loads((RAIZ / "kriteria" / "ejemplos" / "ejemplo_01.json").read_text(encoding="utf-8"))
    riq, seg = datos["raiz"]["hijos"][:2]

    def hijo(id_, nombre, ratings):
        h = copy.deepcopy(riq)
        h.update(id=id_, codigo=id_.upper(), nombre=nombre, hijos=[], justificaciones={})
        h["pesos"] = {"metodo": "pares", "juicios": {}, "directos": {}}
        h["valoracion"]["ratings"] = ratings
        return h

    riq["hijos"] = [hijo("esp", "Especias", {"alt0": "n4", "alt1": "n2", "alt2": "n1", "alt3": "n1"}),
                    hijo("oro", "Oro y plata", {"alt0": "n4", "alt1": "n3", "alt2": "n2", "alt3": "n3"})]
    riq["pesos"]["juicios"] = {"esp": {"oro": 2}}
    naval = hijo("nav", "Riesgo naval", {})
    naval["hijos"] = [hijo("tor", "Tormentas", {"alt0": "n1", "alt1": "n2", "alt2": "n3", "alt3": "n4"}),
                      hijo("mot", "Motín", {"alt0": "n1", "alt1": "n1", "alt2": "n3", "alt3": "n3"})]
    naval["pesos"]["juicios"] = {"tor": {"mot": 3}}
    seg["hijos"] = [naval, hijo("pol", "Riesgo político", {"alt0": "n2", "alt1": "n3", "alt2": "n2", "alt3": "n1"})]
    seg["pesos"]["juicios"] = {"nav": {"pol": 1}}
    ruta = destino / "subcriterios.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


def test_relaciones_con_subcriterios(tmp_path):
    """Con varios niveles, cada padre suma lo de sus hijos y las hojas cortas llegan a la última columna."""
    v = abrir_ventana(Analisis(cargar_proyecto(proyecto_con_subcriterios(tmp_path))))
    try:
        v.mostrar("flujo")
        pausa(400)
        r = js(v, """(() => { const b = [...document.querySelectorAll('#fig-flujo path.banda')].map(p => p.__data__);
            const sale = new Map(), entra = new Map();
            for (const x of b) { sale.set(x.de.id, (sale.get(x.de.id) || 0) + x.valor);
                if (x.tipo === 'arbol') entra.set(x.a.id, x.valor); }
            return { cuadra: [...entra].every(([id, v]) => !sale.has(id) || Math.abs(sale.get(id) - v) < 1e-12),
                     objetivo: sale.get('objetivo'),
                     prioridades: Kriteria.datos().alternativas.map(a => a.prioridad),
                     llegadas: Kriteria.datos().alternativas.map(a => b.filter(x => x.tipo === 'aporte' && x.a.a.id === a.id)
                        .reduce((s, x) => s + x.valor, 0)) }; })()""")
        assert r["cuadra"] and r["objetivo"] == pytest.approx(1)
        assert r["llegadas"] == pytest.approx(r["prioridades"])
        # Toda hoja que no está en el tercer nivel (el de «Tormentas» y «Motín») se prolonga hasta él:
        # esp, oro y pol (nivel 2) y por, cos, fe, med y cor (nivel 1).
        prolongadas = js(v, "document.querySelectorAll('#fig-flujo rect.banda').length")
        assert prolongadas == 8
        for figura in ("flujo", "anillos", "ventajas", "paralelas"):
            v.mostrar(figura)
            pausa(300)
            assert js(v, f"Kriteria.figuras.{figura}.svg().querySelectorAll('text').length") > 5
            assert js(v, f"{SOLAPES}('{figura}')") == [], figura
        v.mostrar("anillos")
        pausa(300)
        rotulos = js(v, "[...Kriteria.figuras.anillos.svg().querySelectorAll('text')].map(t => t.textContent)")
        assert any("Especias" in t or "ESP" in t for t in rotulos)
        assert v.pagina.errores == []
    finally:
        cerrar(v)
