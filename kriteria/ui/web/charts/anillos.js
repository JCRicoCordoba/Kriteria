"use strict";
// Anillos (sunburst): objetivo en el centro, criterios en los anillos interiores y alternativas fuera.
// El ángulo es peso × valoración; pulsando un criterio se amplía y pulsando el centro se vuelve.
Kriteria.figuras.anillos = (() => {
  const K = Kriteria, R = Kriteria.relaciones;
  const ARRIBA = 56, RADIO = 250, CENTRO = 74, LEYENDA = 610, ABAJO = 12;
  const ALTO = ARRIBA + 2 * RADIO + ABAJO;
  const cx = RADIO + 40, cy = ARRIBA + RADIO;
  let svg, contenido, foco = null;

  const TAU = 2 * Math.PI;
  const anguloDe = (x, y) => (Math.atan2(x, -y) + TAU) % TAU;
  // ¿Cabe una caja centrada en (x, y) dentro del sector [r0, r1] × [a0, a1]?
  function cabe(x, y, w, h, s) {
    const lleno = s.a1 - s.a0 >= TAU - 1e-6;
    return [[-1, -1], [1, -1], [-1, 1], [1, 1]].every(([sx, sy]) => {
      const px = x + (sx * w) / 2, py = y + (sy * h) / 2;
      const r = Math.hypot(px, py);
      if (r < s.r0 + 2 || r > s.r1 - 2) return false;
      if (lleno) return true;
      const a = anguloDe(px, py);
      return a >= s.a0 + 0.004 && a <= s.a1 - 0.004;
    });
  }

  // Rótulo de un sector: dos líneas, una o ninguna, lo que quepa.
  function rotulo(s, nombres, cifra) {
    const a = (s.a0 + s.a1) / 2, r = (s.r0 + s.r1) / 2;
    const x = r * Math.sin(a), y = -r * Math.cos(a);
    for (const nombre of nombres.filter(Boolean)) {
      const w1 = K.anchoTexto(nombre, 10.5, 600), w2 = K.anchoTexto(cifra, 10);
      if (cabe(x, y, Math.max(w1, w2) + 4, 28, s)) return { x, y, lineas: [nombre, cifra] };
      const junto = `${nombre} ${cifra}`;
      if (cabe(x, y, K.anchoTexto(junto, 10.5, 600) + 4, 15, s)) return { x, y, lineas: [junto] };
    }
    for (const nombre of nombres.filter(Boolean)) {
      if (cabe(x, y, K.anchoTexto(nombre, 10.5, 600) + 4, 15, s)) return { x, y, lineas: [nombre] };
    }
    return null;
  }

  function actualizar(d) {
    if (!svg) {
      svg = K.crearSvg("#fig-anillos", ALTO, "Criterios y alternativas en anillos");
      contenido = svg.append("g");
    }
    const raiz = R.arbol(d);
    const todos = R.nodos(raiz);
    const centro = todos.find((n) => n.id === foco) ?? raiz;
    foco = centro === raiz ? null : centro.id;

    // Jerarquía desde el nodo ampliado; bajo cada hoja cuelgan las alternativas.
    const puesto = d3.sort(d3.range(d.alternativas.length), (i) => -d.alternativas[i].prioridad);
    const jerarquia = d3.hierarchy(centro, (n) => (n.hijos?.length ? n.hijos
      : n.aportes && puesto.map((i) => ({ alternativa: i, valor: n.aportes[i], hoja: n }))))
      .sum((n) => (n.alternativa !== undefined ? n.valor : 0));
    d3.partition().size([TAU, 1])(jerarquia);
    const anillos = R.profundidad(centro) + 1; // criterios bajo el centro y alternativas
    const grosor = (RADIO - CENTRO) / anillos;
    const radio = (k) => CENTRO + k * grosor;
    const sectores = jerarquia.descendants().slice(1).filter((n) => n.x1 - n.x0 > 1e-6).map((n) => {
      const alt = n.data.alternativa !== undefined;
      const k0 = alt ? anillos - 1 : n.data.nivel - centro.nivel - 1;
      const k1 = alt || n.data.hijos.length ? k0 + 1 : anillos - 1;
      return { n, alt, a0: n.x0, a1: n.x1, r0: radio(k0), r1: radio(k1),
               color: alt ? K.tono(`--alt-${n.data.alternativa % 8}`) : R.colorNodo(n.data) };
    });

    const ganadora = d3.greatestIndex(d.alternativas, (a) => a.prioridad);
    const parte = d.alternativas.map((_, i) => d3.sum(R.hojas(centro), (h) => h.aportes[i]));
    const total = d3.sum(parte) || 1;
    const lider = d3.greatestIndex(parte);
    K.titular(svg, centro === raiz
      ? K.t("{alternativa} gana con el {prioridad}: así reparte cada criterio su peso", {
        alternativa: d.alternativas[ganadora].codigo, prioridad: K.fmt.pct(d.alternativas[ganadora].prioridad) })
      : K.t("{criterio} aporta el {aporte} del resultado; {alternativa} se lleva la mayor parte ({parte})", {
        criterio: centro.codigo, aporte: K.fmt.pct(centro.valor), alternativa: d.alternativas[lider].codigo,
        parte: K.fmt.pct(parte[lider] / total) }),
    K.t("Anillos interiores: criterios · anillo exterior: alternativas · ángulo: peso × valoración · pulsa un criterio para ampliarlo y el centro para volver")
      + K.explorado(d));
    contenido.selectChildren().remove();

    const g = contenido.append("g").attr("transform", `translate(${cx},${cy})`);
    const arco = d3.arc().startAngle((s) => s.a0).endAngle((s) => s.a1).innerRadius((s) => s.r0)
      .outerRadius((s) => s.r1).padAngle(0.004).padRadius(RADIO).cornerRadius(2);
    const sector = g.append("g").selectAll("g").data(sectores).join("g").attr("class", "fila");
    sector.append("path").attr("class", "sector").attr("d", arco).style("fill", (s) => s.color);
    K.conTooltip(sector, (s) => (s.alt
      ? [`${s.n.data.hoja.nombre} → ${d.alternativas[s.n.data.alternativa].nombre}`, [
        { color: s.color, nombre: K.t("Aporte a la prioridad"), valor: K.fmt.pct2(s.n.data.valor) },
        { nombre: K.t("Parte de lo que aporta el criterio"), valor: K.fmt.pct(s.n.data.valor / (s.n.data.hoja.valor || 1)) }]]
      : [s.n.data.completo ?? s.n.data.nombre, [
        { color: s.color, nombre: K.t("Aporte al resultado"), valor: K.fmt.pct2(s.n.data.valor) },
        { nombre: K.t("Parte del centro"), valor: K.fmt.pct(s.n.data.valor / (centro.valor || 1)) }]]));
    const ampliar = (s) => { if (!s.alt) { foco = s.n.data.id; K.tooltip.ocultar(); actualizar(d); } };
    sector.filter((s) => !s.alt).style("cursor", "zoom-in")
      .on("click", (_, s) => ampliar(s))
      .on("keydown", (ev, s) => { if (ev.key === "Enter") ampliar(s); });

    // Rótulos dentro de los sectores, solo donde caben enteros.
    for (const s of sectores) {
      const e = s.alt ? d.alternativas[s.n.data.alternativa] : s.n.data;
      const r = rotulo(s, [e.nombre, e.codigo !== e.nombre && e.codigo], K.fmt.pct(s.n.data.valor));
      if (!r) continue;
      const texto = g.append("text").attr("pointer-events", "none").attr("text-anchor", "middle")
        .style("fill", K.tintaSobre(s.color));
      r.lineas.forEach((linea, k) => texto.append("tspan").attr("x", r.x)
        .attr("y", r.y + (k - (r.lineas.length - 1) / 2) * 13).attr("dy", "0.35em")
        .style("font-size", k ? "10px" : "10.5px").style("font-weight", k ? 400 : 600).text(linea));
    }

    // Centro: el nodo ampliado; al pulsarlo se sube un nivel.
    const padre = todos.find((n) => n.hijos.includes(centro));
    const disco = g.append("g").attr("class", "fila");
    disco.append("circle").attr("class", "centro").attr("r", CENTRO - 3);
    const texto = disco.append("text").attr("text-anchor", "middle").attr("pointer-events", "none");
    const lineas = [[K.recortar(centro.nombre, 2 * CENTRO - 26, 11, 600), 600, 11],
      [centro === raiz ? K.fmt.pct(1) : K.t("{aporte} del resultado", { aporte: K.fmt.pct(centro.valor) }), 400, 10],
      ...(padre ? [[K.t("pulsa para volver"), 400, 10]] : [])];
    lineas.forEach(([linea, grueso, tamano], k) => texto.append("tspan").attr("x", 0)
      .attr("y", (k - (lineas.length - 1) / 2) * 15).attr("dy", "0.35em").attr("class", k ? "secundario" : null)
      .style("font-weight", grueso).style("font-size", `${tamano}px`).text(linea));
    if (padre) {
      const volver = () => { foco = padre.id; K.tooltip.ocultar(); actualizar(d); };
      disco.attr("tabindex", 0).style("cursor", "zoom-out").on("click", volver)
        .on("keydown", (ev) => { if (ev.key === "Enter") volver(); });
    }

    // Leyenda: cada alternativa con su parte de lo que hay en el centro.
    const orden = d3.sort(d3.range(d.alternativas.length), (i) => -parte[i]);
    const leyenda = contenido.append("g").attr("transform", `translate(${LEYENDA},${ARRIBA + 24})`);
    leyenda.append("text").attr("class", "secundario")
      .text(centro === raiz ? K.t("Prioridad de cada alternativa") : K.t("Parte de {criterio}", { criterio: K.recortar(centro.nombre, 200) }));
    const fila = leyenda.selectAll("g.alternativa").data(orden).join("g").attr("class", "alternativa")
      .attr("transform", (_, k) => `translate(0,${26 + k * 22})`);
    fila.append("rect").attr("y", -6).attr("width", 12).attr("height", 12).attr("rx", 2)
      .style("fill", (i) => K.colorAlternativa(i));
    fila.append("text").attr("x", 20).attr("dy", "0.35em")
      .text((i) => K.recortar(d.alternativas[i].nombre, K.ANCHO - LEYENDA - 90));
    fila.append("text").attr("class", "valor").attr("x", K.ANCHO - LEYENDA).attr("text-anchor", "end").attr("dy", "0.35em")
      .text((i) => K.fmt.pct(parte[i] / total));
  }

  return { actualizar, tabla: (d) => K.figuras.flujo.tabla(d), svg: () => svg.node(),
           reiniciar() { svg?.remove(); svg = undefined; foco = null; } };
})();
