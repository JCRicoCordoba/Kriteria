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
  };
  const SECCIONES = [
    { id: "modelo", titulo: "Modelo", vistas: ["modelo"] },
    { id: "resultados", titulo: "Resultados",
      vistas: ["ranking", "contribuciones", "sintesis", "pesos", "jerarquia", "matriz", "consistencia", "perfil"] },
    { id: "sensibilidad", titulo: "Sensibilidad", vistas: ["dinamica", "sensibilidad", "comparada", "notas", "smaa", "sobol", "montecarlo"] },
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
    K.figuras[vista].actualizar(datos, opciones);
    if (vista === "sensibilidad") K.figuras.ranking.actualizar(datos, opciones);
    dibujarTabla();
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
  const huella = (d) => JSON.stringify([K.idioma(), d.alternativas.map((a) => [a.id, a.nombre, a.codigo]),
    d.criterios.map((c) => [c.id, c.nombre, c.codigo]), d.hojas.map((c) => [c.id, c.nombre]),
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

  const MARGEN = 16;

  // Copia autónoma del SVG: los estilos calculados pasan a ser atributos.
  function serializar(svg) {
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
    // Margen alrededor de la figura, también cubierto por el fondo.
    const { width, height } = svg.viewBox.baseVal;
    const caja = { x: -MARGEN, y: -MARGEN, width: width + 2 * MARGEN, height: height + 2 * MARGEN };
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

  async function exportar(id, escala) {
    try {
      dibujar({ duracion: 0 });
      while (datos[vista] === null) await new Promise((r) => setTimeout(r, 30));
      await new Promise((r) => setTimeout(r, 80)); // las transiciones de 0 ms acaban en otro fotograma
      const texto = serializar(K.figuras[vista].svg());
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