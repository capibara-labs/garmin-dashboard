# Plan: amigos, mensajes directos y perfil

Aprobado por Pedro el 2026-12-27 con la muestra `docs/muestras/perfil/index.html` (es la referencia de cómo se ve y qué dice).
Se publica después del chat tipo WhatsApp (`PLAN_CHAT_WHATSAPP.md`), porque los mensajes directos son ese mismo chat.

## Decisiones
- Amigos con solicitud aceptada (no «seguir»). Los del grupo no se vuelven amigos solos.
- Mensajes directos solo entre amigos.
- Un amigo ve lo mismo que alguien de tu grupo, con los mismos dos interruptores (`compartir_actividades`, `compartir_plan`).
- «Perfil» es la cuarta pestaña: Viajes, Chats, (correr), Entreno, Perfil. Chats tiene Mensajes | Actividad | Amigos.
- Viajes y premios siguen siendo de los grupos.
- Nunca salen: peso, sueño, HRV, FC en reposo, nacimiento, correo, GPS ni nombres de Garmin.

## Modelo (migración 0094, una sola para todo)
- `amistades`: `a_id < b_id` (único el par), `pidio_id`, `estado` (`pendiente|aceptada|rechazada|terminada`), `creada`, `respondida`,
  `chat_id` (FK a `grupos`, nulo hasta el primer uso). Un renglón por pareja, siempre el mismo.
- `grupos.directo` (bool, default false): contenedor escondido de una conversación de dos. **Nunca tiene renglones en `miembros_grupo`**,
  así no entra a viajes, premios, límites, listas ni permisos de grupo. Quién participa lo dice `amistades.chat_id`.
- `chat_leido.silenciado` (bool nulo): silencio de un directo (en grupos sigue `miembros_grupo.chat_silenciado`).
- `usuarios.frase` (80, nulo): la frase del perfil, limpia con `clean_text.one_line`.

## Reglas de amistad (todas en el servidor, `web/amigos.py`)
- Solo se pide a quien el buscador dejaría encontrar (`invitaciones_persona.invitable`: viva, con nombre, sin bloqueo, mismo lado del muro
  demo) o a quien comparte grupo. 20 solicitudes por día; 60 amigos como máximo por persona (también al aceptar).
- Si el otro ya te había pedido, pedir = aceptar.
- «Ahora no» es silencioso: quien pidió sigue viendo «Solicitud enviada» y no puede volver a pedir en 30 días. Quien rechazó sí puede pedir.
- Quitar no avisa: `terminada`; se deja de ver el directo. Si vuelven a ser amigos, regresa la conversación.
- Bloquear termina la amistad y cancela solicitudes; desbloquear no la devuelve. Suspendidas, borradas y fusionadas no salen.
- Borrar la cuenta borra sus amistades y trata sus mensajes directos como los de grupo. Fusionar dos cuentas junta amistades sin duplicar
  (gana `aceptada`; si hay dos conversaciones de la misma pareja, los mensajes pasan a una; nunca queda alguien amigo de sí mismo).
- Las dos personas a la vez: nunca dos renglones ni dos contenedores (único + savepoint / bloqueo del renglón).

## Permisos
`permisos.puede_ver_social` y `ve_social` = uno mismo, grupo en común **o amistad aceptada**. Todo lo que hoy repite la regla con
`MiembroGrupo` a mano pasa por ahí: feed, foto de perfil, buscador (fotos y orden), perfil, avisos, bloqueos y reportes. La pausa de un
grupo solo calla en ese grupo: un amigo sí ve. Reaccionar o comentar revisa a esa persona sola, no la lista recortada a 60.

## Contrato servidor ↔ pantalla
- `GET /api/amigos` → `{amigos:[P + {chat, rumbo}], solicitudes:[P], enviadas:[P], sugeridas:[P + {grupo}], max}`; `P={id,usuario,nombre,foto}`.
- `POST /api/amigos/{uid}/pedir | cancelar | aceptar | rechazar | quitar` → `{ok, relacion}`;
  `relacion` ∈ `yo|amigo|pidio|enviada|ninguna` (`pidio` = me lo pidió a mí).
- `GET /api/personas/buscar` agrega `relacion` a cada persona.
- `GET /api/juntos/feed?amigos=1` → solo amigos.
- `GET /api/amigos/chats` → `[{chat, persona:P, ultimo:{yo,texto,foto,creado}|null, sin_leer}]`, el más nuevo primero, incluidos los amigos
  sin mensajes al final. `POST /api/amigos/{uid}/chat` → `{chat}` (crea el contenedor la primera vez).
- El directo usa las rutas de siempre `/api/grupos/{chat}/chat...` (fotos, respuestas, editar, fijar, reacciones, buscar, escribiendo),
  y su GET agrega `directo: {persona: P}`. Sin menciones ni avisos automáticos; nadie es admin (cada quien borra solo lo suyo).
  Cualquier otra ruta de grupo con ese id contesta 404.
- `GET /api/juntos/persona/{uid}` (forma nueva, sin quitar claves viejas): agrega `relacion`, `frase`, `amigos_n`, `km_total`, `sellos`, `sellos_n`,
  `viaje:{zona,zona_id,rumbo,km,de,grupo|null}`, `hechos:{racha,mas_larga_km,mas_larga_tipo,carreras,proxima}`, `viste`. Solo lectura: no entrega sellos, premios ni avisos.
  - `km_total`: los km de toda la vida (`km_vida.total_de`, la misma cuenta del bloque de Tu viaje), corriendo + caminando.
  - `sellos`: los ganados (sin los de zona de oro), el más nuevo primero, máximo 60; `sellos_n` = cuántos hay. Cada uno trae lo que pinta `selloSVG`:
    `{id, nombre, hecho, fecha, dibujo, nivel, tinta, modo, meta?, grupo, numero, dorado, grupo_nombre?}`. Los de grupo salen solo como `grupo:true`
    (sin caras, sin id de grupo); `grupo_nombre` solo si quien mira también está en ese grupo.
  - `viaje`: el viaje que se movió más reciente (el personal o el de un grupo suyo sin pausa), `rumbo` = el lugar al que va, `km`/`de` = avance y largo
    de la ruta como los ve la propia persona. `grupo` (nombre) solo si quien mira también está en él; de un grupo ajeno solo salen ruta y avance.
  - `hechos`: `racha` y `proxima` ({fecha, distancia_km}) siguen «compartir plan»; `mas_larga_km` (corrida; si no hay, caminata, con `mas_larga_tipo`) y
    `carreras` siguen «compartir actividades». Lo apagado va en `null`. La más larga sale de `celebraciones.vigentes` del data.json.
  - `viste`: lo que lleva puesto el monito en la zona del viaje mostrado (`[]` sin viaje o sin actividades).
  - Quien no puede ver recibe `{limitada:true, relacion, id, usuario, nombre, viste:[]}` solo si la persona se deja encontrar por nombre
    (`buscable_por_nombre`), si hay solicitud entre las dos, o si la petición trae su @usuario exacto (`?usuario=` o la ruta de abajo); si no, 404.
    Bloqueo en cualquier sentido, suspendida, borrada, fusionada o del otro lado del muro demo: 404 siempre, con el mismo cuerpo que «no existe».
  - `GET /api/juntos/persona/@{usuario}`: lo mismo, por @ exacto (la usa `#persona/@usuario`); la respuesta trae el `id`. Con límite como el buscador.
  - Con actividades apagadas no salen km, viaje, sellos, la más larga, carreras ni actividades; con plan apagado, ni la meta, ni la racha, ni la próxima carrera.
    A uno mismo le sale todo (también lo apagado), con `interruptores` para poner «Solo tú lo ves» y `comparte` con lo que ven los demás.
- `POST /api/perfil` (`frase` ≤80 por `clean_text.one_line`, `compartir_actividades`, `compartir_plan`; cada campo opcional, ausente = sin cambio) → `{ok, frase, interruptores}`.
  La frase va en «mis datos», se borra con la cuenta y, al fusionar, queda la de la cuenta que se queda (si no tenía, toma la de la otra; deshacer la devuelve).
- `GET /@{usuario}` (nunca dice si existe; con límite como el buscador): con sesión, 303 a `/#persona/@usuario`; sin sesión, 303 a `/entrar` y la
  liga queda en la cookie `oauth_volver` (solo un @ válido, `oauth.LIGA_PERFIL`); al entrar por cualquier camino cae en la liga y de ahí en el perfil;
  en una cuenta nueva espera a Inicio, igual que la invitación de grupo.
- Avisos push: tipo nuevo `amigos` (te mandaron solicitud, te aceptaron), con su interruptor. Los directos usan el tipo `chat`.

## Fases (un commit cada una)
1. Servidor: migración, amistades, permisos, avisos, bloqueo, borrar y fusionar cuentas, mis datos.
2. Servidor: mensajes directos.
3. Servidor: perfil, frase, liga `/@usuario` y textos de privacidad («tus grupos» → «tus grupos y amigos»).
4. Pantalla: pestaña y perfil (propio, de amigo, de alguien del grupo, limitado, editar).
5. Pantalla: Chats en tres partes, directos, solicitudes, buscador y agregar al salir de un grupo.

## Cambios después de publicar
- 2026-12-28: el perfil enseña todos los viajes en curso (`viajes`, el que se movió al último primero), no solo uno; `viaje` sigue siendo el primero.
  Quien pidió o a quien le pidieron amistad conserva su foto si ya comparten grupo.
