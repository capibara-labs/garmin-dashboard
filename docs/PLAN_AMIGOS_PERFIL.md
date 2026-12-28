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
- `GET /api/juntos/persona/{uid}` (forma nueva, sin quitar claves viejas): agrega `relacion`, `frase`, `amigos_n`, `km_total`, `sellos`,
  `viaje:{zona,rumbo,km,de,grupo|null}`, `hechos:{racha,mas_larga_km,carreras,proxima}`. `grupo` solo si quien mira también está en él.
  Quien no puede ver recibe `{limitada:true, relacion, id, usuario, nombre, viste}` solo si la persona se deja encontrar por nombre, si hay
  solicitud entre las dos, o si la petición trae su @usuario exacto (`?usuario=`); si no, 404.
  Con actividades apagadas no salen km, viaje, sellos ni la más larga; con plan apagado, ni la meta, ni la racha, ni la próxima carrera.
  A uno mismo le sale todo, con `interruptores` para poner «Solo tú lo ves».
- `POST /api/perfil` (frase y los dos interruptores). `GET /@usuario` abre ese perfil; sin sesión, la entrada de siempre, y al entrar, el
  perfil. Nunca dice si el usuario existe.
- Avisos push: tipo nuevo `amigos` (te mandaron solicitud, te aceptaron), con su interruptor. Los directos usan el tipo `chat`.

## Fases (un commit cada una)
1. Servidor: migración, amistades, permisos, avisos, bloqueo, borrar y fusionar cuentas, mis datos.
2. Servidor: mensajes directos.
3. Servidor: perfil, frase, liga `/@usuario` y textos de privacidad («tus grupos» → «tus grupos y amigos»).
4. Pantalla: pestaña y perfil (propio, de amigo, de alguien del grupo, limitado, editar).
5. Pantalla: Chats en tres partes, directos, solicitudes, buscador y agregar al salir de un grupo.
