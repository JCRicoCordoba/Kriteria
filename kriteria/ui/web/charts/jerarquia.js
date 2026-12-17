"use strict";
// Jerarquía de criterios: cada bloque mide lo que su peso global.
Kriteria.figuras.jerarquia = (() => {
  const K = Kriteria;
  const ARRIBA = 72, HUECO = 2, MINIMO = 22;
  let svg, contenido;

  function actualizar(d) {
    const raiz = d3.hierarchy(d.jerarquia, (n) => n.hijos);
    const hojas = raiz.leaves();
    raiz.sum((n) => (n.hijos.length ? 0 : n.global));
    const alto = Math.max(260, Math.min(620, hojas.length * 44));
    if (!svg) {
      svg = K.crearSvg("#fig-jerarquia", ARRIBA + alto, "Jerarquía de criterios con sus pesos");
      contenido = svg.append("g");
    }
    K.titular(svg, K.t("Jerarquía de criterios"),
      K.t("La altura de cada bloque es su peso global · debajo del nombre: peso local dentro de su grupo y peso global"));
    contenido.selectChildren().remove();

    const niveles = raiz.height;
    const ancho = K.ANCHO / niveles;
    d3.partition().size([alto, 1])(raiz);
    const principal = (n) => n.ancestors().at(-2).data.id;
    const indice = new Map(d.criterios.map((c, j) => [c.id, j]));
    // Cada nivel se aclara u oscurece hacia la superficie; el color es el del criterio principal.
    const fondo = () => getComputedStyle(document.documentElement).getPropertyValue("--superficie").trim();
    const color = (n) => d3.interpolateRgb(K.colorCriterio(indice.get(principal(n))), fondo())(
      Math.min(0.75, (n.depth - 1) * 0.35));

    const g = contenido.append("g").selectAll("g").data(raiz.descendants().slice(1)).join("g")
      .attr("class", "fila").attr("transform", (n) => `translate(${(n.depth - 1) * ancho},${ARRIBA + n.x0})`);
    // Una hoja ocupa también las columnas que le quedarían vacías a su derecha.
    const w = (n) => (n.children ? ancho : ancho * (niveles - n.depth + 1)) - HUECO;
    const h = (n) => Math.max(0.5, n.x1 - n.x0 - HUECO);
    g.append("rect").attr("width", w).attr("height", h).attr("rx", 3).attr("fill", color);
    g.filter((n) => h(n) >= 12).each(function (n) {
      const dos = h(n) >= MINIMO + 8;
      const tinta = K.tintaSobre(color(n));
      const medio = h(n) / 2;
      const pesos = n.parent.depth === 0 ? K.fmt.pct(n.data.global)
        : `${K.t("local")} ${K.fmt.pct(n.data.local)} · ${K.t("global")} ${K.fmt.pct(n.data.global)}`;
      const texto = d3.select(this).append("text").style("fill", tinta).attr("pointer-events", "none");
      const espacio = w(n) - 20 - (dos ? 0 : K.anchoTexto(pesos, 10) + 12);
      texto.append("tspan").attr("x", 10).attr("y", dos ? medio - 7 : medio).attr("dy", "0.35em")
        .style("font-weight", 600).text(K.recortar(n.data.nombre, espacio, 11, 600));
      const cifra = texto.append("tspan").attr("dy", "0.35em").attr("y", dos ? medio + 8 : medio)
        .style("font-size", "10px").text(pesos);
      if (dos) cifra.attr("x", 10);
      else cifra.attr("x", w(n) - 10 - K.anchoTexto(pesos, 10));
    });
    K.conTooltip(g, (n) => [n.data.nombre, [
      { nombre: K.t("Peso local"), valor: K.fmt.pct2(n.data.local) },
      { nombre: K.t("Peso global"), valor: K.fmt.pct2(n.data.global) }]]);
  }

  const tabla = (d) => ({
    titulo: K.t("Pesos locales y globales"),
    columnas: [K.t("Criterio"), K.t("Peso local"), K.t("Peso global")],
    filas: d3.hierarchy(d.jerarquia, (n) => n.hijos).descendants().slice(1).length
      ? aplanar(d.jerarquia.hijos, 0) : [],
  });
  const aplanar = (nodos, nivel) => nodos.flatMap((n) => [
    [" ".repeat(nivel) + (n.nombre || K.t("(sin nombre)")), K.fmt.pct2(n.local), K.fmt.pct2(n.global)],
    ...aplanar(n.hijos, nivel + 1)]);

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
