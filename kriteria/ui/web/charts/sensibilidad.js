"use strict";
// Figura b) Sensibilidad por gradiente: una línea por alternativa.
Kriteria.figuras.sensibilidad = (() => {
  const K = Kriteria;
  const ALTO = 380;
  const M = { arriba: 66, derecha: 178, abajo: 40, izquierda: 44 };
  const x = d3.scaleLinear([0, 1], [M.izquierda, K.ANCHO - M.derecha]);
  const y = d3.scaleLinear().range([ALTO - M.abajo, M.arriba]);
  let svg, ejeY, capas, peso, cursor, datos, alCambiarPeso = () => {};

  // El margen derecho deja sitio al rótulo más largo del final de las líneas.
  function margenDerecho(d) {
    const largo = d3.max(d.alternativas, (a) => K.anchoTexto(`${K.rotulo(a)}  ${K.fmt.pct(1)}`)) ?? 0;
    return Math.round(Math.min(340, Math.max(120, 22 + largo + 8)));
  }

  function crear(d) {
    M.derecha = margenDerecho(d);
    x.range([M.izquierda, K.ANCHO - M.derecha]);
    svg = K.crearSvg("#fig-sensibilidad", ALTO, "Sensibilidad de las prioridades al peso de un criterio");
    ejeY = svg.append("g").attr("class", "eje").attr("transform", `translate(${M.izquierda},0)`);
    svg.append("g").attr("class", "eje").attr("transform", `translate(0,${ALTO - M.abajo})`)
      .call(d3.axisBottom(x).ticks(10).tickFormat(K.fmt.pct0).tickSize(0).tickPadding(8))
      .call((g) => g.select(".domain").remove());
    svg.append("line").attr("class", "base").attr("x1", x(0)).attr("x2", x(1))
      .attr("y1", ALTO - M.abajo).attr("y2", ALTO - M.abajo);
    svg.append("text").attr("class", "secundario rotulo-x").attr("x", x(1)).attr("y", ALTO - 6)
      .attr("text-anchor", "end");

    cursor = svg.append("line").attr("class", "cursor no-exportar").attr("visibility", "hidden")
      .attr("y1", M.arriba).attr("y2", ALTO - M.abajo);
    capas = {
      lineas: svg.append("g"), guias: svg.append("g"), finales: svg.append("g"),
      etiquetas: svg.append("g"),
    };
    peso = svg.append("g");
    peso.append("line").attr("class", "peso-actual").attr("y1", M.arriba - 8).attr("y2", ALTO - M.abajo);
    peso.append("circle").attr("class", "asa").attr("r", 5).attr("cy", M.arriba - 8);
    peso.append("text").attr("class", "valor halo").attr("y", M.arriba - 18);

    const zona = svg.append("rect").attr("class", "zona arrastrable no-exportar")
      .attr("x", x(0) - 8).attr("y", M.arriba - 26).attr("width", x(1) - x(0) + 16)
      .attr("height", ALTO - M.abajo - M.arriba + 26);
    const aPeso = (px) => Math.round(Math.max(0, Math.min(1, x.invert(px))) * 200) / 200;
    zona.call(d3.drag().container(svg.node())
      .on("start drag", (ev) => {
        ocultarCursor();
        alCambiarPeso(aPeso(ev.x), true);
      })
      .on("end", (ev) => alCambiarPeso(aPeso(ev.x), false)));
    zona.on("pointermove", (ev) => {
      if (ev.buttons) return;
      const w = Math.max(0, Math.min(1, x.invert(d3.pointer(ev)[0])));
      const { pesos, series } = datos.sensibilidad;
      const k = d3.bisectCenter(pesos, w);
      cursor.attr("visibility", "visible").attr("x1", x(pesos[k])).attr("x2", x(pesos[k]));
      const filas = series.map((s, i) => ({
        color: K.colorAlternativa(i), nombre: datos.alternativas[i].nombre, v: s.valores[k],
        valor: K.fmt.pct(s.valores[k]),
      }));
      K.tooltip.mostrar(ev.clientX, ev.clientY, K.t("Con un peso del {peso}", { peso: K.fmt.pct0(pesos[k]) }),
        d3.sort(filas, (f) => -f.v));
    }).on("pointerleave", ocultarCursor);
    capas.cruces = svg.append("g"); // por encima de la zona para tener su propio tooltip
  }

  function ocultarCursor() {
    cursor.attr("visibility", "hidden");
    K.tooltip.ocultar();
  }

  function moverPeso(w) {
    peso.attr("transform", `translate(${x(w)},0)`);
    const derecha = w > 0.85;
    peso.select("text").attr("x", derecha ? -10 : 10).attr("dy", "1em")
      .attr("text-anchor", derecha ? "end" : "start").text(`${K.t("Peso")} ${K.fmt.pct(w)}`);
  }

  function actualizar(d, { duracion = K.DURACION, soloPeso = false } = {}) {
    if (!svg) { crear(d); soloPeso = false; }
    datos = d;
    const criterio = d.explorables.find((c) => c.id === d.criterioActivo);
    moverPeso(d.peso);
    if (soloPeso) return; // al arrastrar, las curvas no cambian

    K.titular(svg, K.t("Sensibilidad al peso de «{criterio}»", { criterio: criterio.nombre }),
      K.t("Prioridad global · los demás criterios conservan su proporción · ● cambia el primer puesto · ○ otro empate"));
    svg.select(".rotulo-x").text(K.t("Peso de {criterio} →", { criterio: K.recortar(criterio.nombre, 500) }));

    const series = d.sensibilidad.series.map((s, i) => ({ ...s, i, nombre: K.rotulo(d.alternativas[i]) }));
    const maximo = d3.max(series, (s) => d3.max(s.valores));
    y.domain([0, Math.ceil(maximo * 10 - 1e-9) / 10]);
    const t = svg.transition("curvas").duration(duracion);
    ejeY.transition(t).call(d3.axisLeft(y).ticks(6).tickFormat(K.fmt.pct0)
      .tickSize(-(x(1) - x(0))).tickPadding(8))
      .call((g) => g.select(".domain").remove());

    const linea = d3.line((_, k) => x(d.sensibilidad.pesos[k]), (v) => y(v));
    capas.lineas.selectAll("path").data(series, (s) => s.id)
      .join((e) => e.append("path").attr("class", "linea").attr("d", (s) => linea(s.valores)))
      .style("stroke", (s) => K.colorAlternativa(s.i))
      .transition(t).attr("d", (s) => linea(s.valores));

    const finales = K.separar(
      series.map((s) => ({ ...s, v: s.valores.at(-1), y: y(s.valores.at(-1)) })), 15, ALTO - M.abajo);
    capas.finales.selectAll("circle").data(finales, (s) => s.id)
      .join((e) => e.append("circle").attr("class", "punto").attr("r", 5).attr("cx", x(1)).attr("cy", (s) => s.y))
      .style("fill", (s) => K.colorAlternativa(s.i))
      .transition(t).attr("cy", (s) => s.y);
    const guia = (s) => `M${x(1) + 7},${s.y}L${x(1) + 18},${s.yEt}`;
    capas.guias.selectAll("path").data(finales, (s) => s.id)
      .join((e) => e.append("path").attr("class", "guia").attr("d", guia))
      .transition(t).attr("d", guia);
    const etiquetas = capas.etiquetas.selectAll("text").data(finales, (s) => s.id)
      .join((e) => e.append("text").attr("x", x(1) + 22).attr("dy", "0.35em").attr("y", (s) => s.yEt));
    etiquetas.text((s) => `${s.nombre}  ${K.fmt.pct(s.v)}`).transition(t).attr("y", (s) => s.yEt);

    const nombre = new Map(d.alternativas.map((a) => [a.id, a.nombre]));
    const cruces = capas.cruces.selectAll("g").data(d.sensibilidad.cruces, (c) => `${c.a}|${c.b}`)
      .join((e) => {
        const g = e.append("g").attr("opacity", 0)
          .attr("transform", (c) => `translate(${x(c.peso)},${y(c.prioridad)})`);
        g.append("circle").attr("class", "zona no-exportar").attr("r", 12);
        g.append("circle").attr("class", "cruce").attr("r", 4);
        g.append("text").attr("class", "valor halo").attr("y", -11).attr("text-anchor", "middle");
        return K.conTooltip(g, (c) => [
          K.t("Empate con un peso del {peso}", { peso: K.fmt.pct(c.peso) }),
          [{ nombre: nombre.get(c.a), valor: K.fmt.pct(c.prioridad) },
           { nombre: nombre.get(c.b), valor: K.fmt.pct(c.prioridad) }],
        ]);
      });
    cruces.select(".cruce").classed("lider", (c) => c.cambiaLider).attr("r", (c) => (c.cambiaLider ? 5 : 4));
    cruces.select("text").text((c) => (c.cambiaLider ? K.fmt.pct(c.peso) : ""));
    cruces.transition(t).attr("opacity", 1)
      .attr("transform", (c) => `translate(${x(c.peso)},${y(c.prioridad)})`);
  }

  function tabla(d) {
    const pasos = d3.range(0, 101, 10);
    const criterio = d.explorables.find((c) => c.id === d.criterioActivo);
    return {
      titulo: K.t("Prioridad según el peso de «{criterio}»", { criterio: criterio.nombre }),
      columnas: [K.t("Alternativa"), ...pasos.map((p) => K.fmt.pct0(p / 100))],
      filas: d.sensibilidad.series.map((s, i) =>
        [d.alternativas[i].nombre, ...pasos.map((p) => K.fmt.pct(s.valores[p]))]),
    };
  }

  return { actualizar, tabla, svg: () => svg.node(),
           reiniciar() { svg?.remove(); svg = undefined; }, alCambiarPeso: (f) => { alCambiarPeso = f; } };
})();
