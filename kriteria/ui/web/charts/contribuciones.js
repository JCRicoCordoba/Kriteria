"use strict";
// Aporte de cada criterio a la prioridad de cada alternativa: barras apiladas.
Kriteria.figuras.contribuciones = (() => {
  const K = Kriteria;
  const PASO = 48, GROSOR = 34, HUECO = 2;
  const M = { arriba: 0, derecha: 64, abajo: 34, izquierda: 160 };
  const puntos = (v) => K.es.format(".1f")(v * 100);
  let svg, x, ejeX, filas, alto, datos;

  function crear(d) {
    const leyenda = K.disponerLeyenda(d.criterios.map((c, j) => ({
      color: K.colorCriterio(j), texto: c.codigo === c.nombre ? c.nombre : `${c.codigo} · ${c.nombre}`,
    })));
    M.arriba = 44 + leyenda.alto + 12;
    M.izquierda = Math.max(160, 16 + d3.max(d.alternativas, (a) => K.anchoTexto(K.corto(a))));
    alto = M.arriba + PASO * d.alternativas.length + M.abajo;
    svg = K.crearSvg("#fig-contribuciones", alto, "Aporte de cada criterio a cada alternativa");
    leyenda.dibujar(svg.append("g").attr("transform", "translate(0,44)"));
    x = d3.scaleLinear().range([M.izquierda, K.ANCHO - M.derecha]);
    ejeX = svg.append("g").attr("class", "eje").attr("transform", `translate(0,${alto - M.abajo})`);
    filas = svg.append("g");
    svg.append("line").attr("class", "base").attr("x1", M.izquierda).attr("x2", M.izquierda)
      .attr("y1", M.arriba).attr("y2", alto - M.abajo);
  }

  function actualizar(d, { duracion = K.DURACION } = {}) {
    if (!svg) crear(d);
    datos = d;
    const orden = d3.sort(d.alternativas, (a) => -a.prioridad);
    const posicion = new Map(orden.map((a, k) => [a.id, k]));
    x.domain([0, Math.max(0.3, Math.ceil(orden[0].prioridad * 10 - 1e-9) / 10)]);
    K.titular(svg, K.t("Aporte de cada criterio a la prioridad global"),
      K.t("Puntos porcentuales; la suma de cada barra es la prioridad de la alternativa") + K.explorado(d));

    const t = svg.transition("aportes").duration(duracion);
    ejeX.transition(t).call(d3.axisBottom(x).ticks(6).tickFormat(K.fmt.pct0)
      .tickSize(-PASO * orden.length).tickPadding(8)).call((g) => g.select(".domain").remove());

    const g = filas.selectAll("g.alternativa").data(d.alternativas, (a) => a.id).join((e) => {
      const nuevo = e.append("g").attr("class", "alternativa")
        .attr("transform", (a) => `translate(0,${M.arriba + posicion.get(a.id) * PASO})`);
      nuevo.append("text").attr("x", M.izquierda - 12).attr("y", PASO / 2).attr("dy", "0.35em")
        .attr("text-anchor", "end").text(K.corto);
      nuevo.append("text").attr("class", "valor total halo").attr("y", PASO / 2).attr("dy", "0.35em")
        .attr("x", M.izquierda);
      return nuevo;
    });
    g.transition(t).attr("transform", (a) => `translate(0,${M.arriba + posicion.get(a.id) * PASO})`);
    g.select(".total").text((a) => K.fmt.pct(a.prioridad))
      .transition(t).attr("x", (a) => x(a.prioridad) + 8);

    const tramos = g.selectAll("g.tramo").data((a) => {
      const acumulado = d3.cumsum(a.aportes);
      return a.aportes.map((v, j) => ({ j, v, x0: acumulado[j] - v, alternativa: a }));
    }).join((e) => {
      const nuevo = e.append("g").attr("class", "tramo");
      nuevo.append("rect").attr("y", (PASO - GROSOR) / 2).attr("height", GROSOR)
        .attr("x", x(0)).attr("width", 0).attr("fill", (s) => K.colorCriterio(s.j));
      const texto = nuevo.append("text").attr("text-anchor", "middle").attr("pointer-events", "none")
        .attr("y", PASO / 2).attr("x", x(0))
        .style("fill", (s) => K.tintaSobre(K.colorCriterio(s.j))).style("font-size", "10px");
      texto.append("tspan").attr("class", "codigo").attr("dy", "-0.25em").style("font-weight", 600);
      texto.append("tspan").attr("class", "cifra").attr("dy", "1.15em");
      return K.conTooltip(nuevo, (s) => [s.alternativa.nombre, [
        { color: K.colorCriterio(s.j), nombre: datos.criterios[s.j].nombre, valor: K.fmt.pct2(s.v) },
        { nombre: K.t("Peso del criterio"), valor: K.fmt.pct2(datos.criterios[s.j].peso) },
        { nombre: K.t("Parte de la prioridad"), valor: K.fmt.pct(s.v / s.alternativa.prioridad) },
      ]]);
    });
    const ancho = (s) => Math.max(0, x(s.x0 + s.v) - x(s.x0) - HUECO);
    const centro = (s) => x(s.x0) + ancho(s) / 2;
    tramos.select("rect").transition(t).attr("x", (s) => x(s.x0)).attr("width", ancho);
    const codigo = (s) => d.criterios[s.j].codigo;
    // Código y cifra si caben los dos; si no, solo la cifra; si tampoco, queda el tooltip.
    const cabeCifra = (s) => ancho(s) >= 3 + K.anchoTexto(puntos(s.v), 10);
    const cabe = (s) => cabeCifra(s) && ancho(s) >= 4 + K.anchoTexto(codigo(s), 10, 600);
    tramos.select("text").transition(t).attr("x", centro);
    tramos.select(".codigo").text((s) => (cabe(s) ? codigo(s) : "")).transition(t).attr("x", centro);
    tramos.select(".cifra").text((s) => (cabeCifra(s) ? puntos(s.v) : ""))
      .attr("dy", (s) => (cabe(s) ? "1.15em" : "0.35em")).transition(t).attr("x", centro);
  }

  return { actualizar, tabla: (d) => K.figuras.ranking.tabla(d), svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
