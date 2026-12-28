# PLAN_REDISENO: marca, tema y experiencia para quien camina

Acordado con Pedro el 2026-12-23, tras una revisión de UX con capturas de la app (v357). Nada construido todavía.
Muestras privadas (bocetos, no la app real):
- Logos, monitos y temas descartados: https://claude.ai/artifact/U35w5yijn48yeLsbUZeADi
- Colores elegidos en cuatro pantallas (Viajes, una llegada, Entreno, chat): https://claude.ai/artifact/QiJeZoJhA47SnVdxAUomg8

## Por qué

La marca se eligió cuando esto era un tablero de entreno de Garmin. Hoy el producto es el viaje con amigos, y el público son
corredores y también gente mayor que no corre y quiere caminar más. Promesa: «Camina o corre: tus kilómetros te llevan de
viaje con tu gente». El plan y las métricas son una capa extra para quien corre.

No se toca: sin rachas ni regaños, altura fija, todo cerrado por defecto, Lexend, la pestaña Entreno y su vocabulario, los
colores de zonas, silueta y estados.

## Decisiones

- **Logo**: «Monito, busto con carita». Reemplaza las 5 barras. Boceto al final de este archivo.
- **Carita**: los monitos sin foto de perfil ganan ojos y sonrisa dentro de la app; los que tienen foto quedan igual.
- **Tema claro «Arena»**: fondo papel cálido y letra casi negra. **Tema oscuro**: el azul de hoy, sin cambios de fondo.
- **Acento**: sigue siendo el verde de hoy (`accent`), en claro y en oscuro: botones, ligas, avance, lo hecho. Se descartó
  el naranja como acento (choca con la Zona 4, las barras de volumen y los avisos; se lee como alerta).
- **Mango**: solo para festejar o resaltar lo de hoy (una llegada, un sello nuevo, el chip «HOY»). Nunca en botones.
- La app sigue el tema del teléfono; el solecito lo cambia a mano y eso se guarda.
- El pulso no se pide en el primer inicio; se pide al entrar a Entreno o armar un plan (detalle en R4).
- Capturas e íconos nuevos en App Store y Play: después, no en este plan.

### Colores del tema claro (el oscuro no cambia)

| token (`diseno/tokens.json`) | hoy (claro) | nuevo (claro) |
|---|---|---|
| page | #eef3f7 | #f5f0e6 |
| surface | #ffffff | #fffdf9 |
| ink | #1d2a3a | #23262b |
| ink-2 | #44546a | #54504a |
| muted | #5e6e80 | #6b655c (verificar 4.5:1 sobre page y surface) |
| grid | #d8e1ea | #e4dccd |
| ring | rgba(29, 42, 58, 0.07) | rgba(60, 45, 20, 0.10) |
| seleccion / pasar | azulados | el mismo alfa sobre rgb(60, 45, 20) |
| axis, sin-dato | azulados | equivalentes cálidos (misma claridad) |

`accent`, `on-accent`, `accent-bg` y todos los demás no cambian. Mango nuevo, en los dos temas: `festejo` #f7b538 (relleno),
`on-festejo` (#23262b claro, #111a24 oscuro) y `festejo-bg` (#fdf0cf claro, #3a2f14 oscuro). `oro` ya existe y se queda para
lo que hoy lo usa; no mezclar los dos sin revisar.

## Cómo se ejecuta

Flujo de CLAUDE.md: Sonnet ejecuta una fase por commit local (nombre de la fase en el mensaje), Opus revisa, junta el push y
despliega por tanda. Cada fase que toque `site/` sube `VERSION` en `site/sw.js` y sus aserciones. Textos nuevos en
`i18n/es.yaml` y `en.yaml`, regenerando `site/i18n/*.json`. Nada de `site/tokens.css` ni `site/iconos.js` a mano.
Lo visual se enseña a Pedro como muestra en su teléfono antes de publicarse (R1, R2, R5 y R6).

## Fases

### R1 · Tema
- `diseno/tokens.json`: los valores claros de la tabla y los tres tokens `festejo*`; regenerar con `scripts/tokens.py`.
- `site/tema.js` (y su copia servida en `/estaticos/tema.js`): sin nada guardado, usar `prefers-color-scheme`; lo guardado
  y `?tema=` siguen mandando. El comentario del archivo dice «oscuro por defecto»: actualizarlo.
- `<meta name="theme-color">` (`site/index.html`, `web/plantillas/base.html`) y `background_color`/`theme_color` del
  manifest están fijos en #111a24: que acompañen al tema.
- Buscar colores azulados escritos a mano en `site/*.css` y `web/` (rgba(29, 42, 58…), #eef3f7, #1d2a3a) y pasarlos a tokens.
- Chip «HOY» y festejos de llegada/sello: de `accent`/`oro` a `festejo` donde aplique; el resto del verde no se toca.
- Pruebas: las que fijan valores de tokens o el tema por defecto (`grep -rn "eef3f7\|tema" tests`), `tests/test_pantallas_node.py`.
- Muestra para Pedro: Viajes, mapa, Entreno y chat reales en claro y oscuro (`?tema=claro|oscuro`).

### R2 · Carita del monito
- `cabeza()` en `site/corredor.js`: sin foto, dos ojos y una sonrisa bajo la banda (proporciones del boceto: ojos a ±0.3 r y
  0.2 r bajo el centro, radio 0.105 r; sonrisa entre ±0.24 r a 0.5 r, curva hasta 0.74 r), color tinta oscura fija.
  La cara no se voltea (ya lo hace `mira`). Con foto, nada cambia.
- Tamaño `mini` y cabezas muy chicas: sin cara si no se lee (decidir con la muestra).
- Revisar: mapa, tarjeta de Hoy, pelotón, «Mi monito», pasaporte, landing, `docs/muestras`.
- Pruebas: `tests/test_pantallas_node.py` y las de corredor que cuenten nodos de la cabeza.

### R3 · Textos de la app de antes
- `sitio.titulo_defecto` («Mi entreno») → «Ahí la Llevas» en minúsculas como la marca, donde hoy se pinta el encabezado.
- `pie.datos` y `sitio.ds.pie_fuente` («Datos de Garmin»): quitarlo o dejarlo solo para quien tiene datos de Garmin.
- `description` de `site/manifest.webmanifest` y `landing.promesa` («Correr, pero divertido») → la promesa nueva.
- Mismas claves en `i18n/en.yaml`. Pruebas que citan esos textos.

### R4 · Primer inicio sin pulso
- `web/perfil.py` (primera vez): ya no manda a `/fc/inicio`; sigue a `/instalar?siguiente=/` como hoy hace `/fc/inicio`.
- La pregunta aparece al entrar a Entreno o armar un plan, una vez, para quien no tiene año de nacimiento ni zonas del
  reloj: tarjeta o paso que se puede cerrar («Ahora no») y no vuelve a salir sola; los campos siguen en «Mis zonas».
- Contenido (`web/plantillas/fc_inicio.html` y sus textos):
  - Solo el año de nacimiento a la vista: «Sirve para estimar tu pulso máximo y calcular tus zonas. Nadie más lo ve.»
  - «¿Sabes tu pulso máximo?» cerrado por defecto; al abrirlo, el campo y «Si no lo sabes, no pasa nada: lo estimamos con tu
    edad y lo ajustamos cuando corras.» Nunca debe sentirse como dato faltante.
  - Pulso en reposo: no se muestra si ya llegó del reloj; si no, igual que el máximo, dentro del mismo desplegable.
- El texto de privacidad visible en `/perfil` se acorta (Garmin, HRV y sueño solo aplican a quien conecta reloj); el aviso
  completo y su versión (`web/privacidad.py`) no cambian sin avisar a Pedro.
- Pruebas: `tests/test_web_perfil.py`, `tests/test_web_entreno.py`, `tests/test_fuentes_fc_perfil.py`,
  `tests/test_sitio_primeros_pasos.py`; prueba nueva: una cuenta nueva llega a Hoy sin pasar por `/fc/inicio`.

### R5 · Pantalla de Viajes
En `site/vista_viajes.js` (`renderSencillo`, `sencilloTarjetaGrupo`, `sencilloChatChico`, `sencilloLigas`) y lo que Python
decide en `web/viajes_orden.py`:
- Arriba, el avance del viaje elegido: «Te faltan N km para <ciudad>», la línea con ciudades y el monito, y la entrada al mapa.
- El chat chico llega cerrado, con su último mensaje en un renglón; se abre al tocarlo (altura fija al elegir, no al abrir).
- «Elegir ruta / Empezar mi viaje», «Crear un grupo», «Unirme con una liga» e «Invitar»: de ligas subrayadas a botones
  (`boton` y `boton sec`), con la acción principal arriba cuando no hay ruta.
- Sin ruta ni grupo: la pantalla empieza por «Empezar mi viaje», no por el saludo.
- Muestra para Pedro antes de construir, con los cuatro estados: con ruta, sin ruta, sin grupo, varios viajes.

### R6 · Logo
- Afinar el boceto contra `site/corredor.js` (misma cabeza, banda y carita de R2) y enseñarlo a Pedro en 512, 60 y 32 px.
- Una sola fuente en `scripts/iconos_pwa.py` (hoy dibuja las barras, `BARRAS`): variantes `web`, `app`, `play`, `ios`.
  Los archivos nativos se generan y se versionan, pero no se manda build ni ficha a las tiendas en este plan.
- Logo junto al nombre (encabezado, landing, plantillas de `web/`), favicon y pantalla de carga. La carga de hoy es «el logo
  se arma» con barras: proponer la nueva animación con muestra antes de construirla.
- `docs/` y `/diseno` (catálogo): actualizar la descripción de la marca.

## Fuera de este plan

- Tamaño de letra: el texto principal se lee bien; solo etiquetas secundarias son chicas.
- Capturas de tienda (hoy la primera es Entreno, y la del mapa tiene rayas negras junto a Mérida, sin verificar si es del
  emulador), íconos y builds para las tiendas.

## Boceto del logo (viewBox 0 0 120 120, esquinas rx 27)

```svg
<svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
<clipPath id="CLIP"><rect width="120" height="120" rx="27"/></clipPath>
<g clip-path="url(#CLIP)">
<rect width="120" height="120" fill="#14202e"/><path d="M38 48 C30 44 24 48 16 44" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round"/><path d="M58 98 L50 136" fill="none" stroke="#f7b538" stroke-width="42" stroke-linecap="round"/><path d="M70 100 L90 110 L101 93" fill="none" stroke="#14202e" stroke-width="17" stroke-linecap="round" stroke-linejoin="round"/><path d="M70 100 L90 110 L101 93" fill="none" stroke="#ffffff" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/><circle cx="66" cy="52" r="33.9" fill="#14202e"/><circle cx="66" cy="52" r="30" fill="#52cfc2"/><clipPath id="HEAD"><circle cx="66" cy="52" r="30"/></clipPath><path d="M34.5 43.0 Q66 26.2 97.5 43.0" fill="none" stroke="#ffffff" stroke-width="7.5" clip-path="url(#HEAD)"/><circle cx="60.6" cy="58.0" r="3.1" fill="#14202e"/><circle cx="78.6" cy="58.0" r="3.1" fill="#14202e"/><path d="M62.4 67.0 Q69.6 74.2 76.8 67.0" fill="none" stroke="#14202e" stroke-width="3.0" stroke-linecap="round"/>
</g>
</svg>
```
