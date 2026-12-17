"use strict";
// Pesos de los criterios.
Kriteria.figuras.pesos = Kriteria.crearBarras({
  selector: "#fig-pesos",
  etiqueta: "Pesos de los criterios",
  elementos: (d) => d.criterios.map((c, i) => ({
    id: c.id, nombre: c.nombre,
    rotulo: c.codigo === c.nombre ? Kriteria.corto(c) : `${Kriteria.corto(c)} (${Kriteria.recortar(c.codigo, 90)})`, valor: c.peso, base: c.pesoBase,
    color: Kriteria.colorCriterio(i),
  })),
  titulo: () => Kriteria.t("Pesos de los criterios"),
  subtitulo: (d) => (d.consistencia
    ? `${d.metodo === "autovector" ? Kriteria.t("Comparación por pares, autovector principal")
      : Kriteria.t("Comparación por pares, media geométrica")} · ${Kriteria.t("RC")} ${Kriteria.fmt.pct2(d.consistencia.cr)}`
    : Kriteria.t("Pesos directos")) + Kriteria.explorado(d),
  tooltip: (d, e) => [e.nombre, [
    { nombre: Kriteria.t("Peso"), valor: Kriteria.fmt.pct2(e.valor) },
    { nombre: Kriteria.t("Peso en el proyecto"), valor: Kriteria.fmt.pct2(e.base) },
  ]],
  tabla: (d) => ({
    titulo: Kriteria.t("Pesos de los criterios"),
    columnas: ["Criterio", "Código", "Peso", "Peso en el proyecto"].map((c) => Kriteria.t(c)),
    filas: d3.sort(d.criterios, (c) => -c.peso)
      .map((c) => [c.nombre, c.codigo, Kriteria.fmt.pct2(c.peso), Kriteria.fmt.pct2(c.pesoBase)]),
  }),
});
