"use strict";
// Con qué frecuencia queda cada alternativa en cada puesto. Lo usan Monte Carlo y SMAA.
Kriteria.puestos = (() => {
  const K = Kriteria;
  const PUESTOS = 4; // los siguientes se suman en el último tramo
  // Tonos y no opacidades: impresos en gris, los puestos siguen distinguiéndose.
  const TONOS = ["--puesto-1", "--puesto-2", "--puesto-3", "--puesto-4"];
  const relleno = (k) => `var(${TONOS[k]})`;
  // Casi siempre no es siempre: 99,97 % no se redondea a 100 %.
  const frecuencia = (v) => (v < 1 && v >= 0.9995 ? `> ${K.fmt.pct(0.999)}` : K.fmt.pct(v));

  const tramos = (puestos) => {
    const p = puestos.slice(0, PUESTOS);
    if (puestos.length > PUESTOS) p[PUESTOS - 1] = d3.sum(puestos.slice(PUESTOS - 1));
    let x0 = 0;
    return p.map((valor, k) => { const t = { k, valor, x0 }; x0 += valor; return t; });
  };
  const rotulo = (k, total) => (k === PUESTOS - 1 && total > PUESTOS
    ? K.t("Puesto {n} o peor", { n: k + 1 }) : K.t("Puesto {n}", { n: k + 1 }));

  // Barras apiladas en g, con título y leyenda. y(k): borde superior de la fila k.
  function dibujar(g, { alternativas, orden, ancho, grosor, y }) {
    const n = alternativas.length;
    g.append("text").attr("class", "valor").attr("y", 60).text(K.t("Puesto en que queda"));
    const leyenda = g.append("g").attr("transform", "translate(0,66)");
    let lx = 0;
    for (const { k } of tramos(alternativas[0].puestos)) {
      const e = leyenda.append("g").attr("transform", `translate(${lx},0)`);
      e.append("rect").attr("width", 9).attr("height", 9).attr("rx", 2).style("fill", relleno(k));
      e.append("text").attr("class", "secundario").attr("x", 13).attr("y", 9).style("font-size", "10px")
        .text(rotulo(k, n));
      lx += 25 + K.anchoTexto(rotulo(k, n), 10);
    }
    const w = d3.scaleLinear([0, 1], [0, ancho]);
    const barra = g.append("g").selectAll("g").data(orden).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${y(k)})`);
    const tramo = barra.selectAll("g").data((i) => tramos(alternativas[i].puestos).filter((t) => t.valor > 0)).join("g")
      .attr("transform", (t) => `translate(${w(t.x0)},0)`);
    tramo.append("rect").attr("height", grosor).attr("width", (t) => Math.max(0.5, w(t.valor) - 1))
      .style("fill", (t) => relleno(t.k));
    // La cifra va dentro de cada tramo en que quepa, con la tinta que más contraste.
    // Con un decimal si cabe; si no, redondeada; si tampoco, sin cifra (está en el tooltip).
    const cabe = (texto, t) => w(t.valor) - 1 >= K.anchoTexto(texto, 11, 600) + 10;
    const cifra = (t) => [frecuencia(t.valor), K.fmt.pct0(t.valor)].find((texto) => cabe(texto, t)) ?? "";
    const holgado = (t) => cabe(frecuencia(t.valor), t) && w(t.valor) >= 54;
    tramo.filter((t) => cifra(t)).append("text").attr("class", "valor")
      .attr("x", (t) => (holgado(t) ? 6 : (w(t.valor) - 1) / 2))
      .attr("text-anchor", (t) => (holgado(t) ? "start" : "middle"))
      .attr("y", grosor / 2).attr("dy", "0.35em")
      .style("fill", (t) => K.tintaSobre(K.tono(TONOS[t.k]))).text(cifra);
    return barra;
  }

  // Nombres a la izquierda, con el color de cada alternativa.
  function nombres(g, d, { orden, izquierda, grosor, y }) {
    const e = g.append("g").selectAll("g").data(orden).join("g")
      .attr("transform", (_, k) => `translate(0,${y(k) + grosor / 2})`);
    e.append("circle").attr("r", 4).attr("cx", izquierda - 12).style("fill", K.colorAlternativa);
    e.append("text").attr("x", izquierda - 22).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((i) => K.corto(d.alternativas[i]));
  }

  return { dibujar, nombres, frecuencia };
})();
