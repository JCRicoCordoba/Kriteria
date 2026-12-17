"use strict";
// Monte Carlo: entre qué valores se mueve cada alternativa y en qué puesto queda.
Kriteria.figuras.montecarlo = (() => {
  const K = Kriteria;
  const PASO = 38, GROSOR = 20, HUECO = 40;
  const M = { arriba: 96, abajo: 26 };
  let svg, contenido;

  function actualizar(d) {
    const mc = d.montecarlo, n = d.alternativas.length;
    const orden = d3.sort(d3.range(n), (i) => -mc.alternativas[i].gana, (i) => -mc.alternativas[i].media);
    if (!svg) {
      svg = K.crearSvg("#fig-montecarlo", M.arriba + PASO * n + M.abajo, "Monte Carlo");
      contenido = svg.append("g");
    }
    const primera = mc.alternativas[orden[0]];
    K.titular(svg, K.t("{codigo} queda primera en el {pct} de las simulaciones", {
      codigo: K.recortar(d.alternativas[orden[0]].codigo, 300, 12, 600), pct: K.puestos.frecuencia(primera.gana) }),
    K.t("{n} simulaciones · los pesos varían hasta ±{pesos} y las valoraciones hasta ±{notas}", {
      n: K.es.format(",d")(mc.simulaciones), pesos: K.fmt.pct0(d.variacion.pesos), notas: K.fmt.pct0(d.variacion.notas) })
      + (d.variacion.propios ? ` · ${K.t("valoraciones con mínimo o máximo propio: {n}", { n: d.variacion.propios })}` : ""));
    contenido.selectChildren().remove();

    const izquierda = 26 + d3.max(d.alternativas, (a) => K.anchoTexto(K.corto(a)));
    const ancho = (K.ANCHO - izquierda - HUECO) / 2;
    const y = (k) => M.arriba + k * PASO, medio = GROSOR / 2;
    K.puestos.nombres(contenido, d, { orden, izquierda, grosor: GROSOR, y });

    // Izquierda: intervalo de la prioridad.
    const g = contenido.append("g").attr("transform", `translate(${izquierda},0)`);
    g.append("text").attr("class", "valor").attr("y", 60).text(K.t("Prioridad"));
    g.append("text").attr("class", "secundario").attr("y", 75).style("font-size", "10px")
      .text(K.t("franja: 90 % central · punto: media · línea: proyecto"));
    const datos = (i) => ({ ...mc.alternativas[i], base: d.alternativas[i][d.modo] });
    const x = d3.scaleLinear([d3.min(orden, (i) => Math.min(datos(i).p5, datos(i).base)),
      d3.max(orden, (i) => Math.max(datos(i).p95, datos(i).base))], [8, ancho - 8]).nice(5);
    const eje = g.append("g").attr("class", "eje").selectAll("g").data(x.ticks(5)).join("g")
      .attr("transform", (v) => `translate(${x(v)},0)`);
    eje.append("line").attr("y1", y(0) - 8).attr("y2", y(n) - 8);
    eje.append("text").attr("y", y(n) + 6).attr("text-anchor", "middle").text(K.fmt.pct0);
    const fila = g.append("g").selectAll("g").data(orden).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${y(k) + medio})`);
    fila.append("rect").attr("class", "zona").attr("y", -medio).attr("width", ancho).attr("height", GROSOR);
    fila.append("rect").attr("y", -5).attr("height", 10).attr("rx", 5).attr("x", (i) => x(datos(i).p5))
      .attr("width", (i) => Math.max(1, x(datos(i).p95) - x(datos(i).p5)))
      .style("fill", K.colorAlternativa).attr("fill-opacity", 0.4);
    fila.append("circle").attr("class", "punto").attr("r", 4.5).attr("cx", (i) => x(datos(i).media))
      .style("fill", K.colorAlternativa);
    fila.append("line").attr("class", "referencia").attr("y1", -medio).attr("y2", medio)
      .attr("x1", (i) => x(datos(i).base)).attr("x2", (i) => x(datos(i).base));

    // Derecha: con qué frecuencia queda en cada puesto.
    const p = contenido.append("g").attr("transform", `translate(${izquierda + ancho + HUECO},0)`);
    const barra = K.puestos.dibujar(p, { alternativas: mc.alternativas, orden, ancho, grosor: GROSOR, y });

    const detalle = (i) => [d.alternativas[i].nombre, [
      { nombre: K.t("Queda primera"), valor: K.fmt.pct2(datos(i).gana) },
      { nombre: K.t("En el proyecto"), valor: K.fmt.pct2(datos(i).base) },
      { nombre: K.t("Media"), valor: K.fmt.pct2(datos(i).media) },
      { nombre: K.t("90 % central"), valor: `${K.fmt.pct2(datos(i).p5)} – ${K.fmt.pct2(datos(i).p95)}` }]];
    K.conTooltip(fila, detalle);
    K.conTooltip(barra, detalle);
  }

  const tabla = (d) => ({
    titulo: K.t("Resultado de las simulaciones"),
    columnas: [K.t("Alternativa"), K.t("En el proyecto"), K.t("Media"), K.t("Percentil 5"), K.t("Percentil 95"),
      K.t("Queda primera")],
    filas: d3.sort(d3.range(d.alternativas.length), (i) => -d.montecarlo.alternativas[i].gana).map((i) => {
      const m = d.montecarlo.alternativas[i];
      return [d.alternativas[i].nombre, ...[d.alternativas[i][d.modo], m.media, m.p5, m.p95, m.gana].map(K.fmt.pct2)];
    }),
  });

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
