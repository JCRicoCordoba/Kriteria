"use strict";
// Razón de consistencia de todas las matrices por pares frente al límite del 10 %.
Kriteria.figuras.consistencia = (() => {
  const K = Kriteria;
  const PASO = 32, LIMITE = 0.1;
  const M = { arriba: 70, abajo: 30, derecha: 120 };
  let svg, contenido;

  const nombre = (m) => (m.id === "objetivo" ? K.t("Criterios principales") : m.nombre || K.t("(sin nombre)"));

  function actualizar(d) {
    const lista = d3.sort(d.matrices, (m) => -m.cr);
    const alto = M.arriba + PASO * lista.length + M.abajo;
    if (svg && svg.node().viewBox.baseVal.height !== alto) { svg.remove(); svg = undefined; }
    if (!svg) {
      svg = K.crearSvg("#fig-consistencia", alto, "Razón de consistencia de las matrices");
      contenido = svg.append("g");
    }
    const malas = lista.filter((m) => m.cr > LIMITE).length;
    K.titular(svg, malas ? K.t("{n} de {total} matrices superan el límite de consistencia", { n: malas, total: lista.length })
      : K.t("Todas las matrices son consistentes"),
    K.t("Razón de consistencia (RC) de cada matriz por pares · la línea marca el límite de Saaty, 10 %"));
    contenido.selectChildren().remove();

    const izquierda = 20 + d3.max(lista, (m) => K.anchoTexto(K.recortar(nombre(m), 250)));
    const x = d3.scaleLinear([0, Math.max(0.12, d3.max(lista, (m) => m.cr) * 1.08)], [izquierda, K.ANCHO - M.derecha]);
    const abajo = alto - M.abajo;
    contenido.append("g").attr("class", "eje").attr("transform", `translate(0,${abajo})`)
      .call(d3.axisBottom(x).ticks(6).tickFormat(K.fmt.pct0).tickSize(M.arriba - abajo).tickPadding(8))
      .call((g) => g.select(".domain").remove());
    contenido.append("line").attr("class", "peso-actual").attr("x1", x(LIMITE)).attr("x2", x(LIMITE))
      .attr("y1", M.arriba - 8).attr("y2", abajo);
    contenido.append("text").attr("class", "valor").attr("x", x(LIMITE)).attr("y", M.arriba - 14)
      .attr("text-anchor", "middle").style("font-size", "10px").text(K.t("límite {peso}", { peso: K.fmt.pct0(LIMITE) }));

    const fila = contenido.append("g").selectAll("g").data(lista).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${M.arriba + (k + 0.5) * PASO})`);
    fila.append("rect").attr("class", "zona").attr("y", -PASO / 2).attr("width", K.ANCHO).attr("height", PASO);
    fila.append("text").attr("x", izquierda - 12).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((m) => K.recortar(nombre(m), 250));
    fila.append("line").attr("class", "recorrido").attr("x1", x(0)).attr("x2", (m) => x(m.cr));
    fila.append("circle").attr("class", "punto").attr("r", 6).attr("cx", (m) => x(m.cr))
      .style("fill", (m) => (m.cr > LIMITE ? "var(--mal)" : "var(--barra)"));
    fila.append("text").attr("class", "valor").attr("x", K.ANCHO).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((m) => `${K.fmt.pct2(m.cr)}${m.cr > LIMITE ? " ✕" : " ✓"}`);
    K.conTooltip(fila, (m) => [nombre(m), [
      { nombre: K.t("Elementos comparados"), valor: m.elementos.length },
      { nombre: K.t("λmáx"), valor: K.es.format(".4f")(m.lambdaMax) },
      { nombre: K.t("IC"), valor: K.es.format(".4f")(m.ci) },
      { nombre: K.t("RC"), valor: K.fmt.pct2(m.cr) }]]);
  }

  const tabla = (d) => ({
    titulo: K.t("Consistencia de las matrices por pares"),
    columnas: [K.t("Matriz"), "n", K.t("λmáx"), K.t("IC"), K.t("RC")],
    filas: d.matrices.map((m) => [nombre(m), m.elementos.length, K.es.format(".4f")(m.lambdaMax),
      K.es.format(".4f")(m.ci), K.fmt.pct2(m.cr)]),
  });

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
