"use strict";
// Ventajas cruzadas (cuerdas dirigidas): lo que cada alternativa saca a cada otra en los criterios
// en que es mejor. La diferencia entre la ida y la vuelta de un par es su diferencia de prioridad.
Kriteria.figuras.ventajas = (() => {
  const K = Kriteria, R = Kriteria.relaciones;
  const ARRIBA = 56, RADIO = 184, GROSOR = 14, PANEL = 520, FILA = 44, ABAJO = 12;
  const cx = RADIO + 90;
  let svg, contenido;

  function titulo(d, matriz) {
    const n = d.alternativas.length;
    let mejor = null;
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const m = Math.min(matriz[i][j], matriz[j][i]);
        if (m > 1e-9 && (!mejor || m > mejor.m)) mejor = { i, j, m };
      }
    }
    if (!mejor) return K.t("Ninguna alternativa compensa sus desventajas: cada una es mejor o igual que las que tiene detrás en todos los criterios");
    const [a, b] = d.alternativas[mejor.i].prioridad >= d.alternativas[mejor.j].prioridad ? [mejor.i, mejor.j] : [mejor.j, mejor.i];
    return K.t("El duelo más compensado: {a} saca {x} a {b} y {b} le devuelve {y}", {
      a: d.alternativas[a].codigo, b: d.alternativas[b].codigo, x: R.pp(matriz[a][b]), y: R.pp(matriz[b][a]) });
  }

  function actualizar(d) {
    const n = d.alternativas.length;
    const orden = d3.sort(d3.range(n), (i) => -d.alternativas[i].prioridad);
    const pares = orden.flatMap((i, k) => orden.slice(k + 1).map((j) => [i, j]));
    const alto = Math.max(ARRIBA + 2 * RADIO + 64, ARRIBA + 40 + pares.length * FILA) + ABAJO;
    if (!svg) {
      svg = K.crearSvg("#fig-ventajas", alto, "Ventajas cruzadas entre alternativas");
      contenido = svg.append("g");
    }
    const { matriz, detalle } = R.ventajas(d);
    K.titular(svg, titulo(d, matriz),
      K.t("Banda de A a B: lo que A saca a B en los criterios en que es mejor · la diferencia entre ida y vuelta es la diferencia de prioridad")
      + K.explorado(d));
    contenido.selectChildren().remove();
    const cy = ARRIBA + 40 + RADIO;
    const g = contenido.append("g").attr("transform", `translate(${cx},${cy})`);
    const total = d3.sum(matriz.flat());

    if (total < 1e-9) {
      g.append("text").attr("class", "secundario").attr("text-anchor", "middle")
        .text(K.t("Las alternativas empatan en todos los criterios"));
    } else {
      const cuerdas = d3.chordDirected().padAngle(0.05).sortSubgroups(d3.descending).sortChords(d3.descending)(matriz);
      const interior = RADIO - GROSOR;
      const cinta = d3.ribbonArrow().radius(interior - 1).padAngle(1 / interior).headRadius(10);
      const bandas = g.append("g").selectAll("path").data(cuerdas).join("path").attr("class", "cuerda")
        .attr("d", cinta).style("fill", (c) => K.colorAlternativa(c.source.index));
      K.conTooltip(bandas, (c) => {
        const [i, j] = [c.source.index, c.target.index];
        return [`${d.alternativas[i].nombre} → ${d.alternativas[j].nombre}`, [
          { color: K.colorAlternativa(i), nombre: K.t("Ventaja sumada"), valor: K.fmt.pct2(matriz[i][j]) },
          ...d3.sort(detalle[i][j], (e) => -e.v).slice(0, 6).map((e) => ({
            color: K.colorCriterio(d.hojas[e.h].principal), nombre: d.hojas[e.h].nombre, valor: K.fmt.pct2(e.v) }))]];
      });
      const arco = d3.arc().innerRadius(interior).outerRadius(RADIO);
      const grupos = g.append("g").selectAll("g").data(cuerdas.groups).join("g").attr("class", "fila");
      grupos.append("path").attr("d", arco).style("fill", (s) => K.colorAlternativa(s.index));
      K.conTooltip(grupos, (s) => [d.alternativas[s.index].nombre, [
        { nombre: K.t("Prioridad"), valor: K.fmt.pct2(d.alternativas[s.index].prioridad) },
        { nombre: K.t("Ventajas sobre las demás"), valor: K.fmt.pct2(d3.sum(matriz[s.index])) },
        { nombre: K.t("Ventajas de las demás sobre ella"), valor: K.fmt.pct2(d3.sum(matriz, (f) => f[s.index])) }]])
        .on("pointerenter focus", (_, s) => bandas.classed("atenuada", (c) => c.source.index !== s.index && c.target.index !== s.index))
        .on("pointerleave blur", () => bandas.classed("atenuada", false));

      // Nombres fuera del círculo, separados en vertical a cada lado.
      const puntos = cuerdas.groups.filter((s) => s.endAngle > s.startAngle).map((s) => {
        const a = (s.startAngle + s.endAngle) / 2;
        return { i: s.index, a, derecha: a < Math.PI, x: (RADIO + 10) * Math.sin(a), y: -(RADIO + 10) * Math.cos(a) };
      });
      for (const lado of [true, false]) {
        const colocados = K.separar(puntos.filter((p) => p.derecha === lado), 15, RADIO + 40);
        g.append("g").selectAll("text").data(colocados).join("text")
          .attr("x", (p) => p.x + (lado ? 2 : -2)).attr("y", (p) => p.yEt).attr("dy", "0.35em")
          .attr("text-anchor", lado ? "start" : "end").style("font-weight", 600)
          .text((p) => R.nombres(d.alternativas, 84, 11, 600)(d.alternativas[p.i]));
      }
    }

    // Panel: cada par con lo que saca la que va delante y lo que le devuelve la otra.
    const maximo = d3.max(matriz.flat()) || 1;
    const ancho = K.ANCHO - PANEL - 80;
    const x = d3.scaleLinear([0, maximo], [0, ancho]);
    const panel = contenido.append("g").attr("transform", `translate(${PANEL},${ARRIBA + 24})`);
    panel.append("text").attr("class", "secundario").text(K.t("Cada par: lo que saca la primera y lo que devuelve la segunda"));
    const fila = panel.selectAll("g.par").data(pares).join("g").attr("class", "par fila")
      .attr("transform", (_, k) => `translate(0,${24 + k * FILA})`);
    fila.append("text").attr("dy", "0.35em").style("font-weight", 600)
      .text(([i, j]) => K.recortar(K.t("{a} frente a {b}: {neto}", {
        a: d.alternativas[i].codigo, b: d.alternativas[j].codigo,
        neto: `${matriz[i][j] >= matriz[j][i] ? "+" : "−"}${R.pp(Math.abs(matriz[i][j] - matriz[j][i]))}` }), ancho + 70, 11, 600));
    for (const [k, quien] of [[0, ([i, j]) => [i, j]], [1, ([i, j]) => [j, i]]]) {
      const y = 12 + k * 10;
      fila.append("rect").attr("y", y).attr("height", 8).attr("rx", 1.5)
        .attr("width", (p) => Math.max(0.5, x(matriz[quien(p)[0]][quien(p)[1]])))
        .style("fill", (p) => K.colorAlternativa(quien(p)[0]));
      fila.append("text").attr("class", "secundario").style("font-size", "9.5px").attr("y", y + 4).attr("dy", "0.35em")
        .attr("x", (p) => x(matriz[quien(p)[0]][quien(p)[1]]) + 6)
        .text((p) => R.pp(matriz[quien(p)[0]][quien(p)[1]]));
    }
    K.conTooltip(fila, ([i, j]) => [`${d.alternativas[i].nombre} · ${d.alternativas[j].nombre}`, [
      { color: K.colorAlternativa(i), nombre: d.alternativas[i].nombre, valor: K.fmt.pct2(matriz[i][j]) },
      { color: K.colorAlternativa(j), nombre: d.alternativas[j].nombre, valor: K.fmt.pct2(matriz[j][i]) },
      { nombre: K.t("Diferencia de prioridad"), valor: K.fmt.pct2(matriz[i][j] - matriz[j][i]) }]]);
  }

  function tabla(d) {
    const { matriz } = R.ventajas(d);
    const orden = d3.sort(d3.range(d.alternativas.length), (i) => -d.alternativas[i].prioridad);
    return {
      titulo: K.t("Ventaja de cada alternativa (fila) sobre cada otra (columna)"),
      columnas: [K.t("Alternativa"), ...orden.map((i) => d.alternativas[i].codigo)],
      filas: orden.map((i) => [d.alternativas[i].nombre, ...orden.map((j) => (i === j ? "—" : K.fmt.pct2(matriz[i][j])))]),
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
