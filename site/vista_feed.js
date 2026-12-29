// Feed de actividades de Juntos (y las ligas al perfil de una persona, que vive en vista_perfil.js): el servidor decide todo; aquí solo se pinta. Va después de vista_chat.js.
// ---- Feed de actividades de Juntos: lo que entrenan las personas con las que compartes un grupo (el servidor decide quién aparece) ----
const feedCache = { items: [], siguiente: null, emojis: [], listo: false, vuelo: null };
const feedAbiertas = new Set();

/** Manda (o quita) una reacción a una actividad y devuelve las reacciones nuevas. El CSRF va como campo de formulario, nunca en JSON. */
async function feedReaccionar(it, emoji) {
  const r = await fetchRed("/api/juntos/reaccionar", { method: "POST", headers: { Accept: "application/json" },
    body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", dueno: String(it.usuario_id), clave: it.clave, emoji }) });
  if (!r.ok) throw await falloHttp(r);
  return (await r.json()).reacciones || {};
}

function feedCuando(fecha) {
  const hoy = new Date(); hoy.setHours(0, 0, 0, 0);
  const dias = Math.round((hoy - parseFecha(fecha)) / 864e5);
  return dias <= 0 ? T("sitio.gr.f.hoy") : dias === 1 ? T("sitio.gr.f.ayer") : dias < 7 ? T("sitio.gr.f.hace", { n: dias }) : fechaCorta(fecha);
}

function feedDetalle(it) {
  const d = it.detalle || {}, z = d.zonas, t = it.trote;
  const p = (txt) => h("p", {}, txt);
  return [
    it.fc_prom || d.fc_max ? p([it.fc_prom ? T("sitio.gr.f.fc", { v: it.fc_prom }) : null, d.fc_max ? T("sitio.gr.f.fcmax", { v: d.fc_max }) : null].filter(Boolean).join(" · ")) : null,
    d.kcal || d.desnivel_m ? p([d.kcal ? T("sitio.gr.f.kcal", { v: fmt(d.kcal, 0) }) : null, d.desnivel_m ? T("sitio.gr.f.desnivel", { v: d.desnivel_m }) : null].filter(Boolean).join(" · ")) : null,
    z ? p(T("sitio.gr.f.zonas", { bajo: fmt(z.bajo, 0), limbo: fmt(z.limbo, 0), alto: fmt(z.alto, 0) })) : null,
    t ? p(T("sitio.gr.f.trote", { pct: fmt(t.pct_trote, 0), t: fmt(t.trote_min, 0), c: fmt(t.camina_min, 0) })) : null,
    it.partes && it.partes.length > 1 ? p(T("sitio.gr.f.partes", { n: it.partes.length })) : null,
  ].filter(Boolean);
}

/** Comentarios de una actividad (texto plano: el panel los pinta como nodos de texto). Se bajan al abrir la fila la primera vez. */
function feedPostComentarios(url, campos) {
  return fetchRed(url, { method: "POST", headers: { Accept: "application/json" }, body: new URLSearchParams({ csrf: $("app").dataset.csrf || "", ...campos }) })
    .then(async (r) => {
      if (r.status === 429) throw new Error(T("sitio.gr.f.com_limite"));
      if (!r.ok) throw await falloHttp(r);
      return r.json();
    });
}

function feedComentarios(it, alCambiar) {
  let estado = { cargando: true, items: [], listo: false };
  const aItems = (r) => r.comentarios.map((c) => ({ id: c.id, texto: c.texto, puede_borrar: c.puede_borrar, puede_reportar: c.puede_reportar,
    nombre: c.mia ? T("sitio.gr.f.yo") : c.nombre || T("sitio.gr.f.alguien"), cuando: feedCuando(c.creado.slice(0, 10)) }));
  const recibir = (r) => { estado = { listo: true, items: aItems(r) }; it.comentarios = r.n; panel.pintar(estado); alCambiar(); };
  const panel = DS.panelComentarios({ max: 280, ayuda: T("sitio.gr.f.com_ayuda"), etiquetaCaja: T("sitio.gr.f.com_caja"), placeholder: T("sitio.gr.f.com_ph"),
    enviarTxt: T("sitio.gr.f.com_enviar"), borrarTxt: T("sitio.gr.f.com_borrar"), reportarTxt: T("sitio.mod.reportar"),
    onReportar: (c) => modReportar("comentario", c.id, () => { estado = { ...estado, items: estado.items.filter((x) => x.id !== c.id) }; it.comentarios = Math.max(0, (it.comentarios || 1) - 1); panel.pintar(estado); alCambiar(); }), vacio: T("sitio.gr.f.com_vacio"), cargandoTxt: T("sitio.gr.f.com_cargando"),
    onEnviar: async (texto) => recibir(await feedPostComentarios("/api/juntos/comentar", { dueno: String(it.usuario_id), clave: it.clave, texto })),
    onBorrar: async (c) => { try { recibir(await feedPostComentarios("/api/juntos/comentario/borrar", { id: String(c.id) })); } catch (e) { panel.pintar({ ...estado, error: e.message }); } } });
  panel.cargar = async () => {
    if (estado.listo) return;
    panel.pintar({ cargando: true });
    try { recibir(await grupoGet(`/api/juntos/comentarios?dueno=${it.usuario_id}&clave=${encodeURIComponent(it.clave)}`)); }
    catch (e) { panel.pintar({ error: T("sitio.gr.f.com_err"), items: [] }); }
  };
  panel.pintar(estado);
  return panel;
}

function feedFila(it, aviso, conPerfil = true) {
  const nombre = it.mia ? T("sitio.gr.f.yo") : it.nombre;
  const fila = h("div", { class: "reacciones" });
  let articulo = null;
  const panel = feedComentarios(it, () => repintar());
  const botonCom = () => DS.botonComentarios({ n: it.comentarios || 0, etiqueta: T(it.mia ? "sitio.gr.f.com_n_mio" : "sitio.gr.f.com_n", { n: it.comentarios || 0, tipo: it.tipo, nombre }),
    onclick: () => { const cab = articulo.querySelector(".act-cab"); if (cab.getAttribute("aria-expanded") !== "true") cab.click(); articulo.querySelector(".coments-caja").focus(); } });
  const repintar = (nuevo) => {
    fila.replaceChildren(...[...feedCache.emojis.filter((e) => it.reacciones[e]).map((e) => {
      const r = it.reacciones[e], quienes = r.quienes.join(", ");
      return DS.chipReaccion({ emoji: e, n: r.n, mia: r.mia, nueva: e === nuevo,
        etiqueta: r.mia ? T("sitio.gr.quitar", { emoji: e, quienes }) : T("sitio.gr.ver_quienes", { emoji: e, quienes }),
        onclick: r.mia ? () => enviar(e)
          : () => grupoDialogo(T("sitio.gr.quienes_t", { emoji: e }), [h("p", {}, T("sitio.gr.quienes", { emoji: e })), quienes ? h("p", {}, quienes) : null].filter(Boolean)) });
    }), it.mia ? null : DS.botonReaccion({ etiqueta: T("sitio.gr.f.reaccionar", { nombre: it.nombre }), onclick: elegir }), botonCom()].filter(Boolean));
  };
  const enviar = async (emoji) => {
    const antes = !!(it.reacciones[emoji] && it.reacciones[emoji].mia);
    const res = await accion(null, async () => { it.reacciones = await feedReaccionar(it, emoji); return true; }, { clave: `reaccion-${it.clave}`, exito: "", alFallar: () => true });
    if (res.ok) { aviso.replaceChildren(); repintar(antes ? null : emoji); return; }
    if (res.tipo !== "ocupado") aviso.replaceChildren(DS.aviso({ clase: "bad", simbolo: "!", texto: res.tipo === "offline" || res.tipo === "timeout" || res.tipo === "servidor" ? res.texto : T("sitio.gr.err_reaccion") }));
  };
  const elegir = () => {
    const d = grupoDialogo(T("sitio.gr.f.reaccionar", { nombre: it.nombre }), [DS.selectorReaccion({ emojis: feedCache.emojis, onElegir: (e) => { d.close(); enviar(e); } })]);
  };
  repintar();
  const iniciales = it.nombre.replace(/^@/, "").split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0].toUpperCase()).join("") || "?";
  const resumen = [it.manual && !it.desde_app ? T("sitio.dia.a_mano") : null, it.km != null ? Tm("sitio.km_n", { n: fmt(U.dist(it.km), 1) }) : null, it.minutos ? T("sitio.min_n", { n: fmt(it.minutos, 0) }) : null].filter(Boolean).join(" · ");
  // own hand-logged row only: the shortest way to edit or delete it
  const editarEnlace = it.editar ? h("a", { class: "pers-ver", href: it.editar }, T("sitio.dia.editar")) : null;
  articulo = DS.filaActividad({ nombre, foto: it.foto, iniciales, color: it.usuario_id, cuando: feedCuando(it.fecha), emoji: it.emoji, tipo: it.tipo, resumen,
    esfuerzo: textoEsfuerzo(it), sesion: it.sesion ? T("sitio.gr.f.sesion", { sesion: it.sesion.nombre, n: it.sesion.n }) : null,
    detalle: [...feedDetalle(it), editarEnlace, conPerfil ? personaEnlace(it.usuario_id, it.nombre, it.mia) : null].filter(Boolean),
    alPersona: conPerfil ? () => { location.hash = `#persona/${it.usuario_id}`; } : null, reacciones: fila, comentarios: panel, abierto: feedAbiertas.has(it.clave), etiquetaAbrir: T(it.mia ? "sitio.gr.f.ver_mio" : "sitio.gr.f.ver", { tipo: it.tipo, nombre, cuando: feedCuando(it.fecha) }),
    onAlternar: (on) => { if (on) { feedAbiertas.add(it.clave); panel.cargar(); } else feedAbiertas.delete(it.clave); } });
  if (feedAbiertas.has(it.clave)) panel.cargar();
  return articulo;
}

// ---- Helpers of the profile links (the profile itself is vista_perfil.js: #persona/<id>) ----
const personaEnlace = (id, nombre, mia = false) =>
  h("a", { class: "pers-ver", href: `#persona/${id}` }, mia ? T("sitio.gr.corr_ver_mio") : T("sitio.gr.p.ver", { nombre }));
const personaLista = (partes) => (partes.length < 2 ? partes.join("") : `${partes.slice(0, -1).join(", ")} ${T("sitio.gr.p.y")} ${partes[partes.length - 1]}`);

function personaFaltan(f) {
  return personaLista(f.map((x) => (x.k === "facil" ? T(x.n === 1 ? "sitio.gr.p.f_facil_uno" : "sitio.gr.p.f_facil_n", { n: x.n }) : T(`sitio.gr.p.f_${x.k}`))));
}
