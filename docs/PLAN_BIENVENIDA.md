# Plan: bienvenida (carrusel de primer inicio)

Acordado con Pedro el 2026-12-28. Quien crea su cuenta no sabe de qué se trata la app: hoy cae en Hoy con la lista
«Primeros pasos», que son tareas, no una explicación. Lo principal que hay que contar es **el viaje con amigos**.

## Qué ve la persona

Una sola vez, justo después de crear la cuenta (y de `/perfil`: nombre y aviso de privacidad), una página `/empezar` con
un carrusel de pantalla completa: se pasa deslizando o con «Siguiente», puntitos abajo, «Saltar» arriba.

1. **Tus pasos te llevan de viaje**: cada kilómetro que caminas o corres te mueve por una ruta real; conoces sus
   lugares y juntas postales. Dibujo: una postal o el mapa de una ruta.
2. **Mejor con tus amigos**: hagan un grupo y viajen juntos; todos suman kilómetros, se echan porras y ganan premios.
   Dibujo: el mapa con varios monitos.
3. **Tu reloj lo anota solo**: conecta tu reloj o tu teléfono y tus caminatas y corridas llegan solas. Dentro de la
   app nativa (hay puente `window.AhiApp.conectarReloj`) lleva el botón «Conectar mi reloj»; en el navegador, solo el texto.
4. **Cierre**, según cómo llegó:
   - Con la liga de un amigo (cookie `oauth_volver` con una invitación vigente y con lugar, `invita_contexto.de_cookie`):
     «{quien} te invita a {grupo}» y el botón «Unirme». No se le pregunta nada.
   - Sola: «¿Qué quieres hacer primero?» con tres opciones:
     - **Viajar con mis amigos** → `/grupos/nuevo`
     - **Viajar por mi cuenta** → `/#viaje/mio`
     - **Solo echar un ojo** → `/`

«Saltar» equivale a «Solo echar un ojo» (y a quien venía invitado lo une igual: a eso vino).

## Reglas

- Solo cuentas nuevas: columna `usuarios.bienvenida_pendiente` (bool, default falso), que se enciende al crear la cuenta
  en el registro real (`registro_nuevo`); nunca en cuentas de prueba, demo ni CLI. Las cuentas que ya existen no la ven.
- `GET /` (`sitio.inicio`): con la columna encendida y el perfil completo, manda a `/empezar` antes de devolver la
  invitación guardada. `POST /empezar` (CSRF) apaga la columna y redirige: invitado → `/` (que ya hace
  `/grupos/unirse/<token>?auto=1`); los demás, según `quiero=amigos|solo|ver`.
- `GET /empezar?otra=1`: verla otra vez (liga «Ver la bienvenida otra vez» en Ajustes); termina en «Listo» → `/`, sin
  pregunta y sin tocar la columna.
- Textos en `i18n/es.yaml` y `en.yaml` (`empezar.*`). Altura fija: todas las pantallas miden lo mismo.
- Los dibujos son los componentes reales del sitio con datos de muestra, como en la portada (`estaticos/landing.js`,
  `landing_demo_<idioma>.json`); nada de capturas. Con `prefers-reduced-motion`, cuadro fijo.
- La lista «Primeros pasos» de Hoy se queda como está.

## Fases (un commit por fase)

- **B1 Lógica y página**: migración, `web/empezar.py` (rutas y lógica), redirección en `inicio`, encendido en el
  registro, plantilla con las cuatro pantallas y sus textos, carrusel que funciona (JS chico en `web/estaticos/`),
  pruebas (`web_ctx`).
- **B2 Dibujos y remate**: los tres dibujos con componentes reales, botón del reloj con el puente, liga en Ajustes,
  `tests/test_pantallas_node.py`, `docs/MAPA_MODULOS.md` y `docs/DETALLE_MODULOS.md`.
- **B3 Pestañas vacías**: revisar con una cuenta nueva qué dicen Plan, Viaje, Amigos y Progreso sin datos
  (`ui.vacios` ya existe) y completar la que no explique para qué sirve.
  Revisado el 2026-12-28: Plan, Viajes, Amigos y Progreso ya explican para qué sirven y traen su botón; no se cambió nada.
