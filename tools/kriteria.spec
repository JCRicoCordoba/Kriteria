# Programa para quien no tiene Python: carpeta dist/Kriteria con Kriteria.exe.
# Uso: python -m PyInstaller --noconfirm tools/kriteria.spec
from pathlib import Path

RAIZ = Path(SPECPATH).parent
PAQUETE = RAIZ / "kriteria"
datos = [(str(f), str(f.parent.relative_to(RAIZ))) for f in PAQUETE.rglob("*")
         if f.suffix in {".json", ".html", ".css", ".js", ".png", ".txt", ".md"} or f.name.startswith("LICENSE")]
datos.append((str(RAIZ / "LICENSE"), "."))  # licencia de Kriteria, junto al programa

a = Analysis([str(PAQUETE / "__main__.py")], pathex=[str(RAIZ)], datas=datos,
             excludes=["tkinter", "pytest", "pypdf"])


def sobra(destino: str) -> bool:
    """Partes de Qt que Kriteria no usa: QML, 3D, herramientas de desarrollo y otros idiomas."""
    ruta = destino.replace("\\", "/")
    nombre = ruta.rsplit("/", 1)[-1]
    if "PySide6/" not in ruta:
        return False
    if "/qml/" in ruta or ".debug." in nombre or "devtools" in nombre:
        return True
    if "/translations/" in ruta:
        return not nombre.removesuffix(".qm").removesuffix(".pak").endswith(("es", "en", "en-US", "en-GB", "es-419"))
    return nombre.removeprefix("lib").startswith((
        "Qt6Quick3D", "Qt6QuickControls2", "Qt6QuickDialogs2", "Qt6Labs", "Qt6Graphs", "Qt6Charts",
        "Qt6DataVisualization"))


a.binaries = [x for x in a.binaries if not sobra(x[0])]
a.datas = [x for x in a.datas if not sobra(x[0])]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="Kriteria", console=False,
          icon=str(PAQUETE / "ui" / "icono.ico"))
COLLECT(exe, a.binaries, a.datas, name="Kriteria")
