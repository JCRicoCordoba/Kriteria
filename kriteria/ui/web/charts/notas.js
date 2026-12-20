"use strict";
// Sensibilidad de las valoraciones: nota actual frente a nota crítica.
Kriteria.figuras.notas = (() => {
  const K = Kriteria;
  const COLUMNAS = 3, PASO = 32, RADIO = 6, SEPARACION = 22;
  const RESULTADO = { minimo: 60, maximo: 0.42, hueco: 8 }; // maximo: parte del panel
  const CABECERA = 44, PIE = 26;
  let svg, contenido, arriba;

  const num = (v) => (Math.abs(v) < 100 ? K.es.format(".2~f")(v) : K.fmt.num(v));
  const puntos = (v) => K.t("{n} puntos", { n: num(Math.abs(v) * 100) });

  // rango: [peor, mejor]; con «menos es mejor», el peor es el número mayor.
  function resultado(c, gana, rango) {
    return partes(c, gana, rango).join(" ");
  }
  // [texto] o [verbo, nota]: así el rótulo puede partirse en dos líneas.
  function partes(c, gana, [peor, mejor]) {
    if (c.entera === null) return [gana ? K.t("gana siempre") : K.t("imposible")];
    const nota = c.textoEntera ?? num(c.entera);
    const signo = c.textoEntera ? "" : (gana ? mejor > peor : mejor < peor) ? "≤ " : "≥ ";
    const hueco = "\u0000";
    const texto = gana ? K.t("pierde con {nota}", { nota: hueco }) : K.t("gana con {nota}", { nota: hueco });
    const [antes, despues] = texto.split(hueco);
    return [antes.trim(), `${signo}${nota}${despues}`.trim()].filter(Boolean);
  }
  const medir = (texto) => K.anchoTexto(texto, 10, 600);
  const posicion = (v, [peor, mejor]) => (mejor === peor ? 1 : (v - peor) / (mejor - peor));

  function actualizar(d) {
    if (!d.notas) return;
    const { escala, rangos, ganadora, alternativas } = d.notas;
    const nombre = new Map(d.alternativas.map((a) => [a.id, a.nombre]));
    const indice = new Map(d.alternativas.map((a, i) => [a.id, i]));
    const codigo = d.alternativas[indice.get(ganadora)].codigo;

    // Primero la ganadora; después, las rivales de mejor a peor.
    const orden = d3.sort(alternativas, (a) => a.id !== ganadora, (a) => -d.alternativas[indice.get(a.id)].prioridad);
    const criterios = d3.sort(d3.range(d.hojas.length).filter((j) => rangos[j]), (j) => -d.hojas[j].pesoBase);
    const filas = Math.ceil(orden.length / COLUMNAS);
    const altoPanel = CABECERA + criterios.length * PASO + PIE;
    if (!svg) {
      arriba = 48;
      svg = K.crearSvg("#fig-notas", arriba + filas * (altoPanel + SEPARACION) - SEPARACION,
        "Sensibilidad de las valoraciones");
      contenido = svg.append("g");
    }
    K.titular(svg, K.t("¿Qué nota tendría que cambiar para que no ganase {codigo}?", { codigo }),
      K.t("Se cambia una sola nota y el resto queda fijo · ● nota actual · ○ nota que cambia la ganadora · imposible: no gana ni con la mejor nota"));
    contenido.selectChildren().remove();

    const izquierda = 16 + d3.max(criterios, (j) => K.anchoTexto(K.recortar(d.hojas[j].nombre, 200)));
    const columnas = Math.min(COLUMNAS, orden.length);
    const ancho = (K.ANCHO - izquierda - SEPARACION * (columnas - 1)) / columnas;
    // La columna de resultado mide lo que el rótulo más largo; si no cabe, se parte en dos líneas.
    const rotulos = orden.flatMap((a) => criterios.filter((j) => a.criterios[j])
      .map((j) => partes(a.criterios[j], a.id === ganadora, rangos[j])));
    const tope = Math.round(ancho * RESULTADO.maximo);
    const enUna = d3.max(rotulos, (p) => medir(p.join(" "))) ?? 0;
    const partida = enUna > tope;
    const columna = Math.min(tope, Math.max(RESULTADO.minimo,
      partida ? d3.max(rotulos, (p) => d3.max(p, medir)) : enUna)) + RESULTADO.hueco;
    const x = d3.scaleLinear([0, 1], [RADIO + 2, ancho - columna - RADIO - 2]);

    const panel = contenido.append("g").selectAll("g").data(orden).join("g")
      .attr("transform", (_, k) => `translate(${izquierda + (k % COLUMNAS) * (ancho + SEPARACION)},`
        + `${arriba + Math.floor(k / COLUMNAS) * (altoPanel + SEPARACION)})`);

    panel.each(function (a, k) {
      const g = d3.select(this);
      const gana = a.id === ganadora;
      const color = K.colorAlternativa(indice.get(a.id));
      const suelo = CABECERA + criterios.length * PASO;

      g.append("text").attr("class", "valor").attr("y", 12).text(K.recortar(d.alternativas[indice.get(a.id)].codigo, ancho, 11, 600));
      g.append("text").attr("class", "secundario").attr("y", 27)
        .text(gana ? K.t("Gana: hasta dónde puede empeorar") : K.t("No gana: cuánto tendría que mejorar"));
      g.append("g").attr("class", "eje").attr("transform", `translate(0,${suelo})`)
        .call(escala
          ? d3.axisBottom(d3.scaleLinear(escala, x.range())).ticks(Math.min(9, Math.abs(escala[1] - escala[0]) >= 4 ? 9 : 4))
            .tickFormat(num).tickSize(CABECERA - suelo).tickPadding(8)
          : d3.axisBottom(x).tickValues([0, 1]).tickFormat((v) => (v ? K.t("mejor") : K.t("peor")))
            .tickSize(CABECERA - suelo).tickPadding(8)).call((e) => e.select(".domain").remove());

      const fila = g.append("g").selectAll("g").data(criterios.map((j) => ({ j, ...a.criterios[j] }))).join("g")
        .attr("class", "fila").attr("transform", (_, i) => `translate(0,${CABECERA + (i + 0.5) * PASO})`);
      fila.append("rect").attr("class", "zona").attr("y", -PASO / 2).attr("width", ancho).attr("height", PASO);
      if (k % COLUMNAS === 0) {
        fila.append("text").attr("x", -16).attr("dy", "0.35em").attr("text-anchor", "end")
          .text((c) => K.recortar(d.hojas[c.j].nombre, 200));
      }
      // El margen llega hasta la nota crítica o, si no la hay, hasta el final de la escala.
      fila.append("line").attr("class", "margen").style("stroke", color)
        .attr("x1", (c) => x(posicion(c.actual, rangos[c.j])))
        .attr("x2", (c) => x(c.entera === null ? (gana ? 0 : 1) : posicion(c.entera, rangos[c.j])));
      fila.filter((c) => c.entera !== null && c.entera !== c.actual).append("circle")
        .attr("class", "nota-critica").attr("r", RADIO - 1).attr("cx", (c) => x(posicion(c.entera, rangos[c.j])));
      fila.append("circle").attr("class", "punto").attr("r", RADIO).attr("cx", (c) => x(posicion(c.actual, rangos[c.j])))
        .style("fill", color);
      const rotulo = fila.append("text").attr("x", ancho).attr("text-anchor", "end")
        .attr("class", (c) => (c.entera === null ? "secundario" : "valor")).style("font-size", "10px");
      rotulo.each(function (c) {
        const p = partes(c, gana, rangos[c.j]);
        const lineas = partida && p.length > 1 && medir(p.join(" ")) > columna - RESULTADO.hueco ? p : [p.join(" ")];
        d3.select(this).selectAll("tspan").data(lineas).join("tspan").attr("x", ancho)
          .attr("dy", (_, k) => (k ? "1.1em" : lineas.length > 1 ? "-0.2em" : "0.35em"))
          .text((linea) => K.recortar(linea, columna - RESULTADO.hueco + 2, 10, 600));
      });

      K.conTooltip(fila, (c) => {
        const datos = [
          { color, nombre: K.t("Nota actual"), valor: c.textoActual ?? num(c.actual) },
          { nombre: gana ? K.t("Deja de ganar con") : K.t("Gana a partir de"),
            valor: c.entera === null ? (gana ? K.t("ninguna nota") : K.t("imposible")) : c.textoEntera ?? num(c.entera) },
        ];
        if (c.exacta !== null) datos.push({ nombre: K.t("Empate exacto"), valor: num(c.exacta) });
        if (gana && c.entera !== null) datos.push({ nombre: K.t("Pasaría a ganar"), valor: nombre.get(c.nuevaGanadora) });
        if (c.entera === null) {
          const nota = num(rangos[c.j][gana ? 0 : 1]);
          datos.push({ nombre: c.margenExtremo >= 0 ? K.t("Con {nota}, ventaja de", { nota }) : K.t("Con {nota}, desventaja de", { nota }),
                       valor: puntos(c.margenExtremo) });
        }
        return [`${nombre.get(a.id)} · ${d.hojas[c.j].nombre}`, datos];
      });
    });
  }

  function tabla(d) {
    const { rangos, ganadora, alternativas } = d.notas;
    const codigo = new Map(d.alternativas.map((a) => [a.id, a.codigo]));
    return {
      titulo: K.t("Nota actual → resultado al cambiarla (entre paréntesis, la nota exacta de empate)"),
      columnas: [K.t("Criterio"), ...alternativas.map((a) => codigo.get(a.id) + (a.id === ganadora ? ` (${K.t("ganadora")})` : ""))],
      filas: d.hojas.map((c, j) => [c.nombre, ...alternativas.map((a) => {
        const n = a.criterios[j];
        if (!n) return "—";
        const exacta = n.exacta === null ? "" : ` (${num(n.exacta)})`;
        return `${n.textoActual ?? num(n.actual)} → ${resultado(n, a.id === ganadora, rangos[j])}${exacta}`;
      })]),
    };
  }

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
