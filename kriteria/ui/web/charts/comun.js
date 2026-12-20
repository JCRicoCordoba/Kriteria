"use strict";
// Utilidades compartidas por las figuras y el editor.
window.Kriteria = (() => {
  const ANCHO = 928;
  const DURACION = 750;

  // --- Idioma: la clave es el texto en español ---------------------------------
  let textos = {}, idioma = "es", formatos = new Map();
  const LOCALES = {
    es: d3.formatLocale({ decimal: ",", thousands: ".", grouping: [3], percent: " %" }),
    en: d3.formatLocale({ decimal: ".", thousands: ",", grouping: [3], percent: "%" }),
  };
  function fijarTextos(nuevo, diccionario) {
    idioma = nuevo;
    textos = diccionario;
    formatos = new Map();
    document.documentElement.lang = nuevo;
  }
  const sinTraducir = new Set(); // para las pruebas
  function t(clave, datos = {}) {
    if (idioma !== "es" && !(clave in textos)) sinTraducir.add(clave);
    return sustituir(textos[clave] ?? clave, datos);
  }
  const sustituir = (texto, datos) => texto
    .replace(/\{(\w+)\}/g, (todo, k) => (k in datos ? datos[k] : todo));
  // Formato que sigue al idioma aunque este cambie después de pedirlo.
  const es = {
    format: (patron) => (v) => {
      if (!formatos.has(patron)) formatos.set(patron, LOCALES[idioma].format(patron));
      return formatos.get(patron)(v);
    },
  };
  const fmt = {
    pct: es.format(".1%"),
    pct0: es.format(".0%"),
    pct2: es.format(".2%"),
    num: es.format(",.6~r"),
    num2: es.format(".2f"),
    ratio: es.format(".2~f"),
  };

  const colorCriterio = (i) => d3.schemeTableau10[i % 10];
  const colorAlternativa = (i) => `var(--alt-${i % 8})`;

  const oscuro = () => document.documentElement.dataset.theme === "dark";
  // Valor de una variable de color del tema, para calcular la tinta que va encima.
  const tono = (variable) => getComputedStyle(document.documentElement).getPropertyValue(variable).trim();

  // Blanco o casi negro, el que más contraste tenga con el relleno.
  function tintaSobre(fondo) {
    const { r, g, b } = d3.rgb(fondo);
    const [lr, lg, lb] = [r, g, b].map((v) => {
      const c = v / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    const lum = 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
    return 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.0533 ? "#ffffff" : "#0b0b0b";
  }

  // Se mide en un canvas porque una figura oculta no tiene geometría.
  const lienzo = document.createElement("canvas").getContext("2d");
  function anchoTexto(texto, tamano = 11, grosor = 400) {
    const fuente = getComputedStyle(document.documentElement).getPropertyValue("--fuente");
    lienzo.font = `${grosor} ${tamano}px ${fuente}`;
    return lienzo.measureText(texto).width;
  }

  // Los nombres los escribe el usuario: pueden faltar o ser larguísimos.
  function recortar(texto, maximo, tamano = 11, grosor = 400) {
    const s = texto || t("(sin nombre)");
    if (anchoTexto(s, tamano, grosor) <= maximo) return s;
    let bajo = 0, alto = s.length;
    while (bajo < alto) {
      const medio = Math.ceil((bajo + alto) / 2);
      if (anchoTexto(`${s.slice(0, medio).trimEnd()}…`, tamano, grosor) <= maximo) bajo = medio;
      else alto = medio - 1;
    }
    return `${s.slice(0, bajo).trimEnd()}…`;
  }
  const corto = (e) => recortar(e.nombre, 250);
  // El nombre si cabe al final de una línea; si no, el código.
  const rotulo = (e) => (anchoTexto(e.nombre) <= 125 ? recortar(e.nombre, 125) : recortar(e.codigo, 125));

  // Separa etiquetas verticales que chocan, sin pasar del límite inferior.
  function separar(puntos, minimo, limite) {
    const orden = d3.sort(puntos, (p) => p.y).map((p) => ({ ...p, yEt: p.y }));
    for (let i = 1; i < orden.length; i++) {
      orden[i].yEt = Math.max(orden[i].yEt, orden[i - 1].yEt + minimo);
    }
    for (let i = orden.length - 1; i >= 0; i--) {
      orden[i].yEt = Math.min(orden[i].yEt, limite);
      limite = orden[i].yEt - minimo;
    }
    return orden;
  }

  // Leyenda horizontal que salta de línea; se mide antes de crear la figura.
  function disponerLeyenda(elementos, ancho = ANCHO) {
    const LINEA = 18;
    let x = 0, fila = 0;
    const puestos = elementos.map((e) => ({ ...e, texto: recortar(e.texto, 320) })).map((e) => {
      const w = 14 + anchoTexto(e.texto);
      if (x > 0 && x + w > ancho) { x = 0; fila++; }
      const puesto = { ...e, x, y: fila * LINEA };
      x += w + 18;
      return puesto;
    });
    return {
      alto: (fila + 1) * LINEA,
      dibujar(g) {
        const e = g.selectAll("g").data(puestos).join("g").attr("transform", (p) => `translate(${p.x},${p.y})`);
        e.append("rect").attr("y", 2).attr("width", 9).attr("height", 9).attr("rx", 2)
          .style("fill", (p) => p.color);
        e.append("text").attr("class", "secundario").attr("x", 14).attr("y", 7).attr("dy", "0.35em")
          .text((p) => p.texto);
      },
    };
  }

  function crearSvg(selector, alto, etiqueta) {
    const svg = d3.select(selector).append("svg")
      .attr("viewBox", [0, 0, ANCHO, alto])
      .attr("width", ANCHO).attr("height", alto)
      .attr("role", "group").attr("aria-label", etiqueta);
    svg.append("rect").attr("class", "fondo").attr("width", ANCHO).attr("height", alto);
    svg.append("text").attr("class", "titulo").attr("y", 14);
    svg.append("text").attr("class", "subtitulo secundario").attr("y", 30);
    return svg;
  }

  function titular(svg, titulo, subtitulo) {
    svg.attr("aria-label", titulo);
    svg.select(".titulo").text(recortar(titulo, ANCHO, 12, 600));
    svg.select(".subtitulo").text(recortar(subtitulo, ANCHO));
  }

  // Mientras se explora un peso, toda figura que lo use debe decirlo.
  function explorado(d) {
    const c = d.explorables.find((e) => e.id === d.criterioActivo);
    if (!c || Math.abs(d.peso - c.pesoBase) < 1e-9) return "";
    return ` · ${t("explorando {codigo} al {peso} (proyecto: {base})",
      { codigo: recortar(c.codigo, 120), peso: fmt.pct(d.peso), base: fmt.pct(c.pesoBase) })}`;
  }

  const nodoTooltip = document.getElementById("tooltip");
  const tooltip = {
    // filas: [{color?, nombre, valor}]. Todo se escribe como texto, nunca como HTML.
    mostrar(x, y, titulo, filas) {
      const raiz = d3.select(nodoTooltip).attr("hidden", null);
      raiz.selectChildren().remove();
      raiz.append("strong").text(titulo);
      const tr = raiz.append("table").selectAll("tr").data(filas).join("tr");
      tr.append("td").filter((f) => f.color).append("span")
        .attr("class", "muestra").style("background", (f) => f.color);
      tr.append("td").text((f) => f.nombre);
      tr.append("td").text((f) => f.valor);
      const caja = nodoTooltip.getBoundingClientRect();
      const izquierda = x + 14 + caja.width > innerWidth ? x - caja.width - 14 : x + 14;
      const arriba = Math.min(y + 14, innerHeight - caja.height - 6);
      raiz.style("left", `${Math.max(4, izquierda)}px`).style("top", `${Math.max(4, arriba)}px`);
    },
    ocultar() { nodoTooltip.hidden = true; },
  };

  // Ratón y teclado muestran lo mismo.
  function conTooltip(seleccion, contenido) {
    const centro = (nodo) => {
      const r = nodo.getBoundingClientRect();
      return [r.left + r.width / 2, r.top + r.height / 2];
    };
    return seleccion
      .attr("tabindex", 0)
      .on("pointermove", (ev, d) => tooltip.mostrar(ev.clientX, ev.clientY, ...contenido(d)))
      .on("pointerleave blur", () => tooltip.ocultar())
      .on("focus", (ev, d) => {
        if (ev.currentTarget.matches(":focus-visible")) {
          tooltip.mostrar(...centro(ev.currentTarget), ...contenido(d));
        }
      });
  }

  return { ANCHO, DURACION, es, fmt, colorCriterio, colorAlternativa, anchoTexto, oscuro, tono, tintaSobre,
           rotulo, recortar, corto, separar, disponerLeyenda,
           t, fijarTextos, sinTraducir, idioma: () => idioma, explorado, estado: { matriz: null },
           crearSvg, titular, tooltip, conTooltip, figuras: {} };
})();
