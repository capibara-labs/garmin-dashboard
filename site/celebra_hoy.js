// Celebrations on Entrenamiento (Hoy), Grupos (Viajes) and Progreso > Cuerpo: what is new for THIS account, what it says, when it opens.
// Python decides what is celebrated (`datos.celebraciones.hoy` and `.cuerpo`, the trips of `ui`); here it is compared with what was seen.
// The trainings' and the trips' celebrations are ONE queue at the top of BOTH tabs until each card is closed (✕) or its days pass (`DIAS`):
// arrivals and prizes first, then the trainings. InBody shows only on Cuerpo. The memory is `VISTOS` (vistos.js): `c:<id>` per thing
// (closed = seen), `i:hoy` (the first visit was noted) and `i:cuerpo` (date of the last InBody seen).
// Without an account key (coach, local build) there is nothing. The pure logic goes apart from the DOM.
const CELEBRA_HOY = (() => {
  const ESPERA_MS = 1000;
  /** How many local days each kind stays if nobody closes it, from the day the account was first shown it (that day is the first).
   *  The kind is what the id starts with; an arrival or a thing won has no kind in its id. */
  const DIAS = { primera: 2, sesion: 1, record: 2, larga: 2, carrera: 2, semana: 2, plan: 3, inbody: 7 };
  const DIAS_VIAJES = 3;

  // ---------- lógica pura ----------

  /** {id: fecha} de todo lo de la lista, con las sesiones que cubre cada semana (con la fecha de la semana). */
  const marcas = (lista) => {
    const m = {};
    for (const x of lista) {
      m[x.id] = x.fecha;
      for (const id of x.cubre || []) m[id] = x.fecha;
    }
    return m;
  };

  const tipoDe = (id) => { const t = String(id).split(":"); return t.length > 1 && t[0] in DIAS ? t[0] : null; };
  /** True if `id`, first shown on `primera`, had its last day before `dia` (both local days, YYYY-MM-DD). */
  const caduco = (id, primera, dia) => (Date.parse(dia) - Date.parse(primera)) / 86400000 >= (DIAS[tipoDe(id)] || DIAS_VIAJES);

  /** Lo de la lista que esta cuenta no ha visto (el id de una semana vista no hace falta: sus sesiones van en `cubre`). */
  const nuevas = (lista, vistos) => lista.filter((x) => !(x.id in vistos));

  /** Lo que dice la tarjeta: { escena, titulo, lineas, marcas, datos } o null si no hay nada. `nuevas` ya viene en orden de prioridad
   *  (plan > carrera > récord > más larga > semana > sesión): la escena es la del mayor (con varios récords, el primero: el de la
   *  distancia más larga) y los demás van como líneas. Las sesiones que cubre una semana nueva no se repiten; las de otra semana sí. */
  const contenido = (nuevas_) => {
    const cubiertas = new Set(nuevas_.filter((x) => x.tipo === "semana").flatMap((x) => x.cubre || []));
    const lista = nuevas_.filter((x) => !(x.tipo === "sesion" && cubiertas.has(x.id)));   // las cubiertas igual se anotan (marcas)
    if (!lista.length) return null;
    const tituloSemana = (x) => T(x.pasada ? "sitio.celebra.t_semana_pasada" : "sitio.celebra.t_semana");
    const tituloRecord = (x) => T("sitio.celebra.t_record", { dist: x.nombre });
    const detalle = {   // las líneas de la escena del mayor
      primera: () => [T("sitio.celebra.l_primera")],
      plan: (x) => [T("sitio.celebra.l_plan", { semanas: x.semanas, hechas: x.hechas, total: x.total })],
      carrera: (x) => [T("sitio.celebra.l_carrera", { km: fmt(U.dist(x.km, 2), 2), tiempo: CELEBRA.reloj(x.tiempo_s) })],
      semana: (x) => [T(x.sesiones === 1 ? "sitio.celebra.l_cumpliste_uno" : "sitio.celebra.l_cumpliste", { n: x.sesiones })],
      record: (x) => [T("sitio.celebra.l_tiempo", { tiempo: CELEBRA.reloj(x.ahora_s) }), T("sitio.celebra.l_antes", { tiempo: CELEBRA.reloj(x.antes_s) })],
      larga: (x) => [T("sitio.celebra.l_larga_antes", { km: fmt(U.dist(x.antes_km), 1), u: U.label() })],
      sesion: (x) => {
        const hecha = T("sitio.celebra.l_hecha", { nombre: x.nombre, min: x.minutos });
        return x.mas_larga ? [hecha, textoMasLarga(x.mas_larga)] : [hecha];
      },
    };
    const resumen = {   // una línea por logro que no es el mayor
      primera: (x) => T("sitio.celebra.t_primera", { km: fmt(U.dist(x.km), 1), u: U.label() }),
      plan: () => T("sitio.celebra.t_plan"), carrera: (x) => detalle.carrera(x)[0], semana: tituloSemana, record: tituloRecord,
      larga: (x) => textoMasLarga({ tipo: x.clase, km: x.km }), sesion: (x) => detalle.sesion(x)[0],
    };
    const [mayor, ...otros] = lista;
    const titulo = {
      primera: () => resumen.primera(mayor),
      plan: () => T("sitio.celebra.t_plan"), carrera: () => T("sitio.celebra.t_carrera"), semana: () => tituloSemana(mayor),
      record: () => tituloRecord(mayor),
      larga: () => T(mayor.clase === "caminata" ? "sitio.celebra.t_larga_caminata" : "sitio.celebra.t_larga_corrida"),
      sesion: () => (lista.length === 1 ? T("sitio.celebra.t_sesion") : T("sitio.celebra.t_sesiones", { n: lista.length })),
    }[mayor.tipo]();
    const enSuUnidad = (x) => ({ ...x, antes: U.dist(x.antes_km), ahora: U.dist(x.km), u: U.label() });   // the scene only draws numbers
    return { escena: mayor.tipo, titulo, lineas: [...detalle[mayor.tipo](mayor), ...otros.map((x) => resumen[x.tipo](x))],
      marcas: marcas(nuevas_), ids: lista.map((x) => x.id), datos: mayor.tipo === "larga" ? enSuUnidad(mayor) : mayor };
  };

  /** Lo que dice la tarjeta de InBody (ya sabemos que es nueva): { escena, titulo, lineas, marcas } o null sin mejora.
   *  Prime > mejora: con prime, la mejora de grasa o músculo va como línea. */
  const contenidoCuerpo = (c) => {
    if (!c || !c.tipo) return null;
    const x = c.datos || {}, f1 = (n) => Number(n).toFixed(1), prime = c.tipo === "prime";
    const lineas = [];
    if (prime) lineas.push(T("sitio.celebra.l_prime", { ahora: f1(x.pgc) }), T("sitio.celebra.l_prime_antes", { antes: f1(x.prime_pgc) }));
    if (["grasa", "ambas"].includes(x.mejora)) lineas.push(T("sitio.celebra.l_grasa", { antes: f1(x.pgc_antes), ahora: f1(x.pgc) }));
    if (["musculo", "ambas"].includes(x.mejora)) lineas.push(T("sitio.celebra.l_musculo", { antes: f1(x.mme_antes), ahora: f1(x.mme) }));
    const titulo = { grasa: "sitio.celebra.t_grasa", musculo: "sitio.celebra.t_musculo", ambas: "sitio.celebra.t_ambas",
      prime: c.superado ? "sitio.celebra.t_prime" : "sitio.celebra.t_prime_alcanzado" }[c.tipo];
    return titulo ? { escena: c.tipo, titulo: T(titulo), lineas, marcas: { [c.id]: c.fecha } } : null;
  };

  /** Lo que se ganó en Viajes: `items` = [{ paso, grupo?, zona, fuente: {viste, foto, reloj} }] (un paso por viaje; `paso.nuevo` = lo cruzaste esta semana) y
   *  `llegadas` = [{ llegada, grupo?, fuente }] (`ui.viaje.llegada` y la de cada `ui.viajes_grupo`, ya elegidas por Python). Solo los `nuevo`, uno por `cosa` y sin los ya
   *  vistos (`vistos` = {cosa o id de llegada: 1}). Una sola tarjeta: la llegada primero («¡Llegaste a <ruta>!» o, si repites, «¡Ganaste otra vez el sello de <ruta>! ×N»),
   *  y una fila por cosa ganada con su botón «Ver»: el sello (con su dibujo) → pasaporte, lo demás → Mi monito.
   *  -> { escena: "cosa", titulo, lineas (the dato, only with one thing and no arrival), filas [{id, texto, href, ver, sello?}], marcas, datos } o null. */
  const contenidoViajes = (items, vistos = {}, llegadas = []) => {
    const lista = [], hay = new Set();
    for (const x of items) {
      const p = x && x.paso;
      if (!p || !p.nuevo || !p.cosa || hay.has(p.cosa)) continue;
      const cosas = p.cosas && p.cosas.length ? p.cosas : [p.cosa];   // the summary of an absence is seen when its things are
      if (cosas.every((id) => id in vistos)) continue;
      hay.add(p.cosa);
      lista.push(x);
    }
    const nuevas = (llegadas || []).filter((x) => x && x.llegada && x.llegada.id && !(x.llegada.id in vistos));
    if (!lista.length && !nuevas.length) return null;
    const nombreDe = (x) => x.paso.titulo || x.paso.nombre || "";
    const verMonito = (zona) => (zona ? `#monito/${zona}` : "#monito");
    // one row per thing: «{name} · {place} · {group}» (a personal thing has no group; a prize has its title and no place)
    const filasLlegada = [], premiosLlegada = [];
    for (const x of nuevas) {
      const ll = x.llegada;
      // the one that won a postcard has its own card on Hoy (postal_hoy.js): its prizes and things are still celebrated here
      if (!ll.postal) filasLlegada.push({ id: `sello:${ll.id}`, texto: [T("sitio.celebra.l_sello", { ruta: ll.ruta }), x.grupo || T("sitio.celebra.tu_viaje")].join(" · "), sello: ll.sello, href: ll.href_pasaporte, ver: T("sitio.celebra.ver_pasaporte") });
      for (const q of ll.premios || []) {
        const id = `premio_${String(q.href).replace("#monito/", "")}_${q.clave}`;
        if (id in vistos || hay.has(id) || premiosLlegada.some((r) => r.id === id)) continue;   // seen, or already a row
        const deGrupo = x.grupo && String(q.href).startsWith("#juntos");   // «Desbloquearon: …» of two groups reads the same: say whose
        const texto = deGrupo ? `${q.titulo} · ${x.grupo}` : q.titulo;
        premiosLlegada.push({ id, texto, href: q.href, ver: T("sitio.celebra.ver"), cosa: q.cosa });   // `cosa`: the garment's own drawing
      }
    }
    // a long absence: ONE summary item with a list
    const unico = !nuevas.length && lista.length === 1 ? lista[0].paso : null;
    const resumen = unico && unico.cosa === "resumen_nuevas" ? unico : null;
    // «Faja · el 15 de enero»: the day it was earned is said when it was not today
    const textoDe = (x) => {
      const lugar = x.paso.titulo ? "" : x.paso.lugar;
      return [nombreDe(x), lugar, x.grupo, x.paso.cuando].filter(Boolean).join(" · ");
    };
    const filaCosa = (x) => ({
      id: resumen ? resumen.cosas[0] : x.paso.cosa,
      texto: resumen ? T("sitio.celebra.todo_monito") : textoDe(x),
      href: verMonito(x.paso.zona || x.zona),
      ver: T("sitio.celebra.ver"),
    });
    const filasCosas = lista.map(filaCosa);
    const filas = [...filasLlegada, ...premiosLlegada, ...filasCosas];
    if (!filas.length) return null;   // only arrivals whose postcard says it all
    const lineas = resumen ? resumen.lista : !nuevas.length && lista.length === 1 && lista[0].paso.dato ? [lista[0].paso.dato] : [];
    const primera = lista[0] || nuevas[0], fuente = primera.fuente || {};
    const deResumen = resumen ? resumen.cosas.map((id, i) => ({ id, nombre: resumen.lista[i] || "" })) : null;
    const cosasLista = deResumen || lista.map((x) => ({ id: x.paso.cosa, nombre: nombreDe(x) }));
    const cosas = [...premiosLlegada.map((r) => ({ id: r.id, nombre: r.texto, dibujo: r.cosa })), ...cosasLista];
    let titulo;
    // several arrivals: no single group's name over another group's stamp
    if (nuevas.length > 1) {   // it names which trips: «Tu viaje y Lu y Karla»
      const nombres = nuevas.map((x) => x.grupo || T("sitio.celebra.tu_viaje"));
      const viajes = nombres.length === 2 ? T("sitio.postal.firma_y", { a: nombres[0], b: nombres[1] })
        : T("sitio.postal.firma_y", { a: nombres.slice(0, -1).join(", "), b: nombres[nombres.length - 1] });
      titulo = T("sitio.celebra.t_llegadas_de", { viajes });
    } else if (nuevas.length) {
      const ll = nuevas[0].llegada, grupo = nuevas[0].grupo || "", otra = ll.veces >= 2;   // a group arrival says whose it is
      const lugar = ll.lugar || ll.ruta;   // an ordered trip: the place reached («Progreso»), not the stage («Mérida a Progreso»)
      if (ll.meta && !otra) titulo = T(grupo ? "sitio.celebra.g_t_meta" : "sitio.celebra.t_meta", { ruta: lugar, grupo });
      else if (grupo && otra) titulo = T("sitio.celebra.g_t_otra_vez", { ruta: ll.ruta, n: ll.veces, grupo });
      else if (grupo) titulo = T("sitio.celebra.g_t_llegaste", { ruta: lugar, grupo });
      else titulo = otra ? T("sitio.celebra.t_otra_vez", { ruta: ll.ruta, n: ll.veces }) : T("sitio.celebra.t_llegaste", { ruta: lugar });
    } else if (resumen) titulo = resumen.nombre;
    else if (lista.length === 1) titulo = T("sitio.celebra.t_cosa", { nombre: nombreDe(primera) });
    else titulo = T("sitio.celebra.t_cosas", { n: filas.length });   // the number is the rows listed below
    // the arrival at a goal is the big festejo and leads to the two choices, which wait at the top of the trip page
    const alMeta = nuevas.length === 1 && nuevas[0].llegada.meta ? nuevas[0].llegada : null;
    const lineaMeta = alMeta && T(alMeta.fin ? "sitio.celebra.fin_linea" : "sitio.celebra.meta_linea");   // the last goal has no next one
    return {
      escena: "cosa", titulo, filas, lineas: alMeta ? [...lineas, lineaMeta] : lineas,
      liga: alMeta ? { texto: T("sitio.celebra.meta_liga"), href: alMeta.href_viaje } : undefined,
      marcas: Object.fromEntries([...nuevas.map((x) => x.llegada.id), ...cosas.map((c) => c.id)].map((id) => [id, 1])),
      datos: { nuevas: cosas.map((c) => c.dibujo || c.id), nombres: cosas.map((c) => c.nombre), viste: fuente.viste || [], foto: fuente.foto || null, reloj: !!fuente.reloj },
    };
  };

  /** Los pasos de Viajes en `u` (= `ui()`): el de tu viaje y el de cada viaje de grupo, con el monito de quien mira. */
  const pasosViajes = (u) => {
    const items = [], v = (u || {}).viaje;
    const mira = (x) => ({ viste: x.viste, foto: x.foto, reloj: x.reloj });
    // the card's own «new thing» does not know the day it was earned: the novedades entry of the same thing does
    const cuandoDe = (cosa) => ((((u || {}).novedades || []).find((n) => n && n.cosa === cosa)) || {}).cuando;
    if (v && v.paso) items.push({ paso: { ...v.paso, cuando: cuandoDe(v.paso.cosa) }, zona: v.paso.zona || v.zona, fuente: mira(v) });
    for (const g of (u || {}).viajes_grupo || []) {
      if (!g || !g.paso) continue;
      // the Viajes card's corredores carry no `yo`: Python sends the viewer first (web/viaje_grupo._corredores_hoy)
      const cs = g.corredores || [], yo = cs.find((c) => c.yo) || cs[0] || {};
      items.push({ paso: g.paso, grupo: typeof g.grupo === "string" ? g.grupo : "", zona: g.paso.zona || g.zona, fuente: mira(yo) });
    }
    // everything won while away (Python: `ui.novedades`, prizes then garments): one item each, the viewer's own monito
    const yo = v || {};
    for (const n of (u || {}).novedades || []) {
      if (n && n.cosa) items.push({ paso: { ...n, nuevo: true }, zona: n.zona, fuente: mira(yo), deNovedad: true });
    }
    return items;
  };

  /** Las llegadas nuevas de Viajes en `u` (= `ui()`): la de tu viaje y la de cada viaje de grupo (cada quien ve la suya), con el monito de quien mira. */
  const llegadasViajes = (u) => {
    const salida = [], v = (u || {}).viaje;
    const mira = (x) => ({ viste: x.viste, foto: x.foto, reloj: x.reloj });
    if (v && v.llegada) salida.push({ llegada: v.llegada, fuente: mira(v) });
    for (const g of (u || {}).viajes_grupo || []) {
      if (!g || !g.llegada) continue;
      const cs = g.corredores || [], yo = cs.find((c) => c.yo) || cs[0] || {};
      salida.push({ llegada: g.llegada, grupo: typeof g.grupo === "string" ? g.grupo : "", fuente: mira(yo) });
    }
    return salida;
  };

  // ---------- what was seen (the account's memory: vistos.js) ----------

  /** The account key; null without one (coach, local build) or when nothing can be remembered. */
  const llaveDe = () => (VISTOS.listo() ? VISTOS.cuenta() : null);
  const marca = (id) => VISTOS.leer(`c:${id}`);
  /** {hoy?: {id: day}, viajes: {id: day}, cuerpo?: "date", primera?: {id: day}}: `hoy` only after the first visit of the account,
   *  `primera` only of what is still waiting for its ✕. */
  const leer = () => {
    const vistas = {}, primera = {};
    for (const k of VISTOS.claves("c:")) {
      const m = VISTOS.leer(k), id = k.slice(2);
      if (m.cerrada) vistas[id] = m.cerrada;
      else if (m.primera) primera[id] = m.primera;
    }
    const cuerpo = VISTOS.leer("i:cuerpo");
    return { hoy: VISTOS.leer("i:hoy") ? vistas : undefined, viajes: vistas, cuerpo: cuerpo ? cuerpo.valor || "" : undefined, primera };
  };
  const cerrarTodas = (ids) => ids.forEach((id) => VISTOS.marcar(`c:${id}`, { cerrada: true }));
  /** Quita las llaves de la animación anterior (semana-vista-*). */
  const limpiarViejas = () => {
    try {
      for (const k of Object.keys(localStorage).filter((x) => x.startsWith("semana-vista-"))) localStorage.removeItem(k);
    } catch (e) { /* sin almacenamiento: nada que limpiar */ }
  };
  const anotar = (nuevasMarcas) => {
    cerrarTodas(Object.keys(nuevasMarcas));
    VISTOS.marcar("i:hoy", { cerrada: true });
  };
  const anotarCuerpo = (fecha) => VISTOS.marcar("i:cuerpo", { cerrada: true, valor: fecha });
  const anotarViajes = (nuevasMarcas) => cerrarTodas(Object.keys(nuevasMarcas));
  /** The phone's local date (YYYY-MM-DD). */
  const diaLocal = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
  /** A card plays its animation only the first time the account is shown it; after that it enters on its final frame. */
  const estrena = (ids) => !ids.every(marca);
  /** Notes the day the account was first shown each id (the first one stays). */
  const anotarPrimera = (ids) => ids.forEach((id) => VISTOS.marcar(`c:${id}`));
  /** What had its last day counts as seen, as if it had been closed: it never comes back. */
  const caducar = () => {
    const r = leer(), dia = diaLocal();
    for (const [id, visto] of Object.entries(r.primera)) {
      const tipo = tipoDe(id), fecha = id.slice("inbody:".length);
      if ((tipo === "inbody" && fecha <= (r.cuerpo || "")) || !caduco(id, visto, dia)) continue;
      if (tipo === "inbody") anotarCuerpo(fecha);
      else cerrarTodas([id]);
    }
  };
  /** The map scene of an arrival was seen: the Hoy card of that same arrival is seen too
   *  (`id` = `<p|g<id>>-<route>-<direction>-<times>`, the same as `ui.*.llegada.id`). */
  const marcarLlegada = (id) => {
    if (llaveDe() !== null) anotarViajes({ [id]: 1 });
  };
  /** True if the account has not celebrated `llegada` (`ui.viaje.llegada`, id per arrival) yet; false without anything to remember with. */
  const llegadaSinVer = (llegada) => !!(llegada && llegada.id) && llaveDe() !== null && !(marca(llegada.id) || {}).cerrada;
  /** Fecha de la última medición InBody que trae el data.json ("" si no hay: cualquier medición futura será nueva). */
  const fechaCuerpo = (d) => ((d.celebraciones || {}).cuerpo || {}).fecha || "";

  // ---------- DOM ----------

  const enApp = () => { const app = $("app"); return !(app && app.hidden) && !document.hidden; };
  const seVe = (id) => { const v = $(id); return !!v && !v.hidden && enApp(); };
  const abiertaEn = (l) => !!l.actual && !l.actual.cerrada;
  let enLista = true;   // #vista-viaje shows the list of trips (not the map or the passport, which use the same node)

  /** What a card shows by itself (the sessions a week covers are marked with it, but they are not on the card). */
  const idsDe = (c) => c.ids || Object.keys(c.marcas);
  /** Opens `c` as the card of `l` at the top of `donde`. `alCerrar`: the ✕; `alFin`: the animation ended (or it did not need to play). */
  function abrir(l, donde, c, { alCerrar, alFin, juega }) {
    document.querySelectorAll(".vr-globo").forEach((globo) => globo.remove());   // one notice at a time: the card says the same
    const nueva = { ids: idsDe(c), cerrada: false, nodo: null, fuente: c.fuente };
    const t = CELEBRA.tarjeta({ titulo: c.titulo, lineas: c.lineas, filas: c.filas, escena: CELEBRA.escena(c.escena, c.datos), liga: c.liga,
      onFin: alFin, onCerrar: () => { nueva.cerrada = true; alCerrar(); } });
    nueva.nodo = t.nodo;
    nueva.mas = t.mas;
    const vieja = l.actual;
    l.actual = nueva;
    if (vieja && !vieja.cerrada && vieja.nodo.isConnected) vieja.nodo.replaceWith(t.nodo);
    else donde.prepend(t.nodo);
    if (juega) vibrarApp("festejo");
    t.abrir({ jugar: juega });
    anotarPrimera(Object.keys(c.marcas));
  }

  // ---- Entrenamiento and Grupos: one queue, one card, in both tabs ----

  /** `datos`: the last data.json painted; `viajes`: some screen was painted already; `pedidos`: the drawing files asked for;
   *  `cargando`: how many of them are on their way; `cerradas`: what was closed on this page (a phone that cannot store
   *  does not repeat it). */
  const FESTEJO = { actual: null, espera: 0, datos: null, viajes: false, pedidos: {}, cargando: 0, cerradas: {} };

  /** The node where the shared card goes now: the tab in view, or null (another screen, the app in the background). */
  const dondeFestejo = () => {
    if (seVe("vista-hoy")) return $("vista-hoy");
    return enLista && seVe("vista-viaje") ? $("vista-viaje") : null;
  };
  /** Which part of the trips and trainings a pass takes: all of it, only what happened today, or only what is older. */
  const SOLO_HOY = "hoy", SOLO_ANTES = "antes";
  const deHoyMismo = (x) => !!x.llegada.hoy;
  const novedadDeHoy = (x) => !!x.deNovedad && !x.paso.cuando && x.paso.cosa !== "resumen_nuevas";
  const deViajes = (reg, parte) => {
    if (!FESTEJO.viajes) return null;
    const u = typeof ui === "function" ? ui() : {};
    let pasos = pasosViajes(u), llegadas = llegadasViajes(u);
    if (parte) {
      const esHoy = parte === SOLO_HOY;
      pasos = pasos.filter((x) => novedadDeHoy(x) === esHoy);
      llegadas = llegadas.filter((x) => deHoyMismo(x) === esHoy);
    }
    const c = contenidoViajes(pasos, { ...reg.viajes, ...FESTEJO.cerradas }, llegadas);
    return c && { ...c, fuente: "viajes" };
  };
  const deHoy = (reg, parte) => {
    const d = FESTEJO.datos;
    if (!d || !d.celebraciones || !reg.hoy) return null;
    let lista = d.celebraciones.hoy || [];
    if (parte) {
      const dia = ausenciaLarga();
      lista = lista.filter((x) => (x.fecha === dia) === (parte === SOLO_HOY));
    }
    const c = contenido(nuevas(lista, { ...reg.hoy, ...FESTEJO.cerradas }));
    return c && { ...c, fuente: "hoy" };
  };
  /** The local day Python calls today when «Mientras no estabas» is the one card of a long absence (`ui.mientras.todo`), else null.
   *  The card tells everything up to yesterday, so none of that plays; what was earned today still does. */
  const ausenciaLarga = () => {
    const u = typeof ui === "function" ? ui() : {};
    return u && u.mientras && u.mientras.todo ? u.mientras.hoy || "" : null;
  };
  /** What the account has not closed yet, in order: the arrival and the prizes, then the trainings. Read each time.
   *  After a long absence only what was earned today opens: the older is marked as seen (the card said it),
   *  so it never plays on the next visit either. */
  const cola = () => {
    if (llaveDe() === null) return [];
    const reg = leer();
    if (ausenciaLarga() === null) return [deViajes(reg), deHoy(reg)].filter(Boolean);
    const antiguas = [deViajes(reg, SOLO_ANTES), deHoy(reg, SOLO_ANTES)].filter(Boolean);
    if (!VISTOS.esCopia()) antiguas.forEach(anotarCerrada);
    return [deViajes(reg, SOLO_HOY), deHoy(reg, SOLO_HOY)].filter(Boolean);
  };
  const anotarCerrada = (c) => {
    Object.assign(FESTEJO.cerradas, c.marcas);
    if (llaveDe() === null) return;
    if (c.fuente === "viajes") anotarViajes(c.marcas);
    else anotar(c.marcas);
  };
  /** The trip card draws the runner and the stamp: those files load first. If one fails, that part simply has no drawing. */
  const dibujosListos = () => {
    const pide = (nombre, falta, cargar) => {
      if (!falta || FESTEJO.pedidos[nombre] || typeof cargar !== "function") return;
      FESTEJO.pedidos[nombre] = true;
      FESTEJO.cargando += 1;
      cargar().catch(() => {}).then(() => { FESTEJO.cargando -= 1; revisarFestejo(); });
    };
    const hayLlegada = llegadasViajes(typeof ui === "function" ? ui() : {}).length > 0;
    pide("corredor", typeof CORREDOR === "undefined", typeof cargarViajeHoy === "function" ? cargarViajeHoy : null);
    pide("sello", hayLlegada && typeof VIAJE === "undefined", typeof cargarViaje === "function" ? cargarViaje : null);
    return FESTEJO.cargando === 0;
  };
  /** The ids of the open card that are over: seen, past their last day, or (the trainings) no longer sent by Python. */
  const pasadas = () => {
    const a = FESTEJO.actual, d = FESTEJO.datos;
    if (llaveDe() === null) return a.ids;   // not this person's any more
    const vistas = leer().viajes;
    const manda = a.fuente === "hoy" && d && d.celebraciones ? marcas(d.celebraciones.hoy || []) : null;
    return a.ids.filter((id) => id in vistas || (manda && !(id in manda)));
  };
  /** What should open next: null with nothing new, or when the open card already says exactly what is left. */
  const porAbrir = (lista) => {
    if (VISTOS.esCopia()) return null;   // an old copy of the data opens nothing new: the fresh answer does
    if (!abiertaEn(FESTEJO)) return lista[0] || null;
    const a = FESTEJO.actual, misma = lista.find((c) => c.fuente === a.fuente);
    return misma && (pasadas().length || !idsDe(misma).every((id) => a.ids.includes(id))) ? misma : null;
  };
  const contarMas = (lista) => {
    if (abiertaEn(FESTEJO)) FESTEJO.actual.mas(lista.filter((c) => c.fuente !== FESTEJO.actual.fuente).length);
  };

  function abrirFestejo() {
    FESTEJO.espera = 0;
    const donde = dondeFestejo(), c = donde ? porAbrir(cola()) : null;
    if (!c || (c.fuente === "viajes" && !dibujosListos())) return;
    abrir(FESTEJO, donde, c, { juega: estrena(idsDe(c)), alFin: () => {},
      alCerrar: () => { anotarCerrada(c); abrirFestejo(); contarMas(cola()); } });   // closing one opens the next at once
    contarMas(cola());
  }

  /** Puts the open card at the top of the tab in view (the same node: it never plays again) and waits to open what is next. */
  function revisarFestejo() {
    if (llaveDe() !== null) caducar();
    const donde = dondeFestejo(), lista = cola();
    if (abiertaEn(FESTEJO)) {
      const a = FESTEJO.actual;
      if (pasadas().length === a.ids.length) {   // nothing left on it: it goes
        a.cerrada = true;
        a.nodo.remove();
      } else if (donde && donde.firstChild !== a.nodo) donde.prepend(a.nodo);
    }
    contarMas(lista);
    // the postcards of the week have their own place, outside this queue
    if (typeof POSTAL_HOY !== "undefined") POSTAL_HOY.poner(donde, abiertaEn(FESTEJO) ? FESTEJO.actual.nodo : null);
    const c = donde ? porAbrir(lista) : null;
    if (!c || (c.fuente === "viajes" && !dibujosListos())) {
      clearTimeout(FESTEJO.espera);
      FESTEJO.espera = 0;
    } else if (!FESTEJO.espera) FESTEJO.espera = setTimeout(abrirFestejo, ESPERA_MS);
  }

  let limpias = false;
  /** After painting Hoy or Viajes with `d` (data.json): the first visit of an account only notes what there is; then the card, if any. */
  function pintar(d) {
    if (!limpias) { limpias = true; limpiarViejas(); }
    FESTEJO.viajes = true;
    if (d && d.celebraciones) {
      FESTEJO.datos = d;
      const lista = d.celebraciones.hoy || [];
      if (llaveDe() !== null && !VISTOS.esCopia()) {
        const reg = leer();
        if (reg.cuerpo === undefined) anotarCuerpo(fechaCuerpo(d));   // the first visit to the app already notes InBody
        if (!reg.hoy) anotar(marcas(lista));
        else {
          const nuevo = nuevas(lista, reg.hoy);
          if (nuevo.length && !contenido(nuevo)) anotar(marcas(nuevo));   // only sessions another week already covers
        }
      }
    } else if (d) FESTEJO.datos = null;
    revisarFestejo();
  }
  /** After painting the list of Viajes. `d`: the data.json (without it, the last one painted stays). */
  function pintarViajes(d) {
    enLista = true;
    pintar(d);
  }
  /** Another screen (the map or the passport of your trip) took over #vista-viaje: no card there. */
  function quitarViajes() {
    enLista = false;
    revisarFestejo();
  }

  // ---- InBody: only on Progreso > Cuerpo ----

  const CUERPO = { actual: null, pendiente: null, espera: 0 };
  const cuerpoSeVe = () => { const c = $("prog-cuerpo"); return !!c && !c.hidden && seVe("vista-progreso"); };
  function abrirCuerpo() {
    CUERPO.espera = 0;
    if (!CUERPO.pendiente || !cuerpoSeVe()) return;
    const { contenido: c, fecha } = CUERPO.pendiente;
    CUERPO.pendiente = null;
    abrir(CUERPO, $("prog-cuerpo"), c, { juega: estrena(idsDe(c)), alFin: () => {}, alCerrar: () => anotarCuerpo(fecha) });
  }
  function revisarCuerpo() {
    if (llaveDe() !== null) caducar();
    const visto = (llaveDe() !== null && leer().cuerpo) || "", pasada = (ids) => ids.every((id) => id.slice("inbody:".length) <= visto);
    if (abiertaEn(CUERPO) && pasada(CUERPO.actual.ids)) {   // its days passed with the page open
      CUERPO.actual.cerrada = true;
      CUERPO.actual.nodo.remove();
    }
    if (!CUERPO.pendiente || !cuerpoSeVe()) { clearTimeout(CUERPO.espera); CUERPO.espera = 0; }
    else if (!CUERPO.espera) CUERPO.espera = setTimeout(abrirCuerpo, ESPERA_MS);
  }
  /** Al pintar Progreso > Cuerpo. Solo celebra una medición más nueva que la última vista. */
  function pintarCuerpo(d) {
    if (llaveDe() !== null) caducar();
    CUERPO.pendiente = null;
    if (llaveDe() !== null && d.celebraciones && !VISTOS.esCopia()) {
      const reg = leer(), cuerpo = d.celebraciones.cuerpo, fecha = fechaCuerpo(d), primera = reg.cuerpo === undefined;
      const c = !primera && fecha > reg.cuerpo ? contenidoCuerpo(cuerpo) : null;
      if (primera || (fecha > reg.cuerpo && !c)) anotarCuerpo(fecha);   // first time here, or nothing better: only noted
      if (!primera && abiertaEn(CUERPO)) $("prog-cuerpo").prepend(CUERPO.actual.nodo);
      const yaDicho = !!c && !!CUERPO.actual && Object.keys(c.marcas).every((id) => CUERPO.actual.ids.includes(id));
      if (c && !yaDicho) CUERPO.pendiente = { contenido: c, fecha };
    }
    clearTimeout(CUERPO.espera);
    CUERPO.espera = 0;
    revisarCuerpo();
  }

  /** On changing the view and on coming back to the app. */
  function revisar() {
    revisarFestejo();
    revisarCuerpo();
  }
  /** True while a celebration card is on screen (or about to open) where the person is looking: it says what a bubble would. */
  const hayTarjeta = () => (!!dondeFestejo() && (abiertaEn(FESTEJO) || cola().length > 0))
    || (cuerpoSeVe() && (!!CUERPO.pendiente || abiertaEn(CUERPO)));

  return {
    hayTarjeta, marcas, nuevas, contenido, contenidoCuerpo, contenidoViajes, pasosViajes, llegadasViajes,
    llegadaSinVer, marcarLlegada, pintar, pintarCuerpo, pintarViajes, quitarViajes, revisar };
})();
