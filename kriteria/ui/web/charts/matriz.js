"use strict";
// Matriz de comparación por pares como mapa de calor divergente.
Kriteria.figuras.matriz = (() => {
  const K = Kriteria;
  const CELDA = 38, HUECO = 2, COLUMNA_PESO = 84;
  const M = { arriba: 88, abajo: 4 };
  let svg, contenido;

  // RdBu en escala logarítmica: 1/9 rojo, 1 neutro, 9 azul. En oscuro, el punto
  // neutro es un gris cercano a la superficie en lugar de casi blanco.
  function color(v) {
    const t = Math.max(-1, Math.min(1, Math.log(v) / Math.log(9)));
    if (!K.oscuro()) return d3.interpolateRdBu((t + 1) / 2);
    return d3.interpolateRgb("#383838", d3.interpolateRdBu(t < 0 ? 0.14 : 0.83))(Math.abs(t));
  }

  const elegida = (d) => d.matrices.find((m) => m.id === K.estado.matriz) ?? d.matrices[0];
  const propia = (e) => (e.codigo === e.nombre ? "" : K.recortar(e.codigo, 90, 11, 600));
  const titulo = (m) => {
    if (m.tipo === "alternativas") return K.t("Comparación por pares de las alternativas en «{nombre}»", { nombre: m.nombre });
    if (m.tipo === "escala") return K.t("Comparación por pares de los niveles de «{nombre}»", { nombre: m.nombre });
    return m.id === "objetivo" ? K.t("Matriz de comparación por pares de los criterios")
      : K.t("Comparación por pares de los subcriterios de «{nombre}»", { nombre: m.nombre });
  };

  function actualizar(d) {
    const m = elegida(d);
    if (svg && svg.node().dataset.n !== String(m.elementos.length)) { svg.remove(); svg = undefined; }
    const criterios = m.elementos;
    const n = criterios.length;
    const izquierda = Math.max(150, 12 + d3.max(criterios, (c) => K.anchoTexto(`${K.corto(c)}  ${propia(c)}`, 11, 600)));
    const ancho = Math.min(84, (K.ANCHO - izquierda - COLUMNA_PESO) / n);
    if (!svg) {
      svg = K.crearSvg("#fig-matriz", M.arriba + n * CELDA + M.abajo, "Matriz de comparación por pares");
      svg.node().dataset.n = n;
      contenido = svg.append("g");
    }
    const { lambdaMax, ci, cr } = m;
    const num = K.es.format(".4f");
    K.titular(svg, K.recortar(titulo(m), K.ANCHO - 240, 12, 600),
      `${K.t("λmáx")} ${num(lambdaMax)} · ${K.t("IC")} ${num(ci)} · ${K.t("RC")} ${K.fmt.pct2(cr)} (${cr <= 0.1
        ? K.t("aceptable: el límite es 10 %") : K.t("no aceptable: el límite es 10 %")})`);
    contenido.selectChildren().remove();

    // Leyenda: la escala de Saaty a ambos lados de la igualdad.
    const marcas = [1 / 9, 1 / 7, 1 / 5, 1 / 3, 1, 3, 5, 7, 9];
    const paso = 24, x0 = K.ANCHO - marcas.length * paso;
    const leyenda = contenido.append("g");
    leyenda.selectAll("rect").data(marcas).join("rect").attr("x", (_, i) => x0 + i * paso)
      .attr("y", 18).attr("width", paso - 1).attr("height", 8).attr("fill", color);
    leyenda.append("g").selectAll("text").data(marcas).join("text").attr("class", "secundario")
      .attr("x", (_, i) => x0 + (i + 0.5) * paso - 0.5).attr("y", 38).attr("text-anchor", "middle")
      .style("font-size", "10px").text((v) => (v < 1 ? `1/${Math.round(1 / v)}` : v));
    leyenda.append("text").attr("class", "secundario").attr("x", x0).attr("y", 11)
      .style("font-size", "10px").text(K.t("Menos que la columna"));
    leyenda.append("text").attr("class", "secundario").attr("x", K.ANCHO).attr("y", 11)
      .attr("text-anchor", "end").style("font-size", "10px").text(K.t("Más"));

    const x = (j) => izquierda + j * ancho;
    const y = (i) => M.arriba + i * CELDA;
    const columnas = contenido.append("g");
    columnas.selectAll("text").data(criterios).join("text").attr("class", "valor")
      .attr("x", (_, j) => x(j) + (ancho - HUECO) / 2).attr("y", M.arriba - 10)
      .attr("text-anchor", "middle").text((c) => K.recortar(c.codigo, ancho - 6, 11, 600));
    columnas.append("text").attr("class", "secundario").attr("x", x(n) + COLUMNA_PESO - 14)
      .attr("y", M.arriba - 10).attr("text-anchor", "end").text(K.t("Peso"));
    contenido.append("text").attr("class", "secundario").attr("x", izquierda - 12).attr("y", M.arriba - 10)
      .attr("text-anchor", "end").text(K.t("Fila frente a columna"));

    const filas = contenido.append("g").selectAll("g").data(criterios).join("g")
      .attr("transform", (_, i) => `translate(0,${y(i)})`);
    const rotulo = filas.append("text").attr("x", izquierda - 12).attr("y", (CELDA - HUECO) / 2)
      .attr("dy", "0.35em").attr("text-anchor", "end");
    rotulo.append("tspan").text((c) => `${K.corto(c)} `);
    rotulo.append("tspan").attr("class", "valor").text(propia);
    filas.append("text").attr("class", "valor").attr("x", x(n) + COLUMNA_PESO - 14)
      .attr("y", (CELDA - HUECO) / 2).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((c) => K.fmt.pct2(c.peso));

    const celdas = filas.selectAll("g.celda").data((a, i) => criterios.map((b, j) => ({
      a, b, i, j, v: m.valores[i][j], texto: m.textos[i][j],
    }))).join("g").attr("class", "celda");
    celdas.append("rect").attr("x", (c) => x(c.j)).attr("width", ancho - HUECO)
      .attr("height", CELDA - HUECO).attr("rx", 2).attr("fill", (c) => color(c.v));
    celdas.append("text").attr("x", (c) => x(c.j) + (ancho - HUECO) / 2).attr("y", (CELDA - HUECO) / 2)
      .attr("dy", "0.35em").attr("text-anchor", "middle").attr("pointer-events", "none")
      .style("font-size", "12px").style("fill", (c) => K.tintaSobre(color(c.v))).text((c) => c.texto);
    K.conTooltip(celdas, (c) => {
      const par = { a: c.a.codigo, b: c.b.codigo };
      const frase = c.v > 1 ? K.t("{a} se prefiere a {b}", par) : c.v < 1 ? K.t("{b} se prefiere a {a}", par)
        : K.t("{a} y {b} igualan", par);
      return [c.i === c.j ? c.a.nombre : frase, [{ nombre: K.t("Juicio"), valor: c.texto }]];
    });
  }

  function tabla(d) {
    const m = elegida(d);
    return {
      titulo: titulo(m),
      columnas: ["", ...m.elementos.map((c) => c.codigo), K.t("Peso")],
      filas: m.elementos.map((c, i) => [c.nombre, ...m.textos[i], K.fmt.pct2(c.peso)]),
    };
  }

  return { actualizar, tabla, color, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
