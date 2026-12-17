#!/bin/sh
# Añade Kriteria al menú de aplicaciones del usuario (sin sudo). Para quitarlo, borra el archivo que indica.
# Uso: sh tools/acceso_linux.sh
set -e
raiz=$(cd "$(dirname "$0")/.." && pwd)
programa="$raiz/dist-linux/Kriteria/Kriteria"
[ -x "$programa" ] || { echo "Falta $programa: créalo antes con PyInstaller (ver README)" >&2; exit 1; }
destino="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$destino"
cat > "$destino/kriteria.desktop" <<FIN
[Desktop Entry]
Type=Application
Name=Kriteria
Comment=Decisión multicriterio (AHP)
Exec="$programa" %f
Icon=$raiz/kriteria/ui/icono.png
Terminal=false
Categories=Office;
StartupWMClass=Kriteria
FIN
echo "Acceso creado en $destino/kriteria.desktop"
