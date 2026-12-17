"use strict";
// Ranking de alternativas.
Kriteria.figuras.ranking = Kriteria.crearBarras({
  selector: "#fig-ranking",
  etiqueta: "Ranking de alternativas",
  elementos: (d) => d.alternativas.map((a, i) => ({
    id: a.id, nombre: a.nombre, rotulo: Kriteria.corto(a), valor: a.prioridad, aportes: a.aportes,
    color: Kriteria.colorAlternativa(i),
  })),
  titulo: (d) => d.proyecto.objetivo || Kriteria.t("Prioridad global"),
  subtitulo: (d) => (d.modo === "ideal" ? Kriteria.t("Prioridad global · síntesis ideal")
    : Kriteria.t("Prioridad global · síntesis distributiva")) + Kriteria.explorado(d),
  tooltip: (d, e) => [
    `${e.nombre} · ${Kriteria.fmt.pct2(e.valor)}`,
    d.criterios.map((c, j) => ({
      color: Kriteria.colorCriterio(j), nombre: c.nombre, valor: Kriteria.fmt.pct2(e.aportes[j]),
    })),
  ],
  tabla: (d) => ({
    titulo: Kriteria.t("Prioridad global y aporte de cada criterio"),
    columnas: [Kriteria.t("Alternativa"), Kriteria.t("Prioridad"), ...d.criterios.map((c) => c.codigo)],
    filas: d3.sort(d.alternativas, (a) => -a.prioridad)
      .map((a) => [a.nombre, a.prioridad, ...a.aportes]
        .map((v, i) => (i ? Kriteria.fmt.pct2(v) : v))),
  }),
});
