"use strict";
// Sensibilidad de todos los criterios a la vez: un panel por criterio.
Kriteria.figuras.comparada = (() => {
  const K = Kriteria;
  const COLUMNAS = 4, SEPARACION = 18, ALTO_PANEL = 206;
  const P = { arriba: 46, abajo: 22 };
  const EJE_Y = 34;
  let svg, contenido, arriba;

  const nota = (s) => {
    if (s.cambios.length) return K.t("crítico {pesos}", { pesos: s.cambios.map((c) => K.fmt.pct(c.peso)).join(" / ") });
    const empate = s.empates.map((e) => K.fmt.pct0(e.peso));
    return empate.length ? K.t("sin cambio (empate al {pesos})", { pesos: empate.join(" / ") }) : K.t("sin cambio");
  };

  function actualizar(d) {
    const leyenda = K.disponerLeyenda([
      ...d.alternativas.map((a, i) => ({ color: K.colorAlternativa(i), texto: a.nombre })),
    ]);
    const filas = Math.ceil(d.criterios.length / COLUMNAS);
    if (!svg) {
      arriba = 44 + leyenda.alto + 10;
      svg = K.crearSvg("#fig-comparada", arriba + filas * (ALTO_PANEL + SEPARACION) - SEPARACION + 2,
        "Sensibilidad de las prioridades al peso de cada criterio");
      contenido = svg.append("g");
    }
    K.titular(svg, K.t("Sensibilidad al peso de cada criterio"),
      K.t("Prioridad global al variar un peso del 0 al 100 % · línea vertical: peso en el proyecto")
      + (d.porCriterio.some((s) => !s.cambios.length) ? ` · ${K.t("«sin cambio»: gana siempre la misma alternativa")}` : "")
      + (d.porCriterio.some((s) => s.cambios.length) ? ` · ${K.t("●: peso crítico, cambia la ganadora")}` : ""));
    contenido.selectChildren().remove();
    leyenda.dibujar(contenido.append("g").attr("transform", "translate(0,44)"));

    const anchoPanel = (K.ANCHO - EJE_Y - SEPARACION * (COLUMNAS - 1)) / COLUMNAS;
    // Al final de las líneas, «ALTERNATIVA 2» se abrevia a «ALT 2» y «Alternativa 2» a «Alt. 2».
    const abreviar = (texto) => texto.replace(/^(alternativa)(?=[\s\d])/iu,
      (palabra) => (palabra === palabra.toUpperCase() ? "ALT" : `${palabra.slice(0, 3)}.`));
    const finDeLinea = (a) => abreviar(a.codigo);
    // El rótulo del final de cada línea ocupa lo que mida, hasta casi la mitad del panel.
    const maximoRotulo = Math.max(70, Math.floor(anchoPanel * 0.45));
    const margenRotulo = 10 + d3.max(d.alternativas, (a) => K.anchoTexto(K.recortar(finDeLinea(a), maximoRotulo, 10), 10));
    const x = d3.scaleLinear([0, 1], [0, anchoPanel - margenRotulo]);
    const tope = Math.ceil(d3.max(d.porCriterio, (s) => d3.max(s.series, (r) => d3.max(r.valores))) * 10 - 1e-9) / 10;
    const y = d3.scaleLinear([0, tope], [ALTO_PANEL - P.abajo, P.arriba]);

    const panel = contenido.append("g").selectAll("g").data(d.porCriterio).join("g")
      .attr("transform", (_, k) => `translate(${EJE_Y + (k % COLUMNAS) * (anchoPanel + SEPARACION)},`
        + `${arriba + Math.floor(k / COLUMNAS) * (ALTO_PANEL + SEPARACION)})`);

    panel.each(function (s, k) {
      const g = d3.select(this);
      const criterio = d.criterios[k];
      g.append("circle").attr("cx", 4).attr("cy", 8).attr("r", 4).attr("fill", K.colorCriterio(k));
      const titulo = g.append("text").attr("x", 13).attr("y", 12).style("font-size", "10px");
      titulo.append("tspan").attr("class", "valor").text(K.recortar(criterio.codigo, 90, 10, 600));
      const libre = anchoPanel - 13 - K.anchoTexto(K.recortar(criterio.codigo, 90, 10, 600), 10, 600) - 4;
      titulo.append("tspan").attr("class", "secundario")
        .text(criterio.nombre === criterio.codigo ? "" : ` ${K.recortar(criterio.nombre, libre, 10)}`);
      const dato = g.append("text").attr("x", 13).attr("y", 27).style("font-size", "10px");
      dato.append("tspan").text(K.recortar(`${K.t("Peso")} ${K.fmt.pct(criterio.pesoBase)} · ${nota(s)}`, anchoPanel - 10, 10));

      g.append("g").attr("class", "eje").call(d3.axisLeft(y).ticks(5)
        .tickFormat(k % COLUMNAS ? "" : K.fmt.pct0).tickSize(-x(1)).tickPadding(6))
        .call((e) => e.select(".domain").remove());
      g.append("g").attr("class", "eje").attr("transform", `translate(0,${y(0)})`)
        .call(d3.axisBottom(x).tickValues([0, 0.5, 1]).tickFormat(K.fmt.pct0).tickSize(0).tickPadding(7))
        .call((e) => e.select(".domain").remove());
      g.append("line").attr("class", "base").attr("x2", x(1)).attr("y1", y(0)).attr("y2", y(0));
      g.append("line").attr("class", "peso-actual").attr("x1", x(criterio.pesoBase))
        .attr("x2", x(criterio.pesoBase)).attr("y1", P.arriba - 8).attr("y2", y(0));

      const linea = d3.line((_, i) => x(s.pesos[i]), (v) => y(v));
      g.append("g").selectAll("path").data(s.series).join("path").attr("class", "linea")
        .style("stroke", (_, i) => K.colorAlternativa(i)).attr("d", (r) => linea(r.valores));

      const finales = K.separar(
        s.series.map((r, i) => ({ i, y: y(r.valores.at(-1)) })), 11, y(0));
      g.append("g").selectAll("path").data(finales.filter((f) => Math.abs(f.y - f.yEt) > 1)).join("path")
        .attr("class", "guia").attr("d", (f) => `M${x(1) + 1},${f.y}L${x(1) + 6},${f.yEt}`);
      g.append("g").selectAll("text").data(finales).join("text").attr("x", x(1) + 8)
        .attr("y", (f) => f.yEt).attr("dy", "0.35em").style("font-size", "10px")
        .text((f) => K.recortar(finDeLinea(d.alternativas[f.i]), maximoRotulo, 10));

      const serie = new Map(s.series.map((r) => [r.id, r.valores]));
      const valorEn = (id, w) => {
        const i = Math.min(99, Math.floor(w * 100));
        return d3.interpolateNumber(serie.get(id)[i], serie.get(id)[i + 1])(w * 100 - i);
      };
      g.append("g").selectAll("circle").data(s.cambios).join("circle").attr("class", "cruce lider")
        .attr("r", 5).attr("cx", (c) => x(c.peso)).attr("cy", (c) => y(valorEn(s.ganadora, c.peso)));

      const cursor = g.append("line").attr("class", "cursor no-exportar").attr("visibility", "hidden")
        .attr("y1", P.arriba).attr("y2", y(0));
      const ocultar = () => { cursor.attr("visibility", "hidden"); K.tooltip.ocultar(); };
      g.append("rect").attr("class", "zona").attr("x", -6).attr("y", P.arriba - 8)
        .attr("width", x(1) + 12).attr("height", y(0) - P.arriba + 8)
        .on("pointermove", (ev) => {
          const i = d3.bisectCenter(s.pesos, Math.max(0, Math.min(1, x.invert(d3.pointer(ev)[0]))));
          cursor.attr("visibility", "visible").attr("x1", x(s.pesos[i])).attr("x2", x(s.pesos[i]));
          K.tooltip.mostrar(ev.clientX, ev.clientY, K.t("{codigo} con un peso del {peso}", { codigo: criterio.codigo, peso: K.fmt.pct0(s.pesos[i]) }),
            d3.sort(s.series.map((r, j) => ({
              color: K.colorAlternativa(j), nombre: d.alternativas[j].nombre,
              v: r.valores[i], valor: K.fmt.pct(r.valores[i]),
            })), (f) => -f.v));
        })
        .on("pointerleave", ocultar);
    });
  }

  function tabla(d) {
    const nombre = new Map(d.alternativas.map((a) => [a.id, a.nombre]));
    return {
      titulo: K.t("Peso crítico de cada criterio"),
      columnas: ["Criterio", "Peso local", "Ganadora", "Peso crítico", "Pasa a ganar"].map((c) => K.t(c)),
      filas: d.criticos.map((s) => [
        d.explorables.find((e) => e.id === s.criterio).nombre, K.fmt.pct2(s.peso), nombre.get(s.ganadora),
        s.cambios.length ? s.cambios.map((c) => K.fmt.pct2(c.peso)).join(" / ") : nota(s),
        s.cambios.map((c) => nombre.get(c.alternativa)).join(" / ") || "—",
      ]),
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
