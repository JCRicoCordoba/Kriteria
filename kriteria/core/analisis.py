"""Estado del análisis: une modelo, prioridades, síntesis y sensibilidad.

Genera un diccionario serializable en JSON, que es todo lo que ve la interfaz.
"""

from __future__ import annotations

import json

import numpy as np

from .evaluacion import Evaluacion, EvaluacionModelo, sugerencias
from .modelo import RAIZ, Modelo
from .montecarlo import MAXIMO, simular
from .sensibilidad import cruces_recta, curva_recta, peso_critico_recta, repartir_pesos
from .sintesis import MODOS, contribuciones, normalizar_locales, rendimiento, sintetizar
from .smaa import aceptabilidad
from .sobol import influencia
from .valoraciones import notas_criticas_columnas

# Cálculos largos: solo se hacen para la vista abierta o al pedirlos.
APARTE = ("montecarlo", "smaa", "sobol")


class Analisis:
    """Exploración «qué pasaría si» sobre un modelo que puede cambiar.

    - Gradiente: un criterio, de cualquier nivel, varía de 0 a 1 y sus hermanos conservan
      la proporción. Siempre se parte de los pesos del proyecto.
    - Dinámica: varios criterios principales a la vez, cada cambio sobre el anterior.

    Ninguna de las dos modifica el modelo.
    """

    def __init__(self, modelo: Modelo, modo: str | None = None, metodo: str | None = None):
        self.modelo = modelo
        if modo is not None:
            modelo.editar_proyecto("modo", modo)
        if metodo is not None:
            modelo.editar_proyecto("metodo", metodo)
        self.criterio: str | None = None
        self.peso = 0.0
        self._dinamicos: np.ndarray | None = None
        self.variacion = {"pesos": 0.2, "notas": 0.1}  # Monte Carlo y Sobol
        self.respetar_orden = False  # SMAA
        self.vista: str | None = None
        self._version = -1
        self._firma = None
        self._cache: dict = {}
        self._sincronizar()

    # --- Sincronización con el modelo ---
    def _sincronizar(self) -> EvaluacionModelo:
        if self._version != self.modelo.version:
            self._version = self.modelo.version
            self._ev = EvaluacionModelo(self.modelo)
            firma = None
            if self._ev.completa:
                self._locales = self._ev.locales()
                self._pesos = self._ev.pesos_hojas()
                firma = (self._locales.tobytes(), self.modo, tuple(h["id"] for h in self._ev.hojas),
                         tuple(a["id"] for a in self._ev.alternativas),
                         tuple((k, e.vector.tobytes(), e.notas and (e.notas.peor, e.notas.mejor))
                               for k, e in self._ev.nodos.items()))
            if firma != self._firma:  # editar un texto no borra lo explorado ni lo calculado
                self._firma = firma
                self._cache = {}
                self._dinamicos = None
                if firma is not None:
                    if self.criterio not in self.explorables:
                        self.criterio = self.explorables[0]
                    self.peso = self._peso_base(self.criterio)
        return self._ev

    @property
    def completo(self) -> bool:
        return self._sincronizar().completa

    @property
    def modo(self) -> str:
        return self.modelo.datos["modo"]

    @property
    def metodo(self) -> str:
        return self.modelo.datos["metodo"]

    @property
    def locales(self) -> np.ndarray:
        self._sincronizar()
        return self._locales

    @property
    def pesos_base(self) -> np.ndarray:
        """Pesos globales de los criterios que valoran alternativas (las hojas)."""
        self._sincronizar()
        return self._pesos

    @property
    def explorables(self) -> list[str]:
        """Criterios cuyo peso puede variar: los que tienen hermanos."""
        salida = [h["id"] for n in self.modelo.recorrer() if len(n["hijos"]) > 1 for h in n["hijos"]]
        return salida or [h["id"] for h in self.modelo.raiz["hijos"]]

    def _grupo(self, id_: str) -> tuple[str, int, np.ndarray]:
        padre = self.modelo.padre(id_)
        i = [h["id"] for h in padre["hijos"]].index(id_)
        return padre["id"], i, self._ev.nodos[padre["id"]].vector

    def _peso_base(self, id_: str) -> float:
        _, i, vector = self._grupo(id_)
        return float(vector[i])

    def _cambio(self, id_: str, peso: float) -> dict[str, np.ndarray]:
        padre, i, vector = self._grupo(id_)
        return {padre: repartir_pesos(vector, i, peso)}

    def _extremos(self, id_: str) -> tuple[np.ndarray, np.ndarray]:
        return (self._ev.pesos_hojas(self._cambio(id_, 0.0)),
                self._ev.pesos_hojas(self._cambio(id_, 1.0)))

    @property
    def pesos(self) -> np.ndarray:
        self._sincronizar()
        return self._ev.pesos_hojas(self._cambio(self.criterio, self.peso))

    # --- Exploración ---
    def elegir_criterio(self, id_: str) -> None:
        self._sincronizar()
        if id_ not in self.explorables:
            raise KeyError(f"Criterio desconocido: {id_!r}")
        self.criterio = id_
        self.restablecer()

    def fijar_peso(self, peso: float) -> None:
        self._sincronizar()
        self.peso = float(min(1.0, max(0.0, peso)))

    def restablecer(self) -> None:
        self._sincronizar()
        if self.criterio is not None and self._ev.completa:
            self.peso = self._peso_base(self.criterio)

    def fijar_modo(self, modo: str) -> None:
        if modo not in MODOS:
            raise ValueError(f"Modo desconocido: {modo!r}")
        self.modelo.editar_proyecto("modo", modo)

    def fijar_metodo(self, metodo: str) -> None:
        self.modelo.editar_proyecto("metodo", metodo)

    def fijar_dinamico(self, id_: str, peso: float) -> None:
        self._sincronizar()
        base = self._ev.nodos[RAIZ].vector
        i = [h["id"] for h in self.modelo.raiz["hijos"]].index(id_)
        actuales = base if self._dinamicos is None else self._dinamicos
        resto = np.delete(actuales, i).sum()
        # Si los demás están a cero se ha perdido su proporción: se recupera la del proyecto.
        self._dinamicos = repartir_pesos(actuales if resto > 0 else base, i, min(1.0, max(0.0, peso)))

    def restablecer_dinamica(self) -> None:
        self._dinamicos = None

    def fijar_variacion(self, pesos: float, notas: float) -> None:
        self.variacion = {"pesos": min(MAXIMO, max(0.0, float(pesos))),
                          "notas": min(MAXIMO, max(0.0, float(notas)))}

    # --- Resultados ---
    def _recordar(self, clave, calcular):
        if clave not in self._cache:
            self._cache[clave] = calcular()
        return self._cache[clave]

    def _por_criterio(self) -> list[dict]:
        """Curvas y peso crítico de los criterios explorables; no dependen del peso explorado."""
        alternativas = [a["id"] for a in self._ev.alternativas]
        salida = []
        for id_ in self.explorables:
            en_cero, en_uno = self._extremos(id_)
            x, y = curva_recta(self._locales, en_cero, en_uno, self.modo)
            r = peso_critico_recta(self._locales, en_cero, en_uno, self._peso_base(id_), self.modo)
            salida.append({
                "criterio": id_,
                "peso": self._peso_base(id_),
                "pesos": x.tolist(),
                "series": [{"id": a, "valores": y[i].tolist()} for i, a in enumerate(alternativas)],
                "ganadora": alternativas[r.ganadora],
                "critico": r.critico,
                "cambios": [{"peso": w, "alternativa": alternativas[i]} for w, i in r.cambios],
                "empates": [{"peso": w, "alternativa": alternativas[i]} for w, i in r.empates],
                "cruces": [{"a": alternativas[c.a], "b": alternativas[c.b], "peso": c.peso,
                            "prioridad": c.prioridad, "cambiaLider": c.cambia_lider}
                           for c in cruces_recta(self._locales, en_cero, en_uno, self.modo)],
            })
        return salida

    def _por_nota(self) -> dict | None:
        """Notas críticas con los pesos del proyecto, donde las alternativas tengan notas."""
        ev = self._ev
        columnas = [ev.nodos[h["id"]].notas for h in ev.hojas]
        if not any(columnas):
            return None
        ids = [a["id"] for a in ev.alternativas]
        ganadora, criticas = notas_criticas_columnas(self._locales, columnas, self._pesos, self.modo)
        rangos = [None if c is None else [c.peor, c.mejor] for c in columnas]
        distintos = {tuple(r) for r in rangos if r}
        comun = distintos.pop() if len(distintos) == 1 else None
        # Con niveles, la interfaz enseña su nombre en lugar del número.
        nombres = []
        for h in ev.hojas:
            v = h["valoracion"]
            escala = ev.escalas.get(v["escala"]) if v["metodo"] == "rating" else None
            niveles = {n["id"]: n["nombre"] for n in self.modelo.escala(v["escala"])["niveles"]} \
                if escala else {}
            nombres.append({round(x, 9): niveles[n] for n, x in escala.valores.items()} if escala else {})

        def celda(j, c) -> dict | None:
            if c is None:
                return None
            return {
                "actual": c.actual, "exacta": c.exacta, "entera": c.entera,
                "textoActual": nombres[j].get(round(c.actual, 9)),
                "textoEntera": None if c.entera is None else nombres[j].get(round(c.entera, 9)),
                "nuevaGanadora": None if c.nueva_ganadora is None else ids[c.nueva_ganadora],
                "margenExtremo": c.margen_extremo,
            }

        return {
            "escala": list(comun) if comun and comun[0] < comun[1] else None,
            "rangos": rangos,
            "ganadora": ids[ganadora],
            "alternativas": [{"id": a, "criterios": [celda(j, c) for j, c in enumerate(fila)]}
                             for a, fila in zip(ids, criticas)],
        }

    def _montecarlo(self) -> dict:
        r = simular(self._ev, self.modo, **self.variacion)
        return {"simulaciones": r.simulaciones, "alternativas": [
            {"id": a["id"], "gana": float(r.gana[i]), "puestos": r.puestos[i].tolist(),
             "media": float(r.media[i]), "p5": float(r.p5[i]), "p95": float(r.p95[i])}
            for i, a in enumerate(self._ev.alternativas)]}

    def _smaa(self) -> dict:
        r = aceptabilidad(self._ev, self.modo, self.respetar_orden)
        return {"repartos": r.repartos, "domina": r.domina, "alternativas": [
            {"id": a["id"], "gana": float(r.gana[i]), "puestos": r.puestos[i].tolist(),
             "pesos": None if r.pesos[i] is None else r.pesos[i].tolist()}
            for i, a in enumerate(self._ev.alternativas)]}

    def _sobol(self) -> dict:
        r = influencia(self._ev, self.modo, **self.variacion)

        def entrada(e) -> dict:
            return {"tipo": e.tipo, "criterio": e.criterio, "alternativa": e.alternativa,
                    "pct": e.en_pct or e.tipo == "peso"}

        return {
            "simulaciones": r.simulaciones, "ganadora": r.ganadora, "pierde": r.pierde,
            "pesos": r.pesos, "notas": r.notas,
            "indices": [{**entrada(i.entrada), "primero": i.primero, "total": i.total} for i in r.indices],
            "reglas": [{"condiciones": [{**entrada(r.entradas[k]), "mayor": a, "hasta": b}
                                        for k, (a, b) in g.condiciones.items()],
                        "ocurre": g.ocurre, "cambia": g.cambia, "recoge": g.recoge} for g in r.reglas]}

    def intervalos(self, id_: str) -> dict:
        """Mínimo y máximo propios de cada alternativa en una hoja."""
        return self._sincronizar().nodos[id_].intervalos

    def calcular(self, nombre: str) -> dict:
        """Uno de los cálculos de ``APARTE``, recordado mientras no cambie nada que le afecte."""
        self._sincronizar()
        datos = json.dumps([[h["valoracion"][k] for k in ("metodo", "direccion", "transformacion", "rango")]
                            + [self._ev.nodos[h["id"]].intervalos] for h in self._ev.hojas])
        clave = (nombre, datos, self.respetar_orden if nombre == "smaa" else tuple(self.variacion.values()))
        return self._recordar(clave, {"montecarlo": self._montecarlo, "smaa": self._smaa,
                                      "sobol": self._sobol}[nombre])

    def _evaluacion(self) -> dict:
        ev = self._ev
        globales = ev.pesos_globales()

        def datos(e: Evaluacion) -> dict:
            return {
                "ids": e.ids, "metodo": e.metodo, "total": e.total, "hechos": e.hechos,
                "completa": e.completa, "vector": None if e.vector is None else e.vector.tolist(),
                "textos": e.textos, "lambdaMax": e.lambda_max, "ci": e.ci, "cr": e.cr,
                "error": e.error, "valores": e.valores,
                "sugerencias": [
                    {"a": e.ids[s.i], "b": e.ids[s.j], "actual": s.actual, "propuesto": s.propuesto,
                     "cr": s.cr} for s in sugerencias(e)],
            }

        return {
            "nodos": {k: {**datos(e), "global": globales.get(k)} for k, e in ev.nodos.items()},
            "escalas": {k: datos(e) for k, e in ev.escalas.items()},
            "pendientes": ev.pendientes,
        }

    def a_dict(self) -> dict:
        ev = self._sincronizar()
        m = self.modelo
        salida = {
            "modelo": m.datos,
            "evaluacion": self._evaluacion(),
            "completo": ev.completa,
            "proyecto": {"nombre": m.nombre, "objetivo": m.raiz["nombre"]},
            "modo": self.modo,
            "metodo": self.metodo,
            "puedeDeshacer": m.puede_deshacer,
            "puedeRehacer": m.puede_rehacer,
        }
        if ev.completa:
            salida |= self._resultados()
        return salida

    def _resultados(self) -> dict:
        ev = self._ev
        pesos = self.pesos
        globales = ev.pesos_globales(self._cambio(self.criterio, self.peso))
        globales_base = ev.pesos_globales()
        por_criterio = self._recordar("criterios", self._por_criterio)
        activo = next(c for c in por_criterio if c["criterio"] == self.criterio)
        principales = self.modelo.raiz["hijos"]
        rama = {h["id"]: k for k, p in enumerate(principales) for h in self.modelo.hojas(p)}
        de_hoja = [rama[h["id"]] for h in ev.hojas]

        def criterio(n: dict, k: int) -> dict:
            return {"id": n["id"], "nombre": n["nombre"], "codigo": n["codigo"] or n["nombre"],
                    "corto": n["corto"].strip(), "principal": k, "peso": globales[n["id"]], "pesoBase": globales_base[n["id"]],
                    "cr": ev.nodos[n["id"]].cr}

        # Los aportes van por criterio principal; con un solo nivel coinciden con las hojas.
        aportes = contribuciones(self._locales, pesos, self.modo)
        agrupados = np.zeros((len(aportes), len(principales)))
        for j, k in enumerate(de_hoja):
            agrupados[:, k] += aportes[:, j]
        base = {m: sintetizar(self._locales, self._pesos, m) for m in MODOS}
        ideal = rendimiento(self._locales, self._pesos)

        perfil = [self._datos_perfil(h) for h in ev.hojas]
        raiz = ev.nodos[RAIZ]
        dinamicos = raiz.vector if self._dinamicos is None else self._dinamicos
        p_dinamica = sintetizar(self._locales, ev.pesos_hojas({RAIZ: dinamicos}), self.modo)
        return {
            "criterioActivo": self.criterio,
            "peso": self.peso,
            "explorables": [{"id": c["criterio"], "nombre": self.modelo.nodo(c["criterio"])["nombre"],
                             "codigo": self.modelo.nodo(c["criterio"])["codigo"]
                             or self.modelo.nodo(c["criterio"])["nombre"],
                             "corto": self.modelo.nodo(c["criterio"])["corto"].strip(),
                             "nivel": self._nivel(c["criterio"]), "pesoBase": c["peso"]}
                            for c in por_criterio],
            "consistencia": None if raiz.cr is None else {
                "lambdaMax": raiz.lambda_max, "ci": raiz.ci, "cr": raiz.cr,
                "consistente": raiz.cr <= 0.10},
            "criterios": [criterio(n, k) for k, n in enumerate(principales)],
            "hojas": [criterio(h, k) for h, k in zip(ev.hojas, de_hoja)],
            "jerarquia": self._jerarquia(globales_base),
            "alternativas": [
                {"id": a["id"], "nombre": a["nombre"], "codigo": a["codigo"] or a["nombre"],
                 "corto": a["corto"].strip(), "prioridad": float(aportes[i].sum()), "aportes": agrupados[i].tolist(),
                 "aportesHojas": aportes[i].tolist(),
                 "distributivo": float(base["distributivo"][i]), "ideal": float(base["ideal"][i]),
                 "rendimiento": float(ideal[i])}
                for i, a in enumerate(ev.alternativas)],
            "sensibilidad": {k: activo[k] for k in ("pesos", "series", "cruces")},
            "porCriterio": [c for c in por_criterio
                            if c["criterio"] in {p["id"] for p in principales}],
            "criticos": [{k: c[k] for k in ("criterio", "peso", "ganadora", "critico", "cambios", "empates")}
                         for c in por_criterio],
            "dinamica": {
                "movida": self._dinamicos is not None,
                "criterios": [{"id": n["id"], "peso": float(dinamicos[k]), "base": float(raiz.vector[k])}
                              for k, n in enumerate(principales)],
                "alternativas": [{"id": a["id"], "prioridad": float(p_dinamica[i]),
                                  "base": float(base[self.modo][i])}
                                 for i, a in enumerate(ev.alternativas)]},
            "matrices": self._matrices(),
            "perfil": perfil,
            "notas": self._recordar("notas", self._por_nota),
            "variacion": {**self.variacion, "propios": sum(len(ev.nodos[h["id"]].intervalos) for h in ev.hojas)},
            "respetarOrden": self.respetar_orden,
            **{n: self.calcular(n) if n == self.vista else None for n in APARTE},
        }

    def _nivel(self, id_: str) -> int:
        nivel = 0
        while (id_ := self.modelo.padre(id_)["id"]) != RAIZ:
            nivel += 1
        return nivel

    def _jerarquia(self, globales: dict[str, float]) -> dict:
        def bajar(n: dict, local: float) -> dict:
            hijos = n["hijos"]
            vector = self._ev.nodos[n["id"]].vector if hijos else []
            return {"id": n["id"], "nombre": n["nombre"], "codigo": n["codigo"] or n["nombre"],
                    "corto": n["corto"].strip(), "local": local, "global": globales[n["id"]],
                    "hijos": [bajar(h, float(w)) for h, w in zip(hijos, vector)]}
        return bajar(self.modelo.raiz, 1.0)

    def _datos_perfil(self, hoja: dict) -> dict:
        """Valores de las alternativas en una hoja, en su unidad y normalizados."""
        e = self._ev.nodos[hoja["id"]]
        v = hoja["valoracion"]
        local = normalizar_locales(e.vector[:, None], "distributivo")[:, 0].tolist()
        datos = {"metodo": v["metodo"], "locales": local, "valores": local, "rango": None,
                 "textos": None, "unidad": "", "direccion": "max"}
        if v["metodo"] == "directa":
            datos |= {"valores": [v["valores"][i] for i in e.ids], "rango": v["rango"],
                      "unidad": v["unidad"], "direccion": v["direccion"]}
        elif v["metodo"] == "rating":
            niveles = {n["id"]: n["nombre"] for n in self.modelo.escala(v["escala"])["niveles"]} \
                if v["escala"] else {}
            datos |= {"valores": e.vector.tolist(), "rango": [0, 1],
                      "textos": [niveles.get(v["ratings"][i]) for i in e.ids]}
        return datos

    def _matrices(self) -> list[dict]:
        """Todas las matrices por pares, para las figuras de juicios y de consistencia."""
        salida = []

        def anadir(id_: str, tipo: str, nombre: str, e: Evaluacion, elementos: list[dict],
                   corto: str = "") -> None:
            if e.matriz is None or len(e.ids) < 2:
                return
            vector = e.vector / e.vector.sum()
            salida.append({
                "id": id_, "tipo": tipo, "nombre": nombre, "corto": corto.strip(),
                "elementos": [{"id": x["id"], "nombre": x["nombre"],
                               "codigo": x.get("codigo") or x["nombre"],
                               "corto": x.get("corto", "").strip(), "peso": float(w)}
                              for x, w in zip(elementos, vector)],
                "valores": e.matriz.tolist(), "textos": e.textos,
                "lambdaMax": e.lambda_max, "ci": e.ci, "cr": e.cr})

        for n in self.modelo.recorrer():
            e = self._ev.nodos[n["id"]]
            if n["hijos"]:
                anadir(n["id"], "criterios", n["nombre"], e, n["hijos"], n["corto"])
            else:
                anadir(n["id"], "alternativas", n["nombre"], e, self._ev.alternativas, n["corto"])
        for esc in self.modelo.datos["escalas"]:
            anadir(esc["id"], "escala", esc["nombre"], self._ev.escalas[esc["id"]], esc["niveles"])
        return salida
