"""Idiomas. La clave de cada texto es el propio texto en español."""

from __future__ import annotations

import json
from pathlib import Path

IDIOMAS = {"es": "Español", "en": "English"}
_CARPETA = Path(__file__).resolve().parent


def textos(idioma: str) -> dict[str, str]:
    if idioma == "es":
        return {}
    return json.loads((_CARPETA / f"{idioma}.json").read_text(encoding="utf-8"))


class Traductor:
    def __init__(self, idioma: str = "es"):
        self.fijar(idioma)

    def fijar(self, idioma: str) -> None:
        if idioma not in IDIOMAS:
            idioma = "es"
        self.idioma = idioma
        self.textos = textos(idioma)

    def __call__(self, clave: str, **params) -> str:
        texto = self.textos.get(clave, clave)
        for k, v in params.items():  # sin str.format: los datos pueden llevar llaves
            texto = texto.replace("{" + k + "}", str(v))
        return texto
