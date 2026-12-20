"use strict";
// Editor del modelo: árbol a la izquierda y panel del elemento elegido a la derecha.
(() => {
  const K = Kriteria, { h } = K;
  const RAIZ = "objetivo";
  let d = null, seleccion = RAIZ, enfocar = null;
  const abiertos = new Set(); // textos largos desplegados

  const $ = (id) => document.getElementById(id);
  const nombreDe = (e) => e.nombre || K.t("(sin nombre)");

  // --- Órdenes -----------------------------------------------------------------------
  const op = (nombre, args = [], clave = null) => K.editar(nombre, args, clave);
  async function borrar(nombre, args, texto) {
    const r = await op(nombre, args);
    if (r.ok) K.avisar(texto, { accion: { texto: K.t("Deshacer"), hacer: () => K.puente.deshacer() } });
  }

  function recorrer(nodo, f, nivel = 0, padre = null) {
    f(nodo, nivel, padre);
    nodo.hijos.forEach((n) => recorrer(n, f, nivel + 1, nodo));
  }
  function buscar(id) {
    let r = null;
    recorrer(d.modelo.raiz, (nodo, nivel, padre) => { if (nodo.id === id) r = { nodo, nivel, padre }; });
    return r;
  }

  function elegir(id, foco = null) {
    seleccion = id;
    enfocar = foco;
    K.redibujarEditor();
  }
  K.elegirEnEditor = (id) => elegir(id);

  async function nuevoCriterio(padre) {
    const r = await op("anadir_criterio", [padre]);
    if (r.ok) elegir(r.valor, "#campo-nombre");
  }
  async function nuevaAlternativa() {
    const r = await op("anadir_alternativa", []);
    if (r.ok) elegir("alternativas", `#alt-${r.valor}`);
  }

  // --- Campos ------------------------------------------------------------------------
  function campoTexto(etiqueta, valor, orden, args, { largo = false, id = null, ayuda = null, clase = "", titulo = null } = {}) {
    const clave = `${orden}:${args.join(":")}`;
    const props = { id, key: clave, value: valor ?? "", placeholder: ayuda, rows: largo ? 3 : null,
      type: largo ? null : "text", oninput: (e) => op(orden, [...args, e.target.value], clave) };
    return h("label", { class: `campo ${clase}`, key: `c${clave}`, title: titulo }, h("span", null, etiqueta), h(largo ? "textarea" : "input", props));
  }

  function campoNumero(valor, guardar, props = {}) {
    return h("input", {
      type: "text", inputmode: "decimal", class: "corto", value: K.escribirNumero(valor), ...props,
      // Se guarda al salir o con Intro: a medio escribir, un número puede no ser válido.
      oninput: (e) => e.target.classList.toggle("invalido", K.leerNumero(e.target.value) === undefined),
      onchange: (e) => {
        const v = K.leerNumero(e.target.value);
        e.target.classList.remove("invalido");
        if (v !== undefined) { guardar(v); return; }
        K.avisar(K.t("«{valor}» no es un número", { valor: e.target.value }), { tipo: "error" });
        K.dibujarEditor(d, { forzar: true });
      },
      onkeydown: (e) => { if (e.key === "Enter") saltar(e.target, e.shiftKey ? -1 : 1); },
    });
  }
  // Enter baja a la casilla siguiente de la misma tabla, como en una hoja de cálculo.
  function saltar(entrada, paso) {
    const casillas = [...(entrada.closest("table")?.querySelectorAll("input[type=text], select") ?? [])];
    const destino = casillas[casillas.indexOf(entrada) + paso];
    if (destino) { destino.focus(); destino.select?.(); } else entrada.blur();
  }

  const segmentos = (valor, opciones, elegirOpcion, etiqueta) =>
    h("div", { class: "segmentos", role: "group", "aria-label": etiqueta }, ...opciones.map(([v, texto]) =>
      h("button", { type: "button", "aria-pressed": String(v === valor), onclick: () => v !== valor && elegirOpcion(v) }, texto)));

  const lista = (valor, opciones, guardar, props = {}) =>
    h("select", { value: valor ?? "", onchange: (e) => guardar(e.target.value), ...props },
      ...opciones.map(([v, texto]) => h("option", { value: v }, texto)));

  const boton = (texto, hacer, clase = "", titulo = null) =>
    h("button", { type: "button", class: clase, onclick: hacer, title: titulo, "aria-label": titulo }, texto);

  const barra = (v, maximo) => h("span", { class: "barrita" }, h("i", { style: `width:${maximo > 0 ? (100 * v) / maximo : 0}%` }));

  // --- Árbol ---------------------------------------------------------------------------
  function estadoDe(id) {
    const e = d.evaluacion.nodos[id];
    if (!e) return ["falta", "○", K.t("Pendiente")];
    if (e.error) return ["error", "!", K.t(e.error.clave, e.error.params)];
    if (!e.completa) return ["falta", "○", K.t("Pendiente: {n} de {total}", { n: e.hechos, total: e.total })];
    if (e.cr > 0.1) return ["dudosa", "✓", K.t("Evaluado, pero con RC {cr}", { cr: K.fmt.pct2(e.cr) })];
    return ["hecha", "✓", K.t("Evaluado")];
  }

  function fila(id, nivel, contenido, { estado = null, teclas = {} } = {}) {
    return h("div", {
      key: `f${id}`, class: `rama${seleccion === id ? " elegida" : ""}`, role: "treeitem", tabindex: seleccion === id ? 0 : -1,
      "aria-selected": String(seleccion === id), "aria-level": nivel + 1, "data-id": id, style: `--nivel:${nivel}`,
      onclick: () => elegir(id),
      onkeydown: (e) => {
        if (e.target !== e.currentTarget) return;
        const clave = (e.altKey ? "Alt+" : "") + e.key;
        const accion = { ArrowDown: () => mover(id, 1), ArrowUp: () => mover(id, -1), ...teclas }[clave];
        if (accion) { e.preventDefault(); accion(); }
      },
    }, estado && h("span", { class: `estado ${estado[0]}`, title: estado[2] }, estado[1]), contenido);
  }
  function mover(id, paso) {
    const filas = [...document.querySelectorAll("#arbol [data-id]")].map((n) => n.dataset.id);
    const destino = filas[filas.indexOf(id) + paso];
    if (destino) elegir(destino, `#arbol [data-id="${CSS.escape(destino)}"]`);
  }
  const focoEn = (id) => `#arbol [data-id="${CSS.escape(id)}"]`;

  async function eliminarCriterio(id) {
    const { nodo, padre } = buscar(id);
    seleccion = padre.id;
    enfocar = focoEn(padre.id);
    await borrar("eliminar_criterio", [id], K.t("«{nombre}» eliminado", { nombre: nombreDe(nodo) }));
  }
  async function desplazar(id, delta) {
    await op("desplazar_criterio", [id, delta]);
    elegir(id, focoEn(id));
  }

  function arbol() {
    const filas = [];
    recorrer(d.modelo.raiz, (n, nivel, padre) => {
      const ev = d.evaluacion.nodos[n.id];
      const deGrupo = padre && d.evaluacion.nodos[padre.id];
      const local = deGrupo?.vector?.[deGrupo.ids.indexOf(n.id)];
      const teclas = padre ? {
        F2: () => elegir(n.id, "#campo-nombre"), Delete: () => eliminarCriterio(n.id),
        "Alt+ArrowUp": () => desplazar(n.id, -1), "Alt+ArrowDown": () => desplazar(n.id, 1),
      } : { F2: () => elegir(n.id, "#campo-nombre") };
      teclas.Insert = () => nuevoCriterio(n.id);
      teclas.Enter = () => padre && nuevoCriterio(padre.id);
      filas.push(fila(n.id, nivel, [
        h("span", { class: `nombre${n.nombre ? "" : " vacio"}`, title: n.nombre },
          padre ? nombreDe(n) : n.nombre || K.t("Objetivo sin definir")),
        local !== undefined && h("span", { class: "cifra", title: ev?.global === null || ev?.global === undefined ? K.t("Peso local")
          : K.t("Peso local {local} · global {global}", { local: K.fmt.pct2(local), global: K.fmt.pct2(ev.global) }) }, K.fmt.pct(local)),
        h("button", { type: "button", class: "mas", tabindex: -1, title: padre ? K.t("Añadir subcriterio") : K.t("Añadir criterio"),
          "aria-label": padre ? K.t("Añadir subcriterio") : K.t("Añadir criterio"),
          onclick: (e) => { e.stopPropagation(); nuevoCriterio(n.id); } }, "+"),
      ], { estado: estadoDe(n.id), teclas }));
    });
    const { alternativas, escalas } = d.modelo;
    const activas = alternativas.filter((a) => a.activa).length;
    return [
      h("div", { class: "arbol", role: "tree", "aria-label": K.t("Jerarquía") },
        h("h3", { key: "t1" }, K.t("Objetivo y criterios")), ...filas,
        h("h3", { key: "t2" }, K.t("Elementos comunes")),
        fila("alternativas", 0, [h("span", { class: "nombre" }, K.t("Alternativas")),
          h("span", { class: "cifra" }, activas === alternativas.length ? activas : `${activas}/${alternativas.length}`)],
        { estado: activas > 1 ? ["hecha", "✓", K.t("Evaluado")] : ["falta", "○", K.t("Pendiente")], teclas: { Insert: nuevaAlternativa } }),
        fila("escalas", 0, [h("span", { class: "nombre" }, K.t("Escalas de valoración")),
          h("span", { class: "cifra" }, escalas.length)]),
        fila("proyecto", 0, [h("span", { class: "nombre" }, K.t("Datos del proyecto"))])),
      progreso(),
    ];
  }

  function progreso() {
    const faltan = d.evaluacion.pendientes;
    if (!faltan.length) {
      return h("div", { class: "progreso listo" }, h("p", null, K.t("Todo evaluado.")),
        boton(K.t("Ver resultados"), () => K.irA("ranking"), "principal"));
    }
    return h("div", { class: "progreso" }, h("p", null, K.t("Falta por evaluar:")), K.listaPendientes(5));
  }

  K.listaPendientes = (maximo = Infinity) => {
    const faltan = d.evaluacion.pendientes;
    return h("ul", { class: "pendientes" }, ...faltan.slice(0, maximo).map((p) => {
      const nodo = p.nodo === "alternativas" ? null : buscar(p.nodo)?.nodo;
      const donde = nodo ? (nodo.id === RAIZ ? K.t("Criterios") : nombreDe(nodo)) : K.t("Alternativas");
      return h("li", null, h("button", { type: "button", class: "enlace", onclick: () => { K.irA("modelo"); elegir(p.nodo); } }, donde),
        ` ${K.t(p.clave, p.params)}`);
    }), faltan.length > maximo && h("li", { class: "nota" }, K.t("y {n} más", { n: faltan.length - maximo })));
  };

  // --- Panel: criterio u objetivo -------------------------------------------------------
  function panelCriterio({ nodo, padre }) {
    const ev = d.evaluacion.nodos[nodo.id];
    const tarjetas = [h("section", { class: "tarjeta", key: `datos${nodo.id}` },
      padre && h("div", { class: "acciones" }, h("span", { class: "nota migas" }, migas(nodo.id)), h("span", { class: "hueco" }),
        boton("↑", () => desplazar(nodo.id, -1), "plano", K.t("Subir")), boton("↓", () => desplazar(nodo.id, 1), "plano", K.t("Bajar")),
        boton(K.t("Eliminar"), () => eliminarCriterio(nodo.id), "plano peligro")),
      h("div", { class: "fila-campos" },
        campoTexto(padre ? K.t("Nombre del criterio") : K.t("Objetivo de la decisión"), nodo.nombre, "editar_criterio", [nodo.id, "nombre"],
          { id: "campo-nombre", clase: "ancho", ayuda: padre ? K.t("Por ejemplo, Viabilidad social") : K.t("¿Qué hay que decidir?") }),
        padre && campoTexto(K.t("Código"), nodo.codigo, "editar_criterio", [nodo.id, "codigo"], { ayuda: "VS" }),
        padre && campoTexto(K.t("Nombre corto en las figuras"), nodo.corto, "editar_criterio", [nodo.id, "corto"],
          { ayuda: K.t("Opcional"), titulo: K.t("Si lo escribes, las figuras lo usan en lugar del nombre y del código; las tablas siguen con el nombre completo") }),
        padre && h("label", { class: "campo" }, h("span", null, K.t("Depende de")), selectorPadre(nodo, padre))),
      campoTexto(padre ? K.t("Definición") : K.t("Descripción"), nodo.descripcion, "editar_criterio", [nodo.id, "descripcion"], { largo: true }),
      h("div", { class: "acciones" }, boton(padre ? K.t("Añadir subcriterio") : K.t("Añadir criterio"), () => nuevoCriterio(nodo.id)),
        padre && boton(K.t("Añadir otro criterio a este nivel"), () => nuevoCriterio(padre.id))))];
    if (nodo.hijos.length) tarjetas.push(tarjetaPesos(nodo, ev));
    else if (padre) tarjetas.push(tarjetaValoracion(nodo, ev), tarjetaJustificaciones(nodo));
    return tarjetas;
  }

  function migas(id) {
    const ruta = [];
    for (let r = buscar(id).padre; r; r = buscar(r.id).padre) ruta.unshift(r.id === RAIZ ? K.t("Objetivo") : nombreDe(r));
    return ruta.join(" › ");
  }

  function selectorPadre(nodo, padre) {
    const propios = new Set();
    recorrer(nodo, (n) => propios.add(n.id));
    const opciones = [];
    recorrer(d.modelo.raiz, (n, nivel) => {
      if (!propios.has(n.id)) opciones.push([n.id, " ".repeat(nivel) + (nivel ? nombreDe(n) : K.t("Objetivo"))]);
    });
    return lista(padre.id, opciones, (v) => op("mover_criterio", [nodo.id, v]));
  }

  function tarjetaPesos(nodo, ev) {
    const { metodo, directos } = nodo.pesos;
    const titulo = nodo.id === RAIZ ? K.t("Pesos de los criterios") : K.t("Pesos de los subcriterios");
    return h("section", { class: "tarjeta", key: `pesos${nodo.id}` },
      h("div", { class: "titulo" }, h("h2", null, titulo), segmentos(metodo, [["pares", K.t("Por pares")], ["directo", K.t("Directos")]],
        (v) => op("metodo_pesos", [nodo.id, v]), K.t("Método"))),
      nodo.hijos.length === 1 ? h("p", { class: "nota" }, K.t("Con un solo elemento, su peso es el 100 %."))
        : metodo === "pares" ? K.comparador({
          grupo: nodo.id, elementos: nodo.hijos, ev, pregunta: K.t("¿Cuál importa más para «{objetivo}» y cuánto?", { objetivo: nombreDe(nodo) }),
          juzgar: (a, b, v, clave) => op("juzgar_criterios", [nodo.id, a, b, v], clave) })
          : [h("table", { class: "valores" }, h("thead", null, h("tr", null, h("th", null, K.t("Criterio")),
            h("th", null, K.t("Importancia")), h("th", { colspan: 2 }, K.t("Peso")))),
          h("tbody", null, ...nodo.hijos.map((n, i) => h("tr", { key: n.id }, h("td", null, nombreDe(n)),
            h("td", null, campoNumero(directos[n.id], (v) => op("peso_directo", [nodo.id, n.id, v], `pd:${n.id}`), { "aria-label": nombreDe(n) })),
            h("td", { class: "con-barra" }, ev.vector && barra(ev.vector[i], d3.max(ev.vector))),
            h("td", { class: "num" }, ev.vector ? K.fmt.pct2(ev.vector[i]) : "—"))))),
          h("p", { class: `nota${ev.error ? " error" : ""}` }, ev.error ? K.t(ev.error.clave, ev.error.params)
            : K.t("Cualquier número vale: los pesos se reparten en proporción hasta sumar 100 %."))]);
  }

  // --- Panel: valoración de alternativas ---------------------------------------------------
  function tarjetaValoracion(nodo, ev) {
    const v = nodo.valoracion;
    const activas = d.modelo.alternativas.filter((a) => a.activa);
    let cuerpo;
    if (!activas.length) {
      cuerpo = h("p", { class: "nota" }, K.t("Aún no hay alternativas."), " ", boton(K.t("Añadir alternativas"), () => elegir("alternativas"), "enlace"));
    } else if (v.metodo === "pares") {
      cuerpo = K.comparador({ grupo: `v${nodo.id}`, elementos: activas, ev,
        pregunta: K.t("En «{criterio}», ¿qué alternativa es preferible y cuánto?", { criterio: nombreDe(nodo) }),
        juzgar: (a, b, x, clave) => op("juzgar_alternativas", [nodo.id, a, b, x], clave) });
    } else cuerpo = v.metodo === "rating" ? cuerpoRating(nodo, v, ev, activas) : cuerpoDirecta(nodo, v, ev, activas);
    return h("section", { class: "tarjeta", key: `val${nodo.id}` },
      h("div", { class: "titulo" }, h("h2", null, K.t("Valoración de las alternativas")),
        segmentos(v.metodo, [["pares", K.t("Por pares")], ["rating", K.t("Rating")], ["directa", K.t("Valor directo")]],
          (m) => op("metodo_valoracion", [nodo.id, m]), K.t("Método"))), cuerpo);
  }

  function tablaValores(activas, ev, columnas, celdas) {
    const total = ev.vector ? d3.sum(ev.vector) : 0;
    return h("table", { class: "valores" },
      h("thead", null, h("tr", null, h("th", null, K.t("Alternativa")), ...columnas.map((c) => h("th", null, c)),
        h("th", { colspan: 2 }, K.t("Prioridad local")))),
      h("tbody", null, ...activas.map((a, i) => h("tr", { key: a.id }, h("td", null, nombreDe(a)),
        ...celdas(a).map((c) => h("td", null, c)),
        h("td", { class: "con-barra" }, ev.vector && barra(ev.vector[i], d3.max(ev.vector))),
        h("td", { class: "num" }, ev.vector ? K.fmt.pct2(ev.vector[i] / total) : "—")))));
  }
  const avisoDe = (ev) => ev.error && h("p", { class: "nota error" }, K.t(ev.error.clave, ev.error.params));

  function cuerpoDirecta(nodo, v, ev, activas) {
    const ajustar = (campo) => (x) => op("ajustar_valoracion", [nodo.id, campo, x]);
    const rango = (e) => {
      const [a, b] = [...e.target.closest(".rango").querySelectorAll("input")].map((n) => K.leerNumero(n.value));
      if (a === null && b === null) ajustar("rango")(null);
      else if (typeof a === "number" && typeof b === "number") ajustar("rango")([a, b]);
    };
    const extremo = (i, texto) => h("input", { type: "text", inputmode: "decimal", class: "corto", "aria-label": texto, placeholder: texto,
      value: K.escribirNumero(v.rango?.[i]), onchange: rango, onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); } });
    return [h("div", { class: "fila-campos" },
      campoTexto(K.t("Unidad"), v.unidad, "ajustar_valoracion", [nodo.id, "unidad"], { ayuda: "€, m², %" }),
      h("label", { class: "campo" }, h("span", null, K.t("Dirección")), lista(v.direccion,
        [["max", K.t("Más es mejor")], ["min", K.t("Menos es mejor")]], ajustar("direccion"))),
      h("label", { class: "campo" }, h("span", null, K.t("Conversión")), lista(v.transformacion,
        [["proporcional", K.t("Proporcional")], ["lineal", K.t("Lineal entre mínimo y máximo")]], ajustar("transformacion"))),
      h("div", { class: "campo" }, h("span", null, K.t("Rango admitido (opcional)")), h("div", { class: "rango", key: `r${nodo.id}` },
        extremo(0, K.t("mínimo")), "–", extremo(1, K.t("máximo"))))),
    tablaValores(activas, ev, [v.unidad ? `${K.t("Valor")} (${v.unidad})` : K.t("Valor")],
      (a) => [campoNumero(v.valores[a.id], (x) => op("valorar", [nodo.id, a.id, x], `vd:${nodo.id}:${a.id}`), { "aria-label": nombreDe(a) })]),
    avisoDe(ev), intervalos(nodo, "directa", activas, (x) => K.escribirNumero(x)),
    h("p", { class: "nota" }, v.transformacion === "lineal"
      ? K.t("Lineal: el peor extremo del rango vale 0 y el mejor, 1. Sin rango se usan el menor y el mayor valor introducidos.")
      : v.direccion === "min" ? K.t("Proporcional: la mitad de valor puntúa el doble.") : K.t("Proporcional: el doble de valor puntúa el doble."),
    !v.rango && ` ${K.t("Con un rango se puede calcular además la nota crítica.")}`)];
  }

  function cuerpoRating(nodo, v, ev, activas) {
    const escala = d.modelo.escalas.find((e) => e.id === v.escala);
    const opciones = [["", K.t("Sin escala (valores de 0 a 1)")], ...d.modelo.escalas.map((e) => [e.id, nombreDe(e)])];
    return [h("div", { class: "fila-campos" },
      h("label", { class: "campo" }, h("span", null, K.t("Escala")),
        lista(v.escala, opciones, (x) => op("ajustar_valoracion", [nodo.id, "escala", x || null]))),
      h("div", { class: "campo" }, h("span", null, " "), boton(escala ? K.t("Editar escala") : K.t("Crear o añadir escalas"), () => elegir("escalas")))),
    tablaValores(activas, ev, escala ? [K.t("Nivel"), K.t("o valor (0 a 1)")] : [K.t("Valor (0 a 1)")], (a) => {
      const r = v.ratings[a.id];
      const guardar = (x) => op("puntuar", [nodo.id, a.id, x], `r:${nodo.id}:${a.id}`);
      const valores = d.evaluacion.escalas[v.escala]?.valores ?? {};
      const libre = campoNumero(typeof r === "number" ? r : null, guardar, { "aria-label": nombreDe(a) });
      return escala ? [lista(typeof r === "string" ? r : "", [["", "—"], ...escala.niveles.map((n) => [n.id,
        `${nombreDe(n)}${n.id in valores ? ` · ${K.fmt.num2(valores[n.id])}` : ""}`])], (x) => guardar(x || null), { "aria-label": nombreDe(a) }), libre] : [libre];
    }), avisoDe(ev), intervalos(nodo, "rating", activas, (x) => (typeof x === "string"
      ? nombreDe(escala.niveles.find((n) => n.id === x)) : K.escribirNumero(x)), escala)];
  }

  // Mínimo y máximo propios de cada valoración, para Monte Carlo y Sobol.
  function intervalos(nodo, metodo, activas, texto, escala = null) {
    const v = nodo.valoracion, propios = v.intervalos[metodo];
    const valores = metodo === "rating" ? v.ratings : v.valores;
    const casilla = (a, i) => {
      const extremo = ["minimo", "maximo"][i], x = propios[a.id]?.[i] ?? null;
      const guardar = (y) => op("acotar", [nodo.id, a.id, extremo, y], `ac:${nodo.id}:${a.id}:${i}`);
      const rotulo = { "aria-label": `${i ? K.t("Máximo") : K.t("Mínimo")}: ${nombreDe(a)}` };
      if (!escala) return campoNumero(x, guardar, { ...rotulo, placeholder: K.t("auto") });
      const opciones = [["", K.t("auto")], ...escala.niveles.map((n) => [n.id, nombreDe(n)])];
      if (typeof x === "number") opciones.push([String(x), K.escribirNumero(x)]);
      return lista(x ?? "", opciones, (y) => guardar(y || null), rotulo);
    };
    const n = activas.filter((a) => propios[a.id]).length;
    return h("details", { key: `in${nodo.id}`, class: "intervalos" },
      h("summary", null, K.t("Mínimo y máximo de cada valoración (opcional)"), h("span", { class: "nota" }, n ? ` ${n}/${activas.length}` : "")),
      h("p", { class: "nota" }, K.t("Entre qué valores podría moverse cada una. Los usan Monte Carlo y Sobol; en «auto» se aplica el porcentaje general.")),
      h("table", { class: "valores" },
        h("thead", null, h("tr", null, h("th", null, K.t("Alternativa")), h("th", null, K.t("Mínimo")), h("th", null, K.t("Valor")), h("th", null, K.t("Máximo")))),
        h("tbody", null, ...activas.map((a) => h("tr", { key: a.id }, h("td", null, nombreDe(a)), h("td", null, casilla(a, 0)),
          h("td", null, valores[a.id] === undefined ? "—" : texto(valores[a.id])), h("td", null, casilla(a, 1)))))));
  }

  function tarjetaJustificaciones(nodo) {
    const n = Object.keys(nodo.justificaciones).length;
    const { alternativas } = d.modelo;
    if (!alternativas.length) return null;
    return h("section", { class: "tarjeta", key: `just${nodo.id}` },
      h("details", { key: `dj${nodo.id}` },
        h("summary", null, h("h2", null, K.t("Justificación de cada valoración")), h("span", { class: "nota" }, ` ${n}/${alternativas.length}`)),
        h("p", { class: "nota" }, K.t("Estos textos se guardan con el proyecto y servirán para el informe.")),
        ...alternativas.map((a) => campoTexto(nombreDe(a), nodo.justificaciones[a.id] ?? "", "justificar", [nodo.id, a.id], { largo: true }))));
  }

  // --- Panel: alternativas --------------------------------------------------------------------
  function panelAlternativas() {
    const { alternativas } = d.modelo;
    return h("section", { class: "tarjeta", key: "alternativas" },
      h("div", { class: "titulo" }, h("h2", null, K.t("Alternativas")), h("div", { class: "acciones" },
        boton(K.t("Importar de Excel o CSV…"), () => K.puente.importar()), boton(K.t("Añadir alternativa"), nuevaAlternativa, "principal"))),
      !alternativas.length && h("p", { class: "vacio" }, K.t("Escribe las opciones entre las que hay que decidir, o impórtalas de una hoja de cálculo.")),
      ...alternativas.map((a, i) => h("article", { class: `alternativa${a.activa ? "" : " inactiva"}`, key: a.id },
        h("div", { class: "fila-campos" },
          h("label", { class: "campo activa", title: K.t("Las inactivas no entran en los cálculos, pero conservan sus datos") },
            h("span", null, K.t("Activa")), h("input", { type: "checkbox", checked: a.activa,
              onchange: (e) => op("activar_alternativa", [a.id, e.target.checked]) })),
          campoTexto(K.t("Código"), a.codigo, "editar_alternativa", [a.id, "codigo"], { ayuda: K.t("Alt. {n}", { n: i }) }),
          campoTexto(K.t("Nombre"), a.nombre, "editar_alternativa", [a.id, "nombre"], { id: `alt-${a.id}`, clase: "ancho" }),
          campoTexto(K.t("Nombre corto en las figuras"), a.corto, "editar_alternativa", [a.id, "corto"],
            { ayuda: K.t("Opcional"), titulo: K.t("Si lo escribes, las figuras lo usan en lugar del nombre y del código; las tablas siguen con el nombre completo") }),
          h("div", { class: "acciones fin" }, boton("↑", () => op("desplazar_alternativa", [a.id, -1]), "plano", K.t("Subir")),
            boton("↓", () => op("desplazar_alternativa", [a.id, 1]), "plano", K.t("Bajar")),
            boton("✕", () => borrar("eliminar_alternativa", [a.id], K.t("«{nombre}» eliminada", { nombre: nombreDe(a) })), "plano peligro", K.t("Eliminar")))),
        campoTexto(K.t("Descripción breve"), a.descripcion, "editar_alternativa", [a.id, "descripcion"]),
        h("details", { key: `det${a.id}`, open: abiertos.has(a.id) || undefined, ontoggle: (e) => abiertos[e.target.open ? "add" : "delete"](a.id) },
          h("summary", { class: "nota" }, K.t("Descripción completa"), a.detalle ? " ✓" : ""),
          campoTexto(K.t("Texto para el informe"), a.detalle, "editar_alternativa", [a.id, "detalle"], { largo: true })))));
  }

  // --- Panel: escalas ----------------------------------------------------------------------------
  function panelEscalas() {
    const { escalas } = d.modelo;
    const usos = new Map();
    recorrer(d.modelo.raiz, (n) => {
      if (!n.hijos.length && n.valoracion.metodo === "rating" && n.valoracion.escala) {
        usos.set(n.valoracion.escala, [...(usos.get(n.valoracion.escala) ?? []), nombreDe(n)]);
      }
    });
    return [h("section", { class: "tarjeta", key: "escalas" },
      h("div", { class: "titulo" }, h("h2", null, K.t("Escalas de valoración")), boton(K.t("Nueva escala"), async () => {
        const r = await op("anadir_escala", ["", [{ nombre: K.t("Alto"), valor: 1 }, { nombre: K.t("Medio"), valor: 0.5 }, { nombre: K.t("Bajo"), valor: 0.2 }]]);
        if (r.ok) elegir("escalas", `#escala-${r.valor}`);
      }, "principal")),
      h("p", { class: "nota" }, K.t("Una escala da nombre a los niveles («Alto», «Medio»…) y un valor de 0 a 1 a cada uno. Se puede usar en varios criterios.")),
      h("div", { class: "biblioteca" }, h("h3", null, K.t("Biblioteca")), ...d.biblioteca.map((b, i) => h("div", { class: "libro", key: `b${i}` },
        h("span", null, h("strong", null, b.nombre), " ", h("span", { class: "nota" }, b.niveles.join(" · "))),
        boton(K.t("Añadir al proyecto"), async () => {
          const r = await K.llamar("anadirDeBiblioteca", i);
          if (r.ok) elegir("escalas", `#escala-${r.valor}`);
        }),
        !b.incorporada && boton("✕", () => K.llamar("quitarDeBiblioteca", i), "plano peligro", K.t("Quitar de la biblioteca")))))),
    ...escalas.map((e) => {
      const ev = d.evaluacion.escalas[e.id];
      return h("section", { class: "tarjeta", key: `e${e.id}` },
        h("div", { class: "titulo" }, campoTexto(K.t("Nombre de la escala"), e.nombre, "editar_escala", [e.id, "nombre"], { id: `escala-${e.id}`, clase: "ancho" }),
          segmentos(e.metodo, [["directo", K.t("Valores directos")], ["pares", K.t("Por pares")]], (m) => op("editar_escala", [e.id, "metodo", m]), K.t("Método"))),
        h("table", { class: "valores" }, h("thead", null, h("tr", null, h("th", null, K.t("Nivel")), h("th", null, K.t("Valor")), h("th", null, ""), h("th", null, ""))),
          h("tbody", null, ...e.niveles.map((n) => h("tr", { key: n.id },
            h("td", null, h("input", { type: "text", value: n.nombre, "aria-label": K.t("Nivel"), onkeydown: (x) => { if (x.key === "Enter") saltar(x.target, 1); },
              oninput: (x) => op("editar_nivel", [e.id, n.id, "nombre", x.target.value], `nn:${e.id}:${n.id}`) })),
            h("td", null, e.metodo === "directo" ? campoNumero(n.valor, (x) => op("editar_nivel", [e.id, n.id, "valor", x], `nv:${e.id}:${n.id}`), { "aria-label": nombreDe(n) })
              : h("span", { class: "num" }, n.id in ev.valores ? K.es.format(".3f")(ev.valores[n.id]) : "—")),
            h("td", { class: "con-barra" }, n.id in ev.valores && barra(ev.valores[n.id], 1)),
            h("td", { class: "acciones" }, boton("↑", () => op("desplazar_nivel", [e.id, n.id, -1]), "plano", K.t("Subir")),
              boton("↓", () => op("desplazar_nivel", [e.id, n.id, 1]), "plano", K.t("Bajar")),
              boton("✕", () => borrar("eliminar_nivel", [e.id, n.id], K.t("«{nombre}» eliminado", { nombre: nombreDe(n) })), "plano peligro", K.t("Eliminar"))))))),
        e.metodo === "pares" && K.comparador({ grupo: `e${e.id}`, elementos: e.niveles, ev, pregunta: K.t("¿Qué nivel es preferible y cuánto?"),
          juzgar: (a, b, v, clave) => op("juzgar_niveles", [e.id, a, b, v], clave) }),
        h("div", { class: "acciones" }, boton(K.t("Añadir nivel"), () => op("anadir_nivel", [e.id])),
          boton(K.t("Guardar en la biblioteca"), async () => {
            const r = await K.llamar("guardarEnBiblioteca", e.id);
            if (r.ok) K.avisar(K.t("Escala guardada: estará disponible en todos los proyectos"));
          }),
          h("span", { class: "nota" }, usos.has(e.id) ? K.t("Se usa en: {criterios}", { criterios: usos.get(e.id).join(", ") }) : K.t("No se usa en ningún criterio")),
          h("span", { class: "hueco" }), boton(K.t("Eliminar escala"), () => borrar("eliminar_escala", [e.id], K.t("«{nombre}» eliminada", { nombre: nombreDe(e) })), "plano peligro")));
    })];
  }

  function panelProyecto() {
    const { nombre, descripcion } = d.modelo;
    return h("section", { class: "tarjeta", key: "proyecto" }, h("h2", null, K.t("Datos del proyecto")),
      campoTexto(K.t("Nombre del proyecto"), nombre, "editar_proyecto", ["nombre"], { clase: "ancho" }),
      campoTexto(K.t("Notas"), descripcion, "editar_proyecto", ["descripcion"], { largo: true }));
  }

  // --- Dibujo ----------------------------------------------------------------------------------------
  K.dibujarEditor = (datos, { forzar = false } = {}) => {
    d = datos;
    if (!["alternativas", "escalas", "proyecto"].includes(seleccion) && !buscar(seleccion)) seleccion = RAIZ;
    K.montar($("arbol"), arbol(), { forzar });
    const panel = { alternativas: panelAlternativas, escalas: panelEscalas, proyecto: panelProyecto }[seleccion];
    const cambia = $("panel").dataset.de !== seleccion;
    K.montar($("panel"), panel ? panel() : panelCriterio(buscar(seleccion)), { forzar: forzar || cambia });
    if (cambia) { $("panel").dataset.de = seleccion; $("panel").scrollTop = 0; }
    if (enfocar) {
      const destino = document.querySelector(enfocar);
      if (destino) { destino.focus(); destino.select?.(); enfocar = null; }
    }
  };
  K.redibujarEditor = () => { if (d) K.dibujarEditor(d); };
  K.reiniciarEditor = (id = RAIZ) => { seleccion = id; abiertos.clear(); enfocar = null; };
})();
