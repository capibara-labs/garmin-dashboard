# Ahí la Llevas: app de Android

Envoltura nativa (Kotlin + Compose) de https://ahilallevas.com. Plan: `docs/PLAN_NATIVA.md`.

## Abrir
Android Studio: File > Open > carpeta `apps/android`. Usa el JDK incluido.

## Compilar y probar
```sh
cd apps/android
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
./gradlew assembleDebug testDebugUnitTest lint
```
Necesita `local.properties` con `sdk.dir=...` (Android Studio lo crea) y la plataforma `android-36`.

## Instalar en un celular
Con depuración USB activa:
```sh
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

## Web local
`./gradlew assembleDebug -PbaseUrl=http://10.0.2.2:8000` (el emulador ve la compu como 10.0.2.2; debug permite http).

## Login (A2)
Entrada nativa: Google (Credential Manager) y correo con código; la sesión se guarda cifrada (Keystore + AES/GCM) y se pone como cookie `sesion` del WebView.
Para que salga el botón de Google hace falta el id del cliente OAuth **Web** (el mismo `GOOGLE_CLIENT_ID` de la web):
```sh
./gradlew assembleDebug -PgoogleWebClientId=XXXX.apps.googleusercontent.com
```
(o ponlo en `~/.gradle/gradle.properties` como `googleWebClientId=...`). Vacío = sin botón de Google, solo correo.
Además, en Google Cloud Console hay que crear un cliente OAuth de tipo **Android** con el paquete `com.ahilallevas.app` y el SHA-1 de la llave
de firma (debug: `./gradlew signingReport`; release: el de la llave de Play). Sin él, Google rechaza el inicio de sesión.

## Push (A4)
Avisos con Firebase Cloud Messaging. El archivo `google-services.json` **no está en el repo** (está en `.gitignore`):
1. En la [consola de Firebase](https://console.firebase.google.com) crea (o abre) el proyecto y agrega una app Android con el paquete `com.ahilallevas.app`.
2. Baja `google-services.json` (Configuración del proyecto > General > Tus apps) y ponlo en `apps/android/app/`.
3. Compila de nuevo. El plugin y la inicialización solo se activan si el archivo existe; sin él la app compila y corre, sin push.
El servidor debe tener la cuenta de servicio de ese mismo proyecto de Firebase para mandar los mensajes (`notification {title, body}` + `data {url, tipo, tag}`).
El token se registra en `POST /api/app/dispositivo` tras el login (y al cambiar, con reintentos) y se quita con `DELETE` al cerrar sesión.

## Health Connect (F4a, `docs/PLAN_FUENTES.md`)
Paquete `com.ahilallevas.app.sources` (en `src/main`). Lee Health Connect por *changes token* **solo desde que la persona conecta** (sin historial), convierte las sesiones a la actividad estándar y las sube a `POST /api/app/actividades` (`docs/CONTRATO_APP.md`).
- API para la pantalla: `Sources.isAvailable(ctx)`, `Permissions.ALL` (los permisos que se piden), `Sources.connect(ctx)` (tras dar permisos: guarda la marca, programa el trabajo), `Sources.disconnect(ctx)`, `Sources.isConnected(ctx)`. `MainActivity` llama `Sources.onAppOpen` al abrir. `Sources.reportPermissions` (al reanudar y en la pantalla) y el final de cada sincronización mandan solo el diagnóstico cuando cambian los permisos dados.
- `SourceSync` (motor, probado en la JVM con un Health Connect falso), `StandardConverter` (puro), `ExerciseTypes` (tipo de Health Connect a clave del servidor; lo desconocido es `otra`), `HealthConnectSource` (la lectura real), `PrefsSyncStore`, `Sources.kt` (`SourcesWorker`: cada 15 min con red + una vez al abrir), `ActivityNotifier` («Llegó tu corrida: 5.2 km»).
- Cada lote lleva un diagnóstico sin datos personales (`diagnostico-fuentes <correo>` en el CLI de la web lo lista).
- Manifiesto: permisos de lectura (ejercicio, distancia, FC, FC en reposo y lectura en segundo plano), el filtro `ACTION_SHOW_PERMISSIONS_RATIONALE` en `HealthPrivacyActivity` y el alias `ViewPermissionUsageActivity` (Android 14) que apunta a ella.

## Conecta tu reloj (F4b)
- `sources/ConnectActivity.kt`: la pantalla (docs/PLAN_ARBOL.md, con docs/PLAN_CONECTAR.md de base). Primero Health Connect; con el permiso se leen hasta 90 días solo para saber qué apps hay (lo que se sube no cambia) y se arma el árbol (`TreePicture`): una rama por fuente, un botón por caso y, si no se encuentra nada, «¿Con qué corres?». En «Más opciones» (`ConnectMore`): los permisos, «Probar mi conexión», la ayuda, «Quitar del árbol» y «Desconectar». Lo que decide es puro y se prueba en la JVM: `ConnectionPath` (contra `apps/shared/connection_cases.json`), `SourceTree` (contra `apps/shared/connection_tree.json`), `SourceList` (orden y detección de fuentes), `PathGatherer`, `PathEntry`. `PathStore` guarda lo de cada fuente por separado. Los textos de cada caso están en `PathTexts`; los pasos de cada app, en `connect_steps_*` y `reloj_*_steps`.
- Informe al servidor (`POST /api/app/conexion/estado`): `ConnectionReport.kt` (cuerpo y cola de 20) y `ConnectionReporter.kt` (cuándo se manda y el trabajo de reintento). Lo que la persona eligió se guarda en las preferencias de `sources.ConnectActivity` (`watch_brand`).
- `sources/HealthPrivacyActivity.kt`: lo que abre Health Connect desde su diálogo de permisos (qué leemos, para qué, liga al aviso de privacidad `/privacidad`).
- Entradas: `AhiApp.conectarReloj()` (fila de Ajustes en la web, solo dentro de la app) y la oferta única al primer inicio (`MainActivity.ofrecerReloj`, `PrefsSyncStore.offered`). Cerrar sesión llama `Sources.signOut` (también borra la cola de informes).
- Probar en el emulador: entrar en la app y llamar `AhiApp.conectarReloj()` con `scripts/cdp.js` (la actividad no es exportada), luego `uiautomator dump` (sin capturas).
- Todos los estados sin datos reales (solo en debug): `adb -s emulator-5554 shell am start -n com.ahilallevas.app/.sources.PathGalleryActivity --es case found` (opcionales `--es theme dark`, `--ez offer true`); los nombres de caso están en `PathGalleryActivity.kt`.
