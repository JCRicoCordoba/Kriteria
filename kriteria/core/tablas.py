"""Importación de alternativas desde Excel o CSV y exportación de resultados a Excel."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

from .analisis import Analisis
from .modelo import RAIZ, ErrorModelo, Modelo, leer_numero

IGNORAR, NOMBRE, CODIGO, DESCRIPCION = "", "nombre", "codigo", "descripcion"
_SINONIMOS = {
    NOMBRE: {"nombre", "alternativa", "alternativas", "name", "alternative", "opcion", "option", "titulo"},
    CODIGO: {"codigo", "cod", "id", "code", "clave", "ref"},
    DESCRIPCION: {"descripcion", "description", "detalle", "notas", "notes", "observaciones"},
}


# --- Importación --------------------------------------------------------------------

def _texto(celda) -> str:
    if celda is None:
        return ""
    if isinstance(celda, float) and celda.is_integer():
        return str(int(celda))
    return str(celda).strip()


def hojas_de(ruta: str | Path) -> list[str]:
    """Nombres de las hojas de un libro; vacío si es un CSV."""
    if Path(ruta).suffix.lower() not in (".xlsx", ".xlsm"):
        return []
    libro = _abrir_libro(ruta)
    try:
        return [h.title for h in libro.worksheets]
    finally:
        libro.close()


def _abrir_libro(ruta):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        return load_workbook(ruta, read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, ValueError) as e:
        raise ErrorModelo("No se pudo leer el libro de Excel: {error}", error=str(e)) from e


def _leer_csv(ruta: str | Path) -> list[list[str]]:
    contenido = Path(ruta).read_bytes()
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:  # lo habitual en un CSV guardado con Excel en Windows
        texto = contenido.decode("cp1252", errors="replace")
    primera = next((linea for linea in texto.splitlines() if linea.strip()), "")
    separador = max(";\t,", key=primera.count)  # si empatan a cero, ';'
    return [[c.strip() for c in fila] for fila in csv.reader(io.StringIO(texto), delimiter=separador)]


def leer_tabla(ruta: str | Path, hoja: str | None = None) -> list[list[str]]:
    """Filas de texto, sin las vacías y todas con el mismo número de columnas."""
    ruta = Path(ruta)
    extension = ruta.suffix.lower()
    if extension in (".csv", ".txt", ".tsv"):
        filas = _leer_csv(ruta)
    elif extension in (".xlsx", ".xlsm"):
        libro = _abrir_libro(ruta)
        try:
            origen = libro[hoja] if hoja else libro.worksheets[0]
            filas = [[_texto(c) for c in fila] for fila in origen.iter_rows(values_only=True)]
        finally:
            libro.close()
    else:
        raise ErrorModelo("Solo se pueden importar archivos .xlsx, .xlsm, .csv, .tsv y .txt")
    filas = [f for f in filas if any(f)]
    if not filas:
        raise ErrorModelo("La tabla está vacía")
    ancho = max(max(i for i, c in enumerate(f) if c) for f in filas) + 1
    return [(f + [""] * ancho)[:ancho] for f in filas]


def _clave(texto: str) -> str:
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().casefold()
    return re.sub(r"[^a-z0-9]+", " ", plano).strip()


def reconocer_columnas(cabecera: list[str], modelo: Modelo) -> list[str]:
    """Destino de cada columna: un campo, ``criterio:<id>`` o nada."""
    criterios = {}
    for h in modelo.hojas():
        for t in (h["codigo"], h["nombre"]):
            if _clave(t):
                criterios[_clave(t)] = f"criterio:{h['id']}"
    destinos, usados = [], set()
    for titulo in cabecera:
        clave = _clave(titulo)
        destino = criterios.get(clave) or next(
            (campo for campo, nombres in _SINONIMOS.items() if clave in nombres), IGNORAR)
        destinos.append(IGNORAR if destino in usados else destino)
        usados.add(destino)
    if NOMBRE not in destinos and destinos:
        libres = [i for i, d in enumerate(destinos) if d == IGNORAR]
        destinos[libres[0] if libres else 0] = NOMBRE
    return destinos


def _numero(texto: str) -> float:
    """Acepta «1.234,5» y «1,234.5»: el último separador es el decimal."""
    t = texto.replace(" ", "").replace(" ", "")
    if "," in t and "." in t:
        miles = "." if t.rfind(",") > t.rfind(".") else ","
        t = t.replace(miles, "")
    return leer_numero(t)


def preparar_alternativas(filas: list[list[str]], destinos: list[str]) -> list[dict]:
    """Convierte las filas en lo que espera ``Modelo.importar_alternativas``."""
    if destinos.count(NOMBRE) != 1:
        raise ErrorModelo("Indica qué columna tiene el nombre de las alternativas")
    repetidos = {d for d in destinos if d and destinos.count(d) > 1}
    if repetidos:
        raise ErrorModelo("Hay dos columnas con el mismo destino")
    salida, vistos = [], set()
    for k, fila in enumerate(filas, 1):
        dato: dict = {"valores": {}}
        for celda, destino in zip(fila, destinos):
            if not destino or not celda:
                continue
            if destino.startswith("criterio:"):
                try:
                    dato["valores"][destino.split(":", 1)[1]] = _numero(celda)
                except ErrorModelo:
                    raise ErrorModelo("Fila {fila}: «{valor}» no es un número",
                                      fila=k, valor=celda) from None
            else:
                dato[destino] = celda
        if not dato.get(NOMBRE):
            raise ErrorModelo("Fila {fila}: falta el nombre", fila=k)
        clave = dato[NOMBRE].casefold()
        if clave in vistos:
            raise ErrorModelo("Fila {fila}: «{nombre}» está repetida", fila=k, nombre=dato[NOMBRE])
        vistos.add(clave)
        salida.append(dato)
    return salida


# --- Exportación --------------------------------------------------------------------

def exportar_excel(analisis: Analisis, ruta: str | Path, t: Callable[..., str]) -> None:
    """Libro con todas las tablas. ``t`` traduce los textos. Los números van como números."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    d = analisis.a_dict()
    if not d["completo"]:
        raise ErrorModelo("Termina las valoraciones pendientes antes de exportar los resultados")
    modelo = analisis.modelo
    libro = Workbook()
    libro.remove(libro.active)
    negrita = Font(bold=True)
    fondo = PatternFill("solid", fgColor="E8ECF2")
    PCT, NUM = "0.00%", "0.0000"

    def hoja(titulo: str, columnas: list[str], filas: list[list], formato: str = PCT,
             formatos: dict[int, str] | None = None, encima: list[list] = ()) -> None:
        # Excel prohíbe estos caracteres y limita el título a 31; además no puede repetirse.
        base = re.sub(r"[\[\]:*?/\\]", " ", titulo).strip("' ")[:31] or "-"
        nombre, k = base, 2
        while nombre.casefold() in (s.casefold() for s in libro.sheetnames):
            nombre = f"{base[:27]} {k}"
            k += 1
        ws = libro.create_sheet(nombre)
        inicio = len(encima) + (2 if encima else 1)

        def poner(i: int, j: int, valor):
            c = ws.cell(i, j, valor)
            if isinstance(valor, str):
                c.data_type = "s"  # un texto que empieza por «=» no es una fórmula
            return c

        for i, fila in enumerate(encima, 1):
            for j, valor in enumerate(fila, 1):
                c = poner(i, j, valor)
                if j == 1:
                    c.font = negrita
                elif isinstance(valor, float):
                    c.number_format = NUM
        for j, texto in enumerate(columnas, 1):
            c = poner(inicio, j, texto)
            c.font, c.fill = negrita, fondo
            c.alignment = Alignment(wrap_text=True, vertical="center",
                                    horizontal="left" if j == 1 else "center")
        for i, fila in enumerate(filas, inicio + 1):
            for j, valor in enumerate(fila, 1):
                c = poner(i, j, valor)
                if isinstance(valor, (int, float)):
                    c.number_format = (formatos or {}).get(j - 1, formato)
        for j in range(1, len(columnas) + 1):
            textos = [columnas[j - 1]] + [f[j - 1] for f in filas if isinstance(f[j - 1], str)]
            ws.column_dimensions[get_column_letter(j)].width = min(
                48, max(11, 2 + max(len(x) for x in textos)))
        ws.freeze_panes = ws.cell(inicio + 1, 2)

    nombre_alt = {a["id"]: a["nombre"] for a in d["alternativas"]}
    nombre_nodo = {n["id"]: n["nombre"] for n in modelo.recorrer()}

    orden = sorted(d["alternativas"], key=lambda a: -a["prioridad"])
    hoja(t("Resultados"),
         [t("Alternativa"), t("Código"), t("Puesto"), t("Distributiva"), t("Ideal"),
          t("Rendimiento ideal"), t("Descripción")],
         [[a["nombre"], a["codigo"], k, a["distributivo"], a["ideal"], a["rendimiento"],
           modelo.alternativa(a["id"])["descripcion"]] for k, a in enumerate(orden, 1)],
         formatos={2: "0"},
         encima=[[t("Proyecto"), d["proyecto"]["nombre"]], [t("Objetivo"), d["proyecto"]["objetivo"]],
                 [t("Síntesis"), t("Ideal") if d["modo"] == "ideal" else t("Distributiva")],
                 [t("Prioridades"), t("Autovector") if d["metodo"] == "autovector"
                  else t("Media geométrica")]])

    def filas_de(nodo: dict, nivel: int) -> list[list]:
        propia = [["    " * nivel + nodo["nombre"], nodo["codigo"], nodo["local"], nodo["global"]]]
        return propia + [f for h in nodo["hijos"] for f in filas_de(h, nivel + 1)]

    hoja(t("Pesos"), [t("Criterio"), t("Código"), t("Peso local"), t("Peso global")],
         [f for h in d["jerarquia"]["hijos"] for f in filas_de(h, 0)])

    hoja(t("Valoraciones"), [t("Criterio"), t("Unidad"), t("Peso global"), *nombre_alt.values()],
         [[h["nombre"], p["unidad"], h["pesoBase"],
           *(x if p["textos"] is None or p["textos"][i] is None else p["textos"][i]
             for i, x in enumerate(p["valores"]))]
          for h, p in zip(d["hojas"], d["perfil"])],
         formato="General", formatos={2: PCT})
    hoja(t("Prioridades locales"), [t("Criterio"), t("Peso global"), *nombre_alt.values()],
         [[h["nombre"], h["pesoBase"], *p["locales"]] for h, p in zip(d["hojas"], d["perfil"])])

    matrices = d["matrices"]
    if matrices:
        hoja(t("Consistencia"), [t("Matriz"), "n", t("λmáx"), t("IC"), t("RC")],
             [[nombre_de_matriz(m, t), len(m["elementos"]), m["lambdaMax"], m["ci"], m["cr"]]
              for m in matrices], formatos={1: "0", 2: NUM, 3: NUM})
        for m in matrices:
            hoja(f"{t('Juicios')} {m['elementos'] and nombre_de_matriz(m, t)}",
                 [nombre_de_matriz(m, t), *(e["codigo"] for e in m["elementos"]), t("Peso")],
                 [[e["nombre"], *(float(Fraction(x)) for x in fila), e["peso"]]
                  for e, fila in zip(m["elementos"], m["textos"])],
                 formato="# ?/?", formatos={len(m["elementos"]) + 1: PCT},
                 encima=[[t("λmáx"), m["lambdaMax"]], [t("IC"), m["ci"]], [t("RC"), m["cr"]]])

    hoja(t("Pesos críticos"),
         [t("Criterio"), t("Peso local"), t("Ganadora"), t("Peso crítico"), t("Pasa a ganar")],
         [[nombre_nodo[c["criterio"]], c["peso"], nombre_alt[c["ganadora"]],
           c["critico"] if c["critico"] is not None else t("sin cambio en 0–100 %"),
           next((nombre_alt[x["alternativa"]] for x in c["cambios"] if x["peso"] == c["critico"]), "—")]
          for c in d["criticos"]])

    mc = analisis.calcular("montecarlo")
    por_id = {a["id"]: a for a in d["alternativas"]}
    hoja("Monte Carlo",
         [t("Alternativa"), t("En el proyecto"), t("Media"), t("Percentil 5"), t("Percentil 95"),
          *(t("Puesto {n}", n=k + 1) for k in range(len(nombre_alt)))],
         [[nombre_alt[m["id"]], por_id[m["id"]][d["modo"]], m["media"], m["p5"], m["p95"], *m["puestos"]]
          for m in sorted(mc["alternativas"], key=lambda m: -m["gana"])],
         encima=[[t("Simulaciones"), mc["simulaciones"]], [t("Variación de los pesos"), d["variacion"]["pesos"]],
                 [t("Variación de las valoraciones"), d["variacion"]["notas"]]])

    def dato(e: dict) -> list[str]:
        return [t("Peso") if e["tipo"] == "peso" else t("Valoración"), nombre_nodo[e["criterio"]],
                nombre_alt.get(e["alternativa"], "")]

    propios = [[nombre_nodo[h["id"]], nombre_alt[a], *("" if x is None else x for x in par)]
               for h in modelo.hojas() for a, par in analisis.intervalos(h["id"]).items()]
    if propios:
        hoja(t("Mínimos y máximos"), [t("Criterio"), t("Alternativa"), t("Mínimo"), t("Máximo")], propios,
             formato="General")
    if len(d["hojas"]) > 1:
        r = analisis.calcular("smaa")
        hoja("SMAA", [t("Alternativa"), t("Gana"), *(t("Puesto {n}", n=k + 1) for k in range(len(nombre_alt))),
                      *(f"{t('Peso típico')}: {c['codigo']}" for c in d["criterios"])],
             [[nombre_alt[a["id"]], a["gana"], *a["puestos"], *(a["pesos"] or ["—"] * len(d["criterios"]))]
              for a in sorted(r["alternativas"], key=lambda a: -a["gana"])],
             encima=[[t("Repartos de pesos"), r["repartos"]],
                     [t("Respetar el orden de los criterios"), t("Sí") if d["respetarOrden"] else t("No")]])
    r = analisis.calcular("sobol")
    hoja("Sobol", [t("Dato"), t("Criterio"), t("Alternativa"), t("Por sí solo"), t("Con sus interacciones")],
         [[*dato(i), i["primero"], i["total"]] for i in r["indices"]],
         encima=[[t("Simulaciones"), r["simulaciones"]], [t("Ganadora"), d["alternativas"][r["ganadora"]]["nombre"]],
                 [t("Deja de ganar"), r["pierde"]]])
    if r["reglas"]:
        # Una fila por condición; las de una misma regla se cumplen a la vez.
        hoja(t("Reglas"), [t("Regla"), t("Dato"), t("Criterio"), t("Alternativa"), t("Más de"), t("Hasta"),
                           t("Deja de ganar"), t("Se da en"), t("Reúne")],
             [[k, *dato(c), "" if c["mayor"] is None else c["mayor"], "" if c["hasta"] is None else c["hasta"],
               g["cambia"], g["ocurre"], g["recoge"]]
              for k, g in enumerate(r["reglas"], 1) for c in g["condiciones"]],
             formato="0.000", formatos={0: "0", 6: PCT, 7: PCT, 8: PCT})

    if d["notas"]:
        filas = []
        for a in d["notas"]["alternativas"]:
            for h, c in zip(d["hojas"], a["criterios"]):
                if c is not None:
                    filas.append([
                        nombre_alt[a["id"]], h["nombre"],
                        c["textoActual"] or c["actual"],
                        (c["textoEntera"] or c["entera"]) if c["entera"] is not None
                        else t("sin cambio"),
                        c["exacta"] if c["exacta"] is not None else "—",
                        nombre_alt.get(c["nuevaGanadora"], "—")])
        hoja(t("Notas críticas"),
             [t("Alternativa"), t("Criterio"), t("Nota actual"), t("Nota crítica"),
              t("Empate exacto"), t("Ganaría")], filas, formato="General", formatos={4: "0.00"})

    textos = [[h["nombre"], nombre_alt[a], x] for h in modelo.hojas()
              for a, x in h["justificaciones"].items() if a in nombre_alt]
    if textos:
        hoja(t("Justificaciones"), [t("Criterio"), t("Alternativa"), t("Justificación")], textos)
    libro.save(ruta)


def nombre_de_matriz(m: dict, t: Callable[..., str]) -> str:
    if m["id"] == RAIZ and m["tipo"] == "criterios":
        return t("Criterios principales")
    return m["nombre"] or t("(sin nombre)")
