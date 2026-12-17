"use strict";
// Barras horizontales ordenadas: ranking de alternativas y pesos de los criterios.
Kriteria.crearBarras = (opciones) => {
  // opciones: selector, etiqueta, elementos(d) -> [{id, nombre, valor, color}],
  // titulo(d), subtitulo(d), tooltip(d, elemento) -> [título, filas], tabla(d)
  const K = Kriteria;
  const PASO = 34, GROSOR = 24;
  const M = { arriba: 64, derecha: 48, abajo: 6, izquierda: 160 };
  let svg, x, ejeX, filas, ultimoOrden = "", datos;

  function trazoBarra(w) { // extremo redondeado, recto en la base
    const r = Math.min(4, w / 2);
    return `M0,0H${w - r}a${r},${r} 0 0 1 ${r},${r}V${GROSOR - r}a${r},${r} 0 0 1 ${-r},${r}H0Z`;
  }
  const cabeDentro = (valor) => x(valor) - x(0) > K.anchoTexto(K.fmt.pct(valor), 11, 600) + 16;
  const xEtiqueta = (valor) => x(valor) - x(0) + (cabeDentro(valor) ? -8 : 6);

  function crear(elementos) {
    const alto = M.arriba + PASO * elementos.length + M.abajo;
    M.izquierda = Math.max(160, 26 + d3.max(elementos, (e) => K.anchoTexto(e.rotulo)));
    svg = K.crearSvg(opciones.selector, alto, opciones.etiqueta);
    x = d3.scaleLinear().range([M.izquierda, K.ANCHO - M.derecha]);
    ejeX = svg.append("g").attr("class", "eje").attr("transform", `translate(0,${M.arriba - 6})`);
    filas = svg.append("g");
    svg.append("line").attr("class", "base")
      .attr("x1", M.izquierda).attr("x2", M.izquierda)
      .attr("y1", M.arriba - 6).attr("y2", alto - M.abajo);
  }

  function actualizar(d, { duracion = K.DURACION } = {}) {
    const elementos = opciones.elementos(d);
    if (!svg) crear(elementos);
    datos = d;
    const orden = d3.sort(elementos, (e) => -e.valor);
    const posicion = new Map(orden.map((e, k) => [e.id, k]));
    // El dominio crece a saltos para que el eje no baile mientras se arrastra.
    x.domain([0, Math.max(0.3, Math.ceil(orden[0].valor * 10 - 1e-9) / 10)]);

    K.titular(svg, opciones.titulo(d), opciones.subtitulo(d));

    const t = svg.transition("valor").duration(duracion);
    ejeX.transition(t).call(d3.axisTop(x).ticks(6).tickFormat(K.fmt.pct0)
      .tickSize(-(PASO * orden.length + 6)).tickPadding(6))
      .call((g) => g.select(".domain").remove());

    const y = (e) => M.arriba + posicion.get(e.id) * PASO + (PASO - GROSOR) / 2;
    const union = filas.selectAll("g.fila").data(elementos, (e) => e.id)
      .join((entra) => {
        const g = entra.append("g").attr("class", "fila")
          .attr("transform", (e) => `translate(${M.izquierda},${y(e)})`);
        g.append("rect").attr("class", "zona").attr("x", -M.izquierda)
          .attr("y", -(PASO - GROSOR) / 2).attr("width", K.ANCHO).attr("height", PASO);
        g.append("path").attr("class", "barra").attr("d", trazoBarra(0));
        g.append("circle").attr("r", 4).attr("cx", -12).attr("cy", GROSOR / 2)
          .style("fill", (e) => e.color);
        g.append("text").attr("class", "nombre").attr("x", -22).attr("y", GROSOR / 2)
          .attr("dy", "0.35em").attr("text-anchor", "end").text((e) => e.rotulo);
        g.append("text").attr("class", "valor").attr("x", 6).attr("y", GROSOR / 2)
          .attr("dy", "0.35em").each(function () { this._valor = 0; });
        return K.conTooltip(g, (e) => opciones.tooltip(datos, e));
      });
    union.attr("aria-label", (e) => `${e.nombre}: ${K.fmt.pct(e.valor)}`);

    union.select(".barra").transition(t).attr("d", (e) => trazoBarra(x(e.valor) - x(0)));
    union.select(".valor").transition(t)
      .attr("x", (e) => xEtiqueta(e.valor))
      .tween("texto", function (e) {
        const entre = d3.interpolateNumber(this._valor, e.valor);
        return (u) => {
          this._valor = entre(u);
          this.textContent = K.fmt.pct(this._valor);
          const dentro = cabeDentro(this._valor);
          this.classList.toggle("dentro", dentro);
          this.setAttribute("text-anchor", dentro ? "end" : "start");
        };
      });

    // El cambio de puesto va aparte: no se reinicia en cada paso del arrastre.
    const clave = orden.map((e) => e.id).join();
    if (clave !== ultimoOrden || duracion === 0) {
      ultimoOrden = clave;
      union.transition("orden").duration(duracion === 0 ? 0 : K.DURACION)
        .attr("transform", (e) => `translate(${M.izquierda},${y(e)})`);
    }
  }

  return { actualizar, tabla: opciones.tabla, svg: () => svg.node(),
           reiniciar() { svg?.remove(); svg = undefined; ultimoOrden = ""; } };
};
