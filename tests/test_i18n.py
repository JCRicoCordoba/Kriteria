"""Todo texto visible tiene traducción, con los mismos huecos, y no sobra ninguna."""

import ast
import re
from pathlib import Path

from kriteria.i18n import Traductor, textos
from kriteria.ui.biblioteca import INCORPORADAS
from kriteria.ui.exportacion import FORMATOS, MARGENES

PAQUETE = Path(__file__).resolve().parent.parent / "kriteria"


def claves() -> set[str]:
    encontradas = {f"Figura a {f[0]}…" for f in FORMATOS.values()} | set(MARGENES.values())
    for nombre, niveles in INCORPORADAS:
        encontradas |= {nombre, *(n for n, _ in niveles)}
    for ruta in PAQUETE.rglob("*.py"):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for n in ast.walk(arbol):
            if isinstance(n, ast.Call) and n.args:
                f = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                k = {"t": 0, "mensaje": 0, "ErrorModelo": 0, "accion": 1}.get(f)
                if k is not None and len(n.args) > k and isinstance(n.args[k], ast.Constant):
                    encontradas.add(n.args[k].value)
            elif isinstance(n, ast.Dict):  # errores que se responden sin excepción
                for c, v in zip(n.keys, n.values):
                    if isinstance(c, ast.Constant) and c.value == "clave" and isinstance(v, ast.Constant):
                        encontradas.add(v.value)
            elif isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("TEMAS", "SECCIONES"):
                encontradas |= {e.elts[1].value for e in n.value.elts}
    for ruta in (PAQUETE / "ui" / "web").rglob("*.js"):
        if "vendor" in ruta.parts:
            continue
        js = ruta.read_text(encoding="utf-8")
        encontradas |= set(re.findall(r'(?:K|Kriteria)\.t\(\s*"((?:[^"\\]|\\.)*)"', js))
        encontradas |= set(re.findall(r'(?:titulo|nota): "([^"]+)"', js))
        for lista in re.findall(r"\[((?:\"[^\"]+\",?\s*)+)\]\s*\.map\(\(c\) => (?:K|Kriteria)\.t\(c\)\)", js):
            encontradas |= set(re.findall(r'"([^"]+)"', lista))
        for bloque in re.findall(r"const (?:GRADOS|VISTAS) = [\[{](.*?)[\]}];", js, re.S):
            encontradas |= set(re.findall(r'"([^"]+)"', bloque))
        if ruta.name == "comun.js":
            encontradas |= set(re.findall(r'(?<![\w.])t\("([^"]+)"', js))
    html = (PAQUETE / "ui" / "web" / "index.html").read_text(encoding="utf-8")
    return encontradas | set(re.findall(r'data-t="([^"]+)"', html))


def test_ingles_completo():
    ingles, necesarias = textos("en"), claves()
    assert len(necesarias) > 200
    assert sorted(necesarias - set(ingles)) == []
    assert sorted(set(ingles) - necesarias) == []


def test_mismos_huecos():
    huecos = lambda s: sorted(re.findall(r"\{\w+\}", s))  # noqa: E731
    assert [k for k, v in textos("en").items() if huecos(k) != huecos(v) or not v.strip()] == []


def test_traductor():
    t = Traductor("en")
    assert t("Fila {fila}: falta el nombre", fila="{x}") == "Row {x}: the name is missing"
    t.fijar("xx")
    assert t.idioma == "es" and t("Fila {fila}: falta el nombre", fila=2) == "Fila 2: falta el nombre"
