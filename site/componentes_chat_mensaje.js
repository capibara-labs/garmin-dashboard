// `DS`, chat message pieces: text with links, the quote, the swipe-to-reply and long-press gestures and the floating menu of a message.
// Loads after componentes_chat.js (it uses `DS` and the global helpers of base.js). Python decides; here things are only painted.
(() => {
  const { ico } = DS;

  // ---- Text: links ----
  const TOP_LEVEL_DOMAINS = "com|mx|org|net|edu|gov|io|co|app|dev|es|me|info|tv|ly|us|ca|uk|de|fr|br|ar|cl|pe|cr";
  const LINK_LABEL = "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?";
  const LINK_PATTERN = `https?:\\/\\/[^\\s<>"'\`]+|(?:${LINK_LABEL}\\.)+(?:${TOP_LEVEL_DOMAINS})(?![\\w@-])(?:[/?#][^\\s<>"'\`]*)?`;
  const BEFORE_BARE_DOMAIN = /[\w@./:-]/;   // «a@b.com», «x.y.com» halves and «http://» leftovers are not links
  const OWN_HOSTS = /^(?:www\.)?ahilallevas\.com$/i;

  /** Takes the punctuation a sentence puts after a link off its end (an unbalanced «)» too). */
  const trimLink = (raw) => {
    let end = raw.length;
    while (end > 0) {
      const last = raw[end - 1];
      const head = raw.slice(0, end);
      const unbalanced = last === ")" && head.split("(").length < head.split(")").length;
      if (/[.,;:!?'"»”’\]}]/.test(last) || unbalanced) end -= 1;
      else break;
    }
    return raw.slice(0, end);
  };

  /** The safe destination of a piece of text that looks like a link: { href, own } or null. Only http and https; a link to our own site
   *  becomes a relative one (the apps open it in place), any other is external. */
  const linkTarget = (text) => {
    const candidate = /^https?:\/\//i.test(text) ? text : `https://${text}`;
    let url = null;
    try { url = new URL(candidate); } catch (e) { return null; }
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    if (!url.hostname.includes(".") || url.username || url.password) return null;
    const own = OWN_HOSTS.test(url.hostname) || (typeof location !== "undefined" && url.host === location.host);
    if (!own) return { href: url.href, own: false };
    const relative = `${url.pathname}${url.search}${url.hash}`;
    return { href: url.pathname === "/" && !url.search && url.hash ? url.hash : relative, own: true };
  };

  /** Cuts a plain text into [{ text, target }] where `target` is null for normal text. */
  const splitLinks = (text) => {
    const pieces = [];
    const finder = new RegExp(LINK_PATTERN, "gi");
    let from = 0;
    let found = finder.exec(text);
    while (found) {
      const start = found.index;
      const raw = trimLink(found[0]);
      const bare = !/^https?:\/\//i.test(raw);
      const target = raw && !(bare && start > 0 && BEFORE_BARE_DOMAIN.test(text[start - 1])) ? linkTarget(raw) : null;
      if (target) {
        if (start > from) pieces.push({ text: text.slice(from, start), target: null });
        pieces.push({ text: raw, target });
        from = start + raw.length;
      }
      found = finder.exec(text);
    }
    if (from < text.length) pieces.push({ text: text.slice(from), target: null });
    return pieces;
  };

  /** The nodes of a plain text: normal text and links (`<a>`), built with nodes and textContent only. */
  const chatLigar = (text) => splitLinks(String(text)).map((piece) => {
    if (!piece.target) return piece.text;
    const attrs = { class: "cb-liga", href: piece.target.href };
    if (!piece.target.own) Object.assign(attrs, { target: "_blank", rel: "noopener noreferrer" });
    return h("a", attrs, piece.text);
  });

  /** 1 to 3 emojis and nothing else (they are shown big, without a bubble). */
  const EMOJI_ONLY = /^(?:\p{Extended_Pictographic}[\uFE0F\u200D\p{Emoji_Modifier}]*){1,3}$/u;
  const emojiSolo = (text) => EMOJI_ONLY.test(String(text || "").trim());

  /** The class that gives a person their colour (the avatar's: the same six for the same id). */
  const AVATAR_COLORS = ["av-0", "av-1", "av-2", "av-3", "av-4", "av-5"];
  const chatColor = (color) => AVATAR_COLORS[color % 6];

  // ---- The quote of a reply ----
  /** The quoted message: author name (in their colour), its text on one or two lines. `onClick` makes it a button (goes to the
   *  original); `linea` shows it on one line (the small chat of the cards). Recibe { nombre, texto, color, onClick, etiqueta, linea }. */
  const chatCita = ({ nombre = "", texto = "", color = 0, onClick = null, etiqueta = "", linea = false } = {}) => h(
    onClick ? "button" : "div", {
      class: `cb-cita ${chatColor(color)}${linea ? " linea" : ""}`, type: onClick ? "button" : null,
      "aria-label": etiqueta || null, onclick: onClick,
    },
    nombre ? h("b", { class: "cb-cita-n" }, nombre) : null, h("span", { class: "cb-cita-t" }, texto));

  // ---- Gestures: swipe right to reply, long press or right click for the menu ----
  const LONG_PRESS_MS = 500;
  const SLOP_PX = 10;       // below it a touch is still a tap
  const EDGE_PX = 24;       // the iPhone back gesture starts here: a swipe never does
  const TRIGGER_PX = 46;    // how far the bubble must go (after the damping) for the reply to open
  const MAX_PX = 72;
  const DAMPING = 0.7;

  /** Gestures of a message row. Recibe { fila (.cb), columna (.cb-col, the part that slides), flecha (the arrow behind), cuerpo (the
   *  bubble), onMenu(), onResponder(), alGesto(activo) }. Touch and pen only swipe: with the mouse the menu has «Responder».
   *  Returns { menuAbierto() } (true from a long press until the next touch: the photo must not open with it). */
  const chatGestos = ({ fila, columna, flecha, cuerpo, onMenu, onResponder, alGesto }) => {
    let state = "idle";   // idle | wait | drag
    let timer = 0;
    let startX = 0;
    let startY = 0;
    let distance = 0;
    let swipes = false;
    let reached = false;
    let menuOpened = false;
    const press = (on) => fila.classList.toggle("cb-aprieta", on);
    const clearTimer = () => {
      clearTimeout(timer);
      timer = 0;
    };
    const reset = () => {
      clearTimer();
      const wasDragging = state === "drag";
      state = "idle";
      distance = 0;
      reached = false;
      press(false);
      fila.classList.remove("cb-arrastra");
      if (columna) columna.style.transform = "";
      if (flecha) {
        flecha.style.opacity = "";
        flecha.style.transform = "";
        flecha.classList.remove("lista");
      }
      if (wasDragging && alGesto) alGesto(false);
    };
    const swallowNextClick = () => {
      const swallow = (event) => {
        event.stopPropagation();
        event.preventDefault();
      };
      fila.addEventListener("click", swallow, { capture: true, once: true });
      setTimeout(() => fila.removeEventListener("click", swallow, true), 60);
    };
    const startMenu = () => {
      reset();
      menuOpened = true;
      if (onMenu) onMenu();
    };
    fila.addEventListener("pointerdown", (event) => {
      menuOpened = false;
      if (event.pointerType === "mouse" || (event.button && event.button !== 0)) return;
      if (event.target.closest && event.target.closest(".reac, .cb-mas")) return;
      reset();
      startX = event.clientX;
      startY = event.clientY;
      swipes = !!onResponder && startX >= EDGE_PX;
      state = "wait";
      if (onMenu && event.target.closest && event.target.closest(".cb-burbuja")) {
        press(true);
        timer = setTimeout(startMenu, LONG_PRESS_MS);
      }
    });
    fila.addEventListener("pointermove", (event) => {
      if (state === "idle") return;
      const across = event.clientX - startX;
      if (state === "wait") {
        if (Math.abs(event.clientY - startY) > SLOP_PX) {
          reset();   // the finger goes up or down: the list scrolls
          return;
        }
        if (Math.abs(across) < SLOP_PX) return;
        clearTimer();
        press(false);
        if (across < 0 || !swipes) {
          reset();
          return;
        }
        state = "drag";
        fila.classList.add("cb-arrastra");
        if (fila.setPointerCapture) fila.setPointerCapture(event.pointerId);
        if (alGesto) alGesto(true);
      }
      distance = across;
      const moved = Math.max(0, Math.min(MAX_PX, across * DAMPING));
      const part = Math.min(1, moved / TRIGGER_PX);
      if (columna) columna.style.transform = `translateX(${moved}px)`;
      if (flecha) {
        flecha.style.opacity = String(part);
        flecha.style.transform = `scale(${0.6 + part * 0.4})`;
        flecha.classList.toggle("lista", part === 1);
      }
      if (part === 1 && !reached) vibrarApp("toque");
      reached = part === 1;
    });
    fila.addEventListener("pointerup", () => {
      const dragged = state === "drag";
      const go = dragged && distance * DAMPING >= TRIGGER_PX;
      reset();
      if (dragged) swallowNextClick();
      if (go && onResponder) onResponder();
    });
    fila.addEventListener("pointercancel", reset);
    cuerpo.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      if (menuOpened || !onMenu) return;
      startMenu();   // Android fires it on the same long press: one menu, not two
    });
    cuerpo.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && event.target === cuerpo && onMenu) {
        event.preventDefault();
        onMenu();
      }
    });
    return { menuAbierto: () => menuOpened };
  };

  // ---- The floating menu of a message ----
  const MENU_MARGIN_PX = 12;
  const MENU_IGNORE_TAP_MS = 350;   // the finger of the long press that opened it is still lifting

  /** The menu next to a message, as a native modal dialog (Escape, the Android back button, a trapped focus and the focus coming back
   *  are the browser's, like the app's other dialogs). Recibe { ancla (the bubble), derecha (bubble on the right), emojis, elegido,
   *  onEmoji(emoji), etiquetaEmoji(emoji), opciones [{ texto, peligro, alElegir }], etiqueta, alCerrar }. Returns { cerrar }. */
  const chatMenuFlotante = ({
    ancla, derecha = false, emojis = [], elegido = "", onEmoji = null, etiquetaEmoji = (emoji) => emoji, opciones = [], etiqueta = "",
    alCerrar,
  } = {}) => {
    const before = document.activeElement;
    const openedAt = Date.now();
    let closed = false;
    const reactions = emojis.length && onEmoji
      ? h("div", { class: "cbm-reacs", role: "group", "aria-label": T("sitio.chat.reaccionar") }, emojis.map((emoji) => h("button", {
        type: "button", class: emoji === elegido ? "on" : "", "aria-label": etiquetaEmoji(emoji), "aria-pressed": String(emoji === elegido),
        onclick: () => {
          cerrar();
          onEmoji(emoji);
        },
      }, emoji)))
      : null;
    const items = opciones.map((option) => h("button", {
      type: "button", role: "menuitem", class: option.peligro ? "cbm-op mal" : "cbm-op",
      onclick: () => {
        cerrar();
        option.alElegir();
      },
    }, option.texto));
    const box = h("div", { class: `cbm-caja${derecha ? " der" : ""}` }, reactions, h("div", { class: "cbm-menu", role: "menu" }, items));
    const dialog = h("dialog", { class: "cbm", "aria-label": etiqueta || null }, box);
    function cerrar() {
      if (closed) return;
      closed = true;
      dialog.close();
    }
    dialog.addEventListener("close", () => {
      closed = true;
      dialog.remove();
      if (before && before.isConnected && before.focus) before.focus({ preventScroll: true });
      if (alCerrar) alCerrar();
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog && Date.now() - openedAt > MENU_IGNORE_TAP_MS) cerrar();
    });
    dialog.addEventListener("keydown", (event) => {
      const buttons = [...dialog.querySelectorAll("button")];
      const at = buttons.indexOf(document.activeElement);
      if (event.key === "Escape") {
        event.preventDefault();
        cerrar();
      } else if (event.key === "ArrowDown" && buttons.length) {
        event.preventDefault();
        buttons[(at + 1) % buttons.length].focus();
      } else if (event.key === "ArrowUp" && buttons.length) {
        event.preventDefault();
        buttons[(at <= 0 ? buttons.length : at) - 1].focus();
      }
    });
    document.body.append(dialog);
    dialog.showModal();
    vibrarApp("toque");
    const anchor = ancla.getBoundingClientRect();
    const height = box.getBoundingClientRect().height || box.offsetHeight;
    const screen = window.innerHeight;
    const below = anchor.bottom + 8;
    const wanted = below + height <= screen - MENU_MARGIN_PX ? below : Math.min(anchor.top - height - 8, screen - height - MENU_MARGIN_PX);
    box.style.top = `${Math.max(MENU_MARGIN_PX, wanted)}px`;
    const first = dialog.querySelector("button");
    if (first) first.focus({ preventScroll: true });
    return { cerrar };
  };

  Object.assign(DS, { chatLigar, emojiSolo, chatColor, chatCita, chatGestos, chatMenuFlotante });
})();
