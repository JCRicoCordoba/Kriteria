"use strict";
// Une el editor, las figuras, los controles y el puente con Python.
(() => {
  const K = Kriteria, { h } = K;
  const raiz = document.documentElement;
  const $ = (id) => document.getElementById(id);
  let puente, datos, vista = "modelo", estructura = "", explorado = "";
  let enVuelo = false, pendiente = null, arrastrando = false;

  const VISTAS = {
    ranking: "Ranking", contribuciones: "Aportes", sintesis: "Síntesis", pesos: "Pesos", jerarquia: "Jerarquía",
    matriz: "Juicios", consistencia: "Consistencia", perfil: "Perfil", dinamica: "Dinámica", sensibilidad: "Por criterio",
    comparada: "Todos los criterios", notas: "Valoraciones", smaa: "SMAA", sobol: "Sobol", montecarlo: "Monte Carlo",
    flujo: "Flujo", anillos: "Anillos", ventajas: "Ventajas cruzadas", paralelas: "Coordenadas paralelas",
  };
  const SECCIONES = [
    { id: "modelo", titulo: "Modelo", vistas: ["modelo"] },
    { id: "resultados", titulo: "Resultados",
      vistas: ["ranking", "contribuciones", "sintesis", "pesos", "jerarquia", "matriz", "consistencia", "perfil"] },
    { id: "sensibilidad", titulo: "Sensibilidad", vistas: ["dinamica", "sensibilidad", "comparada", "notas", "smaa", "sobol", "montecarlo"] },
    { id: "relaciones", titulo: "Relaciones", vistas: ["flujo", "anillos", "ventajas", "paralelas"] },
  ];
  const VARIACIONES = [0, 0.05, 0.1, 0.2, 0.3, 0.5];
  const seccionDe = (v) => SECCIONES.find((s) => s.vistas.includes(v));
  const ultima = new Map(); // sección -> última vista abierta

  // Hay figuras que solo tienen sentido con ciertos datos.
  const CONDICION = {
    jerarquia: (d) => d.jerarquia.hijos.some((n) => n.hijos.length),
    matriz: (d) => d.matrices.length > 0,
    consistencia: (d) => d.matrices.length > 0,
    dinamica: (d) => d.criterios.length > 1,
    sensibilidad: (d) => d.criterios.length > 1,
    comparada: (d) => d.criterios.length > 1,
    notas: (d) => d.notas !== null,
    smaa: (d) => d.hojas.length > 1,
    ventajas: (d) => d.alternativas.length > 1,
    paralelas: (d) => d.hojas.length > 1 && d.alternativas.length > 1,
  };
  const disponible = (v) => v === "modelo" || (datos.completo ? (CONDICION[v]?.(datos) ?? true) : true);

  // --- Peticiones a Python ----------------------------------------------------------
  // Con una en vuelo solo se guarda la última: al arrastrar nunca se acumulan.
  function pedir(accion, arrastre) {
    arrastrando = arrastre;
    if (enVuelo) { pendiente = accion; return; }
    enVuelo = true;
    accion();
  }
  function pedirPeso(w, arrastre) {
    mostrarPeso(w);
    pedir(() => puente.fijarPeso(w), arrastre);
  }
  function mostrarPeso(w) {
    $("peso").value = w;
    $("peso-valor").textContent = K.fmt.pct(w);
  }

  K.llamar = (metodo, ...args) => new Promise((listo) => {
    puente[metodo](...args, (texto) => {
      const r = JSON.parse(texto);
      if (!r.ok) {
        K.avisar(K.t(r.clave, r.params), { tipo: "error" });
        K.dibujarEditor(datos, { forzar: true }); // se recupera el valor anterior
      }
      listo(r);
    });
  });
  K.editar = (op, args, clave) => K.llamar("editar", JSON.stringify({ op, args, clave }));

  // --- Navegación -------------------------------------------------------------------
  K.irA = (v) => {
    if (datos && !disponible(v)) v = seccionDe(v).vistas.find(disponible) ?? "ranking";
    vista = v;
    ultima.set(seccionDe(v).id, v);
    K.tooltip.ocultar();
    if (datos) dibujar({ duracion: 0 });
  };

  function pestanas(contenedor, elementos) {
    K.montar($(contenedor), elementos.map(([id, titulo, activa, ir]) =>
      h("button", { key: id, type: "button", "data-id": id, "aria-current": activa ? "page" : null, onclick: ir }, K.t(titulo))));
  }

  function navegacion() {
    const actual = seccionDe(vista);
    pestanas("secciones", SECCIONES.filter((s) => s.vistas.some(disponible)).map((s) =>
      [s.id, s.titulo, s === actual, () => K.irA(ultima.get(s.id) ?? s.vistas.find(disponible))]));
    const hermanas = actual.vistas.filter(disponible);
    pestanas("vistas", hermanas.length > 1 ? hermanas.map((v) => [v, VISTAS[v], v === vista, () => K.irA(v)]) : []);
  }

  function dibujar(opciones = {}) {
    if (!disponible(vista)) vista = seccionDe(vista).vistas.find(disponible) ?? "ranking";
    const editando = vista === "modelo", falta = !editando && !datos.completo;
    raiz.dataset.vista = vista;
    navegacion();
    $("editor").hidden = !editando;
    $("figuras").hidden = editando || falta;
    $("pendientes").hidden = !falta;
    puente.vistaCambiada(vista, JSON.stringify(datos.completo ? Object.keys(VISTAS).filter(disponible) : []));
    if (editando) { K.dibujarEditor(datos, { forzar: opciones.forzar }); return; }
    if (falta) {
      K.montar($("pendientes"), [h("h2", null, K.t("Aún no hay resultados")),
        h("p", null, K.t("Para calcularlos falta completar:")), K.listaPendientes(),
        h("button", { type: "button", class: "principal", onclick: () => K.irA("modelo") }, K.t("Ir al modelo"))]);
      return;
    }
    // Los cálculos largos llegan después: Python los hace al saber qué vista está abierta.
    const espera = datos[vista] === null;
    $("calculando").hidden = !espera;
    for (const s of document.querySelectorAll(".figura")) {
      s.classList.toggle("visible", (s.id === `fig-${vista}` && !espera) || (vista === "sensibilidad" && s.id === "fig-ranking"));
    }
    dibujarControles();
    if (espera) { $("tabla").hidden = true; return; }
    const fig = paraFiguras(datos);
    K.figuras[vista].actualizar(fig, opciones);
    if (vista === "sensibilidad") K.figuras.ranking.actualizar(fig, opciones);
    dibujarTabla();
  }

  // Las figuras usan el nombre corto donde lo haya; las tablas y el editor, el completo.
  const enFiguras = new WeakMap();
  function paraFiguras(d) {
    if (enFiguras.has(d)) return enFiguras.get(d);
    const cambiar = (e) => (e?.corto ? { ...e, nombre: e.corto, codigo: e.corto, completo: e.nombre } : e);
    const arbol = (n) => ({ ...cambiar(n), hijos: n.hijos.map(arbol) });
    const f = { ...d,
      alternativas: d.alternativas.map(cambiar), criterios: d.criterios.map(cambiar),
      hojas: d.hojas.map(cambiar), explorables: d.explorables.map(cambiar),
      jerarquia: d.jerarquia && arbol(d.jerarquia),
      matrices: d.matrices.map((m) => ({ ...cambiar(m), codigo: undefined, elementos: m.elementos.map(cambiar) })) };
    enFiguras.set(d, f);
    return f;
  }

  // Claves usadas en la figura y su significado: «VS, viabilidad social; AMB, …».
  const literal = (texto) => texto.replace(/[.*+?^$()|[\]{}\\]/g, "\\$&");
  function claves(svg) {
    const textos = [...svg.querySelectorAll("text")].map((n) => n.textContent).join("\n");
    const vistas = new Map();
    const criterios = new Set([...datos.explorables, ...datos.hojas].map((c) => c.id));
    for (const e of [...datos.alternativas, ...datos.explorables, ...datos.hojas]) {
      if (!e.corto || e.corto === e.nombre || vistas.has(e.corto)) continue;
      const exp = new RegExp(`(^|[^\\p{L}\\p{N}])${literal(e.corto)}($|[^\\p{L}\\p{N}])`, "u");
      if (!exp.test(textos)) continue;
      let nombre = e.nombre || K.t("(sin nombre)");
      // «Viabilidad social» pasa a «viabilidad social»; las siglas y los nombres de alternativa, no.
      if (criterios.has(e.id) && /^\p{Lu}\p{Ll}/u.test(nombre)) nombre = nombre.charAt(0).toLocaleLowerCase(K.idioma()) + nombre.slice(1);
      vistas.set(e.corto, nombre);
    }
    return [...vistas].map(([c, n]) => `${c}, ${n}`).join("; ");
  }

  function dibujarTabla() {
    const visible = $("ver-tabla").checked;
    $("tabla").hidden = !visible;
    if (!visible || datos[vista] === null) return;
    const { titulo, columnas, filas } = K.figuras[vista].tabla(datos);
    const caja = d3.select("#tabla");
    caja.selectChildren().remove();
    const tabla = caja.append("table");
    tabla.append("caption").text(titulo);
    tabla.append("thead").append("tr").selectAll("th").data(columnas).join("th").text(String);
    tabla.append("tbody").selectAll("tr").data(filas).join("tr")
      .selectAll("td").data((f) => f).join("td").text(String);
  }

  function dibujarControles() {
    const moviendo = vista === "dinamica" ? datos.dinamica.movida : K.explorado(datos) !== "";
    $("restablecer").hidden = !moviendo && vista !== "sensibilidad";
    $("restablecer").disabled = !moviendo;
    for (const n of document.querySelectorAll(".de-sensibilidad")) n.hidden = vista !== "sensibilidad";
    for (const n of document.querySelectorAll(".de-matriz")) n.hidden = vista !== "matriz" || datos.matrices.length < 2;
    for (const n of document.querySelectorAll(".de-montecarlo")) n.hidden = !["montecarlo", "sobol"].includes(vista);
    for (const n of document.querySelectorAll(".de-smaa")) n.hidden = vista !== "smaa";
    $("respetar-orden").checked = datos.respetarOrden;
    $("criterios").hidden = vista !== "sensibilidad";
    const opciones = (id, lista) => d3.select(id).selectAll("option").data(lista).join("option")
      .attr("value", (o) => o[0]).text((o) => o[1]);
    opciones("#criterio", datos.explorables.map((c) => [c.id, " ".repeat(c.nivel) + K.corto(c)]));
    $("criterio").value = datos.criterioActivo;
    opciones("#matriz", datos.matrices.map((m) => [m.id, m.id === "objetivo" ? K.t("Criterios principales") : K.corto(m)]));
    if (datos.matrices.length) {
      $("matriz").value = (datos.matrices.find((m) => m.id === K.estado.matriz) ?? datos.matrices[0]).id;
    }
    for (const [id, valor] of [["pesos", datos.variacion.pesos], ["notas", datos.variacion.notas]]) {
      opciones(`#variacion-${id}`, VARIACIONES.map((v) => [v, `±${K.fmt.pct0(v)}`]));
      $(`variacion-${id}`).value = valor;
    }
    $("modo").value = datos.modo;
    $("metodo").value = datos.metodo;
    if (pendiente === null) mostrarPeso(datos.peso);
    d3.select("#criterios").selectAll("li").data(datos.criterios)
      .join((e) => {
        const li = e.append("li");
        li.append("span").attr("class", "muestra");
        li.append("span").attr("class", "texto");
        return li;
      })
      .classed("activo", (c) => c.id === datos.criterioActivo)
      .call((li) => li.select(".muestra").style("background", (_, i) => K.colorCriterio(i)))
      .select(".texto").text((c) => `${K.corto(c)} ${K.fmt.pct(c.peso)}`);
  }

  // Los elementos, sus nombres y su orden: si cambian, las figuras se crean de nuevo.
  const huella = (d) => JSON.stringify([K.idioma(), d.alternativas.map((a) => [a.id, a.nombre, a.codigo, a.corto]),
    d.criterios.map((c) => [c.id, c.nombre, c.codigo, c.corto]), d.hojas.map((c) => [c.id, c.nombre, c.corto]),
    d.notas?.rangos.map(Boolean), d.notas?.ganadora]);

  function recibir(texto) {
    datos = JSON.parse(texto);
    enVuelo = false;
    const siguiente = pendiente;
    let soloPeso = false;
    if (datos.completo) {
      const nueva = huella(datos);
      if (nueva !== estructura) for (const f of Object.values(K.figuras)) f.reiniciar();
      estructura = nueva;
      // Al explorar, las curvas no cambian y basta con mover el peso.
      const base = JSON.stringify([datos.criterioActivo, datos.sensibilidad, nueva]);
      soloPeso = base === explorado;
      explorado = base;
    }
    dibujar({ duracion: arrastrando ? 120 : K.DURACION, soloPeso, forzar: datos.forzar });
    if (siguiente) {
      pendiente = null;
      pedir(siguiente, arrastrando);
    }
  }
  // --- Exportación -----------------------------------------------------------
  const PROPIEDADES = ["fill", "fill-opacity", "stroke", "stroke-opacity", "stroke-width", "stroke-linecap",
    "stroke-linejoin", "stroke-dasharray", "paint-order", "opacity", "font-family", "font-size",
    "font-weight", "font-variant-numeric", "text-anchor"];

  // normal: el lienzo entero y un margen; pequeño y ninguno: ajustado a lo dibujado.
  const MARGENES = { normal: 16, pequeno: 4, ninguno: 0 };
  const LINEA_CLAVES = 14;

  // Caja de lo que se ve, en coordenadas del SVG, sin el fondo ni lo que no se exporta.
  function cajaDibujada(svg) {
    const inversa = svg.getScreenCTM().inverse();
    let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
    for (const n of svg.querySelectorAll("text, rect, circle, ellipse, line, path, polygon, polyline")) {
      if (n.matches(".fondo") || n.closest(".no-exportar, .zona")) continue;
      if (n.matches("text") && !n.textContent.trim()) continue;
      const estilo = getComputedStyle(n);
      if (estilo.visibility === "hidden" || estilo.display === "none") continue;
      const r = n.getBoundingClientRect();
      if (!r.width && !r.height) continue;
      const grueso = n.matches("text") ? 0 : (parseFloat(estilo.strokeWidth) || 0) / 2;
      for (const [px, py] of [[r.left, r.top], [r.right, r.bottom]]) {
        const p = new DOMPoint(px, py).matrixTransform(inversa);
        x0 = Math.min(x0, p.x - grueso); y0 = Math.min(y0, p.y - grueso);
        x1 = Math.max(x1, p.x + grueso); y1 = Math.max(y1, p.y + grueso);
      }
    }
    if (!Number.isFinite(x0)) return null;
    return { x: Math.floor(x0), y: Math.floor(y0), width: Math.ceil(x1) - Math.floor(x0), height: Math.ceil(y1) - Math.floor(y0) };
  }

  // Parte el texto de las claves en líneas que caben en el ancho.
  function lineasDeClaves(texto, ancho) {
    const lineas = [];
    let actual = "";
    for (const palabra of texto.split(" ")) {
      const prueba = actual ? `${actual} ${palabra}` : palabra;
      if (actual && K.anchoTexto(prueba, 10.5) > ancho) { lineas.push(actual); actual = palabra; } else actual = prueba;
    }
    if (actual) lineas.push(actual);
    return lineas;
  }

  // Copia autónoma del SVG: los estilos calculados pasan a ser atributos.
  function serializar(svg, { margen = "normal", leyenda = false } = {}) {
    const copia = svg.cloneNode(true);
    const originales = [svg, ...svg.querySelectorAll("*")];
    const copias = [copia, ...copia.querySelectorAll("*")];
    originales.forEach((nodo, i) => {
      const destino = copias[i];
      if (!nodo.closest("defs")) {
        const estilo = getComputedStyle(nodo);
        const esTexto = nodo.matches("text, tspan");
        for (const p of PROPIEDADES) {
          if (/^(font|text)/.test(p) && !esTexto) continue;
          destino.setAttribute(p, estilo.getPropertyValue(p).replaceAll('"', "'"));
        }
      }
      destino.removeAttribute("style");
      destino.removeAttribute("tabindex");
    });
    copia.querySelectorAll(".no-exportar, .zona").forEach((n) => n.remove());
    copia.querySelectorAll("[class]").forEach((n) => n.removeAttribute("class"));

    const { width, height } = svg.viewBox.baseVal;
    const espacio = MARGENES[margen] ?? MARGENES.normal;
    const dibujo = (margen !== "normal" && cajaDibujada(svg)) || { x: 0, y: 0, width, height };

    // Debajo, si se pide, el significado de los nombres cortos.
    const texto = leyenda ? claves(svg) : "";
    if (texto) {
      const muestra = getComputedStyle(svg.querySelector(".subtitulo"));
      const lineas = lineasDeClaves(texto, Math.max(dibujo.width, 300));
      const bloque = document.createElementNS("http://www.w3.org/2000/svg", "text");
      for (const [atributo, valor] of [["fill", muestra.fill], ["font-family", muestra.fontFamily.replaceAll('"', "'")],
        ["font-size", "10.5px"], ["font-weight", "400"], ["text-anchor", "start"]]) bloque.setAttribute(atributo, valor);
      const arriba = dibujo.y + dibujo.height + 10;
      lineas.forEach((linea, k) => {
        const tspan = document.createElementNS("http://www.w3.org/2000/svg", "tspan");
        tspan.setAttribute("x", dibujo.x);
        tspan.setAttribute("y", arriba + 10 + k * LINEA_CLAVES);
        tspan.textContent = linea;
        bloque.append(tspan);
      });
      copia.append(bloque);
      dibujo.height += 10 + lineas.length * LINEA_CLAVES;
    }

    // Margen alrededor de la figura, también cubierto por el fondo.
    const caja = { x: dibujo.x - espacio, y: dibujo.y - espacio,
                   width: dibujo.width + 2 * espacio, height: dibujo.height + 2 * espacio };
    copia.setAttribute("viewBox", Object.values(caja).join(" "));
    copia.setAttribute("width", caja.width);
    copia.setAttribute("height", caja.height);
    for (const [k, v] of Object.entries(caja)) copia.querySelector("rect").setAttribute(k, v);
    copia.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    return new XMLSerializer().serializeToString(copia);
  }

  async function aPng(texto, escala) {
    const imagen = new Image();
    imagen.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(texto)}`;
    await imagen.decode();
    const lienzo = document.createElement("canvas");
    lienzo.width = imagen.naturalWidth * escala;
    lienzo.height = imagen.naturalHeight * escala;
    lienzo.getContext("2d").drawImage(imagen, 0, 0, lienzo.width, lienzo.height);
    return lienzo.toDataURL("image/png");
  }

  async function exportar(id, escala, opciones = {}) {
    try {
      dibujar({ duracion: 0 });
      while (datos[vista] === null) await new Promise((r) => setTimeout(r, 30));
      await new Promise((r) => setTimeout(r, 80)); // las transiciones de 0 ms acaban en otro fotograma
      const texto = serializar(K.figuras[vista].svg(), opciones);
      puente.entregarExportacion(id, escala ? await aPng(texto, escala) : texto, "");
    } catch (e) {
      puente.entregarExportacion(id, "", String(e));
    }
  }

  function traducir() {
    for (const n of document.querySelectorAll("[data-t]")) n.textContent = K.t(n.dataset.t);
  }

  // API que usa Python.
  Object.assign(K, {
    exportar,
    datos: () => datos, // los últimos recibidos de Python (para las pruebas)
    fijarVista: (v) => K.irA(v),
    irASeccion(id) {
      const s = SECCIONES.find((x) => x.id === id);
      if (datos && s.vistas.some(disponible)) K.irA(ultima.get(id) ?? s.vistas.find(disponible));
    },
    fijarTema(tema) {
      raiz.dataset.theme = tema;
      if (datos) dibujar({ duracion: 0 });
    },
    fijarIdioma(idioma, textos) {
      K.fijarTextos(idioma, textos);
      traducir();
      for (const f of Object.values(K.figuras)) f.reiniciar();
      if (datos) dibujar({ duracion: 0 });
    },
    // Un proyecto nuevo o recién abierto empieza sin nada elegido del anterior.
    empezar(v) {
      K.reiniciarEditor();
      K.estado.matriz = null;
      ultima.clear();
      pendiente = null;
      K.irA(v);
    },
    // Da por terminada la casilla que se esté editando y avisa cuando Python ya la tiene.
    confirmar() {
      const activo = document.activeElement;
      if (activo?.matches("input, textarea")) { activo.blur(); activo.focus(); }
      puente.edicionConfirmada();
    },
  });

  $("peso").addEventListener("input", (ev) => pedirPeso(+ev.target.value, true));
  $("peso").addEventListener("change", (ev) => pedirPeso(+ev.target.value, false));
  K.figuras.sensibilidad.alCambiarPeso(pedirPeso);
  K.figuras.dinamica.alMover((id, w, arrastre) => pedir(() => puente.fijarDinamico(id, w), arrastre));
  const alElegir = (id, f) => $(id).addEventListener("change", (ev) => {
    arrastrando = false;
    f(ev.target.value);
  });
  alElegir("criterio", (v) => puente.elegirCriterio(v));
  for (const id of ["variacion-pesos", "variacion-notas"]) {
    alElegir(id, () => puente.fijarVariacion(+$("variacion-pesos").value, +$("variacion-notas").value));
  }
  $("respetar-orden").addEventListener("change", (ev) => puente.respetarOrden(ev.target.checked));
  alElegir("modo", (v) => K.editar("editar_proyecto", ["modo", v]));
  alElegir("metodo", (v) => K.editar("editar_proyecto", ["metodo", v]));
  alElegir("matriz", (v) => { K.estado.matriz = v; dibujar({ duracion: 0 }); });
  $("restablecer").addEventListener("click", () => {
    arrastrando = false;
    if (vista === "dinamica") puente.restablecerDinamica();
    else puente.restablecer();
  });
  $("ver-tabla").addEventListener("change", dibujarTabla);

  new QWebChannel(qt.webChannelTransport, (canal) => {
    puente = canal.objects.puente;
    K.puente = puente;
    puente.datos.connect(recibir);
    puente.listo();
  });
})();