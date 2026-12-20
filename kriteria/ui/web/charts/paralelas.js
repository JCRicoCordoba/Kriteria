"use strict";
// Coordenadas paralelas: un eje por criterio, ordenados por peso y con grosor según el peso,
// y al final la prioridad global. Los cruces de líneas son las compensaciones entre criterios.
Kriteria.figuras.paralelas = (() => {
  const K = Kriteria, R = Kriteria.relaciones;
  const ARRIBA = 100, ALTO_EJES = 300, ABAJO = 24, IZQUIERDA = 44, RADIO = 4;
  let svg, contenido;

  // Valor de cada alternativa en cada criterio, frente a la mejor en él (la mejor vale 100 %).
  function relativos(d) {
    return d.hojas.map((_, j) => {
      const fila = d.alternativas.map((a) => a.aportesHojas[j]);
      const maximo = d3.max(fila);
      return fila.map((v) => (maximo > 0 ? v / maximo : 0));
    });
  }

  function titulo(d, valores, orden) {
    if (orden.length < 2) return K.t("Valor de cada alternativa en cada criterio");
    const [a, b] = orden;
    const supera = d3.range(d.hojas.length).filter((j) => valores[j][b] > valores[j][a] + 1e-9);
    if (!supera.length) return K.t("{a} iguala o supera a {b} en todos los criterios", {
      a: d.alternativas[a].codigo, b: d.alternativas[b].codigo });
    return K.t("{a} gana aunque {b} la supera en {n} de {m} criterios, que pesan el {peso}", {
      a: d.alternativas[a].codigo, b: d.alternativas[b].codigo, n: supera.length, m: d.hojas.length,
      peso: K.fmt.pct(d3.sum(supera, (j) => d.hojas[j].peso)) });
  }

  function actualizar(d) {
    const alto = ARRIBA + ALTO_EJES + ABAJO;
    if (!svg) {
      svg = K.crearSvg("#fig-paralelas", alto, "Coordenadas paralelas de las alternativas");
      contenido = svg.append("g");
    }
    const valores = relativos(d);
    const orden = d3.sort(d3.range(d.alternativas.length), (i) => -d.alternativas[i].prioridad);
    const ejes = d3.sort(d3.range(d.hojas.length), (j) => -d.hojas[j].peso);
    K.titular(svg, titulo(d, valores, orden),
      K.t("Un eje por criterio, de más a menos peso (el grosor es el peso) · 100 %: la mejor en ese criterio · último eje: prioridad global")
      + K.explorado(d));
    contenido.selectChildren().remove();

    const rotulo = (i) => `${d.alternativas[i].nombre}  ${K.fmt.pct(d.alternativas[i].prioridad)}`;
    const derecha = Math.min(220, 16 + d3.max(orden, (i) => K.anchoTexto(rotulo(i), 11, 600)));
    const x = d3.scalePoint([...ejes, "prioridad"], [IZQUIERDA, K.ANCHO - derecha]);
    const paso = x.step();
    const y = d3.scaleLinear([0, 1], [ARRIBA + ALTO_EJES, ARRIBA]);
    const maximo = Math.max(0.1, Math.ceil(d3.max(d.alternativas, (a) => a.prioridad) * 10 - 1e-9) / 10);
    const yP = d3.scaleLinear([0, maximo], [ARRIBA + ALTO_EJES, ARRIBA]);
    const pesoMax = d3.max(d.hojas, (c) => c.peso) || 1;
    const cabecera = R.nombres(d.hojas, paso - 6, 11, 600);
    const nombreAlt = R.nombres(d.alternativas, derecha - 52 - K.anchoTexto(`  ${K.fmt.pct(1)}`), 11, 600);

    // Rejilla de los criterios y escala a la izquierda.
    contenido.append("g").attr("class", "eje").attr("transform", `translate(${IZQUIERDA},0)`)
      .call(d3.axisLeft(y).tickValues([0, 0.25, 0.5, 0.75, 1]).tickFormat(K.fmt.pct0)
        .tickSize(-(x(ejes.at(-1)) - IZQUIERDA)).tickPadding(10))
      .call((g) => g.select(".domain").remove());

    // Ejes de los criterios: grosor según su peso, nombre y peso encima.
    const eje = contenido.append("g").selectAll("g").data(ejes).join("g").attr("class", "fila")
      .attr("transform", (j) => `translate(${x(j)},0)`);
    eje.append("rect").attr("class", "zona").attr("x", -paso / 2).attr("width", paso)
      .attr("y", ARRIBA - 40).attr("height", ALTO_EJES + 40);
    eje.append("line").attr("class", "eje-paralelo").attr("y1", y(0)).attr("y2", y(1))
      .style("stroke-width", (j) => `${1 + 4 * (d.hojas[j].peso / pesoMax)}px`);
    eje.append("text").attr("text-anchor", "middle").attr("y", ARRIBA - 26).style("font-weight", 600)
      .text((j) => cabecera(d.hojas[j]));
    eje.append("text").attr("class", "secundario").attr("text-anchor", "middle").attr("y", ARRIBA - 12)
      .style("font-size", "10px").text((j) => K.fmt.pct(d.hojas[j].peso));
    K.conTooltip(eje, (j) => [d.hojas[j].completo ?? d.hojas[j].nombre, [
      { nombre: K.t("Peso"), valor: K.fmt.pct2(d.hojas[j].peso) },
      ...orden.map((i) => ({ color: K.colorAlternativa(i), nombre: d.alternativas[i].nombre, valor: K.fmt.pct(valores[j][i]) }))]]);

    // Eje de la prioridad global, con su propia escala.
    const ultimo = contenido.append("g").attr("transform", `translate(${x("prioridad")},0)`);
    ultimo.append("g").attr("class", "eje").call(d3.axisRight(yP).ticks(4).tickFormat(K.fmt.pct0).tickSize(4).tickPadding(4))
      .call((g) => g.select(".domain").remove());
    ultimo.append("line").attr("class", "eje-paralelo prioridad").attr("y1", yP(0)).attr("y2", yP(maximo));
    ultimo.append("text").attr("text-anchor", "middle").attr("y", ARRIBA - 26).style("font-weight", 600)
      .text(K.recortar(K.t("Prioridad"), paso - 6, 11, 600));
    ultimo.append("text").attr("class", "secundario").attr("text-anchor", "middle").attr("y", ARRIBA - 12)
      .style("font-size", "10px").text(K.t("global"));

    // Una línea por alternativa; la ganadora, encima.
    const puntos = (i) => [...ejes.map((j) => [x(j), y(valores[j][i])]), [x("prioridad"), yP(d.alternativas[i].prioridad)]];
    const linea = d3.line();
    const lineas = contenido.append("g").selectAll("g").data([...orden].reverse()).join("g").attr("class", "fila");
    lineas.append("path").attr("class", "linea paralela").attr("d", (i) => linea(puntos(i)))
      .style("stroke", (i) => K.colorAlternativa(i));
    lineas.append("g").selectAll("circle").data((i) => puntos(i).map((p) => ({ i, p }))).join("circle")
      .attr("class", "punto").attr("r", RADIO).attr("cx", (q) => q.p[0]).attr("cy", (q) => q.p[1])
      .style("fill", (q) => K.colorAlternativa(q.i));
    K.conTooltip(lineas, (i) => [d.alternativas[i].nombre, [
      { color: K.colorAlternativa(i), nombre: K.t("Prioridad"), valor: K.fmt.pct2(d.alternativas[i].prioridad) },
      ...ejes.slice(0, 8).map((j) => ({ nombre: d.hojas[j].nombre, valor: K.fmt.pct(valores[j][i]) }))]])
      .on("pointerenter focus", (_, i) => lineas.classed("atenuada", (k) => k !== i))
      .on("pointerleave blur", () => lineas.classed("atenuada", false));

    // Nombres a la derecha del último eje, separados si chocan.
    const colocados = K.separar(orden.map((i) => ({ i, y: yP(d.alternativas[i].prioridad) })), 15, ARRIBA + ALTO_EJES + 10);
    const texto = contenido.append("g").selectAll("text").data(colocados).join("text")
      .attr("x", x("prioridad") + 36).attr("y", (p) => p.yEt).attr("dy", "0.35em");
    texto.append("tspan").style("font-weight", 600).style("fill", (p) => K.colorAlternativa(p.i))
      .text((p) => nombreAlt(d.alternativas[p.i]));
    texto.append("tspan").attr("class", "secundario").text((p) => `  ${K.fmt.pct(d.alternativas[p.i].prioridad)}`);
  }

  function tabla(d) {
    const valores = relativos(d);
    const orden = d3.sort(d3.range(d.alternativas.length), (i) => -d.alternativas[i].prioridad);
    return {
      titulo: K.t("Valor de cada alternativa frente a la mejor en cada criterio"),
      columnas: [K.t("Criterio"), K.t("Peso"), ...orden.map((i) => d.alternativas[i].codigo)],
      filas: [
        ...d3.sort(d3.range(d.hojas.length), (j) => -d.hojas[j].peso).map((j) => [
          d.hojas[j].nombre, K.fmt.pct2(d.hojas[j].peso), ...orden.map((i) => K.fmt.pct(valores[j][i]))]),
        [K.t("Prioridad"), "", ...orden.map((i) => K.fmt.pct2(d.alternativas[i].prioridad))]],
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
