"""Importación desde Excel/CSV y exportación a Excel."""

from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from kriteria.core import Analisis, ErrorModelo, Modelo, cargar_proyecto
from kriteria.core.tablas import (exportar_excel, hojas_de, leer_tabla, preparar_alternativas,
                                  reconocer_columnas)

RUTA = Path(__file__).resolve().parent / "datos" / "referencia.json"
PLAN = RUTA.with_name("plan_municipal.json")


def t(clave, **params):
    return clave.format(**params)


def modelo_con_criterios():
    m = Modelo()
    m.anadir_criterio(nombre="Coste", codigo="COS")
    m.anadir_criterio(nombre="Superficie útil")
    return m


@pytest.mark.parametrize("separador,codificacion", [(";", "cp1252"), (",", "utf-8-sig"), ("\t", "utf-8")])
def test_importar_csv(tmp_path, separador, codificacion):
    filas = [["Código", "Alternativa", "cos", "SUPERFICIE UTIL", "Otra"],
             ["A1", "Opción ñ", "1.250.000,5" if separador != "," else "1250000.5", "80", "x"],
             ["", "", "", "", ""],
             ["A2", "Otra", "900", "65", ""]]
    ruta = tmp_path / "t.csv"
    ruta.write_text("\n".join(separador.join(f) for f in filas), encoding=codificacion)
    m = modelo_con_criterios()
    tabla = leer_tabla(ruta)
    destinos = reconocer_columnas(tabla[0], m)
    assert destinos == ["codigo", "nombre", "criterio:c1", "criterio:c2", ""]
    assert m.importar_alternativas(preparar_alternativas(tabla[1:], destinos)) == 2
    assert [a["nombre"] for a in m.alternativas] == ["Opción ñ", "Otra"]
    assert m.nodo("c1")["valoracion"]["valores"] == {"a1": 1250000.5, "a2": 900}
    assert m.nodo("c1")["valoracion"]["metodo"] == "directa"
    assert m.deshacer() and not m.alternativas  # un solo paso


def test_importar_excel_actualiza_y_reemplaza(tmp_path):
    libro = Workbook()
    libro.active.title = "Nada"
    h = libro.create_sheet("Datos")
    for fila in (["Nombre", "Coste"], ["Uno", 10], ["Dos", 12.5]):
        h.append(fila)
    ruta = tmp_path / "t.xlsx"
    libro.save(ruta)
    assert hojas_de(ruta) == ["Nada", "Datos"]
    with pytest.raises(ErrorModelo):
        leer_tabla(ruta)  # la primera hoja está vacía
    tabla = leer_tabla(ruta, "Datos")
    m = modelo_con_criterios()
    m.anadir_alternativa("uno")
    m.anadir_alternativa("Tres")
    datos = preparar_alternativas(tabla[1:], reconocer_columnas(tabla[0], m))
    m.importar_alternativas(datos)
    assert [a["nombre"] for a in m.alternativas] == ["uno", "Tres", "Dos"]
    m.importar_alternativas(datos, reemplazar=True)
    assert [a["nombre"] for a in m.alternativas] == ["Uno", "Dos"]


def test_errores_de_importacion(tmp_path):
    with pytest.raises(ErrorModelo, match="Fila 2.*número"):
        preparar_alternativas([["A", "1"], ["B", "caro"]], ["nombre", "criterio:c1"])
    with pytest.raises(ErrorModelo, match="repetida"):
        preparar_alternativas([["A"], ["a"]], ["nombre"])
    with pytest.raises(ErrorModelo):
        preparar_alternativas([["A"]], [""])
    falso = tmp_path / "f.xlsx"
    falso.write_text("no es un libro")
    with pytest.raises(ErrorModelo):
        leer_tabla(falso)


def test_exportar_referencia(tmp_path):
    m = cargar_proyecto(RUTA)
    m.editar_alternativa("alt2", "descripcion", "=1+1")
    ruta = tmp_path / "r.xlsx"
    exportar_excel(Analisis(m), ruta, t)
    libro = load_workbook(ruta)
    hoja = libro["Resultados"]
    filas = list(hoja.iter_rows(min_row=7, values_only=True))
    assert [round(f[3] * 100, 2) for f in filas] == [45.40, 36.88, 17.71]
    assert hoja["G7"].value == "=1+1" and hoja["G7"].data_type == "s"  # texto, no fórmula
    assert hoja["D7"].number_format == "0.00%"
    cr = [f for f in libro["Consistencia"].iter_rows(min_row=2, values_only=True)][0][4]
    assert cr * 100 == pytest.approx(2.34, abs=.01)
    criticos = [f[3] for f in libro["Pesos críticos"].iter_rows(min_row=2, values_only=True)]
    assert criticos == ["sin cambio en 0–100 %"] * 7


def test_exportar_el_ejemplo_y_uno_incompleto(tmp_path):
    exportar_excel(Analisis(cargar_proyecto(PLAN)), tmp_path / "a.xlsx", t)
    nombres = load_workbook(tmp_path / "a.xlsx").sheetnames
    assert len([n for n in nombres if n.startswith("Juicios")]) == 5
    assert all(len(n) <= 31 for n in nombres)
    with pytest.raises(ErrorModelo):
        exportar_excel(Analisis(Modelo()), tmp_path / "b.xlsx", t)
