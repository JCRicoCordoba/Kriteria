"use strict";
// SMAA: quién gana con todos los repartos de pesos posibles, y con qué pesos gana cada una.
Kriteria.figuras.smaa = (() => {
  const K = Kriteria;
  const PASO = 38, GROSOR = 20, HUECO = 40, ABAJO = 10;
  let svg;

  const orden = (d) => d3.sort(d3.range(d.alternativas.length), (i) => -d.smaa.alternativas[i].gana,
    (i) => -d.alternativas[i][d.modo]);

  function actualizar(d) {
    const { repartos, domina, alternativas } = d.smaa;
    const filas = orden(d), n = filas.length;
    const izquierda = 26 + d3.max(d.alternativas, (a) => K.anchoTexto(K.corto(a)));
    const ancho = (K.ANCHO - izquierda - HUECO) / 2;
    const leyenda = K.disponerLeyenda(d.criterios.map((c, i) => ({ texto: K.recortar(c.nombre, 160), color: K.colorCriterio(i) })), ancho);
    const arriba = 78 + leyenda.alto;
    const y = (k) => arriba + k * PASO;

    svg?.remove();
    svg = K.crearSvg("#fig-smaa", y(n + 1) + ABAJO, "SMAA");
    const primera = d.alternativas[domina ?? filas[0]];
    const codigo = K.recortar(primera.codigo, 300, 12, 600);
    const gana = alternativas[filas[0]].gana;
    K.titular(svg, domina !== null || gana === 1 ? K.t("{codigo} gana con cualquier reparto de pesos", { codigo })
      : K.t("{codigo} es la que gana con más repartos de pesos: el {pct}", { codigo, pct: K.puestos.frecuencia(gana) }),
    [d.respetarOrden ? K.t("{n} repartos al azar que respetan el orden de importancia del proyecto", { n: K.es.format(",d")(repartos) })
      : K.t("{n} repartos al azar entre todos los posibles", { n: K.es.format(",d")(repartos) }),
    domina !== null ? K.t("iguala o supera a las demás en todos los criterios") : K.t("las valoraciones son las del proyecto")].join(" · "));

    const g = svg.append("g");
    K.puestos.nombres(g, d, { orden: filas, izquierda, grosor: GROSOR, y });
    const barra = K.puestos.dibujar(g.append("g").attr("transform", `translate(${izquierda},0)`),
      { alternativas, orden: filas, ancho, grosor: GROSOR, y });

    // Derecha: reparto medio de los pesos cuando gana cada una; debajo, el del proyecto.
    const p = g.append("g").attr("transform", `translate(${izquierda + ancho + HUECO},0)`);
    p.append("text").attr("class", "valor").attr("y", 60).text(K.t("Pesos típicos cuando gana"));
    leyenda.dibujar(p.append("g").attr("transform", "translate(0,68)"));
    const w = d3.scaleLinear([0, 1], [0, ancho]);
    const proyecto = d.criterios.map((c) => c.pesoBase);
    const reparto = p.append("g").selectAll("g").data([...filas, null]).join("g").attr("class", "fila")
      .attr("transform", (_, k) => `translate(0,${y(k)})`);
    const pesosDe = (i) => (i === null ? proyecto : alternativas[i].pesos);
    const tramo = reparto.selectAll("g").data((i) => {
      let x0 = 0;
      return (pesosDe(i) ?? []).map((valor, c) => { const t = { c, valor, x0 }; x0 += valor; return t; });
    }).join("g").attr("transform", (t) => `translate(${w(t.x0)},0)`);
    tramo.append("rect").attr("height", GROSOR).attr("width", (t) => Math.max(0.5, w(t.valor) - 1))
      .style("fill", (t) => K.colorCriterio(t.c));
    tramo.filter((t) => w(t.valor) >= 32).append("text").attr("x", 6).attr("y", GROSOR / 2).attr("dy", "0.35em")
      .style("fill", (t) => K.tintaSobre(K.colorCriterio(t.c))).text((t) => K.fmt.pct0(t.valor));
    reparto.filter((i) => pesosDe(i) === null).append("text").attr("class", "secundario")
      .attr("y", GROSOR / 2).attr("dy", "0.35em").text(K.t("no gana con ningún reparto"));
    g.append("line").attr("class", "separador").attr("x1", izquierda + ancho + HUECO).attr("x2", K.ANCHO)
      .attr("y1", y(n) - (PASO - GROSOR) / 2).attr("y2", y(n) - (PASO - GROSOR) / 2).style("stroke", "var(--rejilla)");
    g.append("text").attr("class", "secundario").attr("x", izquierda + ancho + HUECO - 10).attr("y", y(n) + GROSOR / 2)
      .attr("dy", "0.35em").attr("text-anchor", "end").text(K.t("En el proyecto"));

    K.conTooltip(barra, (i) => [d.alternativas[i].nombre, alternativas[i].puestos.map((v, k) => (
      { nombre: K.t("Puesto {n}", { n: k + 1 }), valor: K.fmt.pct2(v) }))]);
    K.conTooltip(reparto, (i) => [i === null ? K.t("En el proyecto") : d.alternativas[i].nombre,
      (pesosDe(i) ?? []).map((v, c) => ({ color: K.colorCriterio(c), nombre: d.criterios[c].nombre, valor: K.fmt.pct(v) }))]);
  }

  const tabla = (d) => ({
    titulo: K.t("Repartos en que gana cada alternativa y pesos típicos cuando gana"),
    columnas: [K.t("Alternativa"), K.t("Gana"), ...d.criterios.map((c) => c.codigo)],
    filas: [...orden(d).map((i) => {
      const a = d.smaa.alternativas[i];
      return [d.alternativas[i].nombre, K.fmt.pct2(a.gana), ...d.criterios.map((_, c) => (a.pesos ? K.fmt.pct(a.pesos[c]) : "—"))];
    }), [K.t("En el proyecto"), "", ...d.criterios.map((c) => K.fmt.pct(c.pesoBase))]],
  });

  return { actualizar, tabla, svg: () => svg.node(), reiniciar() { svg?.remove(); svg = undefined; } };
})();
