// `DS`, chat: day and automatic lines, photo and viewer, message bubble, writing box and the small chat of the trip cards.
// Loads after componentes.js, componentes_nav.js and componentes_grupo.js (needs `DS`).
(() => {
  const { ico, avatar, esqueleto, menuChico, chipReaccion } = DS;

  /** Separador de día del chat («Hoy», «Ayer», «lun 7 dic»). */
  const chatDia = (texto) => h("div", { class: "cb-dia" }, h("span", {}, texto));

  /** Aviso automático del chat: un renglón gris centrado; con `href` se puede tocar (lleva a la actividad o al viaje). */
  const chatAuto = ({ texto, href, detalle } = {}) => {
    // several walks or runs of one day joined in one line (Python): tap to see each one
    if (Array.isArray(detalle) && detalle.length) {
      return h("details", { class: "cb-auto cb-juntos" }, h("summary", {}, texto),
        h("ul", {}, detalle.map((linea) => h("li", {}, linea))));
    }
    return href ? h("a", { class: "cb-auto", href }, texto) : h("div", { class: "cb-auto" }, texto);
  };

  /** La foto de una burbuja: un botón con el espacio reservado por ancho/alto (aspect-ratio; no salta al cargar), el esqueleto detrás
   *  hasta que carga; al tocarlo abre el visor en grande (si `puede()`). */
  const fotoBurbuja = ({ url, ancho, alto }, alt, puede) => {
    const esq = esqueleto({});
    esq.classList.add("cb-foto-esq");
    const img = h("img", { class: "cb-foto-img", src: url, alt, loading: "lazy", decoding: "async" });
    const quitar = () => { esq.remove(); };
    img.addEventListener("load", quitar);
    img.addEventListener("error", quitar);
    const onClick = () => { if (puede()) visorFoto({ url, alt }); };
    const button = h("button", { type: "button", class: "cb-foto", "aria-label": alt, onclick: onClick }, esq, img);
    if (ancho > 0 && alto > 0) button.style.aspectRatio = `${ancho} / ${alto}`;
    return button;
  };

  /** Visor de foto en grande: capa oscura, imagen completa (contain), botón de cerrar de 44px (también Esc y tocar el fondo). El foco se
   *  queda en el botón, el scroll de la página se bloquea y al cerrar el foco vuelve a donde estaba. Recibe { url, alt, cerrar
   *  (aria-label) }. Con `fotos` [{url, alt}] y `indice` es un álbum: flechas, deslizar y las teclas ← → pasan de una a otra, con un
   *  contador; `alOpciones(i)` (y `opciones`, su aria-label) agrega el botón ⋯ de la foto que se ve (cierra el visor y llama). */
  const visorFoto = ({
    url, alt = "", cerrar = "", fotos = null, indice = 0, opciones = "", alOpciones = null,
  } = {}) => {
    const antes = document.activeElement;
    const overflow = document.body.style.overflow;
    const lista = fotos && fotos.length ? fotos : [{ url, alt }];
    const ultima = lista.length - 1;
    let en = Math.max(0, Math.min(indice, ultima));
    const img = h("img", { class: "vf-img", src: lista[en].url, alt: lista[en].alt || "", decoding: "async" });
    const closeButton = h("button", { type: "button", class: "vf-cerrar", "aria-label": cerrar || T("sitio.chat.cerrar_foto") },
      ico("cerrar"));
    const varias = lista.length > 1;
    const cuenta = varias ? h("span", { class: "vf-cerrar vf-cuenta", "aria-live": "polite" }) : null;
    const flecha = (clase, nombre, icono, paso) => h("button", {
      type: "button", class: `vf-cerrar vf-nav ${clase}`, "aria-label": nombre, onclick: () => ver(en + paso),
    }, ico(icono));
    const anterior = varias ? flecha("ant", T("sitio.chat.foto_anterior"), "flecha-abajo", -1) : null;
    const siguiente = varias ? flecha("sig", T("sitio.chat.foto_siguiente"), "flecha-abajo", 1) : null;
    const botonOpciones = alOpciones ? h("button", {
      type: "button", class: "vf-cerrar vf-opciones", "aria-label": opciones, onclick: () => {
        const cual = en;
        cierra();
        alOpciones(cual);
      },
    }, "⋯") : null;
    const capa = h("div", { class: "vf", role: "dialog", "aria-modal": "true", "aria-label": lista[en].alt || "" },
      img, cuenta, anterior, siguiente, botonOpciones, closeButton);
    function ver(i) {
      if (i < 0 || i > ultima) return;
      en = i;
      img.src = lista[en].url;
      img.setAttribute("alt", lista[en].alt || "");
      if (cuenta) cuenta.textContent = T("sitio.chat.foto_n", { i: en + 1, n: lista.length });
      if (anterior) anterior.disabled = en === 0;
      if (siguiente) siguiente.disabled = en === ultima;
    }
    function cierra() {
      document.removeEventListener("keydown", tecla, true);
      document.body.style.overflow = overflow;
      capa.remove();
      if (antes && antes.focus && antes.isConnected) antes.focus();
    }
    function tecla(e) {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        cierra();
      } else if (e.key === "Tab") {
        e.preventDefault();
        closeButton.focus();   // el foco no sale del botón
      } else if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        ver(en + (e.key === "ArrowLeft" ? -1 : 1));
      }
    }
    let inicioX = null;
    let deslizo = 0;
    capa.addEventListener("pointerdown", (e) => { inicioX = e.clientX; });
    capa.addEventListener("pointerup", (e) => {
      const dx = inicioX === null ? 0 : e.clientX - inicioX;
      inicioX = null;
      if (!varias || Math.abs(dx) < 50) return;
      deslizo = Date.now();
      ver(en + (dx < 0 ? 1 : -1));
    });
    closeButton.addEventListener("click", cierra);
    capa.addEventListener("click", (e) => { if (e.target === capa && Date.now() - deslizo > 100) cierra(); });
    document.addEventListener("keydown", tecla, true);
    document.body.style.overflow = "hidden";
    document.body.appendChild(capa);
    ver(en);
    closeButton.focus();
    return capa;
  };

  /** Varias fotos de un mensaje en una sola cuadrícula (2 columnas, 4 como mucho; si hay más, la última dice «+N»). Recibe { fotos
   *  [{url, alt, estado (cola | enviando | fallo), accion (texto del botón de una foto que falló), alAccion()}], etiqueta, alAbrir(i),
   *  puede() (false un instante tras abrirse el menú: la foto no se abre), max }. Cada casilla guarda su lugar con aspect-ratio. */
  const chatAlbum = ({ fotos = [], etiqueta = "", alAbrir = null, puede = () => true, max = 4 } = {}) => {
    const visibles = fotos.slice(0, max);
    const resto = fotos.length - visibles.length;
    const casilla = (foto, i) => {
      const esq = esqueleto({});
      esq.classList.add("cb-foto-esq");
      const imagen = h("img", { class: "cb-foto-img", src: foto.url, alt: foto.alt || "", loading: "lazy", decoding: "async" });
      const quitar = () => { esq.remove(); };
      imagen.addEventListener("load", quitar);
      imagen.addEventListener("error", quitar);
      const masN = resto > 0 && i === visibles.length - 1 ? h("span", { class: "cb-alb-mas" }, `+${resto}`) : null;
      const abre = h("button", {
        type: "button", class: "cb-alb-abre", "aria-label": foto.alt || etiqueta, onclick: () => { if (puede() && alAbrir) alAbrir(i); },
      }, esq, imagen, masN);
      const accion = foto.estado === "fallo" && foto.accion
        ? h("button", { type: "button", class: "cb-alb-accion", onclick: foto.alAccion }, foto.accion)
        : null;
      return h("div", { class: `cb-alb-foto${foto.estado ? ` ${foto.estado === "fallo" ? "fallo" : "enviando"}` : ""}` }, abre, accion);
    };
    const clase = `cb-album${visibles.length === 3 ? " tres" : ""}`;
    return h("div", { class: clase, role: "group", "aria-label": etiqueta }, visibles.map(casilla));
  };

  /** Achica una foto elegida en el teléfono antes de subirla: respeta la orientación, lado largo ≤ 1600 px, JPEG 0.85.
   *  Devuelve { blob, vista } (vista = miniatura data: de ~96 px para la previa). Si el navegador no puede abrirla (p. ej. HEIC) manda
   *  la original sin vista. */
  const achicarFoto = async (archivo) => {
    try {
      const bitmap = await createImageBitmap(archivo, { imageOrientation: "from-image" });
      const dibuja = (lado) => {
        const scale = Math.min(1, lado / Math.max(bitmap.width, bitmap.height));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(bitmap.width * scale));
        canvas.height = Math.max(1, Math.round(bitmap.height * scale));
        const context = canvas.getContext("2d");
        context.fillStyle = "#fff";   // los PNG con transparencia quedan sobre blanco
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        return canvas;
      };
      const grande = dibuja(1600);
      const blob = await new Promise((ok) => grande.toBlob(ok, "image/jpeg", 0.85));
      const vista = dibuja(96).toDataURL("image/jpeg", 0.7);
      if (bitmap.close) bitmap.close();
      if (blob) return { blob, vista };
    } catch (e) { /* sin canvas o formato que el navegador no abre */ }
    return { blob: archivo, vista: "" };
  };

  /** Parte `texto` en nodos: lo normal como texto y cada tramo [inicio, fin, esTu] de `menciones` (índices de String.slice) en un span
   *  `.chat-mencion` (`-tu` si te mencionan a ti); el resto, con las ligas http(s) como <a> (DS.chatLigar). Solo nodos y textContent. */
  const textoConMenciones = (texto, menciones) => {
    const isSpan = (m) => Array.isArray(m) && m[0] >= 0 && m[1] > m[0] && m[1] <= texto.length;
    const tramos = (menciones || []).filter(isSpan).sort((a, b) => a[0] - b[0]);
    const out = [];
    let i = 0;
    for (const [ini, fin, tu] of tramos) {
      if (ini < i) continue;
      if (ini > i) out.push(...DS.chatLigar(texto.slice(i, ini)));
      const arroba = texto[ini] === "@" ? 1 : 0;   // like WhatsApp: the @ in normal text, only the name colored
      if (arroba) out.push("@");
      out.push(h("span", { class: `chat-mencion${tu ? " chat-mencion-tu" : ""}` }, texto.slice(ini + arroba, fin)));
      i = fin;
    }
    if (i < texto.length) out.push(...DS.chatLigar(texto.slice(i)));
    return out;
  };

  /** Un mensaje del chat. Recibe { imagen {url, ancho, alto} (foto del mensaje; va sobre el texto), altImagen, yo, borrado,
   *  textoBorrado, nombre, foto, iniciales, color, mostrarAutor (nombre; los consecutivos del mismo autor lo omiten pero conservan el
   *  lugar y quedan más juntos), conFoto (la carita; por omisión igual que mostrarAutor; el chat grande la pone en la última de la
   *  racha),
   *  ultimo (última de la racha: lleva el piquito), autor (clave del autor, se guarda en data-autor; sin ella no se agrupa), id (data-id),
   *  texto, menciones [[inicio, fin, esTu]] (tramos de `texto` que se resaltan; las ligas http(s) se vuelven <a>), hora, cita {nombre,
   *  texto, color, onClick, etiqueta} (el mensaje al que responde), reacciones [{emoji, n, mia}], etiquetaChip(r), etiquetaMenu,
   *  etiqueta (aria-label de la burbuja), onChip(emoji), onMenu(), onResponder() (deslizar a la derecha), alGesto(activo), album
   *  ({ fotos, etiqueta, alAbrir(i) }: de 2 fotos en adelante van en una cuadrícula, DS.chatAlbum, en lugar de `imagen`), chico (el
   *  chat chiquito: cita en un renglón, sin deslizar, sin piquito ni emojis grandes), alPersona (tocar la carita abre su perfil) y
   *  etiquetaPersona (lo que dice el botón de la carita) }. Mantener presionado (o clic derecho), Enter y
   *  el botón ⋯ llaman a onMenu: el menú lo arma quien llama. De 1 a 3 emojis solos salen grandes, sin burbuja. */
  const burbujaChat = ({
    yo = false, borrado = false, textoBorrado = "", nombre = "", foto, iniciales = "?", color = 0, mostrarAutor = true, conFoto, autor = "",
    texto = "", hora = "", imagen = null, altImagen = "", menciones = null, reacciones = [], etiquetaChip, etiquetaMenu = "", onChip,
    onMenu, cita = null, ultimo = false, id = null, etiqueta = "", onResponder = null, alGesto = null, chico = false, album = null,
    alPersona = null, etiquetaPersona = "",
  } = {}) => {
    const verFotoLado = conFoto === undefined ? mostrarAutor : conFoto;
    const cara = verFotoLado && !borrado ? avatar({ iniciales, color, foto }) : null;
    const tocable = !!cara && !chico && !!alPersona;   // the face opens the person's profile (a real button: reachable by keyboard)
    const lado = yo ? null : tocable
      ? h("button", { type: "button", class: "cb-lado cb-lado-boton", "aria-label": etiquetaPersona, onclick: alPersona }, cara)
      : h("span", { class: "cb-lado", "aria-hidden": "true" }, cara);
    if (lado && lado.firstChild) lado.firstChild.classList.add("xs");
    let gestures = null;
    // a long press opens the menu: on release the photo must not open too
    const puedeAbrir = () => !(gestures && gestures.menuAbierto());
    const conAlbum = !borrado && album && album.fotos && album.fotos.length > 1;
    const verFoto = conAlbum
      ? chatAlbum({ ...album, puede: puedeAbrir })
      : (!borrado && imagen && imagen.url ? fotoBurbuja(imagen, altImagen, puedeAbrir) : null);
    const big = !chico && !borrado && !cita && !verFoto && !(menciones && menciones.length) && DS.emojiSolo(texto);
    const withName = mostrarAutor && !yo && !borrado;
    const nameNode = withName ? h("span", { class: `cb-nombre ${DS.chatColor(color)}` }, nombre) : null;
    const nameInside = !chico && !big;
    const quote = !borrado && cita
      ? DS.chatCita({ ...cita, linea: chico || !!cita.linea })
      : null;
    const cuerpo = h("div", { class: `cb-burbuja${big ? " cb-grande" : ""}` }, nameInside ? nameNode : null,
      borrado ? h("span", { class: "cb-borrado" }, textoBorrado) : quote, borrado ? null : verFoto,
      borrado ? null : (texto || !verFoto ? h("span", { class: "cb-texto" }, ...textoConMenciones(texto, menciones)) : null),
      !borrado && hora ? h("time", { class: "cb-hora" }, hora) : null);
    const conMenu = !borrado && onMenu;
    const arrow = !chico && !borrado && onResponder ? h("span", { class: "cb-resp", "aria-hidden": "true" }, ico("responder")) : null;
    if (conMenu) {
      cuerpo.setAttribute("tabindex", "0");
      cuerpo.setAttribute("role", "group");
      if (etiqueta) cuerpo.setAttribute("aria-label", etiqueta);
    }
    const mas = h("button", {
      type: "button", class: "cb-mas", "aria-label": etiquetaMenu, hidden: !conMenu, onclick: () => onMenu && onMenu(cuerpo),
    }, "⋯");
    const reactionChip = (r) => chipReaccion({
      emoji: r.emoji, n: r.n, mia: r.mia, etiqueta: etiquetaChip ? etiquetaChip(r) : r.emoji,
      onclick: () => onChip && onChip(r.emoji),
    });
    const chips = reacciones.length ? h("div", { class: "cb-reacs" }, reacciones.map(reactionChip)) : null;
    const col = h("div", { class: "cb-col" }, nameInside ? null : nameNode,
      h("div", { class: "cb-fila" }, yo ? mas : null, cuerpo, yo ? null : mas), chips);
    const flags = `${yo ? " yo" : ""}${borrado ? " borrado" : ""}${mostrarAutor ? "" : " sigue"}${ultimo && !chico ? " cb-cola" : ""}`;
    const nodoCb = h("div", { class: `cb${flags}` }, arrow, lado, col);
    if (conMenu || arrow) {
      gestures = DS.chatGestos({
        fila: nodoCb, columna: col, flecha: arrow, cuerpo, onMenu: conMenu ? () => onMenu(cuerpo) : null,
        onResponder: arrow ? onResponder : null, alGesto,
      });
    }
    if (!borrado) nodoCb.dataset.autor = yo ? "yo" : String(autor);   // la clave de quien escribió: chatChico agrupa por ella
    if (id !== null && id !== undefined) nodoCb.dataset.id = String(id);
    return nodoCb;
  };

  /** Caja para escribir en el chat, siempre abajo: un campo que crece hasta 4 líneas, el contador «n/max» (solo cerca del límite; su
   *  lugar está reservado), el aviso de error y el botón. Recibe { max, etiqueta, placeholder, enviarTxt, onEnviar(texto) -> promesa
   *  (si falla, el texto se queda) }; con `optimista: true` la caja se vacía al enviar, `onEnviar(texto, blob, vista)` no se espera
   *  y quien llama muestra el mensaje y se encarga del fallo; `onEnviar(texto, blob, vista, fotos)` trae también todas las fotos
   *  elegidas [{blob, vista}] (hasta `foto.varias`, que además hace `multiple` al selector; `foto.tope` es el aviso si se eligieron
   *  más). Enter envía con ratón y teclado; Mayús+Enter hace un salto de línea;
   *  en pantallas táctiles Enter hace salto. El nodo trae `error(texto)`, `aviso(texto)`, `foco()`, `valor()`, `estado()`/`poner(texto,
   *  mapa)` (texto y menciones) y `arriba(config)` (la barra de «responder» o «editar» sobre la caja). */
  const chatCaja = ({
    max = 500, etiqueta, placeholder, enviarTxt, onEnviar, foto = null, miembros = null, etiquetaMenciones = "", optimista = false,
  } = {}) => {
    const campo = h("textarea", { class: "cc-campo", rows: "1", maxlength: String(max), "aria-label": etiqueta, placeholder });
    const cuenta = h("span", { class: "cc-cuenta", "aria-hidden": "true" });
    const enviar = h("button", { type: "submit", class: "cc-enviar", "aria-label": enviarTxt, title: enviarTxt, disabled: true },
      ico("enviar"));
    const error = h("p", { class: "cc-error", role: "alert" });
    const decir = (t) => { error.textContent = t || ""; error.classList.remove("cc-ok"); };
    const cerca = max - 100;   // la cuenta solo se ve cuando ya falta poco
    let adjuntos = [];   // the photos chosen: [{ blob, vista }]; several only when `foto.varias` (how many at most) is set
    let enviando = false;
    let soloTexto = false;   // editing a message: no photo
    const ajustar = () => {
      campo.style.height = "auto";
      campo.style.height = `${Math.min(campo.scrollHeight, 4 * 20 + 18)}px`;   // 4 líneas de 20 px más el relleno
      cuenta.textContent = campo.value.length >= cerca ? `${campo.value.length}/${max}` : "";
      enviar.disabled = (!campo.value.trim() && !adjuntos.length) || enviando;
    };
    // foto: { adjuntar, quitar, subiendo (aria-labels/textos), aceptar }
    let previa = null;
    let archivo = null;
    let adjuntar = null;
    const quitarAdjunto = (i = 0) => {
      adjuntos.splice(i, 1);
      pintarPrevia();
      ajustar();
    };
    const miniatura = (adjunto) => (adjunto.vista
      ? h("img", { class: "cc-mini", src: adjunto.vista, alt: "" })
      : h("span", { class: "cc-mini cc-mini-ico" }, ico("foto")));
    // several photos: each thumbnail is a button that takes that photo out (the first one carries the caption)
    const miniaturaQuitable = (adjunto, i) => h("button", {
      type: "button", class: "cc-mini-quita", disabled: enviando, "aria-label": T("sitio.chat.quitar_foto_n", { n: i + 1 }),
      onclick: () => quitarAdjunto(i),
    }, miniatura(adjunto), h("span", { class: "cc-mini-x", "aria-hidden": "true" }, ico("cerrar")));
    const pintarPrevia = () => {
      if (!previa) return;
      previa.hidden = !adjuntos.length;
      let content = [];
      if (adjuntos.length) {
        const aviso = foto.aviso ? [h("span", { class: "cc-previa-aviso" }, foto.aviso)] : [];   // who sees the photo and how long it stays
        if (adjuntos.length === 1) {
          const remove = h("button", {
            type: "button", class: "cc-quitar", "aria-label": foto.quitar, disabled: enviando, onclick: () => quitarAdjunto(0),
          }, ico("cerrar"));
          content = [miniatura(adjuntos[0]), ...aviso, remove];
        } else {
          content = [h("div", { class: "cc-minis" }, adjuntos.map(miniaturaQuitable)), ...aviso];
        }
      }
      previa.replaceChildren(...content);
    };
    if (foto) {
      archivo = h("input", {
        type: "file", class: "cc-archivo", hidden: "", tabindex: "-1", "aria-hidden": "true",
        accept: "image/jpeg,image/png,image/webp,image/heic,image/heif", multiple: foto.varias > 1,
      });
      adjuntar = h("button", {
        type: "button", class: "cc-adjuntar", "aria-label": foto.adjuntar, onclick: () => { if (!enviando) archivo.click(); },
      }, ico("foto"));
      previa = h("div", { class: "cc-previa", hidden: "" });
      archivo.addEventListener("change", async () => {
        const todas = [...(archivo.files || [])];
        archivo.value = "";
        if (!todas.length) return;
        decir("");
        const tope = foto.varias > 1 ? foto.varias : 1;
        const lugar = foto.varias > 1 ? tope - adjuntos.length : 1;
        const elegidas = todas.slice(0, Math.max(0, lugar));
        if (todas.length > elegidas.length && foto.tope) decir(foto.tope);
        const listas = [];
        for (const file of elegidas) listas.push(await achicarFoto(file));
        adjuntos = tope > 1 ? [...adjuntos, ...listas].slice(0, tope) : listas.slice(0, 1);
        pintarPrevia();
        ajustar();
      });
    }
    const mandar = async () => {
      const texto = campo.value.trim();
      if ((!texto && !adjuntos.length) || enviando) return;
      if (optimista) {
        // the message goes out on its own (the caller shows it at once and handles a failure): the box clears and keeps the focus
        const aMandar = fichasMenciones(texto);
        const todas = adjuntos;
        const blob = todas.length ? todas[0].blob : null;
        const vista = todas.length ? todas[0].vista : "";
        campo.value = "";
        recordados.clear();
        cierraMenu();
        adjuntos = [];
        decir("");
        pintarPrevia();
        ajustar();
        campo.focus();
        try { onEnviar(aMandar, blob, vista, todas); } catch (err) { decir(err && err.message ? err.message : ""); }
        return;
      }
      enviando = true;
      enviar.disabled = true;
      enviar.classList.add("en-espera");
      decir("");
      const aEnviar = fichasMenciones(texto);
      if (adjuntos.length) {
        enviar.title = enviar.ariaLabel = foto.subiendo;
        if (adjuntar) adjuntar.disabled = true;
        pintarPrevia();
      }
      try {
        await onEnviar(aEnviar, adjuntos.length ? adjuntos[0].blob : null);
        campo.value = "";
        recordados.clear();
        cierraMenu();
        adjuntos = [];
      } catch (err) {
        decir(err && err.message ? err.message : "");
      }
      enviando = false;
      enviar.classList.remove("en-espera");
      enviar.title = enviar.ariaLabel = enviarTxt;
      if (adjuntar) adjuntar.disabled = soloTexto;
      pintarPrevia();
      ajustar();
      campo.focus();
    };
    // Menciones: `miembros` ([{id, nombre, foto}] o función que los da) abre el menú al teclear «@» (al inicio o tras un espacio).
    // Se recuerda {nombre -> id}; al enviar, cada «@Nombre» intacto pasa a «@{id}».
    const recordados = new Map();
    let menu = null;
    let abierto = false;
    let coinc = [];
    let activo = 0;
    let desde = -1;
    const sinAcento = (t) => String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const lista = () => (typeof miembros === "function" ? miembros() : miembros) || [];
    function cierraMenu() {
      abierto = false;
      if (menu) {
        const open = menu;
        menu = null;
        open.cerrar();
      }
    }
    const pintaActivo = () => { if (menu) menu.activar(activo); };
    const elegir = (m) => {
      const fin = campo.selectionStart;
      campo.value = `${campo.value.slice(0, desde)}@${m.nombre} ${campo.value.slice(fin)}`;
      recordados.set(m.nombre, m.id);
      const pos = desde + m.nombre.length + 2;
      cierraMenu();
      campo.focus();
      campo.setSelectionRange(pos, pos);
      ajustar();
    };
    const revisaMenu = () => {
      if (!miembros) return;
      const pos = campo.selectionStart;
      const antes = campo.value.slice(0, pos);
      const at = antes.lastIndexOf("@");
      const query = at >= 0 && (at === 0 || /\s/.test(antes[at - 1])) ? antes.slice(at + 1) : null;
      if (query === null || /\n/.test(query)) return cierraMenu();
      const needle = sinAcento(query);
      const matches = lista().filter((m) =>
        sinAcento(m.nombre).startsWith(needle) || sinAcento(m.nombre).split(/\s+/).some((w) => w.startsWith(needle)));
      if (!matches.length) return cierraMenu();
      const igual = menu && matches.length === coinc.length && matches.every((m, i) => m === coinc[i]);
      desde = at;
      coinc = matches;
      if (igual) return;
      activo = 0;
      if (menu) {
        const open = menu;
        menu = null;
        open.cerrar();
      }
      const options = matches.slice(0, 6).map((m) => ({ texto: m.nombre, foto: m.foto, alElegir: () => elegir(m) }));
      const onClose = () => {
        abierto = false;
        menu = null;
      };
      menu = menuChico(form, options, { etiqueta: etiquetaMenciones, sinFoco: true, alCerrar: onClose });
      abierto = !!menu;
      pintaActivo();
    };
    const fichasMenciones = (texto) => [...recordados.entries()]
      .sort((x, y) => y[0].length - x[0].length)
      .reduce((result, [nombre, id]) => {
        const escaped = nombre.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const re = new RegExp(`(^|\\s)@${escaped}(?![^\\s.,;:!?\\u00bf\\u00a1)])`, "g");
        return result.replace(re, (_, esp) => `${esp}@{${id}}`);
      }, texto);
    campo.addEventListener("keydown", (e) => {
      if (!abierto || !menu) return;
      const count = Math.min(coinc.length, 6);
      if (e.key === "ArrowDown") {
        e.preventDefault();
        activo = (activo + 1) % count;
        pintaActivo();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        activo = (activo + count - 1) % count;
        pintaActivo();
      } else if ((e.key === "Enter" || e.key === "Tab") && !e.isComposing) {
        e.preventDefault();
        e.stopImmediatePropagation();
        elegir(coinc[activo]);
      } else if (e.key === "Escape") {
        e.preventDefault();
        cierraMenu();
      }
    }, true);
    campo.addEventListener("input", revisaMenu);
    campo.addEventListener("click", revisaMenu);
    campo.addEventListener("blur", () => setTimeout(() => { if (!form.contains(document.activeElement)) cierraMenu(); }, 150));
    const toque = !!(window.matchMedia && matchMedia("(pointer: coarse)").matches);
    campo.addEventListener("input", () => {
      decir("");
      ajustar();
    });
    campo.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !toque) {
        e.preventDefault();
        mandar();
      }
    });
    const onSubmit = (e) => {
      e.preventDefault();
      mandar();
    };
    const barra = h("div", { class: "cc-arriba", hidden: "" });
    const form = h("form", { class: "cc", onsubmit: onSubmit },
      barra, previa, h("div", { class: "cc-fila" }, h("div", { class: "cc-pastilla" }, campo, adjuntar), enviar, archivo),
      h("div", { class: "cc-pie" }, error, cuenta));
    form.error = (t) => decir(t);
    // a calm note in the error slot: it floats over the end of the list (never pushes the layout) and goes away by itself
    let apaga = 0;
    form.aviso = (t) => {
      decir(t);
      error.classList.add("cc-ok");
      clearTimeout(apaga);
      apaga = setTimeout(() => { if (error.classList.contains("cc-ok")) decir(""); }, 6000);
    };
    form.foco = () => campo.focus();
    form.etiquetaEnviar = (texto) => { enviar.title = texto; enviar.setAttribute("aria-label", texto); };   // «Guardar» while editing
    form.valor = () => campo.value;
    // Text and mentions as they are now ({ texto, mapa: {nombre: id} }) and put back: the draft survives an edit that was cancelled.
    form.estado = () => ({ texto: campo.value, mapa: Object.fromEntries(recordados) });
    form.poner = (texto, mapa) => {
      campo.value = texto || "";
      recordados.clear();
      Object.entries(mapa || {}).forEach(([nombre, id]) => recordados.set(nombre, id));
      cierraMenu();
      ajustar();
    };
    // The bar above the box (answering a message or editing one) grows the box; `arriba(null)` closes it. Recibe { cita {nombre, texto,
    // color}, titulo (instead of the name), cancelar (aria-label of the ✕), alCancelar() (✕, Escape), sinFoto (no photo) }.
    let cancelaBarra = null;
    form.arriba = (config) => {
      cancelaBarra = config ? config.alCancelar : null;
      barra.hidden = !config;
      barra.replaceChildren(...(config ? [
        DS.chatCita({ nombre: config.titulo || config.cita.nombre, texto: config.cita.texto, color: config.cita.color }),
        h("button", {
          type: "button", class: "cc-quitar", "aria-label": config.cancelar, onclick: () => cancelaBarra && cancelaBarra(),
        }, ico("cerrar")),
      ] : []));
      soloTexto = !!(config && config.sinFoto);
      if (adjuntar) adjuntar.disabled = soloTexto || enviando;
      if (soloTexto && adjuntos.length) {
        adjuntos = [];
        pintarPrevia();
        ajustar();
      }
    };
    campo.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !e.defaultPrevented && cancelaBarra) {
        e.preventDefault();
        cancelaBarra();
      }
    });
    return form;
  };

  /** Chat chiquito de las tarjetas de Viajes: mide lo mismo siempre. Cerrado, una caja de altura fija con los últimos cinco mensajes
   *  pegados abajo (los renglones miden lo que su contenido: los avisos automáticos menos que los de persona); abierto, una altura fija
   *  mayor con su propio scroll vertical, los últimos veinte mensajes y pegado al final. Solo expandir/colapsar cambia la altura, nunca
   *  elegir ni escribir. Es una caja con fondo y aro de acento. Su encabezado (44px) trae `titulo`, el globito redondo con el número de
   *  nuevos, el botón de ícono «Abrir chat» (`abrir` es su aria-label) y la flecha que expande/colapsa (aria-expanded, gira al abrir;
   *  `verMas`/`verMenos` son su aria-label); abajo, la caja para escribir. Los mensajes son burbujas: de otros a la izquierda con su
   *  carita y nombre; los tuyos a la derecha con el acento.
   *  Agrupa como WhatsApp: en una racha de burbujas con el mismo `data-autor` (el `autor` de burbujaChat; los tuyos son «yo») solo la
   *  primera visible lleva nombre y foto; las demás son renglones `.chc-sigue` (solo la burbuja, más cortos). Un aviso automático, un
   *  borrado u otra persona cortan la racha.
   *  Recibe { mensajes (nodos ya armados con burbujaChat/chatAuto; null = aún sin datos), vacio (texto tenue con 0 mensajes), titulo,
   *  abrir (texto del botón), etiqueta, alAbrir() (el botón «Abrir chat»: el chat completo), caja (las opciones de chatCaja), verMas /
   *  verMenos (textos del botón), etiquetaLista, expandido (arranca abierto), alExpandir(abierto) (se llama al cambiar; quien lo usa
   *  trae los 20 mensajes) }. Only the arrow button expands or collapses; the messages react like in the full chat.
   *  El nodo trae `poner(mensajes, nuevos)` (guarda hasta 20; cerrado muestra los últimos cinco (lo que no cabe se corta arriba con
   *  desvanecido); abierto, todos y baja al final; `undefined` = no tocar los mensajes; `nuevos` = texto de «N nuevos», "" lo quita,
   *  `undefined` no lo toca), `expandir(abierto)`, `expandido`, `ocupado(si)` (aria-busy), `caja`.
   *  «Ver anteriores» (`anteriores` = su texto, `hayAnteriores()` = si hay más, `alAnteriores()` = pide la página y vuelve a `poner`):
   *  sale arriba de la lista abierta; con `nodo.verTodos = true` la lista abierta muestra todo lo que tiene (no solo los últimos 20). */
  const chatChico = ({
    mensajes = null, vacio = "", titulo = "", abrir = "", etiqueta = "", alAbrir, caja = {}, verMas = "", verMenos = "",
    expandido = false, alExpandir, compacto = false, anteriores = "", hayAnteriores, alAnteriores,
  } = {}) => {
    let abierto = false;
    let todos = null;
    // the messages work as in the full chat; only the arrow expands
    const lista = h("div", { class: "chc-lista", role: "region", "aria-label": etiqueta });
    const botonAnteriores = !anteriores ? null : h("button", { type: "button", class: "boton sec chico", onclick: async (ev) => {
      const boton = ev.currentTarget;
      boton.disabled = true;
      try { if (alAnteriores) await alAnteriores(); } finally { boton.disabled = false; }
    } }, anteriores);
    const cajaNodo = chatCaja(caja);
    const nuevos = h("span", { class: "chc-nuevos", hidden: true });
    const btnAbrir = h("button", { type: "button", class: "chc-btn chc-abrir", "aria-label": abrir, onclick: () => alAbrir && alAbrir() },
      ico("expandir"));
    const onToggle = () => nodo.expandir(!abierto);
    const btnVer = h("button", { type: "button", class: "chc-btn chc-ver", "aria-label": verMas, "aria-expanded": "false",
      onclick: onToggle }, ico("flecha-abajo"));
    const cab = h("div", { class: "chc-cab" }, h("span", { class: "chc-titulo" }, titulo), nuevos, btnAbrir, btnVer);
    // compacto: closed, only the last message on one line (a button that expands); the list and the box appear when expanded
    const resumen = compacto ? h("button", { type: "button", class: "chc-resumen", "aria-expanded": "false", onclick: onToggle }) : null;
    const nodo = h("div", { class: compacto ? "chat-chico chc-compacto" : "chat-chico" }, cab, resumen, lista, cajaNodo);
    nodo.caja = cajaNodo;
    nodo.resumir = (texto, espera) => {   // `espera`: neutral text while the data has not arrived (instead of «no messages»)
      if (!resumen) return;
      resumen.textContent = texto || espera || vacio;
      resumen.classList.toggle("chc-resumen-vacio", !texto);
    };
    // al terminar de abrir, sigue pegada al final
    lista.addEventListener("transitionend", () => { if (abierto) lista.scrollTop = lista.scrollHeight; });
    const skeletonRow = (i) => h("div", { class: "chc-fila chc-esq" },
      esqueleto({ forma: "circulo", ancho: "2em", alto: "2em" }), esqueleto({ forma: "linea", ancho: `${[62, 44, 54][i]}%` }));
    const pinta = (conservar = false) => {
      const msgs = todos;
      if (msgs == null) {
        lista.replaceChildren(...[0, 1, 2].map(skeletonRow));
        return;
      }
      const eraEsq = !!lista.querySelector(".esq");
      const ver = abierto ? (nodo.verTodos ? msgs : msgs.slice(-20)) : msgs.slice(-5);
      const hayMas = abierto && botonAnteriores && hayAnteriores && hayAnteriores();
      const filaAnteriores = hayMas ? [h("div", { class: "chc-ant" }, botonAnteriores)] : [];
      const row = (n, i) => {
        // se agrupa sobre lo que se ve: el primero visible siempre trae nombre y foto
        const clave = n.dataset && n.dataset.autor;
        const ant = i ? ver[i - 1].dataset && ver[i - 1].dataset.autor : "";
        const isAuto = n.classList && n.classList.contains("cb-auto");
        const tipo = isAuto ? " chc-aviso" : (clave && clave === ant ? " chc-sigue" : "");
        const conFoto = n.querySelector && (n.querySelector(".cb-foto") || n.querySelector(".cb-album"));
        return h("div", { class: `chc-fila${tipo}${conFoto ? " chc-foto" : ""}` }, n);
      };
      const alto = lista.scrollHeight, arriba = lista.scrollTop;
      lista.replaceChildren(...filaAnteriores, ...(ver.length ? ver.map(row) : [h("p", { class: "chc-vacio" }, vacio)]));
      if (eraEsq) [...lista.children].forEach((n) => n.classList.add("esq-entra"));
      // older messages were added on top: the view does not jump
      if (abierto && conservar) lista.scrollTop = arriba + (lista.scrollHeight - alto);
      else if (abierto) lista.scrollTop = lista.scrollHeight;
    };
    nodo.poner = (msgs, textoNuevos, conservar = false) => {
      if (textoNuevos != null) {   // `textoNuevos` = «N nuevos»: el globito lleva solo el número y el texto completo va en aria-label
        const count = (String(textoNuevos).match(/\d+/) || [""])[0];
        nuevos.textContent = count;
        nuevos.hidden = !count;
        if (count) {
          nuevos.setAttribute("role", "img");
          nuevos.setAttribute("aria-label", textoNuevos);
        } else {
          nuevos.removeAttribute("role");
          nuevos.removeAttribute("aria-label");
        }
      }
      if (msgs !== undefined) {
        todos = msgs;
        pinta(conservar);
      }
    };
    nodo.expandir = (si, sinAviso) => {
      si = !!si;
      if (si === abierto) return;
      abierto = si;
      nodo.expandido = si;
      nodo.classList.toggle("chc-abierto", si);
      btnVer.setAttribute("aria-expanded", String(si));
      btnVer.setAttribute("aria-label", si ? verMenos : verMas);
      if (resumen) resumen.setAttribute("aria-expanded", String(si));
      pinta();
      if (!sinAviso) vibrarApp("toque");
      if (alExpandir && !sinAviso) alExpandir(si);
    };
    nodo.ocupado = (si) => {
      if (si) lista.setAttribute("aria-busy", "true");
      else lista.removeAttribute("aria-busy");
    };
    nodo.expandido = false;
    nodo.verTodos = false;
    nodo.poner(mensajes);
    if (expandido) nodo.expandir(true, true);
    return nodo;
  };

  Object.assign(DS, { chatDia, chatAuto, burbujaChat, visorFoto, chatAlbum, achicarFoto, chatCaja, chatChico });
})();
