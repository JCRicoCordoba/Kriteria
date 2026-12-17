"use strict";
// Perfil de las alternativas: un punto por alternativa en cada criterio.
Kriteria.figuras.perfil = (() => {
  const K = Kriteria;
  const PASO = 40, RADIO = 6;
  const M = { derecha: 78, abajo: 30 };
  let svg, contenido, arriba;

  // Índice de la alternativa que iguala o supera a todas las demás en todos los criterios.
  const dominante = (valores) => d3.range(valores[0].length)
    .find((i) => valores.every((fila) => fila[i] >= d3.max(fila) - 1e-12));

  // Si todos los criterios comparten rango se dibujan las notas; si no, las prioridades locales.
  function rangoComun(d) {
    const [primero] = d.perfil;
    return primero.rango && d.perfil.every((p) => p.metodo === "directa" && p.direccion === "max"
      && p.rango?.join() === primero.rango.join()) ? primero.rango : null;
  }

  // Lo que se valoró, con su nivel o su unidad.
  function valorado(p, i) {
    if (p.metodo === "pares") return K.fmt.pct(p.locales[i]);
    return p.textos?.[i] ?? `${K.fmt.num(p.valores[i])}${p.unidad ? ` ${p.unidad}` : ""}`;
  }

  function actualizar(d) {
    const rango = rangoComun(d);
    const directa = rango !== null;
    const valores = d.perfil.map((p) => (directa ? p.valores : p.locales));
    const leyenda = K.disponerLeyenda(d.alternativas.map((a, i) => ({
      color: K.colorAlternativa(i), texto: a.nombre,
    })));
    if (!svg) {
      arriba = 44 + leyenda.alto + 24;
      svg = K.crearSvg("#fig-perfil", arriba + PASO * d.hojas.length + M.abajo,
        "Perfil de las alternativas por criterio");
      contenido = svg.append("g");
    }
    const mejor = dominante(d.perfil.map((p) => p.locales));
    K.titular(svg, mejor === undefined
      ? K.t("Cada alternativa destaca en criterios distintos")
      : K.t("{codigo} iguala o supera a las demás en todos los criterios", { codigo: d.alternativas[mejor].codigo }),
    directa ? K.t("Valoración de cada alternativa, de {a} a {b} (más es mejor) · criterios ordenados por peso", { a: rango[0], b: rango[1] })
      : K.t("Prioridad de cada alternativa dentro de cada criterio · criterios ordenados por peso"));
    contenido.selectChildren().remove();
    leyenda.dibujar(contenido.append("g").attr("transform", "translate(0,44)"));

    const izquierda = 26 + d3.max(d.hojas, (c) => K.anchoTexto(K.corto(c)));
    const maximo = d3.max(valores, (f) => d3.max(f));
    const x = d3.scaleLinear(directa ? rango : [0, Math.ceil(maximo * 10 - 1e-9) / 10],
      [izquierda, K.ANCHO - M.derecha]);
    const abajo = arriba + PASO * d.hojas.length;
    contenido.append("g").attr("class", "eje").attr("transform", `translate(0,${abajo})`)
      .call(d3.axisBottom(x).ticks(8).tickFormat(directa ? d3.format("d") : K.fmt.pct0)
        .tickSize(arriba - abajo).tickPadding(8)).call((g) => g.select(".domain").remove());
    contenido.append("text").attr("class", "secundario").attr("x", K.ANCHO).attr("y", arriba - 8)
      .attr("text-anchor", "end").text(K.t("Peso"));

    const orden = d3.sort(d3.range(d.hojas.length), (j) => -d.hojas[j].pesoBase);
    const filas = contenido.append("g").selectAll("g").data(orden).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${arriba + (k + 0.5) * PASO})`);
    filas.append("rect").attr("class", "zona").attr("y", -PASO / 2).attr("width", K.ANCHO).attr("height", PASO);
    filas.append("text").attr("x", izquierda - 22).attr("dy", "0.35em").attr("text-anchor", "end")
      .text((j) => K.corto(d.hojas[j]));
    filas.append("text").attr("class", "secundario").attr("x", K.ANCHO).attr("dy", "0.35em")
      .attr("text-anchor", "end").text((j) => K.fmt.pct(d.hojas[j].pesoBase));
    filas.append("line").attr("class", "recorrido")
      .attr("x1", (j) => x(d3.min(valores[j]))).attr("x2", (j) => x(d3.max(valores[j])));

    filas.append("g").selectAll("circle").data((j) => {
      const fila = valores[j];
      return fila.map((v, i) => {
        // Los puntos que se taparían se separan en vertical.
        const iguales = d3.range(fila.length).filter((k) => Math.abs(x(fila[k]) - x(v)) < RADIO);
        return { i, v, dy: (iguales.indexOf(i) - (iguales.length - 1) / 2) * 2 * RADIO };
      });
    }).join("circle").attr("class", "punto").attr("r", RADIO)
      .attr("cx", (p) => x(p.v)).attr("cy", (p) => p.dy).style("fill", (p) => K.colorAlternativa(p.i));

    K.conTooltip(filas, (j) => [d.hojas[j].nombre,
      d.alternativas.map((a, i) => ({
        color: K.colorAlternativa(i), nombre: a.nombre, valor: valorado(d.perfil[j], i),
      }))]);
  }

  function tabla(d) {
    return {
      titulo: K.t("Valoración de las alternativas por criterio"),
      columnas: [K.t("Criterio"), K.t("Peso"), ...d.alternativas.map((a) => a.codigo)],
      filas: d.hojas.map((c, j) => [
        c.nombre, K.fmt.pct2(c.pesoBase), ...d.alternativas.map((_, i) => valorado(d.perfil[j], i))]),
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
