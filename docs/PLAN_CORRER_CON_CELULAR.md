# Plan: correr solo con el celular (GPS que no se corta, diagnóstico a distancia, Adidas y Strava)

Aprobado el 2026-12-30. F1 y F4 a detalle: `PLAN_CONECTAR.md`. Origen: una salida en Android midió 2.09 km y Adidas Running, en el mismo celular y a la vez, 5.04 km.
No se puede iterar saliendo a correr con cada marca: **cada salida debe traer lo necesario para saber qué pasó sin preguntar nada**.

## Decisiones ya tomadas (Pedro, 2026-12-30)
- Sin lectura de capturas de pantalla. Las otras apps entran por Health Connect / Apple Health; primero Adidas, luego Strava, y nada más por ahora.
- Las corridas de una app de correr cuentan completas (medio maratón, maratón). El tope de 10 km queda para lo escrito a mano.
- Avisos del ahorro de batería y ayuda en la pantalla de correr; pasos por marca solo donde de verdad cambian.
- Diagnóstico remoto en cada salida grabada con la app.
- Conectar empieza preguntando con qué corres; después, un dibujo de los dos pasos con esa app o reloj.

## F1. Regla de los 10 km (solo web)
- Las apps ya mandan `app` (paquete de origen) en cada actividad; hoy se valida y se tira. Migración: `actividades_manuales.app` (String 100, nulo).
- `dedupe.no_pulse`: no esconde si `app` es una app de correr conocida (`com.runtastic*`, `com.strava*`). Escrita a mano (`HKWasUserEntered`) sigue con tope.
- Ritmo imposible y duplicados, igual. Subir `RESCAN_ID` para que las guardadas reciban su `app`.
- Confirmar los identificadores con la primera corrida real de cada app.

## F2. Diagnóstico de la salida (Android y servidor; iOS manda lo equivalente)
Campo opcional `diagnostico` en `POST /api/app/salida`. Si viene mal se ignora: **nunca impide guardar la salida**. Sin permisos nuevos.
- Teléfono: marca, modelo, versión de Android y de la app.
- Estado al empezar y en cada cambio: ahorro de batería, `getLocationPowerSaveMode`, excepción de batería, `isBackgroundRestricted`, ubicación precisa, GPS prendido, % de batería.
- Línea de tiempo (segundo, evento): pantalla prendida/apagada, app al frente/atrás, pausa/seguir, servicio iniciado/detenido, proceso muerto y recuperado, ubicación disponible/no.
- Latido cada 30 s con el reloj que no se detiene: si faltan latidos, el teléfono congeló la app; si hay latidos sin puntos, no nos dio ubicación.
- Por minuto: puntos recibidos, contados y tirados por motivo; peor y mejor error; retraso de entrega; satélites vistos y usados.
- Se guarda en disco durante la salida (sobrevive a que cierren la app). Tope de tamaño.

El servidor da un veredicto por hueco: `imprecise` (llegaron y se tiraron), `no_fix` (app viva, sin satélites), `blocked` (app viva, con satélites o ahorro que apaga el GPS, sin puntos),
`frozen` (sin latidos), `killed`, `location_off`, `unknown`. Lo que se deduce se marca como probable, no como seguro.
- Comparación automática: si llega por Salud otra corrida a la misma hora (Adidas, Strava, reloj), se anota la diferencia de km.
- `ahi-cli salidas-gps` lo muestra. Correo a Pedro si falta más de 10 % del tiempo o la otra app midió más de 10 % distinto. Sin coordenadas en el correo.
- Privacidad: avisar en el texto de privacidad (es/en) y borrarlo con la salida y con la cuenta.

## F3. Que no se corte (Android)
- Indicador en la pantalla de correr: «Listo» o «Tu celular puede cortar el GPS», con el motivo y el botón al ajuste. Se vuelve a revisar al regresar.
- Ayuda siempre a la mano, con pasos por marca: Samsung, Xiaomi/Redmi/POCO, Huawei/Honor; las demás, los generales. Los textos los manda el servidor para corregirlos sin versión nueva.
- Sin `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`: Google restringe la petición directa; se abre la pantalla de ajustes.
- Si pasan 30 s sin puntos con la app viva: volver a pedir la ubicación y, además, pedirla directo al GPS. Aviso al volver y en el resumen («faltaron 16 min»).
- El límite de precisión (20 m app, 30 m servidor) solo se cambia con datos de F2. Como se guardan todos los puntos, una salida corta por eso se puede recalcular.
- iPhone: F2 y el aviso de hueco; sin guías por marca.

## F4. Conectar en dos pasos (Android e iOS)
Muestra: `docs/muestras/conectar/index.html` (le gustó a Pedro el 2026-12-30).
1. «¿Con qué corres?»: primero lo más usado (Adidas Running, Strava; Apple Watch, Garmin y Samsung, siempre los tres y en ese orden; el que no sirve con ese teléfono dice «Solo con iPhone» o «Solo con Android»), «Otros relojes» plegado y «Solo corro con Ahí la Llevas».
2. Dibujo con el nombre de lo elegido: `tu app -> Health Connect (Apple Health en iPhone) -> Ahí la Llevas`; la corrida viaja por el camino. Apple Watch: el paso 1 ya viene hecho. Lo que no se puede conectar muestra dónde se corta y ofrece correr con nuestra app.
3. Paso 1 con las instrucciones de esa app; paso 2 con nuestros permisos.
   Estados (muestra `docs/muestras/conectar/estados.html`, tres estilos por elegir): verde continuo SOLO lo comprobado. Paso 1 hecho pero sin comprobar = puntitos y reloj.
   Permiso dado sin corridas = verde de Health Connect a nosotros, puntitos de la app a Health Connect («Debería estar conectado»). Corrida vista en Health Connect = paso 1 verde con datos.
   Corrida recibida por el servidor = todo verde con sus datos reales. Nunca se afirma el paso 1 sin haber visto una corrida de esa app (`WatchSetup.verdict`).
4. El mismo dibujo, chico, queda arriba en cada paso: palomita en lo ya conectado y la flecha que falta resaltada. La prueba de conexión también lo usa.
- En Android el nombre correcto es **Health Connect**; «Google Health» es otra app y confundiría.
- Funciona igual para relojes. Altura fija, claro/oscuro, es/en, lector de pantalla.
- Si conecta Adidas y además usa nuestro botón de correr, cuenta una sola vez (la regla de duplicados ya existe).

## Orden y pruebas
F1 -> F2 + F3 juntas en una versión de Android -> F4 con Adidas -> F4 con Strava. iPhone: se prepara y se sube cuando Apple conteste.
- Sin salir a correr: emulador con ruta simulada, y cortar a propósito cada cosa (ahorro de batería en cada modo, pantalla apagada, puntos de 25-60 m, proceso muerto). Cada caso debe dar su veredicto.
- El emulador no imita las reglas propias de Samsung, Xiaomi o Huawei: eso solo lo confirman las salidas reales, y para eso es F2.
- Adidas: falta confirmar con una corrida real que escribe en Health Connect distancia y hora (las fuentes se contradicen).
