# Plan: conectar con qué corres (Strava, Adidas y relojes), que se entienda y que se pueda diagnosticar

Aprobado por Pedro el 2026-12-30 («planéalo bien y hazlo»). Es la F1 y la F4 de `PLAN_CORRER_CON_CELULAR.md`, a detalle. Estilo: mezcla de A y B de
`docs/muestras/conectar/estados.html` (la corrida viaja por la línea y al lado van sus datos reales). Solo Strava, Adidas Running y los relojes que ya estaban.

## 1. Regla de honestidad
El dibujo tiene tres nodos (tu app o reloj -> Health Connect / Apple Health -> Ahí la Llevas) y dos tramos. Cada tramo tiene UNA apariencia:

| Apariencia | Se ve | Significa |
|---|---|---|
| `off` | punteada gris | falta hacerlo |
| `assumed` | puntitos y reloj | dijiste que sí, o es automático; no lo hemos visto |
| `ok` | verde continua | comprobado |
| `live` | verde continua, la corrida viaja, datos al lado | comprobado con una corrida tuya |
| `broken` | cortada, con «!» | aquí está el problema |

Verde solo con prueba: una corrida DE ESA app. Que llegue algo de Garmin no prueba Strava (hoy sí lo da por bueno: se corrige).

## 2. Todos los casos
Fuente única: `apps/shared/connection_cases.json` (55 situaciones, 26 casos; la escribe `scripts/connection_cases.py`). Una función pura por app
(`ConnectionPath.of(facts)`) da caso, dos apariencias y acción; las dos se prueban contra la misma tabla. Orden de decisión:

1. Nada elegido -> `choose`. No sirve con este teléfono -> `incompatible`. Sin Health Connect -> `health_unsupported` / `health_missing`.
2. Sin permiso, o desconectado: `app_missing` (Android sabe si está instalada) -> `step1` -> `step2`. Apple Watch con iPhone: el paso 1 es automático y se salta.
3. Con permiso pero sin llave del servidor -> `connect_failed`. Permiso negado o quitado después -> `permission_denied`. Falta Distancia -> `permission_distance`.
4. El servidor ya no acepta este teléfono (llave o sesión) -> `account`. Leyendo -> `checking`.
5. Corrida de esa app: sin distancia -> `run_without_distance`; nueva y sin llegar -> `on_the_way` (hasta 30 min) o `stuck_offline|server|unknown`;
   llegó -> `arrived`, `arrived_not_counted` (llegó, pero no cuenta y por qué) o `background_off`; solo de antes de conectar -> `ready`.
6. Ninguna: `app_missing`, `distance_only` (guarda distancia pero no la corrida), `other_app` («vemos corridas de X, ¿corres con esa?»),
   `ran_not_seen` (la persona tocó «Ya corrí y no aparece»), `waiting`; en iPhone `waiting_unconfirmed`.

## 3. Android y iPhone no son iguales
- **Permiso:** Android dice cuáles hay. Apple NUNCA dice si negaron leer: vacío puede ser «no hay» o «no me dejaste». Por eso en iPhone el segundo tramo no se pone
  verde hasta ver cualquier entreno, y el texto pide revisar Salud > perfil > Apps > Ahí la Llevas.
- **Apple Watch:** guarda solo en Apple Health; solo falta el paso 2. En Android no se puede: se ofrece correr con nuestra app. Samsung en iPhone, igual.
- **Instalada:** Android con `<queries>` (`com.strava`, `com.runtastic.android`); iPhone con `LSApplicationQueriesSchemes` solo si el esquema está confirmado; si no, `null` = no se afirma.
- **Segundo plano:** solo Android tiene ese permiso. Android 13 o anterior necesita la app Health Connect.

## 4. Pantallas (las dos apps)
1. **«¿Con qué corres?»**: Adidas Running, Strava; Apple Watch, Garmin, Samsung (siempre los tres, ese orden; «Solo con iPhone» / «Solo con Android»); «Otros relojes» plegado;
   «Solo corro con Ahí la Llevas» (cierra, como «No tengo»). La primera vez reemplaza a «¿Tienes un reloj inteligente?».
2. **El dibujo**, siempre arriba con el nombre elegido, título del caso, una línea que explica y UN botón principal (la acción del caso). Abajo, los pasos del tramo que falta.
3. **«Ya corrí y no aparece»**: visible en `waiting`, `waiting_unconfirmed`, `ready`, `arrived` y `background_off` (ahí dice «Corrí otra vez y no aparece»): que algo haya llegado antes no prueba que siga llegando. Vuelve a leer y sincronizar, marca `ran`, muestra la lista de revisión de esa app y manda el informe.
   Al tocarlo se guarda cuál era la corrida más nueva conocida; `ran` se borra al ver una más nueva que esa, o a las 24 h.
4. La lista de permisos, «Probar mi conexión», la ayuda y «Desconectar» siguen abajo, plegadas en «Más opciones». Permiso parcial sigue sirviendo.
- Altura fija del dibujo y de la ranura de datos en todos los casos; nada salta al cambiar. «Reducir movimiento» = sin animación. TalkBack/VoiceOver leen una frase por tramo.
- Se vuelve a evaluar al abrir, al regresar de otra app, cada 5 s (solo lo guardado) y al tocar el botón. es/en en los recursos nativos.

## 5. Pasos de cada app
- **Strava, Android** (ayuda oficial, leída el 2026-12-30): Tú > ajustes > «Gestionar aplicaciones y dispositivos» > «Health Connect» > permitir todo. Manda tiempo, distancia y calorías
  de actividades con GPS grabadas en Strava. Si falla: revisar en Health Connect que Strava tenga todo permitido y reabrir Strava.
- **Strava, iPhone** (oficial, en inglés): You > ajustes > «Manage Apps and Devices» > «Health» > + > Connect > «Workouts & Routes»; y «Send to Health» prendido. Los nombres en español no se leyeron.
- **Adidas, Android** (guía de terceros de 2024): perfil > ajustes > ajustes de la app > cuentas de socios > Google Health Connect > continuar > compartir.
- **Adidas, iPhone** (misma guía y resumen de su ayuda oficial, que ya no abre): igual, con Apple Health. Lo de Android se confirma con la primera corrida real; por eso existe `distance_only`.
- Los nombres de menú cambian: el texto dice «busca Health Connect en sus ajustes» como respaldo.
- Si alguien usa Garmin y Strava juntos: se elige el reloj, porque Strava no reenvía lo de Garmin.

## 6. Informe al servidor (que se pueda depurar sin preguntar)
`POST /api/app/conexion/estado` con sesión; la llave es opcional (las fallas más comunes pasan ANTES de tenerla). Cuerpo <= 8 KB:
`{plataforma, elegida, caso, primero, segundo, motivo: "cambio"|"corri"|"prueba"|"abrir", datos: {...}, linea: [[segundos_atras, caso]]}`.
`datos` (lista blanca, todo opcional): versión de app y sistema, marca y modelo, `health`, `instalada`, `permisos` (nombres cortos), `segundo_plano`, `conectada`, `dijo_listo_hace_min`, `conectada_hace_min`,
`ultimo_ok_hace_min`, `ultimo_error`, `servidor`, `lectura` (`entrenos`, `apps`, `solo_distancia`), `nueva` (`hace_min`, `sin_distancia`, `despues_de_conectar`), `excepcion` (clase, sin mensaje).
- **Nunca:** distancia, hora exacta, ruta, pulso, nombre de la corrida, correo.
- La app lo manda cuando cambia el caso, al tocar «Ya corrí» o «Probar», y una vez al día al abrir si el caso no es bueno. Sin internet se guarda (20 cambios) y sale después. Nunca bloquea la pantalla.
- Respuesta: `{ok, llegada: null | {app, km, duracion_s, hace_min, cuenta, motivo: null|"duplicada"|"ritmo"|"sin_pulso"|"a_mano"}}`: la última corrida o caminata DE LA APP ELEGIDA que el servidor tiene. Es la prueba de `arrived` y sus datos.
- Tabla `connection_reports` (migración 0101): un renglón por cambio de caso; si se repite, sube `veces` y `ultima`. 60 por persona, 180 días. Se exporta y se borra con la cuenta.
- `web.cli conexiones [--cuenta X] [--dias 30] [--caso C]`: resumen por app y plataforma (cuántos eligieron, dieron permiso, les llegó), atorados por caso, y la historia de una persona. Sin nombres ni correos: solo #id.
- En `/admin/panel`, por persona, el último caso en palabras simples. Sin correos por cada falla (lo pidió Pedro: que quede en el backend).
- Texto de privacidad es/en actualizado.

## 7. Regla de los 10 km (F1)
`actividades_manuales.app` (migración 0100, nulo). `dedupe.no_pulse` no esconde si `app` es de Strava o Adidas; escrito a mano sigue con tope; ritmo imposible y duplicados, igual. `RESCAN_ID` + 1 para que lo guardado reciba su `app`.
La lista de prefijos vive en `web/sources/apps.py` y la usan la regla y el informe.

## 8. Orden
C1 web: regla de los 10 km. C2 web: informe, comando, panel, privacidad, contrato. -> deploy.
C3 Android y C4 iPhone a la vez, contra la misma tabla. -> revisión.
Subir a Play o TestFlight: preguntar antes. iPhone espera la respuesta de Apple.
Después: F2 y F3 de `PLAN_CORRER_CON_CELULAR.md`.

## 9. Qué no se puede probar aquí
Que Adidas en Android escriba la corrida completa y los nombres exactos de los menús de hoy. El informe lo dirá con la primera persona real (`distance_only`, `ran_not_seen`).
