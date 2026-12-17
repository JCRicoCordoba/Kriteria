"use strict";
// Comparación por pares: deslizador y selector verbal, matriz, prioridades y consistencia.
(() => {
  const K = Kriteria, { h } = K;
  const activos = new Map(); // grupo -> "a|b": el par que se está juzgando

  const GRADOS = [
    null, "Igual", "Entre igual y moderada", "Moderada", "Entre moderada y fuerte", "Fuerte",
    "Entre fuerte y muy fuerte", "Muy fuerte", "Entre muy fuerte y extrema", "Extrema"];

  const numero = (texto) => {
    const [a, b = "1"] = String(texto).split("/");
    return Number(a) / Number(b);
  };
  // El deslizador va de −8 (máximo a la izquierda) a 8 (máximo a la derecha).
  const aPosicion = (v) => (v >= 1 ? 1 - v : 1 / v - 1);
  const aJuicio = (p) => (p === 0 ? "1" : p < 0 ? String(1 - p) : `1/${1 + p}`);
  const mostrar = (texto) => (String(texto).includes("/") ? texto : K.escribirNumero(texto));

  function pares(ids) {
    return ids.flatMap((a, i) => ids.slice(i + 1).map((b) => [a, b]));
  }

  function frase(texto, a, b) {
    const v = numero(texto), grado = Math.round(v >= 1 ? v : 1 / v);
    if (Math.abs(v - 1) < 1e-9) return K.t("Igual preferencia");
    return K.t("Preferencia {grado} por «{nombre}»", {
      grado: K.t(GRADOS[Math.min(9, Math.max(2, grado))]).toLowerCase(), nombre: v > 1 ? a : b });
  }

  // opciones: grupo, elementos [{id, nombre, codigo}], ev (evaluación), juzgar(a, b, valor, clave)
  K.comparador = ({ grupo, elementos, ev, juzgar, pregunta }) => {
    const ids = elementos.map((e) => e.id);
    if (ids.length < 2) return h("p", { class: "nota" }, K.t("Hacen falta al menos dos elementos para comparar."));
    if (ev.error) return h("p", { class: "nota error" }, K.t(ev.error.clave, ev.error.params));
    const indice = new Map(ids.map((id, i) => [id, i]));
    const nombre = new Map(elementos.map((e) => [e.id, e.nombre || K.t("(sin nombre)")]));
    const codigo = new Map(elementos.map((e) => [e.id, e.codigo || e.nombre || "—"]));
    const todos = pares(ids);
    const texto = (a, b) => ev.textos[indice.get(a)][indice.get(b)];
    const sinJuzgar = ([a, b]) => texto(a, b) === null;

    let clave = activos.get(grupo);
    if (!todos.some((p) => p.join("|") === clave)) clave = (todos.find(sinJuzgar) ?? todos[0]).join("|");
    activos.set(grupo, clave);
    const posicion = todos.findIndex((p) => p.join("|") === clave);
    const [a, b] = todos[posicion];
    const actual = texto(a, b);

    const ir = (par) => {
      const directo = indice.get(par[0]) < indice.get(par[1]) ? par : [par[1], par[0]];
      activos.set(grupo, directo.join("|"));
      K.redibujarEditor();
    };
    const siguiente = () => {
      const resto = [...todos.slice(posicion + 1), ...todos.slice(0, posicion)];
      ir(resto.find(sinJuzgar) ?? todos[(posicion + 1) % todos.length]);
    };
    const fijar = (valor, unir = false) => juzgar(a, b, valor, unir ? `par:${grupo}:${clave}` : null);

    const verbal = h("select", {
      "aria-label": K.t("Juicio verbal"), value: actual === null ? "" : aJuicio(Math.round(aPosicion(numero(actual)))),
      onchange: (e) => fijar(e.target.value || null),
    },
    h("option", { value: "" }, K.t("Sin juicio")),
    h("option", { value: "1" }, K.t("Igual preferencia")),
    ...[[a, (n) => String(n)], [b, (n) => `1/${n}`]].map(([id, valor]) =>
      h("optgroup", { label: K.t("Se prefiere «{nombre}»", { nombre: nombre.get(id) }) },
        ...d3.range(2, 10).map((n) => h("option", { value: valor(n) }, `${n} · ${K.t(GRADOS[n])}`)))));

    const panel = h("div", { class: "par" },
      h("div", { class: "par-cabecera" },
        h("span", { class: "nota" }, K.t("Par {n} de {total}", { n: posicion + 1, total: todos.length })),
        h("span", { class: "hueco" }),
        h("button", { type: "button", class: "plano", title: K.t("Par anterior"), "aria-label": K.t("Par anterior"),
          onclick: () => ir(todos[(posicion - 1 + todos.length) % todos.length]) }, "‹"),
        h("button", { type: "button", class: "plano", title: K.t("Par siguiente"), "aria-label": K.t("Par siguiente"),
          onclick: () => ir(todos[(posicion + 1) % todos.length]) }, "›")),
      h("p", { class: "pregunta" }, pregunta),
      h("div", { class: `balanza${actual === null ? " pendiente" : ""}` },
        h("strong", { class: actual !== null && numero(actual) > 1 ? "gana" : "" }, nombre.get(a)),
        h("input", { key: clave, type: "range", min: -8, max: 8, step: 1,
          value: actual === null ? 0 : Math.round(aPosicion(numero(actual))),
          "aria-label": K.t("Juicio entre {a} y {b}", { a: nombre.get(a), b: nombre.get(b) }),
          "aria-valuetext": actual === null ? K.t("Sin juicio") : frase(actual, nombre.get(a), nombre.get(b)),
          oninput: (e) => fijar(aJuicio(+e.target.value), true),
          onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); siguiente(); } } }),
        h("strong", { class: actual !== null && numero(actual) < 1 ? "gana" : "" }, nombre.get(b)),
        h("div", { class: "marcas", "aria-hidden": "true" },
          ...[9, 7, 5, 3, 1, 3, 5, 7, 9].map((n) => h("span", null, n)))),
      h("div", { class: "par-pie" }, verbal,
        h("label", null, K.t("Valor"), h("input", { key: `v${clave}`, class: "corto", type: "text", inputmode: "decimal",
          placeholder: "1–9, 1/3", value: actual === null ? "" : mostrar(actual),
          onchange: (e) => fijar(e.target.value.trim() || null),
          onkeydown: (e) => { if (e.key === "Enter") e.target.blur(); } })),
        h("button", { type: "button", onclick: () => fijar("1") }, K.t("Iguales")),
        actual !== null && h("button", { type: "button", class: "plano", onclick: () => fijar(null) }, K.t("Quitar juicio")),
        h("span", { class: "hueco" }),
        h("button", { type: "button", class: "principal", onclick: siguiente },
          ev.hechos < ev.total ? K.t("Siguiente pendiente") : K.t("Siguiente"))),
      h("p", { class: "frase", role: "status" },
        actual === null ? K.t("Mueve el deslizador hacia el elemento preferido, o elige «Iguales».")
          : frase(actual, nombre.get(a), nombre.get(b))));

    const sugerida = ev.cr > 0.1 ? ev.sugerencias[0] : null;
    const esSugerida = (x, y) => sugerida && [sugerida.a, sugerida.b].includes(x) && [sugerida.a, sugerida.b].includes(y);
    const matriz = h("div", { class: "desborda" }, h("table", { class: "matriz" },
      h("thead", null, h("tr", null, h("th", null, ""),
        ...ids.map((id) => h("th", { title: nombre.get(id) }, codigo.get(id))),
        ev.vector && h("th", { class: "peso" }, K.t("Peso")))),
      h("tbody", null, ...ids.map((x, i) => h("tr", null,
        h("th", { title: nombre.get(x) }, codigo.get(x)),
        ...ids.map((y, j) => {
          if (i === j) return h("td", { class: "diagonal" }, "1");
          const v = texto(x, y);
          const activa = (x === a && y === b) || (x === b && y === a);
          const fondo = v === null ? null : K.figuras.matriz.color(numero(v));
          return h("td", null, h("button", {
            type: "button", class: `celda${activa ? " activa" : ""}${v === null ? " falta" : ""}${esSugerida(x, y) ? " sugerida" : ""}`,
            style: fondo ? `background:${fondo};color:${K.tintaSobre(fondo)}` : null,
            "aria-label": `${nombre.get(x)} / ${nombre.get(y)}: ${v ?? K.t("Sin juicio")}`,
            onclick: () => ir([x, y]) }, v === null ? "·" : mostrar(v)));
        }),
        ev.vector && h("td", { class: "peso" }, h("span", { class: "barrita" },
          h("i", { style: `width:${(100 * ev.vector[i]) / d3.max(ev.vector)}%` })), h("span", { class: "num" }, K.fmt.pct(ev.vector[i]))))))));

    return h("div", { class: "comparador" }, panel, h("div", { class: "lado" }, matriz, consistencia()));

    function consistencia() {
      if (ev.cr === null) {
        return h("p", { class: "nota" }, K.t("Juicios hechos: {n} de {total}. El resultado aparece al completarlos.",
          { n: ev.hechos, total: ev.total }));
      }
      const bien = ev.cr <= 0.1;
      const num = K.es.format(".4f");
      return h("div", { class: "consistencia" },
        h("p", null, h("span", { class: `ficha ${bien ? "bien" : "mal"}` },
          `${K.t("RC")} ${K.fmt.pct2(ev.cr)} ${bien ? "✓" : "✕"}`),
        h("span", { class: "nota" }, ids.length < 3 ? K.t("Con dos elementos siempre hay consistencia.")
          : bien ? K.t("Consistencia aceptable (límite 10 %)")
            : K.t("Los juicios se contradicen demasiado (límite 10 %)"))),
        ids.length > 2 && h("p", { class: "nota" }, `${K.t("λmáx")} ${num(ev.lambdaMax)} · ${K.t("IC")} ${num(ev.ci)}`),
        ev.sugerencias.length > 0 && h("details", { key: `sug${grupo}`, open: !bien || undefined },
          h("summary", null, K.t("Juicios que más mejorarían la consistencia")),
          h("ul", null, ...ev.sugerencias.map((s) => h("li", null,
            h("button", { type: "button", class: "enlace", onclick: () => ir([s.a, s.b]) },
              `${codigo.get(s.a)} – ${codigo.get(s.b)}`),
            h("span", null, K.t("de {actual} a {propuesto}: RC {cr}", {
              actual: mostrar(texto(s.a, s.b)), propuesto: aJuicio(Math.round(aPosicion(s.propuesto))), cr: K.fmt.pct2(s.cr) }),
            (s.actual > 1 && s.propuesto < 1) || (s.actual < 1 && s.propuesto > 1) ? h("span", { class: "nota" }, ` · ${K.t("invierte la preferencia")}`) : null),
            h("button", { type: "button", onclick: () => {
              ir([s.a, s.b]);
              juzgar(s.a, s.b, aJuicio(Math.round(aPosicion(s.propuesto))), null);
            } }, K.t("Aplicar"))))),
          h("p", { class: "nota" }, K.t("Son una ayuda para revisar: cambia un juicio solo si refleja lo que piensas."))));
    }
  };
})();
