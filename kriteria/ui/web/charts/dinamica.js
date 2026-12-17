"use strict";
// Sensibilidad dinámica: se arrastran los pesos y las prioridades responden al momento.
Kriteria.figuras.dinamica = (() => {
  const K = Kriteria;
  const PASO = 40, GROSOR = 20, HUECO = 44;
  const M = { arriba: 88, abajo: 8 };
  const CIFRA = 62, MAXIMO = { criterios: 215, alternativas: 210 };
  let svg, contenido, datos, alMover = () => {};

  function crear(d) {
    const filas = Math.max(d.criterios.length, d.alternativas.length);
    svg = K.crearSvg("#fig-dinamica", M.arriba + PASO * filas + M.abajo, "Sensibilidad dinámica");
    contenido = svg.append("g");
    const lado = (x, clase, titulo) => {
      const g = contenido.append("g").attr("class", clase).attr("transform", `translate(${x},0)`);
      g.append("text").attr("class", "valor").attr("y", 62).text(titulo);
      return g;
    };
    // Las barras de los dos lados miden lo mismo; cada lado ocupa lo que piden sus nombres.
    const rotulo = (lista) => 18 + d3.max(d[lista], (e) => K.anchoTexto(K.recortar(e.nombre, MAXIMO[lista])));
    const a = rotulo("criterios"), b = rotulo("alternativas");
    const ancho = (K.ANCHO - HUECO - a - b - 2 * CIFRA) / 2;
    crearPesos(lado(0, "pesos", K.t("Pesos de los criterios: arrastra las barras")), d, a, ancho);
    crearPrioridades(lado(a + ancho + CIFRA + HUECO, "prioridades", K.t("Prioridad de las alternativas")), d, b, ancho);
  }

  function crearPesos(g, d, izquierda, ancho) {
    const x = d3.scaleLinear([0, 1], [0, ancho]).clamp(true);
    g.node()._x = x;
    const fila = g.selectAll("g.fila").data(d.criterios, (c) => c.id).join("g").attr("class", "fila ajustable")
      .attr("transform", (_, k) => `translate(${izquierda},${M.arriba + k * PASO})`)
      .attr("tabindex", 0).attr("role", "slider").attr("aria-valuemin", 0).attr("aria-valuemax", 100)
      .attr("aria-label", (c) => c.nombre);
    fila.append("text").attr("x", -10).attr("y", GROSOR / 2).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((c) => K.recortar(c.nombre, MAXIMO.criterios));
    fila.append("rect").attr("class", "carril").attr("width", ancho).attr("height", GROSOR).attr("rx", 3);
    fila.append("rect").attr("class", "relleno").attr("height", GROSOR).attr("rx", 3)
      .attr("fill", (_, j) => K.colorCriterio(j));
    fila.append("rect").attr("class", "tirador no-exportar").attr("y", -2).attr("width", 8).attr("height", GROSOR + 4).attr("rx", 4);
    fila.append("line").attr("class", "referencia").attr("y1", -5).attr("y2", GROSOR + 5);
    fila.append("text").attr("class", "valor cifra").attr("x", ancho + 10).attr("y", GROSOR / 2).attr("dy", "0.35em");
    const zona = fila.append("rect").attr("class", "zona arrastrable no-exportar").attr("x", -6).attr("y", -6)
      .attr("width", ancho + 12).attr("height", GROSOR + 12);
    const aPeso = (px) => Math.round(x.invert(px) * 200) / 200;
    zona.call(d3.drag().container(function () { return this.parentNode; })
      .on("start drag", (ev, c) => alMover(c.id, aPeso(ev.x), true))
      .on("end", (ev, c) => alMover(c.id, aPeso(ev.x), false)));
    fila.on("keydown", (ev, c) => {
      const delta = { ArrowRight: 0.01, ArrowUp: 0.01, ArrowLeft: -0.01, ArrowDown: -0.01,
                      PageUp: 0.1, PageDown: -0.1 }[ev.key];
      if (!delta) return;
      ev.preventDefault();
      const actual = datos.dinamica.criterios.find((e) => e.id === c.id).peso;
      alMover(c.id, Math.max(0, Math.min(1, actual + delta)), false);
    });
  }

  function crearPrioridades(g, d, izquierda, ancho) {
    g.node()._x = d3.scaleLinear().range([0, ancho]);
    const fila = g.selectAll("g.fila").data(d.alternativas, (a) => a.id).join("g").attr("class", "fila");
    fila.attr("transform", (_, k) => `translate(${izquierda},${M.arriba + k * PASO})`);
    fila.append("text").attr("x", -10).attr("y", GROSOR / 2).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((a) => K.recortar(a.nombre, MAXIMO.alternativas));
    fila.append("rect").attr("class", "relleno").attr("height", GROSOR).attr("rx", 3)
      .style("fill", (_, i) => K.colorAlternativa(i));
    fila.append("line").attr("class", "referencia").attr("y1", -4).attr("y2", GROSOR + 4);
    fila.append("text").attr("class", "valor cifra").attr("y", GROSOR / 2).attr("dy", "0.35em");
    K.conTooltip(fila, (a) => {
      const v = datos.dinamica.alternativas.find((e) => e.id === a.id);
      return [a.nombre, [{ nombre: K.t("Prioridad"), valor: K.fmt.pct2(v.prioridad) },
        { nombre: K.t("En el proyecto"), valor: K.fmt.pct2(v.base) }]];
    });
    g.node()._izquierda = izquierda;
  }

  function actualizar(d, { duracion = K.DURACION } = {}) {
    if (!svg) crear(d);
    datos = d;
    const { criterios, alternativas, movida } = d.dinamica;
    const antes = d3.greatest(alternativas, (a) => a.base), ahora = d3.greatest(alternativas, (a) => a.prioridad);
    const nombre = (id) => d.alternativas.find((a) => a.id === id).codigo;
    K.titular(svg, !movida ? K.t("Sensibilidad dinámica")
      : antes.id === ahora.id ? K.t("Con estos pesos sigue ganando {codigo}", { codigo: nombre(ahora.id) })
        : K.t("Con estos pesos gana {codigo} en lugar de {antes}", { codigo: nombre(ahora.id), antes: nombre(antes.id) }),
    K.t("Al mover un peso, los demás conservan su proporción · la línea vertical marca el valor del proyecto · no cambia el proyecto"));
    const breve = Math.min(duracion, 150);

    const pesos = contenido.select(".pesos"), xp = pesos.node()._x;
    const fp = pesos.selectAll("g.fila").attr("aria-valuenow", (_, j) => Math.round(criterios[j].peso * 100));
    fp.select(".relleno").attr("width", (_, j) => xp(criterios[j].peso));
    fp.select(".tirador").attr("x", (_, j) => xp(criterios[j].peso) - 4);
    fp.select(".referencia").attr("x1", (_, j) => xp(criterios[j].base)).attr("x2", (_, j) => xp(criterios[j].base));
    fp.select(".cifra").text((_, j) => K.fmt.pct(criterios[j].peso));

    const prioridades = contenido.select(".prioridades"), { _x: xa, _izquierda: izquierda } = prioridades.node();
    xa.domain([0, Math.max(0.3, Math.ceil(d3.max(alternativas, (a) => Math.max(a.base, a.prioridad)) * 10 - 1e-9) / 10)]);
    const puesto = new Map(d3.sort(alternativas, (a) => -a.prioridad).map((a, k) => [a.id, k]));
    const fa = prioridades.selectAll("g.fila");
    fa.transition("orden").duration(Math.min(duracion, 350))
      .attr("transform", (a) => `translate(${izquierda},${M.arriba + puesto.get(a.id) * PASO})`);
    const t = svg.transition("barras").duration(breve);
    fa.select(".relleno").transition(t).attr("width", (_, i) => xa(alternativas[i].prioridad));
    fa.select(".referencia").attr("x1", (_, i) => xa(alternativas[i].base)).attr("x2", (_, i) => xa(alternativas[i].base));
    fa.select(".cifra").attr("x", (_, i) => xa(Math.max(alternativas[i].prioridad, alternativas[i].base)) + 8)
      .text((_, i) => K.fmt.pct(alternativas[i].prioridad));
  }

  const tabla = (d) => ({
    titulo: K.t("Prioridades con los pesos explorados"),
    columnas: [K.t("Elemento"), K.t("En el proyecto"), K.t("Explorado")],
    filas: [...d.dinamica.criterios.map((c, j) => [d.criterios[j].nombre, K.fmt.pct2(c.base), K.fmt.pct2(c.peso)]),
      ...d.dinamica.alternativas.map((a, i) => [d.alternativas[i].nombre, K.fmt.pct2(a.base), K.fmt.pct2(a.prioridad)])],
  });

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; },
           alMover: (f) => { alMover = f; } };
})();
