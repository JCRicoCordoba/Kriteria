"use strict";
// Sobol: qué datos deciden la ventaja de la ganadora y en qué casos dejaría de ganar.
Kriteria.figuras.sobol = (() => {
  const K = Kriteria;
  const PASO = 24, GROSOR = 14, MAXIMO = 10, LINEA = 16, REGLAS = 4;
  let svg;

  const num = (v) => (Math.abs(v) < 100 ? K.es.format(".2~f")(v) : K.fmt.num(v));
  const pct = (v) => (v > 0 && v < 0.001 ? `< ${K.fmt.pct(0.001)}` : K.puestos.frecuencia(v));

  function nombrar(d) {
    const criterios = new Map([...d.explorables, ...d.hojas].map((c) => [c.id, c.nombre]));
    const alternativas = new Map(d.alternativas.map((a) => [a.id, a.codigo]));
    return (e, maximo = Infinity) => {
      const c = K.recortar(criterios.get(e.criterio), maximo);
      return e.tipo === "peso" ? K.t("Peso de {criterio}", { criterio: c })
        : K.t("{alternativa} en {criterio}", { alternativa: K.recortar(alternativas.get(e.alternativa), maximo), criterio: c });
    };
  }
  function condicion(c, nombre) {
    const f = c.pct ? K.fmt.pct : num;
    const cuanto = c.mayor === null ? K.t("hasta {b}", { b: f(c.hasta) })
      : c.hasta === null ? K.t("más de {a}", { a: f(c.mayor) })
        : K.t("entre {a} y {b}", { a: f(c.mayor), b: f(c.hasta) });
    return `${nombre}: ${cuanto}`;
  }
  // Solo interesan las reglas en las que pierde más que de media.
  const utiles = (s) => s.reglas.filter((r) => r.cambia > s.pierde).slice(0, REGLAS);

  function actualizar(d) {
    const s = d.sobol, nombre = nombrar(d), ganadora = d.alternativas[s.ganadora];
    const indices = s.indices.slice(0, MAXIMO), reglas = utiles(s);
    const codigo = K.recortar(ganadora.codigo, 200, 12, 600);
    const arriba = 70, finBarras = arriba + indices.length * PASO;
    const altos = reglas.map((r) => Math.max(2, Object.keys(r.condiciones).length) * LINEA + 14);
    const inicioReglas = finBarras + 42;
    svg?.remove();
    svg = K.crearSvg("#fig-sobol", indices.length ? inicioReglas + (reglas.length ? 30 + d3.sum(altos) : 24) : 60, "Sobol");
    if (!indices.length) {
      K.titular(svg, K.t("Con esta variación no cambia ningún dato"), K.t("Elige una variación mayor que cero o pon mínimos y máximos en las valoraciones"));
      return;
    }
    K.titular(svg, K.t("El dato que más decide la ventaja de {codigo}: {dato}", { codigo, dato: nombre(indices[0], 220) }),
      K.t("Pesos hasta ±{pesos} y valoraciones hasta ±{notas} · todos los pesos juntos explican el {p}; todas las valoraciones, el {v}", {
        pesos: K.fmt.pct0(d.variacion.pesos), notas: K.fmt.pct0(d.variacion.notas),
        p: K.fmt.pct(Math.min(1, s.pesos)), v: K.fmt.pct(Math.min(1, s.notas)) }));

    const g = svg.append("g");
    const leyenda = g.append("g").attr("transform", "translate(0,46)");
    let lx = 0;
    // Dos tonos con contraste entre sí y frente al fondo, también en gris.
    for (const [texto, tono] of [[K.t("Por sí solo"), "var(--puesto-1)"], [K.t("Con sus interacciones"), "var(--puesto-3)"]]) {
      const e = leyenda.append("g").attr("transform", `translate(${lx},0)`);
      e.append("rect").attr("width", 9).attr("height", 9).attr("rx", 2).style("fill", tono);
      e.append("text").attr("class", "secundario").attr("x", 13).attr("y", 9).style("font-size", "10px").text(texto);
      lx += 29 + K.anchoTexto(texto, 10);
    }
    const izquierda = 12 + d3.max(indices, (i) => K.anchoTexto(nombre(i, 170)));
    const x = d3.scaleLinear([0, d3.max(indices, (i) => i.total)], [0, K.ANCHO - izquierda - 56]);
    const fila = g.append("g").selectAll("g").data(indices).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${arriba + k * PASO})`);
    fila.append("rect").attr("class", "zona").attr("width", K.ANCHO).attr("height", PASO).attr("y", (GROSOR - PASO) / 2);
    fila.append("text").attr("x", izquierda - 10).attr("y", GROSOR / 2).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((i) => nombre(i, 170));
    for (const [clave, tono] of [["total", "var(--puesto-3)"], ["primero", "var(--puesto-1)"]]) {
      fila.append("rect").attr("x", izquierda).attr("height", GROSOR).attr("width", (i) => Math.max(0.5, x(i[clave])))
        .style("fill", tono);
    }
    fila.append("text").attr("class", "valor").attr("x", (i) => izquierda + x(i.total) + 6).attr("y", GROSOR / 2)
      .attr("dy", "0.35em").text((i) => K.fmt.pct(i.total));
    K.conTooltip(fila, (i) => [nombre(i), [{ nombre: K.t("Por sí solo"), valor: K.fmt.pct2(i.primero) },
      { nombre: K.t("Con sus interacciones"), valor: K.fmt.pct2(i.total) }]]);

    // Abajo: las reglas del árbol de decisión.
    const r = g.append("g").attr("transform", `translate(0,${inicioReglas})`);
    r.append("text").attr("class", "titulo").text(K.t("¿Cuándo dejaría de ganar {codigo}?", { codigo }));
    if (!reglas.length) {
      r.append("text").attr("class", "secundario").attr("y", 18).text(s.pierde === 0
        ? K.t("En ninguna de las simulaciones. Con una variación mayor pueden aparecer casos.")
        : K.t("Solo en el {pct} de las simulaciones: no hay reglas claras. Con una variación mayor pueden aparecer.", { pct: pct(s.pierde) }));
      return;
    }
    r.append("text").attr("class", "secundario").attr("y", 16)
      .text(K.t("De media, en el {pct} de las simulaciones. Sube a lo que indica la barra cuando se cumplen a la vez:", { pct: pct(s.pierde) }));
    const ANCHO_BARRA = 250, xBarra = K.ANCHO - ANCHO_BARRA - 56;
    const w = d3.scaleLinear([0, 1], [0, ANCHO_BARRA]);
    const regla = r.append("g").selectAll("g").data(reglas).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${30 + d3.sum(altos.slice(0, k))})`);
    regla.append("line").attr("x2", K.ANCHO).style("stroke", "var(--rejilla)");
    regla.selectAll(".condicion").data((q) => q.condiciones).join("text").attr("class", "condicion")
      .attr("y", (_, k) => 18 + k * LINEA).text((c) => condicion(c, nombre(c, 190)));
    const b = regla.append("g").attr("transform", `translate(${xBarra},8)`);
    b.append("rect").attr("width", ANCHO_BARRA).attr("height", GROSOR).style("fill", "var(--barra)").attr("fill-opacity", 0.12);
    b.append("rect").attr("width", (q) => w(q.cambia)).attr("height", GROSOR).style("fill", "var(--barra)");
    b.append("line").attr("class", "referencia").attr("x1", w(s.pierde)).attr("x2", w(s.pierde)).attr("y1", -2).attr("y2", GROSOR + 2);
    b.append("text").attr("class", "valor").attr("x", ANCHO_BARRA + 6).attr("y", GROSOR / 2).attr("dy", "0.35em").text((q) => pct(q.cambia));
    b.append("text").attr("class", "secundario").attr("y", GROSOR + 14).style("font-size", "10px")
      .text((q) => K.t("se da en el {a} · reúne el {b} de las derrotas", { a: K.fmt.pct(q.ocurre), b: K.fmt.pct0(q.recoge) }));
  }

  function tabla(d) {
    const nombre = nombrar(d);
    return {
      titulo: K.t("Parte de la variación de la ventaja que explica cada dato (índices de Sobol)"),
      columnas: [K.t("Dato"), K.t("Por sí solo"), K.t("Con sus interacciones")],
      filas: d.sobol.indices.map((i) => [nombre(i), K.fmt.pct2(i.primero), K.fmt.pct2(i.total)]),
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
