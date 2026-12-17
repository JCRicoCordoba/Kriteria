"use strict";
// Componentes mínimos: h() describe el DOM y montar() aplica solo las diferencias.
// Los nodos se conservan, así que no se pierden el foco, el cursor ni un arrastre a medias.
(() => {
  const K = Kriteria;

  // h("div", {class: "x", onclick: f, key: 1}, hijos...). null, false y undefined se ignoran.
  K.h = (etiqueta, props, ...hijos) => ({
    etiqueta, props: props ?? {},
    hijos: hijos.flat(Infinity).filter((v) => v !== null && v !== undefined && v !== false)
      .map((v) => (typeof v === "object" ? v : { texto: String(v) })),
  });

  const PROPIEDADES = new Set(["checked", "disabled", "open", "indeterminate"]);

  function poner(nodo, props, previas, forzar) {
    for (const k of Object.keys(previas)) {
      if (k in props) continue;
      if (k.startsWith("on")) nodo[k] = null;
      else if (PROPIEDADES.has(k)) nodo[k] = false;
      else nodo.removeAttribute(k);
    }
    for (const [k, v] of Object.entries(props)) {
      if (k === "key" || k === "value") continue;
      if (k.startsWith("on")) nodo[k] = v;
      else if (PROPIEDADES.has(k)) { if (nodo[k] !== Boolean(v)) nodo[k] = Boolean(v); }
      else if (v === null || v === undefined || v === false) nodo.removeAttribute(k);
      else if (nodo.getAttribute(k) !== String(v)) nodo.setAttribute(k, v === true ? "" : v);
    }
  }

  function valor(nodo, props, forzar) {
    if (!("value" in props)) return;
    const v = String(props.value ?? "");
    // Lo que se está escribiendo manda, salvo al deshacer o al rechazar un valor.
    if (nodo.value !== v && (forzar || nodo !== document.activeElement)) nodo.value = v;
  }

  function aplicar(padre, hijos, forzar) {
    const porClave = new Map(), sueltos = [];
    for (const n of padre.childNodes) {
      if (n._key !== undefined) porClave.set(n._key, n);
      else sueltos.push(n);
    }
    let sitio = padre.firstChild;
    const usados = new Set();
    for (const v of hijos) {
      let nodo;
      if (v.texto !== undefined) {
        nodo = sueltos.find((n) => n.nodeType === 3 && !usados.has(n)) ?? document.createTextNode("");
        if (nodo.data !== v.texto) nodo.data = v.texto;
      } else {
        const tipo = v.etiqueta.toUpperCase();
        const clave = v.props.key;
        nodo = clave !== undefined ? porClave.get(clave)
          : sueltos.find((n) => n.nodeName === tipo && !usados.has(n));
        if (!nodo || nodo.nodeName !== tipo || usados.has(nodo)) {
          nodo = document.createElement(v.etiqueta);
          nodo._props = {};
          if (clave !== undefined) nodo._key = clave;
        }
        poner(nodo, v.props, nodo._props);
        nodo._props = v.props;
        aplicar(nodo, v.hijos, forzar);
        valor(nodo, v.props, forzar);
      }
      usados.add(nodo);
      if (nodo === sitio) sitio = sitio.nextSibling;
      else padre.insertBefore(nodo, sitio);
    }
    for (const n of [...padre.childNodes]) if (!usados.has(n)) n.remove();
  }

  K.montar = (contenedor, hijos, { forzar = false } = {}) =>
    aplicar(contenedor, K.h("x", null, hijos).hijos, forzar);

  // --- Avisos breves ---------------------------------------------------------------
  let temporizador;
  K.avisar = (texto, { tipo = "", accion = null } = {}) => {
    const caja = document.getElementById("aviso");
    clearTimeout(temporizador);
    caja.className = tipo;
    K.montar(caja, [K.h("span", null, texto),
      accion && K.h("button", { type: "button", onclick: () => { caja.hidden = true; accion.hacer(); } }, accion.texto)]);
    caja.hidden = false;
    temporizador = setTimeout(() => { caja.hidden = true; }, tipo === "error" ? 7000 : 4500);
  };

  // Número escrito por el usuario: coma o punto decimal. null si está vacío; undefined si no vale.
  K.leerNumero = (texto) => {
    const s = texto.trim().replace(/\s/g, "").replace(",", ".");
    if (s === "") return null;
    const v = Number(s);
    return Number.isFinite(v) ? v : undefined;
  };
  K.escribirNumero = (v) => (v === null || v === undefined ? ""
    : K.idioma() === "es" ? String(v).replace(".", ",") : String(v));
})();
