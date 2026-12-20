"use strict";
// Diagrama de flujo (Sankey): del objetivo a los criterios y de ellos a las alternativas.
// Cada banda es peso × valoración; el grosor de cada nodo, lo que aporta al resultado.
Kriteria.figuras.flujo = (() => {
  const K = Kriteria, R = Kriteria.relaciones;
  const ARRIBA = 56, ABAJO = 8, NODO = 12, HUECO = 14, HUECO_ALT = 26, SEPARA = 6;
  let svg, contenido;

  // Banda entre dos tramos verticales, con curvas suaves.
  function banda(x0, a0, b0, x1, a1, b1) {
    const xm = (x0 + x1) / 2;
    return `M${x0},${a0}C${xm},${a0} ${xm},${a1} ${x1},${a1}L${x1},${b1}C${xm},${b1} ${xm},${b0} ${x0},${b0}Z`;
  }

  function disponer(d, alto) {
    const raiz = R.arbol(d);
    const niveles = R.profundidad(raiz);
    const hojas = R.hojas(raiz);
    const total = raiz.valor || 1;
    const n = d.alternativas.length;
    const util = alto - ARRIBA - ABAJO;
    const k = (util - Math.max(HUECO * (hojas.length - 1), HUECO_ALT * Math.min(1, hojas.length - 1) * (n - 1))) / total;
    const huecoAlt = n > 1 ? Math.min(HUECO_ALT, (util - total * k) / (n - 1)) : 0;

    // Rótulos de las alternativas a la derecha: nombre y prioridad.
    const rotuloAlt = (a) => `${a.nombre}  ${K.fmt.pct(a.prioridad)}`;
    const derecha = Math.min(300, 10 + d3.max(d.alternativas, (a) => K.anchoTexto(rotuloAlt(a), 11, 600)));
    const columnas = niveles + 1; // objetivo, niveles de criterios y alternativas
    const paso = (K.ANCHO - derecha - NODO) / columnas;
    const x = (c) => c * paso;

    // Las hojas se apilan en la última columna de criterios; cada padre se centra sobre sus hijos.
    let y = ARRIBA + (util - (total * k + HUECO * (hojas.length - 1))) / 2;
    for (const h of hojas) {
      h.y0 = y; h.y1 = y + h.valor * k;
      y = h.y1 + HUECO;
    }
    const colocar = (nodo) => {
      if (!nodo.hijos.length) return;
      nodo.hijos.forEach(colocar);
      const medio = (nodo.hijos[0].y0 + nodo.hijos.at(-1).y1) / 2;
      nodo.y0 = medio - (nodo.valor * k) / 2;
      nodo.y1 = medio + (nodo.valor * k) / 2;
    };
    colocar(raiz);

    // Alternativas de mayor a menor prioridad, centradas.
    const orden = d3.sort(d3.range(n), (i) => -d.alternativas[i].prioridad);
    const alts = new Array(n);
    y = ARRIBA + (util - (total * k + huecoAlt * (n - 1))) / 2;
    for (const i of orden) {
      const a = d.alternativas[i];
      const valor = d3.sum(hojas, (h) => h.aportes[i]);
      alts[i] = { i, a, valor, y0: y, y1: y + valor * k, entrada: 0 };
      y = alts[i].y1 + huecoAlt;
    }

    // Bandas del árbol: cada padre reparte su grosor entre sus hijos, de arriba abajo.
    const bandas = [];
    for (const nodo of R.nodos(raiz)) {
      let salida = nodo.y0;
      for (const h of nodo.hijos) {
        const g = h.valor * k;
        bandas.push({ tipo: "arbol", de: nodo, a: h, valor: h.valor, color: R.colorNodo(h),
          d: banda(x(nodo.nivel) + NODO, salida, salida + g, x(h.nivel), h.y0, h.y1) });
        salida += g;
      }
    }
    // Bandas de las hojas a las alternativas: salen en el orden de las alternativas y llegan en el de las hojas.
    const xHoja = x(niveles) + NODO, xAlt = x(columnas);
    for (const h of hojas) {
      let salida = h.y0;
      for (const i of orden) {
        const g = h.aportes[i] * k, alt = alts[i];
        if (g > 0) {
          bandas.push({ tipo: "aporte", de: h, a: alt, valor: h.aportes[i], color: R.colorNodo(h),
            d: banda(xHoja, salida, salida + g, xAlt, alt.y0 + alt.entrada, alt.y0 + alt.entrada + g) });
        }
        salida += g;
        alt.entrada += g;
      }
    }
    return { raiz, niveles, hojas, alts, orden, bandas, x, paso, total, derecha, rotuloAlt };
  }

  function titulo(d, hojas) {
    const ganadora = d3.greatestIndex(d.alternativas, (a) => a.prioridad);
    const a = d.alternativas[ganadora];
    const mejor = d3.greatest(hojas, (h) => h.aportes[ganadora]);
    return K.t("{alternativa} reúne el {prioridad} del resultado; su mayor aporte llega de {criterio} ({aporte})", {
      alternativa: a.codigo, prioridad: K.fmt.pct(a.prioridad), criterio: mejor.codigo, aporte: R.pp(mejor.aportes[ganadora]) });
  }

  function actualizar(d) {
    const hojasModelo = d.hojas.length;
    const alto = ARRIBA + Math.max(320, hojasModelo * 32, d.alternativas.length * 48) + ABAJO;
    if (!svg) {
      svg = K.crearSvg("#fig-flujo", alto, "Flujo de los pesos hacia las alternativas");
      contenido = svg.append("g");
    }
    const L = disponer(d, alto);
    K.titular(svg, titulo(d, L.hojas),
      K.t("Cada banda es peso × valoración: lo que un criterio aporta a una alternativa · grosor proporcional")
      + (d.modo === "ideal" ? ` · ${K.t("síntesis ideal")}` : "") + K.explorado(d));
    contenido.selectChildren().remove();

    const capaBandas = contenido.append("g");
    const caminos = capaBandas.selectAll("path").data(L.bandas).join("path")
      .attr("class", "banda").attr("d", (b) => b.d).style("fill", (b) => b.color);
    K.conTooltip(caminos, (b) => b.tipo === "aporte"
      ? [`${b.de.nombre} → ${b.a.a.nombre}`, [
        { color: b.color, nombre: K.t("Aporte a la prioridad"), valor: K.fmt.pct2(b.valor) },
        { nombre: K.t("Parte de la prioridad de la alternativa"), valor: K.fmt.pct(b.valor / (b.a.valor || 1)) },
        { nombre: K.t("Parte de lo que aporta el criterio"), valor: K.fmt.pct(b.valor / (b.de.valor || 1)) }]]
      : [`${b.de.nombre} → ${b.a.nombre}`, [{ color: b.color, nombre: K.t("Peso"), valor: K.fmt.pct2(b.valor) }]]);

    // Al señalar un nodo se resaltan sus bandas.
    const resaltar = (nodo) => caminos
      .classed("resaltada", (b) => nodo && (b.de === nodo || b.a === nodo))
      .classed("atenuada", (b) => nodo && b.de !== nodo && b.a !== nodo);

    // Criterios (y objetivo): una hoja que no llega al último nivel se alarga hasta él.
    const criterios = contenido.append("g").selectAll("g").data(R.nodos(L.raiz)).join("g").attr("class", "fila");
    // La prolongación de una hoja corta es una banda recta hasta la columna de las hojas.
    criterios.filter((n) => !n.hijos.length && n.nivel < L.niveles).append("rect").attr("class", "banda")
      .attr("x", (n) => L.x(n.nivel) + NODO).attr("y", (n) => n.y0)
      .attr("width", (n) => L.x(L.niveles) - L.x(n.nivel) - NODO).attr("height", (n) => Math.max(1, n.y1 - n.y0))
      .style("fill", R.colorNodo);
    const corta = (n) => !n.hijos.length && n.nivel < L.niveles;
    for (const [filtro, columna] of [[() => true, (n) => n.nivel], [corta, () => L.niveles]]) {
      criterios.filter(filtro).append("rect").attr("x", (n) => L.x(columna(n))).attr("y", (n) => n.y0)
        .attr("width", NODO).attr("height", (n) => Math.max(1, n.y1 - n.y0)).attr("rx", 2)
        .style("fill", R.colorNodo);
    }
    K.conTooltip(criterios, (n) => [n.completo ?? n.nombre, [
      { nombre: n.nivel ? K.t("Aporte al resultado") : K.t("Total"), valor: K.fmt.pct2(n.valor) },
      ...(n.nivel && d.modo === "ideal" ? [{ nombre: K.t("Peso global"), valor: K.fmt.pct2(n.pesoBase) }] : []),
      ...(n.aportes ? L.orden.map((i) => ({ color: K.colorAlternativa(i), nombre: d.alternativas[i].nombre,
        valor: K.fmt.pct2(n.aportes[i]) })) : [])]])
      .on("pointerenter focus", (_, n) => resaltar(n)).on("pointerleave blur", () => resaltar(null));

    // Rótulos de los criterios, a la derecha de su nodo (las hojas, tras el último nivel).
    const espacio = L.paso - NODO - 2 * SEPARA;
    const etiqueta = R.nombres(R.nodos(L.raiz).slice(1), espacio - K.anchoTexto(` ${K.fmt.pct(0.888)}`));
    criterios.append("text").attr("class", "halo").attr("pointer-events", "none")
      .attr("x", (n) => (n.hijos.length ? L.x(n.nivel) : L.x(L.niveles)) + NODO + SEPARA)
      .attr("y", (n) => (n.y0 + n.y1) / 2).attr("dy", "0.35em")
      .text((n) => {
        if (!n.nivel) return K.recortar(n.nombre, espacio, 11, 600);
        const cifra = ` ${K.fmt.pct(n.valor)}`;
        return etiqueta(n) + cifra;
      })
      .style("font-weight", (n) => (n.nivel ? null : 600));

    // Alternativas.
    const alts = contenido.append("g").selectAll("g").data(L.orden.map((i) => L.alts[i])).join("g").attr("class", "fila");
    const xAlt = L.x(L.niveles + 1);
    alts.append("rect").attr("x", xAlt).attr("y", (a) => a.y0).attr("width", NODO)
      .attr("height", (a) => Math.max(1, a.y1 - a.y0)).attr("rx", 2).style("fill", (a) => K.colorAlternativa(a.i));
    const rotulos = K.separar(L.orden.map((i) => ({ i, y: (L.alts[i].y0 + L.alts[i].y1) / 2 })), 15, ARRIBA + 10000);
    const yRotulo = new Map(rotulos.map((r) => [r.i, r.yEt]));
    const texto = alts.append("text").attr("x", xAlt + NODO + SEPARA).attr("y", (a) => yRotulo.get(a.i)).attr("dy", "0.35em");
    texto.append("tspan").style("font-weight", 600)
      .text((a) => K.recortar(a.a.nombre, L.derecha - 14 - K.anchoTexto(`  ${K.fmt.pct(a.a.prioridad)}`, 11, 600), 11, 600));
    texto.append("tspan").attr("class", "secundario").text((a) => `  ${K.fmt.pct(a.a.prioridad)}`);
    K.conTooltip(alts, (a) => [a.a.nombre, [
      { nombre: K.t("Prioridad"), valor: K.fmt.pct2(a.a.prioridad) },
      ...d3.sort(L.hojas, (h) => -h.aportes[a.i]).slice(0, 6).map((h) => ({
        color: R.colorNodo(h), nombre: h.nombre, valor: K.fmt.pct2(h.aportes[a.i]) }))]])
      .on("pointerenter focus", (_, a) => resaltar(a)).on("pointerleave blur", () => resaltar(null));
  }

  function tabla(d) {
    const hojas = R.hojas(R.arbol(d));
    const orden = d3.sort(d3.range(d.alternativas.length), (i) => -d.alternativas[i].prioridad);
    return {
      titulo: K.t("Aporte de cada criterio a cada alternativa (peso × valoración)"),
      columnas: [K.t("Criterio"), K.t("Aporte al resultado"), ...orden.map((i) => d.alternativas[i].codigo)],
      filas: [
        ...hojas.map((h) => [h.completo ?? h.nombre, K.fmt.pct2(h.valor), ...orden.map((i) => K.fmt.pct2(h.aportes[i]))]),
        [K.t("Prioridad"), K.fmt.pct2(1), ...orden.map((i) => K.fmt.pct2(d.alternativas[i].prioridad))]],
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
