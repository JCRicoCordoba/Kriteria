"use strict";
// Cálculos que comparten las figuras de relaciones entre criterios, pesos y alternativas.
Kriteria.relaciones = (() => {
  const K = Kriteria;

  // Árbol de criterios con lo que cada nodo aporta al resultado: suma de peso × valoración.
  // Con la síntesis distributiva coincide con el peso global; con la ideal, es su parte del resultado.
  function arbol(d) {
    const hoja = new Map(d.hojas.map((c, j) => [c.id, j]));
    const principal = new Map(d.criterios.map((c, k) => [c.id, k]));
    const bajar = (n, nivel, k) => {
      const nodo = { id: n.id, nombre: n.nombre, codigo: n.codigo, completo: n.completo, nivel, principal: k,
                     pesoBase: n.global, hijos: [] };
      if (n.hijos.length) {
        nodo.hijos = n.hijos.map((h) => bajar(h, nivel + 1, k ?? principal.get(h.id)));
        nodo.valor = d3.sum(nodo.hijos, (h) => h.valor);
      } else {
        nodo.j = hoja.get(n.id);
        nodo.aportes = d.alternativas.map((a) => a.aportesHojas[nodo.j]);
        nodo.valor = d3.sum(nodo.aportes);
      }
      return nodo;
    };
    return bajar(d.jerarquia, 0, undefined);
  }

  const nodos = (n) => [n, ...n.hijos.flatMap(nodos)];
  const hojas = (n) => (n.hijos.length ? n.hijos.flatMap(hojas) : [n]);
  const profundidad = (n) => (n.hijos.length ? 1 + d3.max(n.hijos, profundidad) : 0);

  // Color de un criterio: el de su criterio principal, más claro cuanto más abajo.
  function colorNodo(n) {
    if (n.principal === undefined) return K.tono("--barra");
    return d3.interpolateRgb(K.colorCriterio(n.principal), K.tono("--superficie"))(Math.min(0.6, (n.nivel - 1) * 0.3));
  }

  // Ventaja de i sobre j: lo que i saca a j en los criterios en que es mejor.
  // ventaja[i][j] − ventaja[j][i] es la diferencia de prioridad entre las dos.
  function ventajas(d) {
    const n = d.alternativas.length;
    const matriz = d3.range(n).map(() => new Array(n).fill(0));
    const detalle = d3.range(n).map(() => d3.range(n).map(() => []));
    d.hojas.forEach((c, h) => {
      for (let i = 0; i < n; i++) {
        for (let j = 0; j < n; j++) {
          const v = d.alternativas[i].aportesHojas[h] - d.alternativas[j].aportesHojas[h];
          if (i !== j && v > 1e-12) {
            matriz[i][j] += v;
            detalle[i][j].push({ h, v });
          }
        }
      }
    });
    return { matriz, detalle };
  }

  // Puntos porcentuales con un decimal.
  const pp = (v) => K.t("{n} pp", { n: K.es.format(".1f")(v * 100) });

  // El nombre si cabe; si no, el código; si tampoco, el nombre recortado.
  function nombre(e, maximo, tamano = 11, grosor = 400) {
    if (K.anchoTexto(e.nombre || "", tamano, grosor) <= maximo) return e.nombre || K.t("(sin nombre)");
    if (e.codigo && K.anchoTexto(e.codigo, tamano, grosor) <= maximo) return e.codigo;
    return K.recortar(e.nombre, maximo, tamano, grosor);
  }

  // Lo mismo para una serie: o todos con nombre o todos con código, para que no se mezclen.
  function nombres(lista, maximo, tamano = 11, grosor = 400) {
    const caben = lista.every((e) => K.anchoTexto(e.nombre || "", tamano, grosor) <= maximo);
    return (e) => (caben ? e.nombre || K.t("(sin nombre)") : nombre({ ...e, nombre: e.codigo || e.nombre }, maximo, tamano, grosor));
  }

  return { arbol, nodos, hojas, profundidad, colorNodo, ventajas, pp, nombre, nombres };
})();
