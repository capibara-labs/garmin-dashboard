// Registers the service worker and moves an app that stayed open to the new version without asking: when the person pulls to refresh, or
// when they come back after `AWAY_MS` or more. Until then the new version waits. Loaded by the pages of the web and by the site.
(function () {
  // Selector de idioma del pie: al cambiar envía el mismo formulario (sin JS queda el botón del <noscript>).
  document.addEventListener("change", (e) => {
    const sel = e.target;
    if (sel && sel.matches && sel.matches(".pie-idioma select") && sel.form) sel.form.requestSubmit ? sel.form.requestSubmit() : sel.form.submit();
  });
  const yo = document.currentScript;
  // Página sin sesión (lo dice el servidor con data-olvidar): borra las copias de data.json. Las borra la página misma (vale
  // aunque aún controle un service worker viejo) y avisa al worker para que no guarde las que vengan en camino.
  if (yo && yo.dataset.olvidar) {
    try {
      const sw = navigator.serviceWorker && navigator.serviceWorker.controller;
      if (sw) sw.postMessage("OLVIDAR");
      caches.keys().then((ks) => Promise.all(ks.map((k) => caches.open(k).then((c) => c.keys().then((rs) =>
        Promise.all(rs.filter((r) => new URL(r.url).pathname.endsWith("/data.json")).map((r) => c.delete(r)))))))).catch(() => {});
    } catch (_) {}   // sin Cache Storage no hay copia que borrar
    try {   // the trip copies and the last photo addresses of this phone go with the session (base.js is not loaded on these pages)
      const propias = (k) => k.startsWith("copiaViaje:") || k === "fotosVistas" || k.startsWith("chatBorrador:");
      Object.keys(localStorage).filter(propias).forEach((k) => localStorage.removeItem(k));
    } catch (_) {}
    try { if (window.AhiApp && window.AhiApp.sesionCerrada) window.AhiApp.sesionCerrada(); } catch (_) {}   // dentro de la app nativa: vuelve a su pantalla de entrada
  }
  if (!("serviceWorker" in navigator)) return;
  const AWAY_MS = 15 * 60 * 1000;   // away for less than this: the person is in the middle of something
  const FRESH_MS = 30 * 1000;       // a page this new already has the latest code (it goes to the network first)
  const PROBE_MS = 2500;            // the check for a connection may not take longer: by then the person is using the app
  const SITE = () => !!document.getElementById("app");   // the other pages may answer a form, which must not be sent again
  const labels = (yo && yo.dataset) || {};
  let registration = null;
  let missed = false;       // another tab moved to the new version: this page still runs the old code
  let quiet = false;        // this page is new and lets the worker take over: nothing to reload
  let applying = false;
  let reloading = false;
  let returned = false;
  let hiddenAt = 0;
  let touches = 0;
  const typed = new Set();
  const hadController = !!navigator.serviceWorker.controller;   // without one this is the first install: nothing is new

  const ready = () => missed || !!(registration && registration.waiting);

  /** Something half-done that a reload would lose. */
  function busy() {
    if (document.querySelector("dialog[open]")) return true;
    return [...typed].some((el) => el.isConnected && (el.type === "checkbox" || el.type === "radio" ? el.checked !== el.defaultChecked
      : !!String(el.value || "").trim() && el.value !== el.defaultValue));
  }

  function reload() {
    if (!applying || reloading) return;
    reloading = true;
    try { sessionStorage.setItem("afterUpdate", String(Math.round(window.scrollY || 0))); } catch (_) {}   // vistas.js goes back to the same height
    location.reload();
  }

  /** True when the server answers now: a reload without a connection would leave an error page. */
  function online() {
    if (!registration || navigator.onLine === false) return Promise.resolve(false);
    return Promise.race([registration.update().then(() => true, () => false), new Promise((ok) => setTimeout(() => ok(false), PROBE_MS))]);
  }

  /** Moves to the version that is waiting. Resolves false when there is none, or no connection: the page stays as it is. */
  function apply(stillFine = () => true) {
    if (applying) return Promise.resolve(true);
    if (!ready()) return Promise.resolve(false);
    return online().then((ok) => {
      if (!ok || !stillFine()) return false;
      applying = true;
      setTimeout(() => {   // the answer reaches the native app first (it hides its pull-to-refresh spinner)
        const worker = registration.waiting;
        if (!worker) { reload(); return; }
        try { worker.postMessage("SKIP_WAITING"); } catch (_) {}
        setTimeout(reload, 3000);   // in case the change of controller never comes
      }, 150);
      return true;
    });
  }
  /** `ready`, `apply`: pull to refresh (vistas.js). `look`: ask the server for a new version, to have it ready for later. */
  window.AhiVersion = { ready, apply: () => apply(), look: () => { if (registration) registration.update().catch(() => {}); } };

  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (applying) reload();
    else if (hadController && !quiet) missed = true;
    quiet = false;
  });

  /** A new worker finished installing: a page just opened already has the latest code; any other keeps it waiting. */
  function arrived(worker) {
    if (returned || performance.now() > FRESH_MS) return;
    quiet = true;
    try { worker.postMessage("SKIP_WAITING"); } catch (_) {}
  }

  document.addEventListener("input", (e) => { if (e.target && "defaultValue" in e.target && e.target.type !== "search") typed.add(e.target); });
  document.addEventListener("pointerdown", () => { touches++; }, true);

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { hiddenAt = Date.now(); return; }
    returned = true;
    const away = hiddenAt ? Date.now() - hiddenAt : 0;
    hiddenAt = 0;
    const before = touches;
    if (away >= AWAY_MS && ready() && SITE() && !busy()) apply(() => touches === before && !busy() && !document.hidden);
    else window.AhiVersion.look();   // iOS hardly ever looks on its own
  });

  // The number in the footer: a tap looks for a new version and moves to it; without one it says «Estás al día».
  document.addEventListener("click", (e) => {
    const b = e.target && e.target.closest && e.target.closest("[data-version-app]");
    if (!b || !registration || b.dataset.looking) return;
    const version = b.textContent;
    const say = (text, ms) => {
      b.textContent = text || version;
      if (ms) setTimeout(() => { b.textContent = version; delete b.dataset.looking; }, ms);
    };
    b.dataset.looking = "1";
    returned = true;
    say(labels.buscando);
    const installed = (worker) => new Promise((ok) => {
      if (!worker || worker.state === "installed") { ok(); return; }
      worker.addEventListener("statechange", () => ok());
      setTimeout(ok, 8000);
    });
    registration.update().catch(() => {}).then(() => new Promise((ok) => setTimeout(ok, 400))).then(() => installed(registration.installing))
      .then(() => apply()).then((ok) => { if (ok) say(labels.actualizando); else say(ready() ? version : labels.alDia, 2500); });
  });

  navigator.serviceWorker.register("/sw.js").then((reg) => {
    registration = reg;
    if (reg.waiting && hadController) arrived(reg.waiting);
    reg.addEventListener("updatefound", () => {
      const worker = reg.installing;
      if (!worker) return;
      worker.addEventListener("statechange", () => { if (worker.state === "installed" && navigator.serviceWorker.controller) arrived(worker); });
    });
  }).catch(() => {});
})();
