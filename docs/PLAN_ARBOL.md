# Plan: varias fuentes a la vez, en un árbol (sobre `PLAN_CONECTAR.md`)

Aprobado por Pedro el 2026-12-30. Muestra: `docs/muestras/conectar/arbol.html` (manda en lo visual y los textos). Cambia la pantalla de conectar de las dos apps:
antes se elegía UNA fuente; ahora hay una lista sin límite y cada una tiene su estado. La lectura, la sincronización y los duplicados no cambian (ya leen todas).

## 0. Salud primero (acordado con Pedro después de la muestra; manda sobre lo demás)
1. **Conectar con la salud del celular** (Health Connect / Apple Health) es SIEMPRE lo primero: `connect_health` (sin fuentes) o `step2` (con fuentes). Dibujo: un nodo punteado «Tus apps y relojes», Salud y Ahí la Llevas;
   título «Conecta la salud de tu celular», línea «Ahí guardan tus corridas tu reloj y tus apps. Con un permiso vemos cuáles usas.», principal «Conectar». La primera vez (`offer`) abre aquí, con «Solo corro con Ahí la Llevas» abajo.
2. **Buscar:** con permiso y llave, `checking` («Buscando tus corridas»): una lectura de hasta **90 días** (Android devuelve lo que permite: 30 días antes del primer permiso y todo lo posterior; NO se pide el permiso de datos pasados. iPhone, 90).
   Es solo para saber qué apps hay: lo que se SUBE no cambia (desde que se conecta). El detalle (distancia, tiempo) se lee solo de la más nueva de cada app.
3. **Poblar el árbol** con lo encontrado + `fuentes` del servidor. Si hay algo: «Encontramos corridas de Garmin y Strava», sin preguntar nada. Si no hay nada: `choose`, «¿Con qué corres?», y luego los pasos de esa app (`step1`).
   En iPhone sin nada visible se dicen las dos posibilidades: no hay corridas o falta el permiso, con botón a Salud.
4. **Viejo es gris, no verde:** caso `old` (la más nueva, en el teléfono o en el servidor, es de hace más de 30 días): rama `assumed`, «Última: hace 3 meses». Tarjeta: «Si la sigues usando, tu próxima corrida debe llegar sola.
   Si no llega, revisa estos pasos», y los pasos de la app. Principal «Listo, ir a la app»; segundo «Ya corrí y no aparece». No es falla ni pendiente (no entra al informe diario).
5. **Quitar del árbol:** una agregada a mano sin corridas, o una `old`. Se guarda cuándo se quitó; si se ve o llega una corrida más nueva que eso, reaparece sola. No desconecta nada, y el texto lo dice.

## 1. Modelo
- `ConnectionPath.of(facts)` sigue dando el camino de UNA fuente. El árbol es la lista de fuentes, cada una con su camino, más cuál está elegida (`source`, la de siempre).
- **Fuentes del árbol** = las agregadas a mano + las que se detectan, sin repetir, en este orden: las que ya llegan (la más reciente primero), luego las agregadas (la más vieja primero).
  Detectadas: (a) corridas o caminatas en la lectura del teléfono, (b) las que el servidor ya recibió alguna vez (`fuentes`), (c) `runOrigins`. Solo paquetes conocidos con exactitud.
- Quien viene de la versión anterior: su `source` guardada entra como agregada. Nada se desconecta ni se borra.
- Paquete desconocido: cuenta para un reloj solo si es el ÚNICO reloj del árbol (`counts` de hoy); con dos relojes no prueba a ninguno.
- Lo que era de la cuenta y ahora es por fuente: `ran_at`, `ran_newest`, `timeline`, `reported`, `llegada`, `claimed`. La clave vieja de `ran_*` vale para la elegida.
- Incompatible con el teléfono (Apple Watch en Android, Samsung en iPhone): su explicación de hoy, sola; nunca entra a un árbol con otras.
- «Quitar del árbol» (en Más opciones): sección 0.

## 2. Cambios a la tabla (`scripts/connection_cases.py`)
En `withoutRuns`, con permiso y conexión:
Sin conexión, SIEMPRE Salud primero (`connect_health` sin fuente, `step2` con fuente), aunque la app no esté instalada o falte su paso.
La más nueva (teléfono o servidor) de hace más de 30 días y sin «ya corrí» -> `old`.
1. `installed == false` -> `app_missing`. 2. `distanceOnly` -> `distance_only`. 3. `ran` -> `ran_not_seen`.
4. **nuevo:** sin `claimed` y no automática -> `step1` con (`off`, segundo tramo `ok`, o `assumed` en iPhone sin confirmar), acción `open_app`.
5. `waiting` / `waiting_unconfirmed`.
`others` solo sirve para saber que en iPhone sí podemos leer (segundo tramo `ok` y `waiting`, no `waiting_unconfirmed`); deja de decidir el caso, y `other_app` ya no sale (el servidor lo sigue aceptando de versiones viejas). Que haya corridas de Garmin NUNCA estorba para agregar Adidas.

## 3. Reglas del árbol (`apps/shared/connection_tree.json`, una función pura por app: `SourceTree`)
Entrada: lista ordenada de `{source, case, first, second, minutes}` y la elegida. Salida:
- `visible`: hasta 3, todas. Más de 3: 2 y «+N» (N = las que no se ven). Las 2: la primera de la lista y la elegida; si la elegida es la primera, la primera que no esté bien; si todas están bien, la segunda.
- `hidden_pending`: alguna escondida no está bien (la rama de «+N» va de puntitos, no verde).
- `trunk` (Salud -> nosotros, uno solo): el de la elegida; pero si ese es `off` o `assumed` y otra lo tiene `ok`/`live`, gana ese. `broken` de la elegida siempre se ve.
- `word` por fuente, en este orden: `ready` -> `connected` («Conectada»); `on_the_way` («En camino»); `checking` -> `looking` («Buscando»); `step2` con una corrida que ya había llegado -> `paused` («En pausa»); `step1`, `step2`, `connect_failed`, `permission_denied`,
  `permission_distance`, `health_*`, `choose` -> `to_connect` («Por conectar»); `first` = `live` u `ok` con el segundo `broken` -> `stuck` («Falta mandarla»); `first` = `live` u `ok` -> `arrives` («Ya llega»);
  `first` = `broken` -> `cut` («Se corta»); lo demás -> `run` («Falta correr»).
El caso `old` da la palabra `old` y no es pendiente ni bien. «Bien» = `first` es `ok` o `live` y el segundo no es `broken` (una corrida atorada no está bien).

## 4. Pantalla
De arriba a abajo: «‹» regresar solo en la pregunta; título y línea de la elegida; fuentes en columnas (tocar una la elige); ramas; Salud; tronco; Ahí la Llevas; tarjeta de la elegida (altura mínima fija:
pasos, o el detalle del tramo cortado, o los datos de la última corrida); botón principal; segundo botón (ranura fija); «+ Agregar otra app o reloj»; Más opciones.
- `step1`: principal **«Ya lo conecté»**; segundo «Abrir Adidas Running» (Android, si se puede).
- Al tocar «Ya lo conecté»: se guarda, se vuelve a leer y se ve «Buscando corridas de X» al menos 1 s; luego lo que toque.
- `waiting*`: «Listo. Solo falta salir a correr». Principal **«Listo, ir a la app»** (cierra); segundo «Ya corrí y no aparece». En iPhone sin confirmar, la línea también dice que revise el permiso.
- `ready`: «¡X ya está conectada!», «Encontramos corridas que ya tenías ahí»; la tarjeta dice que las de antes de conectarse no suman y las siguientes sí. Principal «Listo, ir a la app».
- `arrived`: como hoy. `old`: sección 0.
- La pregunta dice «¿Con qué corres?» si no hay ninguna y «¿Con qué más corres?» si ya hay; las que están dicen «Ya está» y no se pueden volver a agregar.
- Una sola fuente = árbol de una rama, recta. Los km viajan por las ramas que llegan y por el tronco. Altura fija; «reducir movimiento»; una frase por fuente para TalkBack/VoiceOver.
- La primera vez (`offer`) es igual; «Listo, ir a la app» también cierra.

## 4b. Cerrar sesión, desconectar y volver
- Desconectar y cerrar sesión cortan el TRONCO (dejamos de leer Salud), no las apps: Garmin o Adidas siguen guardando ahí. El árbol conserva sus fuentes.
- Al volver a entrar, una fuente que el servidor ya recibió alguna vez (`llegada`) cuenta como `claimed`: nunca se piden otra vez sus pasos. Con la oferta de reconectar (`wasConnected`), también todas las agregadas a mano.
- Sin conexión y con alguna fuente que ya había llegado: `step2`, palabra «En pausa», título «Vuelve a conectar», línea «Dejamos de leer Health Connect (Apple Health). Con un toque vuelven todas.»,
  principal «Volver a conectar». Si los permisos siguen dados es un solo toque; uno para todas.
- El informe se puede mandar sin conexión (solo pide sesión): así `fuentes` llena el árbol antes de reconectar.
- Al reconectar vuelve a `arrived` / `waiting` de inmediato con lo que el servidor recuerda.

## 5. Servidor
- La respuesta de `POST /api/app/conexion/estado` agrega `fuentes`: `[{fuente, app, km, duracion_s, hace_min, cuenta, motivo}]`, la última corrida o caminata de cada fuente conocida que ya llegó alguna vez, sin límite de fecha. `llegada` se queda igual para versiones viejas. Clave ausente = lista vacía.
- El informe es uno por fuente: al cambiar el caso de esa fuente, o el primero de cada visita para la elegida. `datos.arbol`: `["garmin:arrived", "adidas:waiting"]` (códigos, máximo 15).
- El informe diario al abrir: la primera fuente que no esté bien.

## 6. Orden
A1 servidor + tablas compartidas -> A2 Android y A3 iPhone contra las mismas tablas -> revisión de Opus -> prueba interna y cerrada de Play, TestFlight. No App Review.
