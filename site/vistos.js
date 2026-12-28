// What this person already saw, remembered on the ACCOUNT and not only on this phone (docs/PLAN_POSTALES_Y_RESUMEN.md, sections 4 and 5).
// The marks of `ui.vistos` (only in the person's own data.json) are joined with a local copy `vistos-<key>`: seen in either one is seen.
// Every change goes to `POST /api/vistos` a second later; what does not get there waits in `vistos-cola-<key>` for the next load.
// Without `ui.vistos` (a coach, the catalog) nothing is ever sent. Without an account key there is nothing to remember.
// A key starts with its family: `c:` celebration cards, `p:` postcards, `m:` km seen on the map, `h:` km seen on the Hoy card,
// `v:` things found on a map, `i:` loose flags. A mark is [first day, closed day or null, value or null].
const VISTOS = (() => {
  const RUTA = "/api/vistos";
  const ESPERA_MS = 1000;
  const TANDA = 50;
  const DIAS_CORTOS = 60;   // `c:` and `p:` older than this are dropped, like on the server
  const CLAVE = /^[cpmhvi]:[\p{L}\p{N}_ :#|./¡!'’(),-]{1,97}$/u;
  const SUBIDO = "i:subido";
  const SUBIDO_TELEFONO = "vistos-subido-telefono";   // the old memories without an account key go up only once per phone
  const extra = {};     // by storage name: what this phone could not store
  const remotas = {};   // by account: marks Python sent somewhere else (the things found, in GET /api/viaje)
  const arrancadas = new Set();
  let espera = 0, enviando = false, copia = false;

  // ---------- this phone ----------

  const crudo = (nombre) => { try { return localStorage.getItem(nombre); } catch (e) { return undefined; } };
  const interpretar = (texto) => { try { return JSON.parse(texto); } catch (e) { return null; } };
  const esObjeto = (x) => !!x && typeof x === "object" && !Array.isArray(x);
  const leerJson = (nombre, defecto) => {
    if (nombre in extra) return extra[nombre];
    const v = interpretar(crudo(nombre));
    return (Array.isArray(defecto) ? Array.isArray(v) : esObjeto(v)) ? v : defecto;
  };
  const poner = (nombre, texto) => { try { localStorage.setItem(nombre, texto); return true; } catch (e) { return false; } };
  const guardarJson = (nombre, v) => {
    if (poner(nombre, JSON.stringify(v))) delete extra[nombre];
    else extra[nombre] = v;
  };
  const dos = (n) => String(n).padStart(2, "0");
  const hoy = () => { const d = new Date(); return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}`; };

  // ---------- whose ----------

  const datosUi = () => (typeof ui === "function" ? ui() : {}) || {};
  /** The account key, or null (coach, local build). */
  const cuenta = () => {
    const llave = ((datosUi().primer_inicio || {}).barras || {}).llave;
    return llave === undefined || llave === null ? null : llave;
  };
  /** `ui.vistos`, or null: then nothing is sent. */
  const servidor = () => {
    const v = datosUi().vistos;
    return esObjeto(v) && esObjeto(v.marcas) ? v : null;
  };
  const csrf = () => {
    const app = typeof $ === "function" ? $("app") : null;
    return (app && app.dataset && app.dataset.csrf) || "";
  };
  const nombreLocal = (llave) => `vistos-${llave}`;
  const nombreCola = (llave) => `vistos-cola-${llave}`;
  /** True if marks can be read: there is an account and either the server's marks or this phone's storage. */
  const listo = () => cuenta() !== null && (!!servidor() || crudo(nombreLocal(cuenta())) !== undefined);

  // ---------- reading ----------

  const fuentes = (llave) => [((servidor() || {}).marcas) || {}, leerJson(nombreLocal(llave), {}), remotas[llave] || {}];
  const unir = (marcas, pendiente) => {
    const dia = marcas.map((m) => m[0]).filter(Boolean).sort()[0] || null;
    const cerrada = marcas.map((m) => m[1]).find(Boolean) || null;
    const valores = [pendiente, ...marcas.map((m) => m[2])].filter((v) => v !== undefined && v !== null);
    return { primera: dia, cerrada, valor: valores.length ? valores[0] : null };
  };
  const mirar = (llave, k) => {
    const marcas = fuentes(llave).map((f) => f[k]).filter(Array.isArray);
    if (!marcas.length) return null;
    const pendiente = leerJson(nombreCola(llave), []).find((c) => c.k === k);
    return unir(marcas, pendiente && pendiente.valor);
  };

  // ---------- sending ----------

  const programar = () => {
    if (!espera && servidor() && csrf()) espera = setTimeout(enviar, ESPERA_MS);
  };
  const encolar = (llave, cambio) => {
    if (!servidor()) return;
    const cola = leerJson(nombreCola(llave), []);
    const antes = cola.find((c) => c.k === cambio.k);
    const junto = { ...(antes || {}), ...cambio };
    guardarJson(nombreCola(llave), antes ? cola.map((c) => (c === antes ? junto : c)) : [...cola, junto]);
    programar();
  };
  /** The status of the answer; 0 without network. */
  const mandar = async (cambios, token) => {
    try {
      const r = await fetch(RUTA, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ csrf: token, cambios: JSON.stringify(cambios) }), keepalive: true, credentials: "same-origin" });
      return r.status;
    } catch (e) { return 0; }
  };
  /** Takes out of the queue what was sent as it was sent: a change made meanwhile stays. */
  const quitar = (llave, enviados) => {
    const idos = new Set(enviados.map((c) => JSON.stringify(c)));
    guardarJson(nombreCola(llave), leerJson(nombreCola(llave), []).filter((c) => !idos.has(JSON.stringify(c))));
  };
  /** A refused batch is never sent again as it is: its items go one by one and the refused ones are dropped. */
  const deUnoEnUno = async (llave, tanda, token) => {
    for (const cambio of tanda) {
      const estado = await mandar([cambio], token);
      if (estado !== 200 && estado !== 422) return false;
      quitar(llave, [cambio]);
    }
    return true;
  };
  /** Sends the queue of the account on screen. No network, 401, 403, 429 or 5xx: it stays for the next load. */
  async function enviar() {
    clearTimeout(espera);
    espera = 0;
    const llave = cuenta(), token = csrf();
    if (enviando || llave === null || !servidor() || !token) return;
    enviando = true;
    try {
      while (cuenta() === llave) {
        const tanda = leerJson(nombreCola(llave), []).slice(0, TANDA);
        if (!tanda.length) break;
        const estado = await mandar(tanda, token);
        if (estado === 200) quitar(llave, tanda);
        else if (estado !== 422 || !(await deUnoEnUno(llave, tanda, token))) break;
      }
    } finally {
      enviando = false;
    }
  }

  // ---------- writing ----------

  const valorValido = (v) => typeof v === "string" && v.length <= 60 && !v.startsWith("http") && !/\p{Cc}/u.test(v);
  const podar = (marcas) => {
    const limite = new Date(Date.parse(hoy()) - DIAS_CORTOS * 86400000).toISOString().slice(0, 10);
    return Object.fromEntries(Object.entries(marcas).filter(([k, m]) => !/^[cp]:/.test(k) || !m[0] || m[0] >= limite));
  };
  const escribir = (llave, k, marca) => {
    const local = leerJson(nombreLocal(llave), {});
    guardarJson(nombreLocal(llave), podar({ ...local, [k]: marca }));
    const s = servidor();
    if (s) s.marcas[k] = marca;   // what was just noted counts over the copy the page was painted with
  };

  // ---------- once per phone: what it remembered before the account did ----------

  /** A mark of the old memory: what is already known stays, and it goes to the account all the same. */
  const traer = (llave, k, { primera, cerrada, valor } = {}) => {
    if (!CLAVE.test(k)) return;
    const antes = mirar(llave, k) || {};
    const conocido = antes.valor !== undefined && antes.valor !== null;
    const nuevo = !conocido && valor !== undefined && valorValido(valor) ? valor : null;
    const marca = [antes.primera || primera || hoy(), antes.cerrada || (cerrada ? hoy() : null), conocido ? antes.valor : nuevo];
    escribir(llave, k, marca);
    encolar(llave, { k, ...(cerrada ? { cerrada: true } : {}), ...(nuevo !== null ? { valor: nuevo } : {}) });
  };
  // The phone's old memories (`celebrado-*`, `viaje-orden-llegadas-*` and the rest below) are read only to upload them once per account.
  // They can all go after 2027-01-27 (30 days after the account started remembering).

  /** `celebrado-<key>`: {hoy: {id: date}, viajes: {thing: 1}, cuerpo, jugadas: {dia, ids}, primera: {id: day}, viajes_primera}. */
  const traerCelebrado = (llave) => {
    const r = interpretar(crudo(`celebrado-${llave}`));
    if (!esObjeto(r)) return;
    const pares = (x) => Object.entries(esObjeto(x) ? x : {});
    const jugadas = esObjeto(r.jugadas) && Array.isArray(r.jugadas.ids) ? r.jugadas : { ids: [] };
    pares(r.primera).forEach(([id, dia]) => traer(llave, `c:${id}`, { primera: dia }));
    jugadas.ids.forEach((id) => traer(llave, `c:${id}`, { primera: jugadas.dia }));
    pares(r.hoy).forEach(([id, dia]) => traer(llave, `c:${id}`, { primera: dia, cerrada: true }));
    pares(r.viajes).forEach(([id]) => traer(llave, `c:${id}`, { cerrada: true }));
    // an older version dropped a trip card by itself the next day: those were seen
    pares(r.viajes_primera).filter(([, dia]) => dia < hoy()).forEach(([id]) => traer(llave, `c:${id}`, { cerrada: true }));
    if (esObjeto(r.hoy)) traer(llave, "i:hoy", { cerrada: true });
    if (typeof r.cuerpo === "string") traer(llave, "i:cuerpo", { cerrada: true, valor: r.cuerpo });
  };
  /** The map's km: the close map stored {e: stage, km}, the older one a number. */
  const kmMapa = (texto) => {
    const v = interpretar(texto);
    if (typeof v === "number") return String(v);
    return esObjeto(v) && typeof v.e === "string" ? `${v.e}:${v.km}` : null;
  };
  const traerViajes = (llave, nombres) => {
    const resto = (prefijo) => nombres.filter((n) => n.startsWith(prefijo)).map((n) => [n, n.slice(prefijo.length)]);
    resto(`viaje-km-${llave}-`).forEach(([nombre, cola]) => {
      const valor = kmMapa(crudo(nombre));
      if (valor !== null) traer(llave, `m:${cola.replace("-", ":")}`, { valor });
    });
    resto(`viaje-hoy-${llave}-`).forEach(([nombre, cola]) => traer(llave, `h:${cola}`, { valor: crudo(nombre) }));
    resto(`viaje-cosa-${llave}-`).forEach(([, cosa]) => traer(llave, `i:cosa:${cosa}`, { valor: "1" }));
    leerJson(`encontradas-${llave}`, []).filter((x) => typeof x === "string").forEach((x) => traer(llave, `v:${x}`));
  };
  const traerDelTelefono = (llave, nombres) => {
    if (crudo(SUBIDO_TELEFONO)) return;
    const prefijo = "viaje-orden-llegadas-";
    nombres.filter((n) => n.startsWith(prefijo)).forEach((n) => {
      leerJson(n, []).forEach((marca) => traer(llave, `i:llegada:${n.slice(prefijo.length)}:${marca}`, { cerrada: true }));
    });
    if (crudo("monito-menu-visto")) traer(llave, "i:monito-menu", { cerrada: true });
    poner(SUBIDO_TELEFONO, "1");
  };
  /** Once per account and page: the old memory goes up the first time, and what stayed queued is sent. */
  const arrancar = (llave) => {
    if (llave === null || !servidor() || arrancadas.has(llave)) return;
    arrancadas.add(llave);
    const bandera = `vistos-subido-${llave}`;
    if (crudo(bandera) === null) {
      let nombres = [];
      try { nombres = Object.keys(localStorage); } catch (e) { /* no storage: nothing to bring */ }
      traerCelebrado(llave);
      traerViajes(llave, nombres);
      traerDelTelefono(llave, nombres);
      escribir(llave, SUBIDO, [hoy(), hoy(), null]);
      encolar(llave, { k: SUBIDO, cerrada: true });
      poner(bandera, "1");
    }
    if (leerJson(nombreCola(llave), []).length) programar();
  };

  // ---------- what the rest of the site uses ----------

  /** {primera, cerrada, valor} of `k`; null if it was never seen; undefined if nothing can be remembered. */
  const leer = (k) => {
    if (!listo()) return undefined;
    arrancar(cuenta());
    return mirar(cuenta(), k);
  };
  /** Every known key that starts with `prefijo`. */
  const claves = (prefijo) => {
    if (!listo()) return [];
    arrancar(cuenta());
    return [...new Set(fuentes(cuenta()).flatMap((f) => Object.keys(f)))].filter((k) => k.startsWith(prefijo));
  };
  /** Notes `k`: the first day never changes, `cerrada` is never taken back and the last `valor` (a string) wins. */
  const marcar = (k, { cerrada, valor } = {}) => {
    if (!listo() || !CLAVE.test(k)) return;
    const llave = cuenta();
    arrancar(llave);
    const antes = mirar(llave, k);
    const nuevo = valorValido(valor) ? valor : null;
    if (antes && (!cerrada || antes.cerrada) && (nuevo === null || antes.valor === nuevo)) return;
    const { primera = null, cerrada: cuando = null, valor: tenia = null } = antes || {};
    escribir(llave, k, [primera || hoy(), cuando || (cerrada ? hoy() : null), nuevo !== null ? nuevo : tenia]);
    encolar(llave, { k, ...(cerrada ? { cerrada: true } : {}), ...(nuevo !== null ? { valor: nuevo } : {}) });
  };
  /** Keys the server already has and told some other way (not in `ui.vistos`): they count as seen and are not sent. */
  const recibir = (lista) => {
    const llave = cuenta();
    if (llave === null) return;
    remotas[llave] = { ...(remotas[llave] || {}), ...Object.fromEntries(lista.map((k) => [k, [null, null, null]])) };
  };
  /** Told after each data.json: the service worker marks the old copy it hands out without network. */
  const respuesta = (r) => { copia = !!(r && r.headers && r.headers.get && r.headers.get("X-Copia")); };

  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("visibilitychange", () => { if (document.hidden && espera) enviar(); });
  }

  return { leer, marcar, listo, claves, recibir, cuenta, respuesta, esCopia: () => copia };
})();
