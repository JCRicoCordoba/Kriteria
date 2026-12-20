"""Modelo editable de una decisión: jerarquía, alternativas, juicios y escalas.

El documento es un diccionario serializable en JSON (formato 2). Cada juicio se guarda
por la pareja de identificadores que compara, así que sobrevive a reordenar, mover,
añadir o desactivar elementos. Al cambiar de método no se borran los datos del anterior.

Toda modificación pasa por un método marcado con ``@operacion``, que la hace
atómica (si falla, no cambia nada) y la deja en el historial de deshacer.
"""

from __future__ import annotations

import copy
import functools
import json
import math
import os
import time
from collections.abc import Callable, Iterator
from fractions import Fraction
from pathlib import Path

FORMATO = 2
RAIZ = "objetivo"
EJEMPLOS = Path(__file__).resolve().parent.parent / "ejemplos"
EJEMPLO = EJEMPLOS / "ejemplo_01.json"
EJEMPLO_02 = EJEMPLOS / "ejemplo_02.json"

METODOS_PESOS = ("pares", "directo")
METODOS_VALORACION = ("pares", "rating", "directa")
DIRECCIONES = ("max", "min")
TRANSFORMACIONES = ("proporcional", "lineal")
PASOS_HISTORIAL = 200
VENTANA_FUSION = 1.0  # segundos: los cambios seguidos en un mismo campo son un solo paso


class ErrorModelo(ValueError):
    """Error que se enseña a quien usa la aplicación.

    ``clave`` es el texto en español sin sustituir, que la interfaz puede traducir.
    """

    def __init__(self, clave: str, **params):
        super().__init__(clave.format(**params))
        self.clave = clave
        self.params = params


# --- Construcción de las piezas del documento ---------------------------------

def _comparacion() -> dict:
    return {"metodo": "pares", "juicios": {}, "directos": {}}


def _valoracion() -> dict:
    return {"metodo": "pares", "juicios": {}, "escala": None, "ratings": {}, "unidad": "",
            "direccion": "max", "transformacion": "proporcional", "rango": None, "valores": {},
            "intervalos": {"directa": {}, "rating": {}}}


def _nodo(id_: str, nombre: str = "", codigo: str = "") -> dict:
    return {"id": id_, "codigo": codigo, "nombre": nombre, "corto": "", "descripcion": "", "hijos": [],
            "pesos": _comparacion(), "valoracion": _valoracion(), "justificaciones": {}}


def _alternativa(id_: str, nombre: str = "", codigo: str = "") -> dict:
    return {"id": id_, "codigo": codigo, "nombre": nombre, "corto": "", "descripcion": "", "detalle": "",
            "activa": True}


def documento_nuevo(nombre: str = "", objetivo: str = "") -> dict:
    return {"formato": FORMATO, "nombre": nombre, "descripcion": "", "metodo": "autovector",
            "modo": "distributivo", "raiz": _nodo(RAIZ, objetivo), "alternativas": [],
            "escalas": []}


# --- Juicios -------------------------------------------------------------------

def leer_juicio(valor: int | float | str) -> int | float | str:
    """Forma canónica de un juicio: ``3``, ``"1/3"`` o, si no es exacto, un decimal."""
    try:
        texto = valor.strip().replace(",", ".") if isinstance(valor, str) else valor
        f = Fraction(texto)
    except (ValueError, ZeroDivisionError, TypeError, OverflowError):
        raise ErrorModelo("«{valor}» no es un juicio válido", valor=valor) from None
    if f <= 0:
        raise ErrorModelo("Los juicios deben ser positivos")
    corto = f.limit_denominator(99)
    if corto > 0 and abs(float(corto) - float(f)) < 1e-12:
        return corto.numerator if corto.denominator == 1 else f"{corto.numerator}/{corto.denominator}"
    return float(f)


def inverso(juicio: int | float | str) -> int | float | str:
    f = Fraction(juicio)
    return leer_juicio(f"{f.denominator}/{f.numerator}")


def juicio_entre(juicios: dict, a: str, b: str) -> int | float | str | None:
    """Cuánto más importa ``a`` que ``b``; ``None`` si aún no se ha juzgado."""
    directo = juicios.get(a, {}).get(b)
    if directo is not None:
        return directo
    contrario = juicios.get(b, {}).get(a)
    return None if contrario is None else inverso(contrario)


def _poner_juicio(juicios: dict, a: str, b: str, valor) -> None:
    for x, y in ((a, b), (b, a)):
        if x in juicios:
            juicios[x].pop(y, None)
            if not juicios[x]:
                del juicios[x]
    if valor is not None:
        juicios.setdefault(a, {})[b] = valor


def _quitar_de_juicios(juicios: dict, id_: str) -> None:
    juicios.pop(id_, None)
    for a in list(juicios):
        juicios[a].pop(id_, None)
        if not juicios[a]:
            del juicios[a]


def _juicios_de_triangulo(filas: list, ids: list[str], que: str) -> dict:
    n = len(filas) + 1
    if n != len(ids):
        raise ErrorModelo("Los juicios de {que} son de orden {n} y se esperaba {esperado}",
                          que=que, n=n, esperado=len(ids))
    juicios: dict = {}
    for i, fila in enumerate(filas):
        if len(fila) != n - 1 - i:
            raise ErrorModelo("Los juicios de {que} no forman un triángulo superior", que=que)
        for k, valor in enumerate(fila):
            _poner_juicio(juicios, ids[i], ids[i + 1 + k], leer_juicio(valor))
    return juicios


def leer_numero(valor) -> float:
    """Número finito; admite coma decimal en los textos."""
    if isinstance(valor, bool):
        raise ErrorModelo("«{valor}» no es un número", valor=valor)
    try:
        v = float(valor.strip().replace(",", ".") if isinstance(valor, str) else valor)
    except (ValueError, TypeError, AttributeError):
        raise ErrorModelo("«{valor}» no es un número", valor=valor) from None
    if not math.isfinite(v):
        raise ErrorModelo("«{valor}» no es un número", valor=valor)
    return int(v) if v.is_integer() and abs(v) < 1e15 else v


# --- Lectura: migración y validación ------------------------------------------

def _migrar_v1(d: dict) -> dict:
    """Formato 1: criterios en un solo nivel y matrices como triángulo superior."""
    doc = documento_nuevo(d["nombre"], d["objetivo"])
    doc["descripcion"] = d.get("nota", "")
    criterios = [_nodo(c["id"], c["nombre"], c.get("codigo", c["nombre"])) for c in d["criterios"]]
    doc["raiz"]["hijos"] = criterios
    doc["alternativas"] = [
        _alternativa(a["id"], a["nombre"], a.get("codigo", a["nombre"])) for a in d["alternativas"]]
    ids = [a["id"] for a in doc["alternativas"]]
    juicios = d["juicios"]
    doc["raiz"]["pesos"]["juicios"] = _juicios_de_triangulo(
        juicios["criterios"], [c["id"] for c in criterios], "los criterios")
    if ("alternativas" in juicios) == ("valoraciones" in d):
        raise ErrorModelo("Valora las alternativas por pares o directamente, pero no de ambas formas")
    escala = list(d.get("escala", (1, 9)))
    if not 0 <= escala[0] < escala[1]:
        raise ErrorModelo("La escala debe ser [mínimo, máximo], sin valores negativos")
    for c in criterios:
        v = c["valoracion"]
        if "alternativas" in juicios:
            v["juicios"] = _juicios_de_triangulo(juicios["alternativas"][c["id"]], ids, c["nombre"])
            continue
        notas = d["valoraciones"][c["id"]]
        if len(notas) != len(ids):
            raise ErrorModelo("{que} debe tener {n} valoraciones y tiene {hay}",
                              que=c["nombre"], n=len(ids), hay=len(notas))
        if not all(escala[0] <= leer_numero(x) <= escala[1] for x in notas):
            raise ErrorModelo("Las valoraciones deben estar entre {a} y {b}", a=escala[0], b=escala[1])
        v.update(metodo="directa", rango=escala, valores=dict(zip(ids, map(leer_numero, notas))))
    if "cartera" in d:  # ya no se usa, pero no se pierde al guardar
        doc["cartera"] = d["cartera"]
    return doc


def _completar(dato: dict, plantilla: dict, que: str) -> dict:
    """Rellena las claves que falten y comprueba los tipos de las que hay."""
    if not isinstance(dato, dict):
        raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})", que=que)
    for clave, defecto in plantilla.items():
        if clave not in dato:
            dato[clave] = copy.deepcopy(defecto)
        elif defecto is not None and not isinstance(dato[clave], type(defecto)):
            raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})",
                              que=f"{que}.{clave}")
    return dato


def _uno_de(valor, opciones, que: str) -> None:
    if valor not in opciones:
        raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})", que=f"{que}: {valor}")


def _validar_juicios(juicios: dict, ids: set[str], que: str) -> dict:
    limpios: dict = {}
    for a, fila in juicios.items():
        if not isinstance(fila, dict):
            raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})", que=que)
        for b, valor in fila.items():
            if a in ids and b in ids and a != b:
                _poner_juicio(limpios, a, b, leer_juicio(valor))
    return limpios


def _validar_rango(rango) -> list | None:
    if rango is None:
        return None
    if not isinstance(rango, (list, tuple)) or len(rango) != 2:
        raise ErrorModelo("El rango necesita un mínimo y un máximo")
    a, b = (leer_numero(v) for v in rango)
    if a >= b:
        raise ErrorModelo("El mínimo del rango debe ser menor que el máximo")
    return [a, b]


def normalizar(datos: dict) -> dict:
    """Devuelve un documento completo de formato 2 o lanza ``ErrorModelo``."""
    if not isinstance(datos, dict):
        raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})", que="JSON")
    if "formato" not in datos:
        try:
            doc = _migrar_v1(datos)
        except (KeyError, TypeError, AttributeError, IndexError) as e:
            raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})",
                              que=str(e)) from e
    elif datos["formato"] == FORMATO:
        doc = copy.deepcopy(datos)
    else:
        raise ErrorModelo("El proyecto usa el formato {formato}, que esta versión no conoce",
                          formato=datos["formato"])

    _completar(doc, documento_nuevo(), "proyecto")
    _uno_de(doc["metodo"], ("autovector", "media_geometrica"), "metodo")
    _uno_de(doc["modo"], ("distributivo", "ideal"), "modo")
    vistos: set[str] = set()

    def registrar(id_) -> None:
        if not isinstance(id_, str) or not id_ or id_ in vistos:
            raise ErrorModelo("Hay identificadores repetidos o vacíos: {id}", id=id_)
        vistos.add(id_)

    for a in doc["alternativas"]:
        _completar(a, _alternativa(""), "alternativa")
        registrar(a["id"])
    alternativas = set(vistos)
    vistos.clear()
    for e in doc["escalas"]:
        _completar(e, {"id": "", "nombre": "", "metodo": "directo", "niveles": [], "juicios": {}}, "escala")
        _uno_de(e["metodo"], ("directo", "pares"), "escala")
        registrar(e["id"])
        niveles = {}
        for n in e["niveles"]:
            _completar(n, {"id": "", "nombre": "", "valor": None}, "nivel")
            n["valor"] = None if n["valor"] is None else leer_numero(n["valor"])
            niveles[n["id"]] = n
        if len(niveles) != len(e["niveles"]):
            raise ErrorModelo("Hay identificadores repetidos o vacíos: {id}", id=e["nombre"])
        e["juicios"] = _validar_juicios(e["juicios"], set(niveles), "escala")
    escalas = set(vistos)
    vistos.clear()

    def revisar(nodo: dict) -> None:
        _completar(nodo, _nodo(""), "criterio")
        registrar(nodo["id"])
        p = _completar(nodo["pesos"], _comparacion(), "pesos")
        v = _completar(nodo["valoracion"], _valoracion(), "valoracion")
        _uno_de(p["metodo"], METODOS_PESOS, "pesos")
        _uno_de(v["metodo"], METODOS_VALORACION, "valoracion")
        _uno_de(v["direccion"], DIRECCIONES, "direccion")
        _uno_de(v["transformacion"], TRANSFORMACIONES, "transformacion")
        for h in nodo["hijos"]:
            revisar(h)
        hijos = {h["id"] for h in nodo["hijos"]}
        p["juicios"] = _validar_juicios(p["juicios"], hijos, "pesos")
        p["directos"] = {k: leer_numero(x) for k, x in p["directos"].items() if k in hijos}
        v["juicios"] = _validar_juicios(v["juicios"], alternativas, "valoracion")
        v["rango"] = _validar_rango(v["rango"])
        v["valores"] = {k: leer_numero(x) for k, x in v["valores"].items() if k in alternativas}
        v["ratings"] = {k: x if isinstance(x, str) else leer_numero(x)
                        for k, x in v["ratings"].items() if k in alternativas}
        if v["escala"] not in escalas:
            v["escala"] = None
        _completar(v["intervalos"], _valoracion()["intervalos"], "intervalos")
        for metodo, pares in v["intervalos"].items():
            if metodo not in ("directa", "rating") or not all(
                    isinstance(p, list) and len(p) == 2 for p in pares.values()):
                raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})", que="intervalos")
            v["intervalos"][metodo] = {
                k: [x if x is None or (isinstance(x, str) and metodo == "rating") else leer_numero(x)
                    for x in p] for k, p in pares.items() if k in alternativas}

    revisar(doc["raiz"])
    return doc


# --- El modelo ------------------------------------------------------------------

def operacion(f: Callable) -> Callable:
    @functools.wraps(f)
    def envuelta(self: Modelo, *args, clave: str | None = None, **kwargs):
        if self._anidada:  # una operación dentro de otra forma un solo paso
            return f(self, *args, **kwargs)
        antes = self._texto
        self._anidada = True
        try:
            resultado = f(self, *args, **kwargs)
        except Exception:
            self.datos = json.loads(antes)
            raise
        finally:
            self._anidada = False
        self._registrar(antes, clave)
        return resultado

    envuelta.es_operacion = True
    return envuelta


class Modelo:
    def __init__(self, datos: dict | None = None, ruta: Path | None = None,
                 reloj: Callable[[], float] = time.monotonic):
        self.datos = normalizar(datos) if datos is not None else documento_nuevo()
        self.ruta = ruta
        self.version = 0
        self._reloj = reloj
        self._anidada = False
        self._texto = self._serializar()
        self._guardado = self._texto
        self._atras: list[str] = []
        self._adelante: list[str] = []
        self._ultima: tuple[str | None, float] = (None, 0.0)

    # --- Archivo ---
    def _serializar(self) -> str:
        return json.dumps(self.datos, ensure_ascii=False)

    @property
    def modificado(self) -> bool:
        return self._texto != self._guardado

    def guardar(self, ruta: str | Path | None = None) -> None:
        """Escribe en un archivo temporal y lo renombra: un fallo no estropea el anterior."""
        destino = Path(ruta) if ruta is not None else self.ruta
        if destino is None:
            raise ErrorModelo("El proyecto aún no tiene archivo")
        texto = json.dumps(self.datos, ensure_ascii=False, indent=2) + "\n"
        temporal = destino.with_name(destino.name + ".tmp")
        try:
            temporal.write_text(texto, encoding="utf-8", newline="\n")
            os.replace(temporal, destino)
        finally:
            temporal.unlink(missing_ok=True)
        self.ruta = destino
        self._guardado = self._texto

    def marcar_sin_guardar(self) -> None:
        """Para un proyecto recuperado: su archivo no tiene estos cambios."""
        self._guardado = ""

    # --- Historial ---
    def _registrar(self, antes: str, clave: str | None) -> None:
        self._texto = self._serializar()
        if self._texto == antes:
            return
        ahora = self._reloj()
        fusiona = (clave is not None and clave == self._ultima[0]
                   and ahora - self._ultima[1] <= VENTANA_FUSION and self._atras)
        if not fusiona:
            self._atras.append(antes)
            del self._atras[:-PASOS_HISTORIAL]
        self._ultima = (clave, ahora)
        self._adelante.clear()
        self.version += 1

    @property
    def puede_deshacer(self) -> bool:
        return bool(self._atras)

    @property
    def puede_rehacer(self) -> bool:
        return bool(self._adelante)

    def _saltar(self, origen: list[str], destino: list[str]) -> bool:
        if not origen:
            return False
        destino.append(self._texto)
        self._texto = origen.pop()
        self.datos = json.loads(self._texto)
        self._ultima = (None, 0.0)
        self.version += 1
        return True

    def deshacer(self) -> bool:
        return self._saltar(self._atras, self._adelante)

    def rehacer(self) -> bool:
        return self._saltar(self._adelante, self._atras)

    # --- Consultas ---
    @property
    def nombre(self) -> str:
        return self.datos["nombre"]

    @property
    def raiz(self) -> dict:
        return self.datos["raiz"]

    @property
    def alternativas(self) -> list[dict]:
        """Las activas, que son las que entran en los cálculos."""
        return [a for a in self.datos["alternativas"] if a["activa"]]

    def recorrer(self, nodo: dict | None = None) -> Iterator[dict]:
        nodo = nodo or self.raiz
        yield nodo
        for h in nodo["hijos"]:
            yield from self.recorrer(h)

    def hojas(self, nodo: dict | None = None) -> list[dict]:
        return [n for n in self.recorrer(nodo) if not n["hijos"] and n["id"] != RAIZ]

    def nodo(self, id_: str) -> dict:
        for n in self.recorrer():
            if n["id"] == id_:
                return n
        raise ErrorModelo("No existe el criterio «{id}»", id=id_)

    def padre(self, id_: str) -> dict:
        for n in self.recorrer():
            if any(h["id"] == id_ for h in n["hijos"]):
                return n
        raise ErrorModelo("No existe el criterio «{id}»", id=id_)

    def alternativa(self, id_: str) -> dict:
        return self._buscar(self.datos["alternativas"], id_)

    def escala(self, id_: str) -> dict:
        return self._buscar(self.datos["escalas"], id_)

    @staticmethod
    def _buscar(lista: list[dict], id_: str) -> dict:
        for e in lista:
            if e["id"] == id_:
                return e
        raise ErrorModelo("No existe el elemento «{id}»", id=id_)

    @staticmethod
    def _id_libre(prefijo: str, usados) -> str:
        usados = set(usados)
        k = 1
        while f"{prefijo}{k}" in usados:
            k += 1
        return f"{prefijo}{k}"

    @staticmethod
    def _desplazar(lista: list[dict], id_: str, delta: int) -> None:
        i = next(k for k, e in enumerate(lista) if e["id"] == id_)
        j = max(0, min(len(lista) - 1, i + int(delta)))
        lista.insert(j, lista.pop(i))

    @staticmethod
    def _texto_en(destino: dict, campo: str, valor, permitidos: tuple[str, ...]) -> None:
        if campo not in permitidos or not isinstance(valor, str):
            raise ErrorModelo("Campo no editable: {campo}", campo=campo)
        destino[campo] = valor

    @staticmethod
    def _opcion(valor, opciones) -> str:
        if valor not in opciones:
            raise ErrorModelo("Opción desconocida: {valor}", valor=valor)
        return valor

    # --- Operaciones: proyecto y criterios ---
    @operacion
    def editar_proyecto(self, campo: str, valor: str) -> None:
        if campo == "metodo":
            self._opcion(valor, ("autovector", "media_geometrica"))
        elif campo == "modo":
            self._opcion(valor, ("distributivo", "ideal"))
        self._texto_en(self.datos, campo, valor, ("nombre", "descripcion", "metodo", "modo"))

    @operacion
    def anadir_criterio(self, padre: str = RAIZ, nombre: str = "", codigo: str = "") -> str:
        p = self.nodo(padre)
        id_ = self._id_libre("c", (n["id"] for n in self.recorrer()))
        p["hijos"].append(_nodo(id_, nombre, codigo))
        return id_

    @operacion
    def editar_criterio(self, id_: str, campo: str, valor: str) -> None:
        self._texto_en(self.nodo(id_), campo, valor, ("nombre", "codigo", "corto", "descripcion"))

    def _olvidar_hijo(self, padre: dict, id_: str) -> None:
        _quitar_de_juicios(padre["pesos"]["juicios"], id_)
        padre["pesos"]["directos"].pop(id_, None)

    @operacion
    def eliminar_criterio(self, id_: str) -> None:
        padre = self.padre(id_)
        nodo = self.nodo(id_)
        padre["hijos"].remove(nodo)
        self._olvidar_hijo(padre, id_)

    @operacion
    def desplazar_criterio(self, id_: str, delta: int) -> None:
        self._desplazar(self.padre(id_)["hijos"], id_, delta)

    @operacion
    def mover_criterio(self, id_: str, nuevo_padre: str, posicion: int | None = None) -> None:
        """Cambia de rama. Los juicios con sus antiguos hermanos dejan de tener sentido."""
        nodo, antiguo, nuevo = self.nodo(id_), self.padre(id_), self.nodo(nuevo_padre)
        if any(n["id"] == nuevo_padre for n in self.recorrer(nodo)):
            raise ErrorModelo("Un criterio no puede depender de sí mismo ni de sus subcriterios")
        antiguo["hijos"].remove(nodo)
        if antiguo is not nuevo:
            self._olvidar_hijo(antiguo, id_)
        nuevo["hijos"].insert(len(nuevo["hijos"]) if posicion is None else int(posicion), nodo)

    @operacion
    def metodo_pesos(self, id_: str, metodo: str) -> None:
        self.nodo(id_)["pesos"]["metodo"] = self._opcion(metodo, METODOS_PESOS)

    @operacion
    def juzgar_criterios(self, id_: str, a: str, b: str, valor) -> None:
        nodo = self.nodo(id_)
        self._juzgar(nodo["pesos"]["juicios"], [h["id"] for h in nodo["hijos"]], a, b, valor)

    def _juzgar(self, juicios: dict, ids: list[str], a: str, b: str, valor) -> None:
        if a not in ids or b not in ids or a == b:
            raise ErrorModelo("No se pueden comparar «{a}» y «{b}»", a=a, b=b)
        if valor is not None:
            valor = leer_juicio(valor)
            if not 1 / 9 - 1e-9 <= float(Fraction(valor)) <= 9 + 1e-9:
                raise ErrorModelo("El juicio debe estar entre 1/9 y 9")
        _poner_juicio(juicios, a, b, valor)

    @operacion
    def peso_directo(self, id_: str, hijo: str, valor) -> None:
        nodo = self.nodo(id_)
        self._buscar(nodo["hijos"], hijo)
        self._poner_numero(nodo["pesos"]["directos"], hijo, valor, minimo=0)

    @staticmethod
    def _poner_numero(destino: dict, clave: str, valor, minimo: float | None = None,
                      maximo: float | None = None) -> None:
        if valor is None or valor == "":
            destino.pop(clave, None)
            return
        v = leer_numero(valor)
        if minimo is not None and v < minimo:
            raise ErrorModelo("El valor no puede ser menor que {minimo}", minimo=minimo)
        if maximo is not None and v > maximo:
            raise ErrorModelo("El valor no puede ser mayor que {maximo}", maximo=maximo)
        destino[clave] = v

    # --- Operaciones: alternativas ---
    @operacion
    def anadir_alternativa(self, nombre: str = "", codigo: str = "", descripcion: str = "") -> str:
        id_ = self._id_libre("a", (a["id"] for a in self.datos["alternativas"]))
        nueva = _alternativa(id_, nombre, codigo)
        nueva["descripcion"] = descripcion
        self.datos["alternativas"].append(nueva)
        return id_

    @operacion
    def editar_alternativa(self, id_: str, campo: str, valor: str) -> None:
        self._texto_en(self.alternativa(id_), campo, valor,
                       ("nombre", "codigo", "corto", "descripcion", "detalle"))

    @operacion
    def activar_alternativa(self, id_: str, activa: bool) -> None:
        self.alternativa(id_)["activa"] = bool(activa)

    @operacion
    def desplazar_alternativa(self, id_: str, delta: int) -> None:
        self.alternativa(id_)
        self._desplazar(self.datos["alternativas"], id_, delta)

    @operacion
    def eliminar_alternativa(self, id_: str) -> None:
        self.datos["alternativas"].remove(self.alternativa(id_))
        for n in self.recorrer():
            v = n["valoracion"]
            _quitar_de_juicios(v["juicios"], id_)
            for d in (v["ratings"], v["valores"], n["justificaciones"], *v["intervalos"].values()):
                d.pop(id_, None)

    # --- Operaciones: valoración de las alternativas en un criterio ---
    @operacion
    def metodo_valoracion(self, id_: str, metodo: str) -> None:
        self.nodo(id_)["valoracion"]["metodo"] = self._opcion(metodo, METODOS_VALORACION)

    @operacion
    def juzgar_alternativas(self, id_: str, a: str, b: str, valor) -> None:
        ids = [x["id"] for x in self.datos["alternativas"]]
        self._juzgar(self.nodo(id_)["valoracion"]["juicios"], ids, a, b, valor)

    @operacion
    def ajustar_valoracion(self, id_: str, campo: str, valor) -> None:
        v = self.nodo(id_)["valoracion"]
        if campo == "unidad" and isinstance(valor, str):
            v["unidad"] = valor
        elif campo == "direccion":
            v["direccion"] = self._opcion(valor, DIRECCIONES)
        elif campo == "transformacion":
            v["transformacion"] = self._opcion(valor, TRANSFORMACIONES)
        elif campo == "rango":
            v["rango"] = _validar_rango(valor)
        elif campo == "escala":
            if valor is not None:
                self.escala(valor)
            if valor != v["escala"]:  # los niveles de otra escala no significan nada aquí
                v["ratings"] = {k: x for k, x in v["ratings"].items() if not isinstance(x, str)}
                self._olvidar_niveles(v)
            v["escala"] = valor
        else:
            raise ErrorModelo("Campo no editable: {campo}", campo=campo)

    @operacion
    def valorar(self, id_: str, alternativa: str, valor) -> None:
        self.alternativa(alternativa)
        v = self.nodo(id_)["valoracion"]
        minimo, maximo = v["rango"] or (None, None)
        self._poner_numero(v["valores"], alternativa, valor, minimo, maximo)

    @operacion
    def puntuar(self, id_: str, alternativa: str, valor) -> None:
        """Rating: el id de un nivel de la escala o un número de 0 a 1."""
        self.alternativa(alternativa)
        v = self.nodo(id_)["valoracion"]
        if isinstance(valor, str) and valor:
            if v["escala"] is None:
                raise ErrorModelo("Elige antes una escala")
            self._buscar(self.escala(v["escala"])["niveles"], valor)
            v["ratings"][alternativa] = valor
        else:
            self._poner_numero(v["ratings"], alternativa, valor, 0, 1)

    @operacion
    def acotar(self, id_: str, alternativa: str, extremo: str, valor) -> None:
        """Mínimo o máximo de una valoración, para Monte Carlo y Sobol. ``None`` lo quita."""
        self.alternativa(alternativa)
        v = self.nodo(id_)["valoracion"]
        if v["metodo"] not in v["intervalos"]:
            raise ErrorModelo("Las valoraciones por pares no admiten mínimo y máximo")
        i = ("minimo", "maximo").index(self._opcion(extremo, ("minimo", "maximo")))
        pares = v["intervalos"][v["metodo"]]
        par = list(pares.get(alternativa, (None, None)))
        if v["metodo"] == "rating" and isinstance(valor, str) and valor:
            if v["escala"] is None:
                raise ErrorModelo("Elige antes una escala")
            self._buscar(self.escala(v["escala"])["niveles"], valor)
            par[i] = valor
        else:
            suelto: dict = {}
            limites = (0, 1) if v["metodo"] == "rating" else (v["rango"] or (None, None))
            self._poner_numero(suelto, "x", valor, *limites)
            par[i] = suelto.get("x")
            if (par[i] is not None and par[i] <= 0 and v["metodo"] == "directa"
                    and v["direccion"] == "min" and v["transformacion"] == "proporcional"):
                raise ErrorModelo("Con «menos es mejor», la conversión proporcional exige valores mayores "
                                  "que cero: usa la lineal")
        if all(isinstance(x, (int, float)) for x in par) and par[0] > par[1]:
            raise ErrorModelo("El mínimo no puede ser mayor que el máximo")
        if par == [None, None]:
            pares.pop(alternativa, None)
        else:
            pares[alternativa] = par

    @staticmethod
    def _olvidar_niveles(v: dict, nivel: str | None = None) -> None:
        """Quita de los intervalos un nivel, o todos, cuando deja de existir."""
        for k, par in list(v["intervalos"]["rating"].items()):
            nuevo = [None if isinstance(x, str) and nivel in (None, x) else x for x in par]
            if nuevo == [None, None]:
                del v["intervalos"]["rating"][k]
            else:
                v["intervalos"]["rating"][k] = nuevo

    @operacion
    def justificar(self, id_: str, alternativa: str, texto: str) -> None:
        self.alternativa(alternativa)
        notas = self.nodo(id_)["justificaciones"]
        if texto:
            notas[alternativa] = str(texto)
        else:
            notas.pop(alternativa, None)

    # --- Operaciones: escalas de rating ---
    @operacion
    def anadir_escala(self, nombre: str = "", niveles: list | None = None,
                      metodo: str = "directo", juicios: dict | None = None) -> str:
        id_ = self._id_libre("e", (e["id"] for e in self.datos["escalas"]))
        propios = [{"id": n.get("id") or f"n{k}", "nombre": str(n["nombre"]),
                    "valor": None if n.get("valor") is None else leer_numero(n["valor"])}
                   for k, n in enumerate(niveles or [], 1)]
        self.datos["escalas"].append({
            "id": id_, "nombre": nombre, "metodo": self._opcion(metodo, ("directo", "pares")),
            "niveles": propios,
            "juicios": _validar_juicios(juicios or {}, {n["id"] for n in propios}, "escala")})
        return id_

    @operacion
    def editar_escala(self, id_: str, campo: str, valor: str) -> None:
        if campo == "metodo":
            self._opcion(valor, ("directo", "pares"))
        self._texto_en(self.escala(id_), campo, valor, ("nombre", "metodo"))

    @operacion
    def eliminar_escala(self, id_: str) -> None:
        self.datos["escalas"].remove(self.escala(id_))
        for n in self.recorrer():
            v = n["valoracion"]
            if v["escala"] == id_:
                v["escala"] = None
                v["ratings"] = {k: x for k, x in v["ratings"].items() if not isinstance(x, str)}
                self._olvidar_niveles(v)

    @operacion
    def anadir_nivel(self, escala: str, nombre: str = "", valor=None) -> str:
        e = self.escala(escala)
        id_ = self._id_libre("n", (n["id"] for n in e["niveles"]))
        e["niveles"].append({"id": id_, "nombre": nombre, "valor": None})
        if valor is not None:
            self.editar_nivel(escala, id_, "valor", valor)
        return id_

    @operacion
    def editar_nivel(self, escala: str, nivel: str, campo: str, valor) -> None:
        n = self._buscar(self.escala(escala)["niveles"], nivel)
        if campo == "valor":
            self._poner_numero(n, "valor", valor, 0, 1)
            n.setdefault("valor", None)
        else:
            self._texto_en(n, campo, valor, ("nombre",))

    @operacion
    def desplazar_nivel(self, escala: str, nivel: str, delta: int) -> None:
        niveles = self.escala(escala)["niveles"]
        self._buscar(niveles, nivel)
        self._desplazar(niveles, nivel, delta)

    @operacion
    def eliminar_nivel(self, escala: str, nivel: str) -> None:
        e = self.escala(escala)
        e["niveles"].remove(self._buscar(e["niveles"], nivel))
        _quitar_de_juicios(e["juicios"], nivel)
        for n in self.recorrer():
            v = n["valoracion"]
            if v["escala"] == escala:
                v["ratings"] = {k: x for k, x in v["ratings"].items() if x != nivel}
                self._olvidar_niveles(v, nivel)

    @operacion
    def juzgar_niveles(self, escala: str, a: str, b: str, valor) -> None:
        e = self.escala(escala)
        self._juzgar(e["juicios"], [n["id"] for n in e["niveles"]], a, b, valor)

    # --- Operación: importación ---
    @operacion
    def importar_alternativas(self, filas: list[dict], reemplazar: bool = False) -> int:
        """Cada fila: ``nombre`` y, si los hay, ``codigo``, ``descripcion`` y ``valores``.

        ``valores`` va de id de criterio a número. Los criterios que los reciben pasan a
        valoración directa. Una alternativa con el nombre de otra ya existente la actualiza.
        """
        if not filas:
            raise ErrorModelo("No hay ninguna alternativa que importar")
        if reemplazar:
            for a in list(self.datos["alternativas"]):
                self.eliminar_alternativa(a["id"])
        por_nombre = {a["nombre"].strip().casefold(): a["id"] for a in self.datos["alternativas"]}
        hojas = {h["id"] for h in self.hojas()}
        for fila in filas:
            nombre = str(fila["nombre"]).strip()
            id_ = por_nombre.get(nombre.casefold())
            if id_ is None:
                id_ = self.anadir_alternativa(nombre)
                por_nombre[nombre.casefold()] = id_
            for campo in ("codigo", "descripcion"):
                if fila.get(campo):
                    self.editar_alternativa(id_, campo, str(fila[campo]))
            for criterio, valor in fila.get("valores", {}).items():
                if criterio not in hojas:
                    raise ErrorModelo("No existe el criterio «{id}»", id=criterio)
                self.metodo_valoracion(criterio, "directa")
                self.valorar(criterio, id_, valor)
        return len(filas)


def cargar_proyecto(ruta: str | Path = EJEMPLO) -> Modelo:
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErrorModelo("El archivo no es un proyecto de Kriteria válido ({que})", que=str(e)) from e
    return Modelo(datos, Path(ruta))
