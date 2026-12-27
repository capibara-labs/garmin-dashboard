// Celebrations on Entrenamiento (Hoy), Grupos (Viajes) and Progreso > Cuerpo: what is new for THIS phone, what it says, when it opens.
// Python decides what is celebrated (`datos.celebraciones.hoy` and `.cuerpo`, the trips of `ui`); here it is compared with what was seen.
// The trainings' and the trips' celebrations are ONE queue at the top of BOTH tabs until each card is closed (✕) or its days pass (`DIAS`):
// arrivals and prizes first, then the trainings. InBody shows only on Cuerpo. Memory in localStorage `celebrado-<key>`:
// { hoy: {id: date}, viajes: {thing: 1}, cuerpo: "date of the last InBody seen", jugadas: { dia, ids } (what played its animation today),
// primera: {id: local day this phone first showed it} (only of what is still waiting for its ✕) }.
// Without a key (coach, local build) or storage there is nothing. The pure logic goes apart from the DOM.
const CELEBRA_HOY = (() => {
  const DIAS_VISTOS = 21;
  const ESPERA_MS = 1000;
  /** How many local days each kind stays if nobody closes it, from the day THIS phone first showed it (that day is the first).
   *  The kind is what the id starts with; an arrival or a thing won has no kind in its id. */
  const DIAS = { sesion: 1, record: 2, larga: 2, carrera: 2, semana: 2, plan: 3, inbody: 7 };
  const DIAS_VIAJES = 3;

  // ---------- lógica pura ----------

  /** Quita de `vistos` ({id: fecha}) lo de hace más de 21 días respecto a `hoy` (AAAA-MM-DD). */
  const podar = (vistos, hoy) => {
    const limite = new Date(Date.parse(`${hoy}T00:00:00Z`) - DIAS_VISTOS * 86400000).toISOString().slice(0, 10);
    return Object.fromEntries(Object.entries(vistos).filter(([, fecha]) => String(fecha) >= limite));
  };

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

  /** Lo de la lista que este teléfono no ha visto (el id de una semana vista no hace falta: sus sesiones van en `cubre`). */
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
      plan: () => T("sitio.celebra.t_plan"), carrera: (x) => detalle.carrera(x)[0], semana: tituloSemana, record: tituloRecord,
      larga: (x) => textoMasLarga({ tipo: x.clase, km: x.km }), sesion: (x) => detalle.sesion(x)[0],
    };
    const [mayor, ...otros] = lista;
    const titulo = {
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
   *  vistos en este teléfono (`vistos` = {cosa o id de llegada: 1}). Una sola tarjeta: la llegada primero («¡Llegaste a <ruta>!» o, si repites, «¡Ganaste otra vez el sello de <ruta>! ×N»),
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
      filasLlegada.push({ id: `sello:${ll.id}`, texto: [T("sitio.celebra.l_sello", { ruta: ll.ruta }), x.grupo || T("sitio.celebra.tu_viaje")].join(" · "), sello: ll.sello, href: ll.href_pasaporte, ver: T("sitio.celebra.ver_pasaporte") });
      for (const q of ll.premios || []) {
        const id = `premio_${String(q.href).replace("#monito/", "")}_${q.clave}`;
        if (id in vistos || hay.has(id) || premiosLlegada.some((r) => r.id === id)) continue;   // seen, or already a row
        const deGrupo = x.grupo && String(q.href).startsWith("#juntos");   // «Desbloquearon: …» of two groups reads the same: say whose
        premiosLlegada.push({ id, texto: deGrupo ? `${q.titulo} · ${x.grupo}` : q.titulo, href: q.href, ver: T("sitio.celebra.ver") });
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
    const lineas = resumen ? resumen.lista : !nuevas.length && lista.length === 1 && lista[0].paso.dato ? [lista[0].paso.dato] : [];
    const primera = lista[0] || nuevas[0], fuente = primera.fuente || {};
    const deResumen = resumen ? resumen.cosas.map((id, i) => ({ id, nombre: resumen.lista[i] || "" })) : null;
    const cosasLista = deResumen || lista.map((x) => ({ id: x.paso.cosa, nombre: nombreDe(x) }));
    const cosas = [...premiosLlegada.map((r) => ({ id: r.id, nombre: r.texto })), ...cosasLista];
    let titulo;
    // several arrivals: no single group's name over another group's stamp
    if (nuevas.length > 1) titulo = T("sitio.celebra.t_llegadas", { n: nuevas.length });
    else if (nuevas.length) {
      const ll = nuevas[0].llegada, grupo = nuevas[0].grupo || "", otra = ll.veces >= 2;   // a group arrival says whose it is
      if (ll.meta && !otra) titulo = T(grupo ? "sitio.celebra.g_t_meta" : "sitio.celebra.t_meta", { ruta: ll.ruta, grupo });
      else if (grupo && otra) titulo = T("sitio.celebra.g_t_otra_vez", { ruta: ll.ruta, n: ll.veces, grupo });
      else if (grupo) titulo = T("sitio.celebra.g_t_llegaste", { ruta: ll.ruta, grupo });
      else titulo = otra ? T("sitio.celebra.t_otra_vez", { ruta: ll.ruta, n: ll.veces }) : T("sitio.celebra.t_llegaste", { ruta: ll.ruta });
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
      datos: { nuevas: cosas.map((c) => c.id), nombres: cosas.map((c) => c.nombre), viste: fuente.viste || [], foto: fuente.foto || null, reloj: !!fuente.reloj },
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
      if (n && n.cosa) items.push({ paso: { ...n, nuevo: true }, zona: n.zona, fuente: mira(yo) });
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

  // ---------- memoria del teléfono ----------

  const llaveDe = () => {
    const l = ((((typeof ui === "function" ? ui() : {}).primer_inicio || {}).barras) || {}).llave;
    return l === undefined || l === null ? null : `celebrado-${l}`;
  };
  /** { hoy?: {id: fecha}, cuerpo?: "fecha", viajes?: {cosa: 1} } | null (primera vez: sin registro, o roto) | undefined (el teléfono no deja leer).
   *  Un registro de antes sin `cuerpo` es primera vez para cuerpo; uno sin `hoy` (lo creó Cuerpo), primera vez para Hoy. */
  const leer = (llave) => {
    let texto;
    try { texto = localStorage.getItem(llave); } catch (e) { return undefined; }
    try {
      const v = JSON.parse(texto);
      const objeto = (x) => !!x && typeof x === "object" && !Array.isArray(x);
      const conocido = objeto(v) && (typeof v.cuerpo === "string"
        || [v.hoy, v.viajes, v.viajes_primera, v.jugadas, v.primera].some(objeto));
      return conocido ? v : null;
    } catch (e) { return null; }
  };
  const guardar = (llave, v) => { try { localStorage.setItem(llave, JSON.stringify(v)); return true; } catch (e) { return false; } };
  /** Mezcla en el registro lo que devuelve `parche(registro)`. */
  const actualizar = (llave, parche) => {
    const reg = leer(llave);
    if (reg !== undefined) guardar(llave, { ...(reg || {}), ...parche(reg || {}) });
  };
  /** Quita las llaves de la animación anterior (semana-vista-*). */
  const limpiarViejas = () => {
    try {
      for (const k of Object.keys(localStorage).filter((x) => x.startsWith("semana-vista-"))) localStorage.removeItem(k);
    } catch (e) { /* sin almacenamiento: nada que limpiar */ }
  };
  const hoyIso = (d) => ((d && d.generado) || "").slice(0, 10) || new Date().toISOString().slice(0, 10);
  const anotar = (llave, nuevasMarcas, hoy) => actualizar(llave, (r) => ({ hoy: podar({ ...(r.hoy || {}), ...nuevasMarcas }, hoy) }));
  const anotarCuerpo = (llave, fecha) => actualizar(llave, () => ({ cuerpo: fecha }));
  const anotarViajes = (llave, nuevasMarcas) => actualizar(llave, (r) => ({ viajes: { ...(r.viajes || {}), ...nuevasMarcas } }));
  /** The phone's local date (YYYY-MM-DD): a card plays its animation the first time each local day. */
  const diaLocal = () => { const d = new Date(), p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; };
  /** True (and remembers it) if any of `ids` has not played its animation today; if they all did, the card enters on its final frame. */
  const juegaHoy = (llave, ids) => {
    const dia = diaLocal(), antes = (leer(llave) || {}).jugadas;
    const ya = antes && antes.dia === dia && Array.isArray(antes.ids) ? antes.ids : [];
    if (ids.every((id) => ya.includes(id))) return false;
    actualizar(llave, () => ({ jugadas: { dia, ids: [...new Set([...ya, ...ids])] } }));
    return true;
  };
  /** An older record dropped by itself the trip things of an earlier day (`viajes_primera`): they stay seen; it is not used any more. */
  const pasarViejo = (llave) => {
    const primera = (leer(llave) || {}).viajes_primera;
    if (!primera) return;
    const dia = diaLocal();
    const caducas = Object.entries(primera).filter(([, visto]) => visto < dia).map(([id]) => [id, 1]);
    actualizar(llave, (r) => ({ viajes: { ...(r.viajes || {}), ...Object.fromEntries(caducas) }, viajes_primera: undefined }));
  };
  /** Notes the day this phone first showed each id (the first one stays). */
  const anotarPrimera = (llave, ids) => actualizar(llave, (r) => {
    const dia = diaLocal();
    return { primera: { ...Object.fromEntries(ids.map((id) => [id, dia])), ...(r.primera || {}) } };
  });
  /** What had its last day counts as seen, as if it had been closed: it never comes back. What is seen needs no first day. */
  const caducar = (llave) => {
    const r = leer(llave), dia = diaLocal();
    if (!r || !r.primera) return;
    const hoy = { ...(r.hoy || {}) }, viajes = { ...(r.viajes || {}) }, quedan = {};
    let cuerpo = r.cuerpo;
    for (const [id, visto] of Object.entries(r.primera)) {
      const tipo = tipoDe(id), fecha = id.slice("inbody:".length);
      const yaVista = tipo === "inbody" ? fecha <= (cuerpo || "") : id in (tipo ? hoy : viajes);
      if (yaVista) continue;
      if (!caduco(id, visto, dia)) quedan[id] = visto;
      else if (tipo === "inbody") cuerpo = fecha;
      else if (tipo) hoy[id] = dia;
      else viajes[id] = 1;
    }
    if (Object.keys(quedan).length === Object.keys(r.primera).length) return;
    const lleno = (x) => (Object.keys(x).length ? x : undefined);
    actualizar(llave, () => ({ hoy: r.hoy && hoy, viajes: r.viajes ? viajes : lleno(viajes), cuerpo, primera: lleno(quedan) }));
  };
  /** The map scene of an arrival was seen: the Hoy card of that same arrival is seen too
   *  (`id` = `<p|g<id>>-<route>-<direction>-<times>`, the same as `ui.*.llegada.id`). */
  const marcarLlegada = (id) => {
    const llave = llaveDe();
    if (llave) anotarViajes(llave, { [id]: 1 });
  };
  /** True if this phone has not celebrated `llegada` (`ui.viaje.llegada`, id per arrival) yet; false without a key or storage (nothing to remember with). */
  const llegadaSinVer = (llegada) => {
    const llave = llegada && llegada.id ? llaveDe() : null, reg = llave ? leer(llave) : undefined;
    return reg !== undefined && !((reg || {}).viajes || {})[llegada.id];
  };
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
    anotarPrimera(llaveDe(), Object.keys(c.marcas));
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
  const deViajes = (reg) => {
    if (!FESTEJO.viajes) return null;
    const u = typeof ui === "function" ? ui() : {};
    const c = contenidoViajes(pasosViajes(u), { ...(reg || {}).viajes, ...FESTEJO.cerradas }, llegadasViajes(u));
    return c && { ...c, fuente: "viajes" };
  };
  const deHoy = (reg) => {
    const d = FESTEJO.datos;
    if (!d || !d.celebraciones || !reg || !reg.hoy) return null;
    const c = contenido(nuevas(d.celebraciones.hoy || [], { ...reg.hoy, ...FESTEJO.cerradas }));
    return c && { ...c, fuente: "hoy" };
  };
  /** What this phone has not closed yet, in order: the arrival and the prizes, then the trainings. Read each time. */
  const cola = () => {
    const llave = llaveDe(), reg = llave ? leer(llave) : undefined;
    return reg === undefined ? [] : [deViajes(reg), deHoy(reg)].filter(Boolean);
  };
  const anotarCerrada = (c) => {
    Object.assign(FESTEJO.cerradas, c.marcas);
    const llave = llaveDe();
    if (!llave) return;
    if (c.fuente === "viajes") anotarViajes(llave, c.marcas);
    else anotar(llave, c.marcas, hoyIso(FESTEJO.datos));
    caducar(llave);   // its first day is not needed any more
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
    const a = FESTEJO.actual, llave = llaveDe(), reg = llave ? leer(llave) || {} : null, d = FESTEJO.datos;
    if (!reg) return a.ids;   // not this person's any more
    const vistas = { ...(reg.viajes || {}), ...(reg.hoy || {}) };
    const manda = a.fuente === "hoy" && d && d.celebraciones ? marcas(d.celebraciones.hoy || []) : null;
    return a.ids.filter((id) => id in vistas || (manda && !(id in manda)));
  };
  /** What should open next: null with nothing new, or when the open card already says exactly what is left. */
  const porAbrir = (lista) => {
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
    abrir(FESTEJO, donde, c, { juega: juegaHoy(llaveDe(), idsDe(c)), alFin: () => {},
      alCerrar: () => { anotarCerrada(c); abrirFestejo(); contarMas(cola()); } });   // closing one opens the next at once
    contarMas(cola());
  }

  /** Puts the open card at the top of the tab in view (the same node: it never plays again) and waits to open what is next. */
  function revisarFestejo() {
    if (llaveDe()) caducar(llaveDe());
    const donde = dondeFestejo(), lista = cola();
    if (abiertaEn(FESTEJO)) {
      const a = FESTEJO.actual;
      if (pasadas().length === a.ids.length) {   // nothing left on it: it goes
        a.cerrada = true;
        a.nodo.remove();
      } else if (donde && donde.firstChild !== a.nodo) donde.prepend(a.nodo);
    }
    contarMas(lista);
    const c = donde ? porAbrir(lista) : null;
    if (!c || (c.fuente === "viajes" && !dibujosListos())) {
      clearTimeout(FESTEJO.espera);
      FESTEJO.espera = 0;
    } else if (!FESTEJO.espera) FESTEJO.espera = setTimeout(abrirFestejo, ESPERA_MS);
  }

  let limpias = false;
  /** After painting Hoy or Viajes with `d` (data.json): the first visit of a phone only notes what there is; then the card, if any. */
  function pintar(d) {
    if (!limpias) { limpias = true; limpiarViejas(); }
    const llave = llaveDe(), reg = llave ? leer(llave) : undefined;
    FESTEJO.viajes = true;
    if (reg !== undefined) pasarViejo(llave);
    if (d && d.celebraciones) {
      FESTEJO.datos = d;
      const lista = d.celebraciones.hoy || [], hoy = hoyIso(d);
      if (reg !== undefined) {
        if (!reg || reg.cuerpo === undefined) anotarCuerpo(llave, fechaCuerpo(d));   // the first visit to the app already notes InBody
        if (!reg || !reg.hoy) anotar(llave, marcas(lista), hoy);
        else {
          const nuevo = nuevas(lista, reg.hoy);
          if (nuevo.length && !contenido(nuevo)) anotar(llave, marcas(nuevo), hoy);   // only sessions another week already covers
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
    const { contenido: c, fecha, llave } = CUERPO.pendiente;
    CUERPO.pendiente = null;
    abrir(CUERPO, $("prog-cuerpo"), c, { juega: juegaHoy(llave, idsDe(c)), alFin: () => {}, alCerrar: () => anotarCuerpo(llave, fecha) });
  }
  function revisarCuerpo() {
    const llave = llaveDe();
    if (llave) caducar(llave);
    const visto = ((llave && leer(llave)) || {}).cuerpo || "", pasada = (ids) => ids.every((id) => id.slice("inbody:".length) <= visto);
    if (abiertaEn(CUERPO) && pasada(CUERPO.actual.ids)) {   // its days passed with the page open
      CUERPO.actual.cerrada = true;
      CUERPO.actual.nodo.remove();
    }
    if (!CUERPO.pendiente || !cuerpoSeVe()) { clearTimeout(CUERPO.espera); CUERPO.espera = 0; }
    else if (!CUERPO.espera) CUERPO.espera = setTimeout(abrirCuerpo, ESPERA_MS);
  }
  /** Al pintar Progreso > Cuerpo. Solo celebra una medición más nueva que la última vista. */
  function pintarCuerpo(d) {
    if (llaveDe()) caducar(llaveDe());
    const llave = llaveDe(), reg = llave && d.celebraciones ? leer(llave) : undefined;
    CUERPO.pendiente = null;
    if (reg !== undefined) {
      const cuerpo = d.celebraciones.cuerpo, fecha = fechaCuerpo(d), primera = !reg || reg.cuerpo === undefined;
      const c = !primera && fecha > reg.cuerpo ? contenidoCuerpo(cuerpo) : null;
      if (primera || (fecha > reg.cuerpo && !c)) anotarCuerpo(llave, fecha);   // first time here, or nothing better: only noted
      if (!primera && abiertaEn(CUERPO)) $("prog-cuerpo").prepend(CUERPO.actual.nodo);
      const yaDicho = !!c && !!CUERPO.actual && Object.keys(c.marcas).every((id) => CUERPO.actual.ids.includes(id));
      if (c && !yaDicho) CUERPO.pendiente = { contenido: c, fecha, llave };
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
    hayTarjeta, podar, marcas, nuevas, contenido, contenidoCuerpo, contenidoViajes, pasosViajes, llegadasViajes,
    llegadaSinVer, marcarLlegada, pintar, pintarCuerpo, pintarViajes, quitarViajes, revisar };
})();
