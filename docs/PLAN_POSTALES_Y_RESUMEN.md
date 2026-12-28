# Plan: lo ya visto por cuenta, postales y resumen animado

Diseño y plan aprobados por Pedro el 2026-12-28; autorizó construir y publicar todo y lo revisa ya hecho (también fotos y textos). **Fases 0 a 14 hechas** (2026-12-28); falta la revisión, publicar y la prueba de Pedro. Escrito contra `origin/main` en `75b0ade3` (sitio v434, última
migración 0094). Si al empezar hay algo más nuevo, confirma con grep los nombres y números de línea que se citan.

Referencia de cómo se ve, se mueve y qué dice:
- `docs/muestras/postales/plantilla.html` (la postal), `flujo.html` (cómo llega), `creditos.json` y `fotos/` (21 fotos con licencia).
- `docs/muestras/resumen/plantilla.html` (el resumen: `CASES` trae todos los tiempos y textos), `rutas.json`, `arma.py`.
- Vivas: https://claude.ai/artifact/WnBg3NjKQgKkjKA4e2GjMs (resumen), https://claude.ai/artifact/NvMSpmbwBhPdbd5LfxNCE7 (postales).

Las muestras usan una ruta inventada (Mérida a Bacalar, 100 km). La app tiene los viajes en orden; § 2 dice cómo se traduce.

## 1. Decisiones de Pedro

**Lo ya visto**
- Se recuerda en la cuenta, no en el teléfono: otro teléfono no repite nada.
- Nada se abre solo. Única excepción: el resumen, justo después de que la propia persona toca «Empezar viaje», y se puede saltar.

**Postales**
- Hojas: 1) dibujo del lugar con los monitos, mensaje a mano y timbre; 2 a 4) tres fotos reales con texto corto, autor y licencia;
  5) la historia (2 o 3 párrafos).
- Tocar un sello ganado del pasaporte abre la postal directo. Abajo lleva «Ver el viaje». ✕ regresa a donde estabas.
- Gratis para todos. Quien ya había llegado la tiene en su pasaporte, sin avisos viejos, con su fecha y la ropa de ese día.
- Avisa al ganarla. Si una corrida pasa por varios lugares, **un solo aviso**: «Ganaste 2 postales».
- Se queda en Hoy una semana aunque ya se haya abierto («Está aquí hasta el 3 de enero»); después vive en el pasaporte.
- **Todos los lugares tienen postal** (2026-12-28), los 35 con sello y los 46 pueblos. La de un pueblo es más sencilla: ver § 2.1. Los cuatro viajes.
- Mientras un lugar no tenga contenido, se queda como hoy; nada truena.

**Resumen animado**
- Siempre cuenta el viaje desde la salida, se dibuja en el momento con los km (no es un video) y se puede ver cuando sea.
- Tres versiones: *empezando* (~10.6 s), *a la mitad* (~11.4 s) y *llegando* (~16 s). Fluido: no se detiene en cada lugar.
- Zoom de ciudad **solo** en la salida y en la llegada; la ciudad llena la pantalla en un movimiento continuo, sin cuadrito.
- El camino y la barra se pintan con el color de cada quien, según sus km. Con mucha gente: colores de todos, caritas solo la tuya y las dos
  con más km más «+N», y al final hasta 5 nombres «y N más».
- Llegada: dos palos delgados y listón rojo sin texto, confeti de los dos lados, y la imagen se vuelve la postal con su sello.
- Botón: pastilla «▶ Ver resumen» en el mapa de tamaño completo; solo un ▶ redondo en el mapa del grupo; nada en la tarjeta de Hoy.
  Sustituye al botón ↻.
- Tocar la imagen adelanta a la siguiente parte. Hay pausar y repetir.

**Fuera de alcance:** compartir (ligas, imágenes, «¿Corres con nosotros?»), cobrar por postales, rutas clásicas, cambios en las apps nativas.

## 2. Cómo se traduce la muestra a los viajes en orden

| En la muestra | En la app |
|---|---|
| «De Mérida a Bacalar, 100 km» | **La meta en curso** (una pieza): Mérida → Chichén Itzá 300 km, → Bacalar 310, → Mérida 290 (km de equipo; solo y caminando son menos, los da Python). Es la misma cuenta de la barra y de los colores del grupo. |
| Paradas con sello | Los finales de etapa de esa pieza (Progreso, Izamal, Chichén). Los pueblos chicos son un punto, sin nombre ni sello. |
| Llegada con listón | La meta. Desde el pasaporte, «Ver el viaje» de una etapa intermedia (Izamal) termina en ese lugar, también con listón. |
| Contar en vez de nombrar | Cuando la pieza tiene más de 4 sellos (hoy solo Oviedo → Lugo, 5). |

- Tienen postal completa los lugares con sello, y sencilla los pueblos (§ 2.1).
- La siguiente etapa arranca sola al llegar. Por eso, mientras `llego_meta` sea verdadero y la pieza nueva lleve 0 km, el resumen del mapa
  cuenta la pieza recién terminada (*llegando*); con el primer km nuevo pasa a la pieza en curso (*a la mitad*).
- Los videos de llegada que ya existen («▶ Ver la llegada a…» en la hoja de una etapa) se quedan; solo dejan de abrirse solos.
- La palabra es «meta», nunca «milestone».

### 2.1 La postal de un pueblo
- Dos hojas: 1) el dibujo del pueblo (`DIBUJOS.dib`, grande, sobre el paisaje genérico de `escenas.js`) con los monitos y el mensaje a mano; 2) **una** foto real con texto corto (≤220) y crédito. Sin historia larga ni timbre de sello.
- Se gana al pasar por ahí: su renglón es `PasoLugar` (no hay `Sello`). Su id lleva un cuarto trozo: `pais/ruta/clave/lugar`; el de un lugar con sello es `pais/ruta/clave`. Mismo `POSTAL.abrir`, misma ruta (`GET /api/postales/{pais}/{ruta}/{clave}?lugar=`), con `tipo: "pueblo"`.
- `pasos_lugar` gana también `postal_desde` y `postal_avisada` (0095). Los pone `viaje_lugares._anotar` al crear el renglón de un pueblo de un viaje en orden (nunca `viaje_relleno`, ni los finales de etapa, que ya son del sello).
- Mensaje: «¡Pasé por {lugar}! {nota}» / «¡Pasamos por {lugar}! {nota}».
- Pasaporte: debajo de los sellos de cada viaje, un renglón cerrado «Postales de los pueblos · 4 de 11» que al abrir enseña las ganadas como miniaturas. Las que faltan no se nombran.
- Hoy y aviso: cuentan igual que las otras y van en el mismo renglón y el mismo aviso. Con varias: una sola tarjeta «Ganaste 3 postales», con sus nombres.
- Un pueblo repetido en dos viajes de la persona (sola y en grupo) es una postal por cada uno, como los sellos; en el pasaporte sale una sola vez (la primera).

### Decisiones tomadas al escribir el plan (Pedro puede cambiarlas)
1. El resumen cubre la meta en curso, no los 900 km completos.
2. El mensaje y el timbre de la postal dicen los km **de esa etapa** («Corrí 51 km para llegar»), los mismos que ya dice su sello.
3. La postal de Hoy lleva una ✕ por si alguien no la quiere ver toda la semana.
4. Repetir una etapa no vuelve a dar la postal: se festeja como hoy.
5. En la postal de un grupo, tu monito lleva la ropa de ese día y los demás la que traen hoy (no se guarda la de otros).

## 3. Reglas para quien ejecuta

- Un agente Sonnet nuevo por fase, un commit local por fase con su nombre. Opus revisa cada tanda, corre la suite, publica y verifica.
- Lee `AGENTS.md` y solo los rangos que cite la fase. Código y comentarios en inglés; textos en `i18n/es.yaml` y `en.yaml` (`sitio.*`).
- Pruebas de la fase: solo las relacionadas, con `-n 3` como máximo y nunca dos corridas a la vez. La suite completa y `ruff check .`, una vez por tanda.
- Sin capturas ni Chrome: pruebas de node (`tests/dom_sitio.js`), dump-dom y curl.
- `site/`: renglones ≤140, sin librerías, colores solo de `tokens.css` (se agregan en `diseno/tokens.json` y se corre `scripts/tokens.py`),
  sube `VERSION` en `sw.js` una vez por tanda. Archivo nuevo: `ESTATICOS_SITE`, `index.html` y sus pruebas.
- Python decide, el JS pinta. Rutas nunca `async def`; POST con `form=Depends(formulario)`; lo ajeno contesta 404.
- Si algo del código no coincide con este plan, para y repórtalo; no inventes una regla nueva.
- Reporte final de ≤15 líneas: qué cambió, pruebas corridas con su resultado y dudas.

## 4. Modelo (migración `0095_vistos_y_postales.py`, una sola para todo)

**`vistos`**: `id`, `usuario_id` (FK `usuarios.id`, CASCADE, índice), `clave` (String 100), `primera` (Date), `cerrada` (Date, nulo),
`valor` (String 60, nulo), `actualizado` (DateTime). Único (`usuario_id`, `clave`).

La `clave` empieza por su familia:

| Familia | Qué guarda | Ejemplo | Se borra |
|---|---|---|---|
| `c:` | tarjeta de celebración: primer día y ✕ | `c:record:5000:2026-12-20`, `c:g12-yu_izamal-ida-1` | a los 60 días |
| `p:` | postal de Hoy: abierta (`valor` = `abierta`) y ✕ | `p:yucatan_orden/yu_izamal/g12` | a los 60 días |
| `m:` | último km visto en el mapa (`valor` = `etapa:km`) | `m:p:yucatan_orden` | nunca |
| `h:` | último km visto en la tarjeta de Hoy | `h:g12-yu_izamal` | nunca |
| `v:` | cosas encontradas tocando el mapa | `v:yucatan\|iguana` | nunca |
| `i:` | banderas sueltas | `i:monito-menu`, `i:subido` | nunca |

Borrar a los 60 días es seguro: Python no manda celebraciones de más de unos días.

**`sellos`** y **`pasos_lugar`** ganan dos columnas nulas:
- `postal_desde` (Date): el día en que ganó la postal. Nulo = sello de antes o entregado por relleno: tiene postal, pero sin aviso ni tarjeta.
- `postal_avisada` (Boolean): ya se atendió su aviso al celular.

No hace falta guardar la ropa: `web/viaje.py:_llevaba` ya la saca con `vestuario.puesto_el_dia` y la fecha del sello.
Es lo más nuevo que habías ganado hasta ese día (lo mismo que hoy dice «Así ibas en…» en el pasaporte), no lo que hayas elegido a mano.

Cuentas: `vistos` va en «mis datos» (`web/cuenta.py`), se borra con la cuenta y en `web/fusion.py` se clasifica `VACIA`; al fusionar se une
(gana la `primera` más vieja y cualquier `cerrada`) y deshacer no la necesita. Las columnas nuevas de `sellos` viajan con el sello.

## 5. Contratos

**`ui.vistos`** en el `data.json` propio, fuera de la caché de `_calcular_cacheado`: `{subido: bool, marcas: {clave: [primera, cerrada|null, valor|null]}}`.
Sin las `v:`, que van en `GET /api/viaje` (`encontradas: [..]`). Solo en los datos de la propia persona, nunca para el coach. Se agrega a la lista blanca de `validar.py`.

**`POST /api/vistos`** (csrf, `cambios` = JSON): lista de 1 a 50 `{k, cerrada?: true, valor?: str}` → `{ok: true}`.
- `k` cumple `(c|p|m|h|v|i):[A-Za-z0-9_:#|./-]{1,97}`; `valor` ≤60. Si no, 422. Antes de fijar la expresión, revisa los ids reales de
  `dashboard/celebraciones.py`, `viaje_llegada.id_de` y `mapa_vida.js`.
- Idempotente: `primera` nunca cambia, `cerrada` nunca se quita, `valor` gana el último. Tope de 800 renglones por persona: al pasarse borra los más viejos de `c:` y `p:`.
- Dos teléfonos a la vez nunca truenan (único + savepoint, como `sumar_sello`).

**`GET /api/postales/{pais}/{ruta}/{clave}`** → la postal de **un sello de quien pregunta**; de otro modo 404 con el mismo cuerpo.
```
{lugar, fecha, km, unidad, modo: "correr"|"caminar", grupo: str|null, escena: "llegada-izamal",
 mensaje, firma: [nombres], firma_mas: n, corredores: [{yo, color, viste, foto?}], resto: n,
 fotos: [{src, titulo, texto, alt, autor, licencia, liga}], historia: [str], sello: <lo que pinta selloSVG>, resumen: bool}
```
`resumen` = se puede ver el viaje (sigue en ese grupo o es personal, y el sello no es de relleno). Nombres y caritas con la regla de
`sello_marca.caras_de_grupo` (sin bloqueados ni en pausa); la firma lleva hasta 3 y «N más». Si ya no está en el grupo: solo su monito y su nombre.

**Sello del pasaporte**: `postal: true` si está ganado y su lugar tiene postal. **`ui.*.llegada`** agrega `postal: true` (`_llegada_vale`).

**`ui.postales`** → `[{id: "pais/ruta/clave", lugar, dibujo, titulo, de: "Tu viaje"|<grupo>, hasta: "3 de enero", abierta: bool, sigue?: href}]`,
la más nueva primero, máximo 5. Entra un sello con `postal_desde` entre hoy − 7 y hoy, sin ✕ y con km propios (`premios.viajes_sin_km`: quien
puso 0 km no festeja). `hasta` = `postal_desde` + 7 días. `sigue` solo en una meta con `llego_meta` vigente: lleva a elegir qué sigue.

**`GET /api/viaje/resumen?pais=&etapa=`** y **`GET /api/grupos/{gid}/viaje/resumen?pais=&etapa=`** (`etapa` opcional). Solo lectura: no
entrega sellos, premios ni gasta avisos. Quien no es del grupo, viaje sin empezar o etapa no terminada: 404.
```
{estado: "salida"|"camino"|"llegada", pais, viaje, origen: {nombre}, meta: {nombre}, grupo: bool, caminar: bool,
 total, km, antes: km|null, contar: bool,
 paradas: [{nombre, dibujo, lon, lat, km, sello: bool}],        # empieza en la salida; km acumulados dentro de la pieza
 costa: [[lon, lat]], sigue: {nombre, faltan}|null, faltan_meta,
 reparto: [{color, km, nombre|null}],                            # el orden de la barra; color 0 = «Otros», al final
 corredores: [...], resto: n, escena_salida, escena_llegada|null, postal: "pais/ruta/clave"|null}
```
El payload de `trip` agrega `resumen: true` cuando hay algo que contar (viaje activo).

---

# Tanda A: lo ya visto, por cuenta

### Fase 0. Poner el repo al día (hecha)
La copia local va 223 commits atrás de `origin/main` y tiene cambios de Pedro sin guardar: `docs/README.md` (1 renglón), `docs/PLAN_REDISENO.md`
y `docs/muestras/landing/`. **No los pierdas ni los metas en tus commits.**
1. `git status --short`, luego `git pull --rebase --autostash` y otra vez `git status --short`: deben seguir los tres. Si hay conflicto, para y pregunta.
2. Commit con este plan, `docs/muestras/postales/`, `docs/muestras/resumen/` y su renglón en `docs/README.md` (con `git add -p`: solo tu renglón).
3. ¿Ya se borró el código de las zonas viejas (autorizado para ~2026-12-29)? Si ya, sáltate lo que este plan dice de rutas clásicas. Si no, no lo borres aquí.

### Fase 1. Servidor de lo visto (hecha)
- `web/modelos.py`: `Visto` y las dos columnas de `Sello`. Migración 0095, con ida y vuelta probada.
- `web/vistos.py` (nuevo): `de(db, uid)`, `anotar(db, uid, cambios, hoy)`, `limpiar(...)` y la ruta; regístralo en `crear_app()` antes de `sitio`.
- `web/calculo.py`: `ui.vistos` junto a `ui.logros`, solo si `viaje and not pref`. `dashboard/validar.py`: su forma.
- `web/cuenta.py`, `web/fusion.py`: § 4.
- **Pruebas** (`tests/test_vistos.py`, con `web_ctx`): guardar y releer; `primera` no cambia; sin sesión y sin CSRF; clave mala y 51 cambios → 422;
  dos a la vez; tope; el coach no lo recibe; exportar, borrar y fusionar.

### Fase 2. El sitio usa la cuenta para las celebraciones (hecha)
- `site/vistos.js` (nuevo, objeto `VISTOS`, se carga con `celebra_hoy.js`): `leer(k)`, `marcar(k, {cerrada, valor})`, `listo()`.
  - Une lo del servidor con una copia local (`vistos-<llave>`). Lo visto en cualquiera de los dos cuenta como visto.
  - Junta los cambios 1 s y los manda con `fetch(..., keepalive)`. Si falla, quedan en `vistos-cola-<llave>` y salen en la siguiente carga. Nunca muestra error.
  - Con una copia vieja de datos en pantalla (`esCopia`) no estrena nada: espera la respuesta fresca.
- **Paso único por teléfono**: si no existe `vistos-subido-<llave>`, sube lo que ese teléfono ya recordaba (`celebrado-<llave>`, `viaje-orden-llegadas-*`,
  mapa, encontradas, `monito-menu-visto`) y al final marca `i:subido`. Cuenta sin `i:subido` y teléfono sin memoria = primera vez: solo anota lo que hay, como hoy.
- `site/celebra_hoy.js`: `leer`, `guardar`, `actualizar`, `anotar`, `anotarViajes`, `anotarPrimera`, `caducar` pasan por `VISTOS`. Las reglas de días (`DIAS`, `DIAS_VIAJES`) no cambian.
  `juegaHoy`: la entrada animada sale solo la primera vez de la cuenta (sin `primera`); después la tarjeta entra ya quieta.
- **Pruebas** (`tests/test_vistos_pantalla.py`, node; ajusta `test_sitio_celebra_hoy.py`): cerrar en el teléfono A y abrir en el B sin tarjeta; sin red y luego con red; un teléfono viejo sube su memoria una sola vez; copia vieja no estrena; `localStorage` bloqueado no truena.

### Fase 3. Nada se abre solo y el resto de las memorias (hecha)
- Se quitan las aperturas automáticas: `llegadaSola` en `viaje_orden.js` (~372 y su llamada ~687) y, si siguen vivas, `escenaSola`, `salidaSola`, `solaPersonal` y `solaGrupo` de `viaje_pasaporte.js`. Los botones para verlas se quedan.
- Pasan a `VISTOS`: `mapa_grande.js` (`readSeen` ~1234 y `note` ~1331, familia `m:`), `viaje_hoy.js` (~63, `h:`), `mapa_vida.js` (~150–175, `v:`) y `monito-menu-visto` (`viaje_mapa.js` ~907, `vista_grupo.js` ~154, `i:`).
- El monito que avanza solo en el mapa con km nuevos **se queda** (no abre nada ni tapa): solo corre una vez por cuenta.
- Quien entra a un grupo (`m:g<id>` sin valor) ve el mapa donde va, sin animación ni festejos anteriores a su entrada.
- **Pruebas**: al pintar viaje, grupo, pasaporte y Hoy con llegadas nuevas, `ESCENAS.abrir` se llama 0 veces; el mapa no repite en otro teléfono; quien entra a un grupo no ve nada viejo.

**Publicar tanda A.** Pedro prueba: cierra una tarjeta en el celular, abre en la compu y no debe volver a salir.

---

# Tanda B: postales

### Fase 4. Contenido y fotos: la estructura (hecha)
- `viaje/postales/yucatan_orden.yaml` y `viaje/postales/__init__.py` (`cargar(pais)`, `de(pais, lugar)`, `tiene(pais, ruta_id)`, `validar(raw)`), con el estilo de `viaje/orden/__init__.py`. La llave es el **id del lugar** (`izamal`), no el de la etapa.
```yaml
izamal:
  nota: {es: "Aquí casi todo está pintado de amarillo.", en: "..."}      # ≤60 letras
  fotos:                                                                  # exactamente 3
    - archivo: izamal-1.jpg
      titulo: {es: ..., en: ...}      # ≤45
      texto: {es: ..., en: ...}       # ≤170
      alt: {es: ..., en: ...}
      autor: "ros k @ getfunky_paris"
      licencia: "CC BY 2.0"
      liga: "https://commons.wikimedia.org/wiki/File:..."
      recortada: true
  historia: {es: [p1, p2, p3], en: [...]}                                 # 2 o 3 párrafos, ≤420 cada uno
  fuentes: ["https://..."]                                                # no sale en pantalla
```
- Entran los tres que ya están: Izamal y Chichén (textos en `postales/flujo.html`), Bacalar (`resumen/plantilla.html`, `HISTORY` y sus fotos), con su traducción.
- Fotos en `site/postales/`, ruta `GET /postales/{archivo}` en `web/sitio.py` **antes** de `/{archivo}`: solo nombres que estén en un yaml, `immutable` un año. Agrega `/postales/` a `_PREFIJOS_ESTATICOS`. Cambiar una foto = nombre nuevo. No van en `ESTATICOS` del `sw.js`.
- Cada foto: JPG, lado largo ≤1200 px, ≤160 KB, sin EXIF ni GPS.
- **Pruebas** (`tests/test_postales_contenido.py`): 3 fotos por lugar que existen y pesan lo debido; licencia en la lista permitida; es/en completos; largos; `fuentes` no vacío; lugar inventado o `../` → 404.

### Fase 5. Contenido: los 81 lugares (hecha)
Para Yucatán faltan, con sello: Progreso, Holbox, Cancún, Playa del Carmen, Campeche y Mérida. Ideas de foto (confirma con fuente todo dato):

| Lugar | Fotos sugeridas |
|---|---|
| Progreso | el muelle largo · el malecón · flamencos en la ría |
| Holbox | la playa y sus bancos de arena · calles de arena · tiburón ballena o aves |
| Cancún | la playa · ruinas de El Rey · laguna Nichupté |
| Playa del Carmen | Portal Maya · Quinta Avenida · un cenote cercano o Xaman-Há |
| Campeche | murallas y baluartes · calle de colores · Fuerte de San Miguel |
| Mérida | catedral y Plaza Grande · Paseo de Montejo · Casa de Montejo |

Procedimiento por foto: 1) búscala en la API de Wikimedia Commons; 2) lee la licencia en **la página del archivo**; solo CC0, dominio público, CC BY o
CC BY-SA (nunca NC ni ND); 3) sin personas reconocibles en primer plano, marcas de agua ni fechas; 4) descarga, recorta, comprime y anota autor, licencia y liga; 5) mírala.
Textos: español llano, frases cortas, sin exagerar; cada dato respaldado por al menos una liga en `fuentes`; nada sobre precios u horarios.

Pedro no aprueba antes: revisa después. Opus mira todas las fotos y lee todos los textos antes del commit. Si no hay foto buena con licencia, el lugar se queda sin postal y se reporta.

Pueblo en el yaml: mismo formato con `tipo: pueblo`, **una** foto (texto ≤220) y sin `historia`. Un archivo por viaje: `baja_california`, `camino_santiago`, `holanda_orden`, `yucatan_orden`.
Reparto: un agente por viaje, en paralelo, sin commits. Fotos: `site/postales/<lugar>-<n>.jpg` con el id del lugar en minúsculas y guion bajo.

### Fase 6. Servidor de la postal (hecha)
- `web/postales.py` (nuevo): la ruta de § 5, `de_hoy(db, usuario, hoy, idioma)` para `ui.postales` y `con_postal(pais, ruta)`.
- `viaje_lugares.sumar_sello`: parámetro `postal=False`. Solo lo pasan las llegadas reales: `viaje_etapas.py` ~180 y `viaje_etapas_grupo.py` ~135. Al **crear** el sello, si el lugar tiene postal, pone `postal_desde=fecha`. Nunca `viaje_relleno` ni `viaje_mover`.
- `web/viaje.py:_sello` agrega `postal`; `viaje_llegada.de` agrega `postal`; `validar.py` acepta las dos formas.
- Mensaje (`viaje.postal_*`): solo «¡Ya llegué a {lugar}! {nota} Corrí {km} km para llegar.»; grupo «¡Ya llegamos a {lugar}! Juntamos {km} km para llegar.»; variante caminando y en inglés; sin km si el sello no los tiene.
- **Pruebas** (`tests/test_postales.py`): el sello de otra persona → 404; bloqueado y en pausa no salen; ya no está en el grupo; sello de relleno (con postal, sin tarjeta, `resumen` falso); ropa del día del sello; caminata; día 7 sí y día 8 no; con ✕ no; 0 km en el grupo no; repetir no la regresa.

### Fase 7. La pantalla de la postal (hecha)
- `site/postal.js` (`POSTAL.abrir(id, {volver, alCerrar, desde})`) y `site/postal.css`, cargados solo al abrir. Sale de `flujo.html` (`openPostcard`, `drawScene`).
- Diálogo a pantalla completa con el patrón de `disenoAbrirCompleto` (`vista_grupos_nuevo.js` ~420): lo demás `inert`; atrás de Android, Escape y ✕ cierran; el foco y el scroll regresan.
- El dibujo usa el fondo de la escena sin letrero ni confeti: expón `ESCENAS.fondo(id, tipo)` (= `fondoDe`) en `escenas.js`. Animación de ~4 s y se queda quieta; tocar el dibujo la repite.
- Letra a mano: la muestra pide Caveat a Google y la CSP lo bloquea. Guarda `site/fuentes/Caveat-latin.woff2` (licencia OFL), agrégala a `FUENTES` y a `@font-face` en `postal.css`.
- Altura fija: todas las hojas miden lo mismo; la historia se desplaza adentro. Se pasa con el dedo, con ‹ › y con el teclado. Fotos con `loading="lazy"` y tamaño reservado; si una falla, queda su texto.
- Pie de foto: «Foto: {autor} · {licencia}» con liga, y «recortada» cuando aplique.
- **Pasaporte** (`viaje_pasaporte.js`, `hueco` ~560): un sello con `postal` abre la postal en vez del panel. Lo que decía el panel (veces, versión, credencial y Compostela del Camino) pasa al final de la hoja del dibujo, como «Más de este sello». Sin `postal`: el panel de siempre.
- «Ver el viaje» queda preparado y oculto hasta la fase 13.
- **Pruebas** (`tests/test_postal_pantalla.py`; agrégala a `test_pantallas_node.py`): abre desde el pasaporte y regresa al mismo sello; cinco hojas; 404 y sin red con mensaje; movimiento reducido queda quieta; `esc` de todos los textos.

### Fase 8. Una semana en Hoy (hecha)
- Lugar propio arriba de `#vista-hoy`, **fuera de la cola de `CELEBRA_HOY`**: la cola enseña una tarjeta a la vez, y una postal de siete días taparía los festejos de entrenamientos.
- Tarjeta baja y de altura fija: miniatura del dibujo, «Ganaste la postal de Izamal» (o «Ganaste 2 postales»), de qué viaje es, «Está aquí hasta el 3 de enero», y ✕. Abierta o sin abrir mide lo mismo; solo cambia el punto de «nueva». Con varias, un renglón por postal.
- Abrirla marca `p:<id>` con `valor=abierta`; ✕ marca `cerrada`. En una meta, liga «Elegir qué sigue» (`sigue`).
- `contenidoViajes` (`celebra_hoy.js` ~96): una llegada con `postal` ya no hace su renglón de sello; sus premios y ropa sí se festejan. `mientras.py` no cambia.
- **Pruebas** (`tests/test_postal_hoy.py`): postal y récord el mismo día salen los dos; una y varias; abrir no la quita; ✕ la quita en otro teléfono; sin postal, Hoy queda igual que antes.

### Fase 9. El aviso al celular (hecha)
- `web/avisos.py`: `postales(db, settings, uids, hoy, mandar)`, llamada en `avisar_actividad` **después** de `revisar_viajes_y_premios`, para la persona y los miembros sin pausa de sus grupos.
  - Toma los sellos con `postal_desde` ≥ hoy − 2 y `postal_avisada` nulo, y los aparta con un solo `UPDATE … RETURNING`: dos procesos no avisan dos veces.
  - Un aviso por persona: «¡Llegaste a Izamal! Ganaste su postal.» / «¡Llegaron a Izamal! Ganaron su postal.» / «Ganaste 2 postales: Progreso e Izamal.» Abre `/#postal/<pais>/<ruta>/<clave>`, o el pasaporte si son varias.
- `ciudades` (~520) hoy corre **antes** de guardar llegadas. Se parte en dos: preparar (antes, igual que hoy, con la línea del chat) y mandar (después), quitando de los push solo a quien recibe la postal de ese lugar. Quien no la gana (0 km propios) sigue recibiendo «¡Pasaron por X!».
- Tipo nuevo `postal` en `push.TIPOS`, con su interruptor (`notif.tipo_postal`, «Tus postales»), tal como están los otros.
- **Pruebas** (`tests/test_postales_aviso.py`): dos lugares en una corrida → 1 aviso; abrir la app antes que el aviso no lo pierde ni lo repite; en pausa o apagado no; sellos viejos nunca; el grupo no recibe dos avisos por la misma llegada.

**Publicar tanda B.** Pedro prueba: tocar un sello de Yucatán y pasar las cinco hojas en su teléfono.

---

# Tanda C: resumen animado

### Fase 10. Servidor del resumen (hecha)
- `web/viaje_resumen.py` (nuevo): función pura `armar(item, pieza, hasta, reparto, gente, ...)` y las dos rutas de § 5.
- Reutiliza: `viaje_etapas.estado` y `viaje_etapas_grupo.estado` con `zonas=(pais,)` y `avisos=False`; `item["hoy"]` para `km`, `total` y lugares;
  `poner_km_antes` (con `avisos=False` no se llama sola: llámala aparte); `_aporte_orden` y `de_la_meta` para nombres, colores y km.
- El `reparto` es el de la barra del mapa: mismo orden, mismos colores, `Otros` al final, y suma igual que `km` (±0.1).
- Estado: con `etapa` → `llegada` a ese lugar, sumando solo hasta esa etapa; sin `etapa`: `llego_meta` y 0 km en la pieza nueva → `llegada` de la anterior; menos de 0.05 km → `salida`; lo demás → `camino`.
- Escenas: `escena_llegada` es la de la etapa. `escena_salida` es `salida-<lugar>`; no existe para Tijuana, Cataviña, Santa Rosalía ni Ciudad Constitución: en las tres últimas usa `llegada-<lugar>` y en Tijuana la genérica `salida`.
- **Pruebas** (`tests/test_viaje_resumen.py`): los tres estados; meta recién alcanzada; etapa repetida; vuelta nueva con el viaje completo; caminando; grupo de 10 (10 colores, 3 caritas y resto 7); bloqueado va en «Otros»; no es miembro → 404; consultas acotadas; pedirlo no gasta avisos.

### Fase 11. El mapa que corre (hecha)
- `site/resumen_guion.js` (puro, sin DOM, se prueba en node): `RESUMEN_GUION.de(datos)` devuelve cámara, km contra tiempo, letreros, saltos y duración. Los tiempos salen de `CASES` de la muestra:

| Versión | Dura | Saltos al tocar |
|---|---|---|
| empezando | 10.6 s | 6 · 8 |
| a la mitad | 11.4 s | 2.8 · 6.7 · 9.8 |
| llegando | 16 s | 2.8 · 8.4 · 13.5 |

- `site/resumen_viaje.js` (`RESUMEN.abrir(datos, {volver})`) y `site/resumen.css`, cargados al tocar el botón. Mismo diálogo a pantalla completa que la postal.
- Porta de la muestra: `build` (cámara con zoom logarítmico), `steady`, `kmAt`, `legend`. Costa y curvas con `VIAJE_ORDEN.proyeccion` y `hastaKm`; corredores con `CORREDOR.peloton`.
- Reglas: ritmo parejo sin paradas; los sellos caen al pasar; «Ya pasamos por X» o, con `contar`, «Ya pasé 5 lugares»; en grupo habla de nosotros («Llevamos») y solo de mí («Llevo»); unidades con `U`.
- Reloj con `performance.now()`; al esconder la app se pausa. Tocar adelanta, y hay Pausar y Repetir. Movimiento reducido: solo la imagen final, con toda su información.
- En esta fase, sin ciudades: abre y cierra con la ruta.
- **Pruebas** (`tests/test_resumen_guion.py`): los km nunca bajan; el corredor nunca sale del cuadro; ningún brinco mayor a 24 px por cuadro a 360 px; letreros que no se enciman; piezas de 1, 2, 3 y 5 sellos; 0.1 km; 0.1 km antes de la meta; sin `antes`.

### Fase 12. Ciudades, listón, confeti y postal (hecha)
- Ciudad dentro del mismo mapa, como fondo con máscara de orilla suave (`CITY_SCALE` 1.17, `CITY_Y` 214), con los **mismos** corredores todo el tiempo. Solo salida y llegada.
- `finishLine`: palo lejano detrás de los corredores y palo cercano delante; el listón se rompe cuando pasa el primero y las mitades cuelgan. `confetti` empieza al romperse, desde los dos lados.
- Al final la imagen se cierra en la postal, cae el sello y al tocarla abre `POSTAL.abrir`. Sin postal: termina en el festejo con el sello.
- **Teléfonos lentos**: si los primeros 20 cuadros de un acercamiento promedian más de 40 ms, el siguiente cambio de ciudad es un fundido simple. No se guarda nada.
- **Pruebas** (`tests/test_resumen_pantalla.py`): orden de capas del listón; confeti después de romperse; una sola pareja de corredores en el DOM; con y sin postal; cierra a la mitad y no queda ningún `requestAnimationFrame`.

### Fase 13. Los botones (hecha)
- `mapa_grande.js` (`create` ~1553): fuera ↻ (`repeat`, `canRepeat`, `repeatStretches`, `lastRuns`, `sitio.viaje.repetir`). Se conserva `REPEAT_SPOTS` para acomodar el nuevo.
- `ops.resumen` = `"pastilla"` en el mapa completo (`disenoMapaOrden` → `opsGrande`, y el mapa de la página del viaje en `viaje_orden.js` ~668) o `"redondo"` en el chico (`opsCerca`). Solo si `trip.resumen`. El redondo lleva `aria-label` «Ver resumen» y mide lo mismo que el de centrar.
- Quien toca «Empezar viaje» (`mandar` en `viaje_orden.js`, con respuesta buena y viaje que no estaba activo) ve la versión *empezando*, con ✕ «Saltar». Cambiar de etapa no lo abre. A los demás del grupo tampoco.
- «Ver el viaje» en la postal, si `resumen`: abre el resumen de esa etapa y al cerrar regresa a la postal.
- **Pruebas** (ajusta `test_mapa_grande.py` y `test_diseno_grupos_pantalla.py`): cada mapa trae el botón que le toca y ninguno en Hoy; el botón no tapa al corredor; empezar lo abre una vez; error al empezar no lo abre.

### Fase 14. Cierre (hecha)
- Nota: el ↻ de los mapas clásicos viejos (`componentes_nav.js`, `sitio.viaje.repetir`) **se queda**; la fase 13 lo quitó solo del mapa de los viajes en orden.
- Borra lo que quedó sin uso (llaves viejas de `localStorage`, textos sin llamar). `viaje-orden-llegadas-*` y `celebrado-*` se dejan de leer 30 días después de publicar la tanda A.
- `docs/MAPA_MODULOS.md`, `docs/DETALLE_MODULOS.md` y en `docs/RECETAS.md` la receta «Agregar una postal» (yaml, 3 fotos, licencia, aprobación, prueba).

**Publicar tanda C.** Pedro prueba en su teléfono y en uno viejo: los tres resúmenes y el listón.

---

## 6. Revisión de Opus antes de publicar cada tanda
- Suite completa con `pipefail`, `ruff check .`, un solo head de alembic, `dashboard/validar.py`, `VERSION` arriba.
- `git diff origin/main --stat`: `stable` no se toca (este plan no cambia `motor.yml`, `subir.py`, `garmin_connect.py` ni `paquete.py`).
- Peso: `data.json` crece ≤2 KB en una cuenta normal; Hoy no baja ningún archivo grande nuevo (postal y resumen se cargan al tocarlos).
- Después: `/salud`, `sw.js` con la versión nueva, una foto de `/postales/` y el registro de errores de Cloud Run.

## 7. Riesgos
| Riesgo | Qué se hace |
|---|---|
| El zoom de ciudad va lento en un teléfono viejo | Fundido automático (fase 12) y prueba de Pedro antes de dar por cerrada la tanda C |
| Festejos que reaparecen al estrenar la tanda A | El teléfono sube su memoria una vez y lo visto en cualquier lado cuenta |
| Foto con licencia mal leída | Lista cerrada de licencias, liga guardada, prueba automática y aprobación de Pedro |
| Dos avisos por la misma llegada | El push de `ciudades` se calla si hay postal; apartado atómico |
| Chocar con otra sesión que publique a la vez | `git pull --rebase`, revisar el número de migración y la suite antes de cada push |
