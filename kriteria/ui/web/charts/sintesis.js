"use strict";
// Las dos síntesis, lado a lado: distributiva, ideal normalizada y rendimiento ideal.
Kriteria.figuras.sintesis = (() => {
  const K = Kriteria;
  const PASO = 34, GROSOR = 20, HUECO = 28, VALOR = 52;
  const M = { arriba: 92, abajo: 8 };
  const PANELES = [
    { campo: "distributivo", titulo: "Distributiva", nota: "suma 100 %" },
    { campo: "ideal", titulo: "Ideal, normalizada", nota: "suma 100 %" },
    { campo: "rendimiento", titulo: "Ideal, rendimiento", nota: "100 %: la mejor en todo" },
  ];
  let svg, contenido;

  function actualizar(d) {
    const orden = d3.sort(d3.range(d.alternativas.length), (i) => -d.alternativas[i][d.modo]);
    if (!svg) {
      svg = K.crearSvg("#fig-sintesis", M.arriba + PASO * orden.length + M.abajo, "Comparación de las dos síntesis");
      contenido = svg.append("g");
    }
    const lider = (campo) => d3.greatest(d.alternativas, (a) => a[campo]);
    const puestos = (campo) => d3.sort(d.alternativas, (a) => -a[campo]).map((a) => a.id).join();
    const mismo = puestos("distributivo") === puestos("ideal");
    K.titular(svg, mismo ? K.t("Las dos síntesis ordenan igual las alternativas")
      : lider("distributivo").id === lider("ideal").id
        ? K.t("Las dos síntesis coinciden en la ganadora, pero no en todo el orden")
        : K.t("La ganadora depende de la síntesis elegida"),
    K.t("La distributiva reparte cada criterio entre todas; la ideal compara con la mejor de cada criterio"));
    contenido.selectChildren().remove();

    const izquierda = 26 + d3.max(d.alternativas, (a) => K.anchoTexto(K.corto(a)));
    const ancho = (K.ANCHO - izquierda - HUECO * 2) / 3;
    const y = (k) => M.arriba + k * PASO;
    const nombres = contenido.append("g").selectAll("g").data(orden).join("g")
      .attr("transform", (_, k) => `translate(0,${y(k) + GROSOR / 2})`);
    nombres.append("circle").attr("r", 4).attr("cx", izquierda - 12).style("fill", K.colorAlternativa);
    nombres.append("text").attr("x", izquierda - 22).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((i) => K.corto(d.alternativas[i]));

    const panel = contenido.append("g").selectAll("g").data(PANELES).join("g")
      .attr("transform", (_, k) => `translate(${izquierda + k * (ancho + HUECO)},0)`);
    panel.append("text").attr("class", "valor").attr("y", 62).text((p) => K.t(p.titulo));
    panel.append("text").attr("class", "secundario").attr("y", 77).style("font-size", "10px").text((p) => K.t(p.nota));
    panel.each(function (p) {
      // Las dos normalizadas comparten escala para poder compararlas.
      const maximo = p.campo === "rendimiento" ? 1
        : d3.max(d.alternativas, (a) => Math.max(a.distributivo, a.ideal));
      const x = d3.scaleLinear([0, maximo], [0, ancho - VALOR]);
      const fila = d3.select(this).selectAll("g").data(orden).join("g").attr("class", "fila")
        .attr("transform", (_, k) => `translate(0,${y(k)})`);
      fila.append("rect").attr("class", "barra").attr("height", GROSOR).attr("rx", 2)
        .attr("width", (i) => x(d.alternativas[i][p.campo]));
      fila.append("text").attr("class", "valor").attr("y", GROSOR / 2).attr("dy", "0.35em")
        .attr("x", (i) => x(d.alternativas[i][p.campo]) + 6).text((i) => K.fmt.pct(d.alternativas[i][p.campo]));
      d3.select(this).append("line").attr("class", "base").attr("y1", y(0) - 6).attr("y2", y(orden.length) - 4);
      K.conTooltip(fila, (i) => [d.alternativas[i].nombre, PANELES.map((q) => ({
        nombre: K.t(q.titulo), valor: K.fmt.pct2(d.alternativas[i][q.campo]) }))]);
    });
  }

  const tabla = (d) => ({
    titulo: K.t("Prioridades según la síntesis"),
    columnas: [K.t("Alternativa"), ...PANELES.map((p) => K.t(p.titulo))],
    filas: d3.sort(d.alternativas, (a) => -a[d.modo])
      .map((a) => [a.nombre, ...PANELES.map((p) => K.fmt.pct2(a[p.campo]))]),
  });

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
