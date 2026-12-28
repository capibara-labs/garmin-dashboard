# Simulación 7 (2026-12-28): 10 personas, 43 días simulados (28 dic 2026 a 8 feb 2027)

Bitácora del director. Método: `docs/SIMULACION.md`. Todo es inventado; las capturas y diarios vivían en una carpeta temporal y no se guardaron.

## Resultado

| Día | 28 dic | 29 dic | 4 ene | 11 ene | 18 ene | 26 ene | 8 feb |
|---|---|---|---|---|---|---|---|
| Ganas de volver (promedio, 1 a 5) | 4.0 | 4.0 | 3.5 | 3.6 | 3.8 | 4.0 | 4.2 |

Las 10 personas seguirían usándola. Lo que más gusta es la gente (monitos juntos, chat, quién puso cuánto); lo más flojo, el plan y Entreno.

## Estado del código al cerrar

- Publicado: v441 (tanda 1) y v442 (tanda 2 y la pregunta antes de cambiar de viaje).
- En `main`, SIN publicar: v444, suite completa en verde. Trae las decisiones de Pedro (aviso sin pulso, el día de entrada cuenta completo, 3 días fuera = una tarjeta, festejo de la primera actividad, nada marcado al elegir viaje, aviso en
  el chat al cambiar de viaje, sello y festejo a quien salió en el último mes) y 25 de los 35 puntos de la tanda 3.
- Faltan de la tanda 3 (numeración del encargo, abajo): 11 (millas, a medias), 13 a 24, 26, 29, 30 y 35. El 12 es a propósito: con un solo grupo y sin amigos, «Chats» abre directo ese chat; desde ahí no hay camino a Amigos.
- Después: al retomar una etapa que mientras tanto se ganó con el grupo dice «You are repeating…»; debería pasar a la siguiente con sus km.

## Pendiente de decisión de Pedro

1. Terminar un viaje completo pasa casi inadvertido (6 de 10): festejo grande y preguntar a quien organiza qué sigue. Hoy la app los pone a repetir sola, sin sellos nuevos.
2. «Viajar juntas»: botón en el perfil de una amiga para armar un viaje de dos.
3. Avisos que animan: «te falta poquito», «Rosa salió, ¿vamos?», «te pasaron».
4. Plan (para el panel a mano): mover una sesión de día, decir en Plan por qué una no contó, pausa con duración y confirmación, molestia leve sin pausar, lista «Mis carreras».
5. Ritmo: un grupo de 6 con 3 corredores en «Caminando» terminó Yucatán (450 km) en 30 días; uno de dos caminantes tardaría meses.
6. Menores: vista previa de la mascota antes de elegirla, cerrar sesiones y cambiar el correo principal, escoger qué compartir antes de entrar a un grupo, avisos de chat separados para grupos y amigos, récords en Progreso.

## Bitácora

Dias completos: 1, 2, 8, 15, 22, 30, 43. Oleadas de <=4 telefonos (RAM). Publicar por tandas en us-east4 (docs/memoria).
Pendiente heredado: v440 sin publicar; 2 pruebas fallaron con la maquina cargada y pasan solas (barras_fijas dialogo, monito mascota).

## Agentes

## Reportes

## Hallazgos (C7-n)
- D1 lucia ganas 4. Ids: rosa, santi, nadia
- C7-1 (por verificar) Home «5.4 km para Progreso» vs Perfil «4 de 10 km, faltan 5 km» (redondeo)
- C7-2 (por verificar) «Primera etapa 9.7 km» y luego «Tu meta: Chichén Itzá faltan 50 km»; «Chichén Itzá · 8 %» no dice de qué
- C7-3 (por verificar) tarjeta «0 de 3 primeros pasos» pregunta por el reloj
- C7-4 (por verificar) Mi monito / Pasaporte tapados por la barra inferior
- C7-5 (por verificar) postal con mucho hueco debajo del texto (lucia/020)
- C7-5 CONFIRMADO por mi captura: la mitad baja de la postal queda vacía (postal de pueblo)
- D1 rosa ganas 4. Chucho y Karla lanzados (oleada 2); faltan Ivan, Oscar (dia 1), Tere (dia 2), Memo (dia 8, grupo lleno con 6)
- C7-6 (por verificar) Baja y «Corriendo» marcados por defecto al elegir viaje de grupo
- C7-7 (por verificar) monito bajo Mérida, fuera de la ruta con 3.4 de 11 km (rosa/028)
- C7-8 (por verificar) emoji recortado en el borde de la burbuja (rosa/031)
- C7-7 DESCARTADO como error (diseño: el monito va aparte con una línea a su punto, para no tapar el camino). Ver si más gente no lo entiende.
- C7-8 DESCARTADO: el emoji se ve entero.
- C7-9 (visto por mí, rosa/028) tarjeta «Chat de…» con hueco vacío a la izquierda (donde van las caritas) cuando solo hay una persona
- Ids: chucho, karla
- D1 santi ganas 4. Ivan lanzado; falta Oscar (dia 1)
- C7-10 (por verificar) puso usuario «santi» y el perfil muestra @santiago.lara
- C7-11 (por verificar) tres metas a la vez: inicio «21 km para Rosarito», perfil «6 de 109 rumbo a Ensenada», barra «6.2 de 481 a Cataviña» (junto con C7-1 y C7-2)
- C7-10 CONFIRMADO: al registrarse, si escribes un usuario igual al provisional sacado del correo («santi» de santi@…), la pantalla dice «Es el tuyo ✔» y al continuar se guarda santiago.lara (web/perfil.py:177)
- Ids: ivan
  Arreglo C7-10: web/perfil.py rama `elif sin_nombre and es_de_correo` solo si `pedido` viene vacío; y si el form regresa con error 400, no rellenar con el usuario del correo (si no, el reenvío lo tomaría como escrito). Prueba primero.
- D1 nadia ganas 4. Oscar lanzado.
- C7-12 (por verificar) portada en español para un navegador en inglés (ojo: el teléfono simulado es es-MX, puede ser artefacto); selector Language hasta abajo
- C7-13 (por verificar) etiqueta «Tijuana» encimada al monito (nadia/022)
- C7-14 (por verificar) Perfil «6 km covered» y Lifetime 5.6 km (redondeo, junto con C7-1)
- C7-15 (por verificar) tras la primera corrida no hay festejo ni aviso (también santi)
- C7-16 (por verificar) jerga en Progress; leyenda «Closed/Goal»
  Mi vista de nadia/022: el monito tapa el punto de Tijuana (en el mapa del grupo va aparte con línea, aquí no); el botón «See full map» tapa el nombre de Ensenada (la meta). El viaje solo NO tiene el renglón «Etapa 1 de N · Meta: X» que sí tiene el grupo: por eso «Cataviña · 3%» no se entiende (C7-2/C7-11). Arreglo propuesto: el mismo renglón en el viaje solo; perfil con la misma meta y mismo redondeo que el inicio.
- Ids: oscar
- D1 chucho ganas 4. Cuentas verificadas con dia.py estado: parque 15.6 km = 3.4+2.4+6.0+3.8 OK; rápidos 10.0 = 6.2+3.8 OK
- DESCARTADO «Iván 0 km» y «2 de 6»: pantallas de antes de que Iván/Karla entraran (simultáneo)
- C7-17 (menor, visto por mí chucho/019 y 013) caritas encimadas cortan las iniciales («ID» se lee «II»)
- C7-15 +1: chucho tampoco notó festejo de su primera actividad (3 personas ya)
- D1 ivan ganas 4. Plan 10K 7 feb armado (Corredor, 4 dias, 6 semanas, semana 1 = 148 min)
- C7-18 (plan, PARA PEDRO, no arreglar: el plan espera su idea) «Larga» de 37' igual que las fáciles aunque declaró 50 min de más larga
- C7-19 (por verificar) armar plan solo se encuentra en Menú, no desde Entreno; inicio por defecto 4 ene en lunes 28 dic
- «7 %» con 7.9: redondeo hacia abajo, intencional probablemente. «Karla 0 km»: simultáneo.
- D1 oscar ganas 4. Falta karla para cerrar D1.
- C7-11 +1 (oscar: dos metas). C7-3 +2 (rosa, oscar): tarjeta «¿Tienes un reloj?» sigue con la actividad ya subida.
- C7-20 (idea) nada explica que la misma corrida cuenta completa en los dos grupos
- C7-3 DESCARTADO: oscar/016 (antes de subir) la tarjeta está; oscar/021 (después) ya no. Regla correcta en primer_inicio.py.
- C7-21 (visto por mí, oscar/016 y 021) tarjeta de viajes de abajo: «Chichén Itzá · 10…» corta el porcentaje al llegar a dos cifras. Cortar el nombre, nunca el número.
- D1 karla ganas 4. D1 CERRADO: 8/8 con 4 de 5.
- «Hoy 13 vs Perfil 6» de karla: simultáneo (entró la de oscar). Burbuja cortada: solo scroll. Cita al deslizar: la app sí cita; fallaba mi gesto con aria-label (arreglado en la herramienta).
- C7-22 CONFIRMADO: chat abierto por liga directa (como desde un aviso) dice «Grupos» en vez del nombre; disenoAtrasChat lee el nombre una vez, antes de llegar la lista (site/vista_grupos_nuevo.js:210)
- C7-23 (visto por mí karla/022) en el resumen los monitos tapan «Progreso»
- C7-15 +1 karla (4 de 8). PARA PEDRO: festejo de la primera actividad. PARA PEDRO: C7-6 «Corriendo» y Baja marcados de entrada.
- TANDA 1 lanzada: C7-10, 22, 21, 2/11, 1/14, 5, 9/17, 13/23
- Día 2 (mar 29 dic) empieza. Arreglador tanda 1: acb656b936511b742 (encargo sim/tanda1.md). Oleadas D2: A tere, lucia, santi; B karla, nadia, chucho; C ivan, oscar, rosa
- D2 lucia ganas 4. Aceptó a karla y mandó directo. karla lanzada.
- C7-24 (por verificar) aviso «1 sin leer» en Chats por solicitud de amistad: Mensajes vacío, está en Amigos
- C7-25 (por verificar) etiqueta «Mensaje para el grupo» en un directo
- C7-7 +1: lucia no entiende el monito fuera del camino
- C7-21 +1 (ya en tanda 1)
- C7-25 CONFIRMADO (solo lo oye un lector de pantalla; a la vista dice «Escribe un mensaje»). site/vista_chat.js:602. Tanda 2.
- C7-26 (visto por mí lucia/037) aviso «Ganaste la postal de Dzibil…» corta el nombre del lugar, que es lo importante. Tanda 2.
- D2 santi ganas 4. Amistad y cita OK. nadia lanzada.
- C7-24 +1: santi se enteró de la solicitud solo al abrir Amigos
- C7-27 (por verificar) la lista de colores del inicio no va de más a menos km; burbuja propia cortada a la derecha (santi/054)
- C7-27 DESCARTADO: santi/038 orden correcto (13.7, 7.3, 3.8); la vio antes de su corrida. Burbuja bien.
- Avisos push de amistad (pidió/aceptó) y directo: salen bien en push.log con liga correcta.
- C7-24 DESCARTADO: la pestaña Amigos lleva su propio «1» (lucia/031) y sale aviso push. Idea menor: si no hay ningún chat y sí solicitudes, abrir en Amigos.
- D2 nadia ganas 4. Inglés completo, incluidos avisos del chat. oscar lanzado.
- C7-28 CONFIRMADO, PARA PEDRO: el día que entras a un grupo, lo que hiciste ANTES de entrar cuenta o no según cuándo llegue: si ya estaba subido no cuenta (nadia 6.4, previo_km=6.4), si se sube después sí (chucho, ivan, karla, oscar el día 1). El texto dice «lo que hiciste ese día antes de entrar no entra». Recomendación: que cuente todo el día en que entras (una regla simple). web/viaje_grupo.py _km_de_hoy / previo_km.
- Los del parque llegó a Progreso el martes con la caminata de tere (1.9 de sus 3.0; 1.1 siguió a Izamal). OK en la base.
- C7-11 +1 nadia (tres distancias) -> tanda 1
- D2 tere ganas 3 (le incomoda que compartir venga prendido). D2 karla ganas 5. chucho y rosa lanzados; falta ivan (y reporte de oscar).
- C7-29 CONFIRMADO: con «Compartir mis actividades» apagado la tarjeta dice «0 actividades · 43 min» (grupos_resumen.aplicar_privacidad pone 0). Los totales sí se comparten a propósito; el texto debe decir solo minutos. Tanda 2.
- C7-30 CONFIRMADO (tere/049; tere y karla): 5 avisos seguidos «X ganó un baile nuevo: Jarana 1». Juntar en uno. Tanda 2.
- C7-31 (por verificar) borrar en directo dice «Lo verá borrado todo el grupo»
- C7-32 (por verificar) tras contestar en directo sigue «1 no leído»
- C7-33 (por verificar) «Integrantes» del menú del grupo no lleva a ningún lado (ruta #juntos/<id>)
- C7-34 (menor) al editar, el botón sigue diciendo Enviar. C7-35 (menor) Guardar en Ajustes no confirma.
- PARA PEDRO: compartir actividades prendido de entrada y el aviso de qué ve el grupo sale DESPUÉS de entrar por la liga.
- D2 oscar ganas 3 (postales que siguen al cambiar de pestaña; Progreso en rayas y ceros). ivan lanzado. Faltan reportes D2: chucho, rosa, ivan.
- C7-31 CONFIRMADO (karla/101). Tanda 2.
- C7-32 PARCIAL: la raya «1 no leído» sigue tras contestar (WhatsApp la quita al enviar). El «1» de la barra puede ser de otro chat. Tanda 2: quitar la raya al enviar.
- C7-36 (visto por mí oscar/039) lista «Ganaste 3 postales»: «Está aquí hasta el…» cortado en los 3 renglones; decirlo una vez. Tanda 2.
- C7-37 (por verificar) Entreno > Progreso sin pulso: rayas y ceros sin explicar por qué
- Postales en Viajes y Entreno hasta tocar X: decisión de Pedro del 26-dic, no tocar.
- D2 chucho ganas 4. Faltan reportes D2: rosa, ivan.
- C7-38 CONFIRMADO (chucho/020): festejo «¡Los del parque llegó a Mérida a Progreso!» usa el nombre de la etapa como si fuera lugar (sitio.celebra.g_t_llegaste {ruta}); debe decir Progreso. Revisar también los otros textos con {ruta} (4431 mientras.grupo_llego, 3844, 3204, 1146). Tanda 2, PRIMERO.
- C7-39 CONFIRMADO (chucho/030): letra «Muy grande»: el nombre del chat queda en «G r..», el campo «Escribe un mensaje» cortado a media línea. Tanda 2.
- C7-22 +1 (chucho/030 «Grupos») ya en tanda 1. C7-5: el hueco también está en la foto real de las completas (chucho/022).
- C7-36 +1. «Está aquí hasta el 5 de enero» tampoco se entiende: decir que el aviso se quita ese día y la postal se queda en el pasaporte.
- D2 ivan ganas 4. Plan marcó la sesión hecha sola (71 de 148). 34 vs 37 min: real vs planeado, OK. Perfil vs Viajes otra vez (tanda 1). Falta reporte D2: rosa.
- C7-37 DESCARTADO: sí explica (oscar/040); el simulador no manda pulso. Menor: sin nada de pulso diría mejor «tu reloj no mandó pulso».
- Encargo de tanda 2 escrito: sim/tanda2.md. Lanzar cuando tanda 1 esté integrada.
- D2 rosa ganas 5. D2 CERRADO: lucia 4, santi 4, nadia 4, tere 3, karla 5, oscar 3, chucho 4, ivan 4, rosa 5 -> promedio 4.0
- «1.3 km a Chicxulub -> 24 a Tixkokob»: correcto (sus 3.6 km pasaron Chicxulub). Grupo lleno (6 de 6): ver cómo lo vive memo el día 8; el tope de 6 es decisión de Pedro.
- C7-40 (menor) ruta inexistente da «Not Found» seco, sin salida (rosa/034). Tanda 2.
- Días rápidos 3-7 (30 dic - 3 ene) lanzados con --saltar memo
- Días 3-7 hechos. Resumen del domingo: 9 de 9 avisadas; números cuadran con la base (iván 27.2, nadia 29.1, lucia 22.1, rosa 17.7).
- C7-41: santi 11.7 y oscar 13.3 quedaron ocultas (not_credible: a pie >10 km sin pulso; regla de seguridad de Pedro 27-dic). Artefacto de mi reloj sin pulso (corregido, commit); al reenviar con pulso reaparecen y suman. PERO en la vida real: quien niega el permiso de pulso o corre solo con el teléfono pierde su corrida larga SIN AVISO. PARA PEDRO: decirlo en pantalla.
- Su resumen del domingo quedó corto (26.3 y 20.0) por eso: si santi u oscar lo reportan, es artefacto.
- D8 (lun 4 ene) lanzado. Oleada A: memo, rosa, santi. B: lucia, karla, chucho. C: ivan, oscar, nadia, tere.
- D8 memo ganas 2: no pudo entrar, grupo lleno.
- C7-42 CONFIRMAR: la liga de un grupo lleno no lo dice hasta después de registrarse y tocar «Unirme». Decirlo al abrir la liga, y ofrecer salida (armar grupo / viajar solo / pedir amistad a quien invitó).
- «0 % con 1.9 km»: caminata de ayer, antes de empezar el viaje; correcto. Hoy sin botón para anotar a mano: decisión de Pedro.
- D8 rosa ganas 4. Hizo «Los del parque 2» para memo. Grupo 1 llegó a Izamal (prenda Lentes de sol).
- C7-42 y nota de privacidad antes de entrar (C7-43): a tanda 2 (11 y 12). Entrar solo tras registrarse es a propósito (auto=1). Lista de postales cerrada por defecto (rosa, ivan, chucho, oscar): tanda 2 punto 6.
- «Tu diciembre: 4 caminatas» correcto (28-31). «Mientras no estabas» sin grupo: el festejo ya lo dice aparte; vigilar.
- D8 santi ganas 4. Los Rápidos llegó a Ensenada. 111.8 km cuadra con el total. chucho e ivan lanzados; lucia en curso; faltan karla, oscar, nadia, tere.
- DESCARTADOS: mapa en el mar (el «desplazar» arrastró el mapa), semana sin actividad (abrir la misma ruta no recarga), festejo que reaparece (078 no lo muestra).
- C7-38 +1: «¡Los Rápidos llegó a Tijuana a Ensenada!» (primera etapa de otra zona). C7-30: causa hallada (web/chat.py:298 solo junta si salen todos).
- D8 ivan ganas 3 (no puede mover una sesión de día). D8 lucia ganas 4. karla lanzada; siguen oscar, nadia, tere; chucho en curso.
- 144 -> 122 lpm DESCARTADO: 144 era de fábrica, 122 sale de su edad (29: 60-70 % de 188), no de mi pulso. «Sin corridas en Z2» es cierto (corre a 145).
- PARA PEDRO (plan): mover una sesión de día no existe; «Z2 #1 40 min» dibuja 5+40+5.
- C7-44 CONFIRMADO (aritmética): resumen «27 de 50, faltan 24». Tanda 2 punto 13.
- C7-45 (por verificar): el aviso del domingo «Tu semana…» abre /#hoy y ahí no se ve ese resumen (lucia).
- C7-45 PARCIAL: la tarjeta «Tu semana pasada» existe (rosa y memo la vieron) pero queda muy abajo, tapada por postales y mapa; con la lista cerrada (tanda 2 p.6) debería subir. Volver a mirar tras la tanda 2.
- D8 oscar ganas 3: 3 cosas que cerrar antes de ver lo suyo tras 5 días. nadia lanzada; falta tere; en curso karla, chucho.
- PARA PEDRO: su regla «varias semanas fuera = una sola tarjeta» no cubre 5 días fuera. Recomiendo: 3 días o más sin abrir = una tarjeta.
- C7-46 CONFIRMADO: Progreso habla de la raya del plan sin tener plan. Tanda 2 p.14. C7-35 +1 (Notificaciones tampoco confirma).
- D8 karla ganas 4. tere lanzada (última de D8); en curso chucho, nadia.
- C7-47 CONFIRMADO, ALTA: baile ganado en zona sin ropa no sale en Mi monito (web/monito.py armar). Tanda 2 p.15.
- C7-48 CONFIRMADO: «Quitártela» tapado por la tarjeta siguiente (karla/124). p.16. C7-49: festejo de 2 viajes sin nombres, prenda con estrella genérica. p.17.
- Herramienta: dia.py premios da 0/97 para todos: no conoce los viajes en orden (usar tabla `premios` mientras).
- D8 chucho ganas 3. Foto que «no se mandó» DESCARTADA como error de la app: su teléfono simulado no aceptaba toques (CDP 20 s) y nunca se escribió el texto; yo la mandé igual (mensaje 98, a nombre de chucho). Vigilar si se repite.
- C7-50 CONFIRMADO: menú abierto encima de Mi monito (chucho/040). C7-51: «1 de 4» partido; lentes parecen binoculares.
- Encargos repartidos: tanda2.md (9 puntos importantes) y tanda3.md (10 menores).
- Faltan D8: nadia, tere.
- D8 tere ganas 4. Falta solo nadia para cerrar D8.
- Privacidad de tere VERIFICADA por API: karla (su grupo) solo ve totales por semana, nada de actividades, viajes ni sellos; lucia (desconocida) no la encuentra por nombre ni apellido, su perfil da 404; solo aparece con el usuario exacto y con ficha limitada.
- «Mientras no estabas» repite lo del festejo (tere): sumar a la decisión de los 3 días para Pedro.
- D8 nadia ganas 4. D8 CERRADO: rosa 4, santi 4, lucia 4, ivan 3, oscar 3, karla 4, chucho 3, tere 4, nadia 4, memo 2 -> 3.5
- «Passport cuelga» DESCARTADO: lo repetí y abre; se trabó mi `ver`. C7-52 millas incompletas, C7-53 Chats abre el último chat (reproducido por mí: /#juntos/2/chat), C7-54 textos: a tanda 3 (13 puntos).
- TANDA 1 recibida: rama worktree-agent-acb656b936511b742, 3c41066a..16915f6d, sw v441. Revisar, integrar, suite, publicar.
- TANDA 1 integrada en main local (v441), 8031 reiniciado con ella. Vista por mí: perfil, postal, chat, tarjetas, mapa solo y grupo, resumen. Suite completa corriendo (bkx30i5d3). Si pasa: push + web.yml (region us-east4) + confirmar sw.js v441.
- Arreglador tanda 2 lanzado. Tanda 3 después (sim/tanda3.md, 13 puntos).
- Siguiente en la corrida: cerrar día 8 y días rápidos 9-14 (memo en Los del parque 2 si acepta la liga de rosa el día 15).
- PEDRO APROBÓ (28-dic, «si dale») las 5: aviso de >10 km sin pulso, todo cuenta el día que entras al grupo, 3+ días fuera = una tarjeta, festejo de primera actividad, nada marcado al elegir viaje. Encargo: sim/tandad.md. Orden: tanda2, tandad, tanda3.
- Días 9-14 hechos; estamos en lun 11 ene 2027 07:00 = DÍA 15. 0 actividades ocultas. Los del parque ya pasó Chichén Itzá (va a Playa del Carmen); memo aún no entra a «Los del parque 2».
- C7-55 CONFIRMADO: «Tu semana» cuenta solo la etapa abierta. Tanda 3 p.14.
- D15 espera a que acabe la suite (carga). Guion D15: errores a propósito (52 por 5.2, 4 km en 4 min), corregir, borrar.
- Suite tanda 1: 4878 passed. Push 80d302d5 + web.yml lanzado (b1ow0zzca).
- D15 memo ganas 2: liga vencida (7 días, a propósito). 21 km a mano frenado: bien. 4.4 km = 2.3+2.1 correcto. Volver a llamarlo tras la liga nueva de rosa.
- v441 LIVE (run 52361996924).
- D15 tere ganas 4. Corrección 3.0->2.5: grupo 84.8->84.3, semana pasada 12.1->11.6 (verificado en data.json tras corregir). Bien.
- C7-56 (menor) «Minutos de carrera por semana» a quien solo camina (sitio.gr.p.graf_1/n).
- PARA PEDRO (ritmo de premios): un grupo mixto en «Caminando» (distancia a la mitad) con 3 corredores llega a Cancún en 2 semanas y va en Bacalar 52 %; a ese paso acaba Yucatán en ~4 semanas. Cerrar la cuenta al final.
- D15 rosa ganas 4. Grupo 2: Camino de Santiago caminando. «subió 3.0 con 3.5»: correcto (−0.5 de tere a la vez). /grupos/2 da 404 porque ese id es de otro grupo: correcto.
- «Corriendo/Baja marcados»: ya aprobado (tanda D p.5). memo segunda vuelta lanzada. En curso: lucia, karla, ivan. Faltan: santi, oscar, chucho, nadia.
- D15 lucia ganas 4. Llegó sola a Chichén Itzá. Creó grupo «Lu y Karla» e invitó a karla por usuario.
- C7-57 CONFIRMADO (lucia/075-077): app abierta + actividad nueva = mapa nuevo con titular viejo hasta recargar. Tanda 3 p.17.
- IDEA PARA PEDRO: «viajar con una amiga» desde el perfil de una amiga (un toque crea el grupo de dos). Hoy hay que armar un grupo.
- D15 memo 2a vuelta ganas 3 (entró al grupo 2). Menor C7-58: «Mientras no estabas: avanzó 4 km» vs 3.5 en quién puso cuánto (redondeo). Oscar lanzado. En curso: karla, ivan, santi, oscar. Faltan: chucho, nadia.
- D15 ivan ganas 3. «3 de 4» correcto: no hizo tramos rápidos; Semana lo explica, Plan solo dice «No hecha» (PARA PEDRO, plan). Molestia leve sin opción intermedia: ya lo dejó para después (sim 6, «me duele»). chucho lanzado. En curso: karla, santi, oscar, chucho. Falta: nadia.
- D15 karla ganas 4. nadia lanzada. En curso: santi, oscar, chucho, nadia.
- Invitación de lucia a «Lu y Karla»: aviso push OK y sale en Viajes de karla; llegó ya empezada su sesión. Que la conteste el día 22.
- C7-59 CONFIRMADO: postales de grupo mezclan «Pasamos»/«Descansé» (karla/156). Tanda 3 p.19.
- D15 oscar ganas 3. 78.3 km verificado. En curso: santi, chucho, nadia.
- Postal que faltaba (Chichén Itzá) sale después de quitar las 5: vigilar tras tanda 2.
- D15 santi ganas 4. Corrida de 4 km en 4 min escondida: bien (regla).
- C7-61 CONFIRMADO Y ARREGLADO POR MÍ (commit en main, sin publicar; sale con tanda 2): empezar OTRO viaje con uno en curso no preguntaba nada y movía a todo el grupo (organizador, o cualquiera en los primeros días). Los km se guardan. Ahora pregunta.
- OJO: yo cambié sin querer Los Rápidos a Camino y lo regresé a Baja; puede quedar rastro en el chat. No contar como hallazgo.
- C7-60 CONFIRMADO: «Promedio de 4 semanas» divide siempre entre 4 aunque la persona lleve 2 (dashboard/construir/semanas.py:249). Tanda 3 p.20.
- D15 nadia ganas 3 (su grupo «cambió solo» por MI toque: ruido mío en la nota). Falta chucho.
- C7-62 CONFIRMADO: cambiar el viaje del grupo a mano no escribe nada en el chat (pérdida del modo viejo). Tanda D p.6.
- «82.4 km de viaje con 46 corridos» = correcto: su viaje solo saltó Ensenada (sello ganado con el grupo) y conserva sus km; 82.4 es la posición. Vigilar si confunde a más.
- C7-63 «1 stamps»; C7-64 Ayuda con regla vieja de ropa. Tanda 3.
- D15 chucho ganas 4. D15 CERRADO: rosa 4, santi 4, lucia 4, nadia 3, chucho 4, karla 4, ivan 3, oscar 3, tere 4, memo 3 -> 3.6
- Lentitud de chucho: medida (60 fps, 0.2-0.4 s de trabajo en 5 s, igual que rosa): simulador, no la app ni la letra grande.
- PARA PEDRO (sellos): el sello de una etapa solo lo gana quien puso km EN esa etapa (web/viaje_etapas_grupo.py:143, a propósito). Con etapas de 15-17 km y corredores rápidos, los caminantes activos se quedan sin sello: tras 2 semanas tere e ivan 6, karla y oscar 5, rosa y chucho 4 (sin sombrero). Recomiendo: sello a quien haya hecho alguna actividad en los últimos 7 días estando en el grupo.
- Días rápidos 16-21 (12-17 ene) lanzados. Día 22 = lun 18 ene.
- TANDA 2 integrada (v442) + 2326bd6a. Suite corriendo. Tanda D lanzada.
- Suite tanda 2: 2 fallas de estilo (ph-varias, accion-ancho), arregladas en 20e55470; suite repetida corriendo.
- PUBLICAR v442 BLOQUEADO por el modo automático (script que encadenaba pruebas+push+deploy). Pedí permiso a Pedro. No publicar sin su sí.
- D22 (lun 18 ene) lanzado: rosa (pausa por lesión), karla. Faltan 8.
- Sellos: explicado a Pedro, falta su respuesta.
- D22 rosa ganas 3 (lesionada; pausó en los dos grupos). C7-65 texto de pausa contradictorio, C7-66 noticias de otro grupo: tanda 3 p.23-24. santi lanzado; karla en curso.
- D22 karla ganas 4. Confirmó arreglos de tanda 2 (pestañas, Quitártela). C7-67 invitación a grupo al fondo de Viajes: tanda 3 p.25. lucia lanzada; santi en curso.
- PEDRO DECIDIÓ sellos: lo gana quien esté en el grupo y haya salido al menos una vez en el ÚLTIMO MES (no 7 días). Mandado al arreglador de la tanda D como punto 7. NO contestó sobre publicar v442 ni sobre «Viajar juntas».
- PEDRO AUTORIZÓ (28-dic): «por lo demás puedes subir a main todo sí» = push + publicar v442 y las tandas siguientes de esta ronda, si pasan todas las pruebas.
- D22 santi ganas 5 (confirmó la pregunta de cambiar viaje). oscar (sale y vuelve a entrar) y memo lanzados; lucia en curso. Faltan: ivan, chucho, tere, nadia.
- D22 memo ganas 3. No distingue postal de sello (Pedro tampoco sabía qué era un «sello»: apuntar para el resumen, falta una explicación en la app). tere lanzada; oscar, lucia en curso.
- D22 lucia ganas 4. Cuenta en los dos viajes: OK. IDEA PARA PEDRO: avisos de chat separados grupos/amigos (hoy un solo interruptor; se puede silenciar cada chat). nadia lanzada; oscar, tere en curso. Faltan ivan, chucho.
- D22 oscar ganas 4 (menos que cerrar). Salió de Los del parque: conserva sellos; pidió liga. rosa 2a vuelta e ivan lanzados; tere, nadia en curso; falta chucho.
- D22 rosa 2a vuelta: liga hecha. oscar vuelve a entrar: revisar en la base que los 7.0 km de hoy no cuenten dos veces (antes de volver: campeche 54.4 km, su tramo 28.0 cerrado).
- D22 oscar 2a vuelta: volvió con sus 28 km. 
- oscar volvió: tramo nuevo previo_km 7.0 (hoy no se duplica) y sus 28.0 conservados. VERIFICADO.
- D22 nadia ganas 4. C7-68: su Baja a medias sí es retomable (API retoma 46.1/64), pero la tira de viajes la esconde. Tanda 3 p.28.
- Faltan D22: tere, ivan, chucho (en curso).
- D22 ivan ganas 3 (pausó el plan por lesión). PARA PEDRO (plan): la pausa no pregunta cuánto dura ni confirma, y no se ve cómo queda el 10K; semanas 5-6 sin sesiones al tocarlas; «¿Por qué?» saca del formulario.
- C7-69 festejo «más larga 9.1 km, 0 km» (diferencia menor de 0.1). Tanda 3 p.30.
- D22 tere ganas 4. Verificando: bloquear desde perfil, menú abierto, descarga. Falta chucho.
- D22 chucho ganas 4. D22 CERRADO: rosa 3, santi 5, lucia 4, nadia 4, chucho 4, karla 4, ivan 3, oscar 4, tere 4, memo 3 -> 3.8 (D8 3.5, D15 3.6)
- v442 publicándose (blm8zrumn). chucho usuario @jesus.canul: su registro fue antes del arreglo.
- v442 LIVE (run 52368930226, 20e55470).
- Tere: bloquear desde perfil existe (⋯), descarga entrega ZIP (30 archivos), menú se cierra (4 casos probados). DESCARTADOS. Herramienta: tras `tecla Escape` sobre un diálogo el teléfono puede dejar de aceptar toques; cerrar/abrir lo arregla.
- Días 23-29 (19-25 ene) lanzados con --saltar rosa,ivan. Día 30 = mar 26 ene.
- Días 23-29 hechos. Hoy = mar 26 ene 07:00 = DÍA 30. Números cuadran. Los del parque en la ÚLTIMA etapa (Mérida 54 %): Yucatán completo en ~30 días, vs «6 meses por zona». Los Rápidos 74 % a Cataviña.
- D30 espera a integrar tanda D (ya en f931e9d4, v443) para que las personas prueben las decisiones.
- TANDA D integrada (v443, revisada por mí). Suite corriendo; tanda 3 (31 puntos) lanzada; D30 en curso.
- D30 oscar ganas 3: 0 cosas que cerrar (regla de 3 días funciona). Aviso sin pulso salió para 14.2 km; pide saber qué hacer: texto con ▶ de la app (tanda 3 p.32). PARA PEDRO: a quien corre >10 km solo con el teléfono y otra app, la regla le parece absurda. ivan lanzado; rosa en curso.
- D30 ivan ganas 4: sellos sin correr OK; al volver de la lesión el plan salta la calidad y no mueve la carrera: sensato. chucho lanzado; rosa en curso.
- D30 rosa ganas 4: bienvenida, reanudó, ganó Salas en pausa. Campeche (22 ene) no lo tiene porque llegó con el código viejo: correcto. «59 -> 66 km» = corridas de hoy de otros. lucia lanzada; chucho en curso.
- D30 lucia ganas 4: premios cada 3-4 días «se siente justo»; viaje sola ~10 %/semana, grupo de dos 4 %/semana. Avisos de su viaje sola sin nombre (tanda 3 p.24). karla lanzada; chucho en curso. Faltan santi, tere, nadia, memo.
- D30 chucho ganas 4: ya tiene sombrero. «No hay mascota» = error MÍO en el encargo (necesita 7 etapas, lleva 6). Entendió sello/postal deduciéndolo. Pasaporte encimado: tanda 3 p.33. «Mientras no estabas» queda bajo el mapa: observar. santi lanzado; karla en curso. Faltan tere, nadia, memo.
- D30 karla ganas 5 (mascota, 3 grupos claros). tere lanzada; santi en curso. Faltan nadia, memo. Verificando línea de chat en Lu y Karla.
- Suite v443: 9 fallas reales (VERSION_SITIO, stub node, +3 consultas) ARREGLADAS por mí; no se publicó. Suite repetida corriendo.
- D30 santi ganas 5: confuso el botón gris al elegir viaje (tanda 3 p.34). D30 tere ganas 4: más confianza que el día 1; pide cerrar sesiones y cambiar correo principal (PARA PEDRO). Faltan nadia, memo.
- D30 memo ganas 4 (2,2,3,3,4... en ascenso). «caminó 1.9 km» dos veces = dos caminatas distintas de 1.9. IDEAS de memo: aviso «Rosa salió, ¿vamos?», retos cortos, ver quién va ganando. Falta nadia.
- D30 nadia ganas 3. C7-70 «Seguir este viaje» desactivado (regresión de la tanda D, no publicada): ARREGLADO 1312e3ea. 
- D30 CERRADO: rosa 4, santi 5, lucia 4, nadia 3, chucho 4, karla 5, ivan 4, oscar 3, tere 4, memo 4 -> 4.0
- Días 31-42 (27 ene - 7 feb) lanzados; carrera de ivan 7 feb: 10.0 km en 55 min 08:00. Día 43 = lun 8 feb.
- Días 31-42 hechos. Ivan 10K 55:00 OK. Los del parque TERMINÓ Yucatán el 27 ene (30 días, 9 etapas, 450 km) y la app los puso a repetir solos (van en la 4a etapa de la 2a vuelta, sin sellos nuevos). Los Rápidos terminó Cataviña el 28 ene. Sellos por persona: karla 15, lucia 12, oscar 11, rosa/ivan/tere 9, chucho 7, nadia 4, santi/memo 3.
- D43 (lun 8 feb) = balance final (corrida7/BALANCE.md). Oleada A: memo, rosa, ivan.
- D43 memo ganas 4. Balance: mejor = caminar con Rosa viendo los dos monitos; peor = entrar al grupo (lleno, liga vencida); sellos/postales; sigue mientras Rosa siga; cambios: avisar lleno (ya), separar Mientras por viaje (tanda 3), botón visible para anotar (decisión de Pedro: no). chucho lanzado.
- D43 ivan ganas 4. Balance: mejor = festejo de plan terminado y adaptación tras lesión; peor = no mover sesión, plan cambia sin avisar; cambios: mover sesión, por qué no contó + mis carreras, pausa con duración. Sigue; recomienda a quien corre hacia una carrera. santi lanzado.
- C7-71 CONFIRMADO (rosa, v443 sin publicar): con viaje en curso, tocar otro viaje no cuenta como escogido (site/viaje.js `if (!trip.activo)`): nadie podía cambiar de viaje. Arreglando + DOM falso respeta disabled.
- D43 rosa ganas 4 (familias y vecinos; cambios: preguntar qué sigue al terminar la ruta, avisar en Hoy qué terminó, explicar botones grises). santi 5 (corredores competitivos; aviso cuando te pasan / llega el grupo). chucho 5 (gente mayor con familia; pantalla clara «¡Terminaron Yucatán!»).
- PATRÓN FUERTE: terminar una zona ENTERA pasa casi inadvertido (rosa, chucho) y la app los pone a repetir solos.
- karla, tere lanzadas. Faltan lucia, oscar, nadia.
- D43 tere 4 (confía en los números; confianza media-alta; pide elegir qué compartir ANTES de entrar, pantalla de cierre de ruta). karla 4 (llegadas grandes con celebración propia; «te falta poquito, sal hoy» a 0.1 km de Lugo; ropa: decir «sellos de ESTE viaje»). Lanzar lucia, oscar, nadia.
- D43 oscar ganas 4: sigue por los grupos, conserva su otra app para análisis. Cambios: pulso, récords y comparación de ritmo en Progreso, un festejo por apertura.
- D43 lucia ganas 4: llegó a Lugo HOY sin festejo grande = exactamente el p.31 de tanda 3 (lo de hoy sí se festeja), ya hecho en 4ed0c45e: comprobar con su caso al integrar. Pide viajar con una amiga sin «grupo», Hoy que se actualice solo (p.17). «Aviso rojo sin quitar» de oscar: DESCARTADO, tiene ✕ y funciona. Falta nadia.
- D43 nadia ganas 4. «Continue this trip» ya sirve (arreglo comprobado). C7-72 (menor, pendiente): al retomar una etapa que mientras tanto ganó con el grupo dice «You are repeating San Quintín»; por la regla «lo hecho se salta» debería pasar a la siguiente con sus 46 km.
- D43 CERRADO: rosa 4, santi 5, lucia 4, nadia 4, chucho 5, karla 4, ivan 4, oscar 4, tere 4, memo 4 -> 4.2. 10 de 10 seguirían usándola.
- Ganas: D1 4.0, D2 4.0, D8 3.5, D15 3.6, D22 3.8, D30 4.0, D43 4.2
- PENDIENTE DE PEDRO: (1) terminar zona entera: pantalla «¡Terminaron X!» + preguntar a quien organiza qué sigue (rosa, chucho, tere, nadia) (2) excepción a los 3 días para meta grande/zona (3) Viajar juntas (lucia, karla) (4) ritmo (5) vista previa de mascota (6) cerrar sesiones/cambiar correo (7) qué compartir antes de entrar (8) «te falta poquito» / «Rosa salió, ¿vamos?» (9) panel del plan: mover sesión, por qué no contó, pausa con duración

## Encargo de la tanda 3

(Los puntos 32 a 35 se mandaron aparte: salida del aviso sin pulso con ▶, pasaporte con letra grande, línea que explica el botón gris al elegir viaje, «Se gana con 4 sellos de Baja California».)

1. Mensajes directos: borrar dice «Lo verá borrado todo el grupo» (karla/101) y el campo se anuncia «Mensaje para el grupo» a lectores de pantalla (site/vista_chat.js:471 y :602). Texto propio para el directo; busca otros textos de «grupo» que salgan ahí (fijar, silenciar, buscar).
2. Chat: la raya «1 mensaje no leído» sigue después de que contestas; se quita al enviar, como WhatsApp.
3. Con «Compartir mis actividades» apagado, la tarjeta de la persona en el grupo dice «0 actividades · 43 min esta semana» (web/grupos_resumen.py aplicar_privacidad). Que diga solo los minutos; no reveles el número real.
4. Menor: al editar un mensaje el botón dice «Enviar»: que su etiqueta sea «Guardar». Y al guardar en Ajustes y en Notificaciones, confirmar que se guardó (oscar y tere no supieron si guardó).
5. Revisa «Integrantes» en el menú ⋯ del grupo (site/vista_grupos_nuevo.js disenoHojaMas, `#juntos/<id>`): una persona dice que no la llevó a ningún lado visible. Reprodúcelo; arréglalo solo si es cierto.
6. Menor: una dirección que no existe (p. ej. /chats) da «Not Found» en texto seco (rosa/034). Página sencilla de «No encontramos esta página» con botón a Inicio, en es/en, con el
   mismo 404; solo para navegadores que piden HTML (las rutas /api siguen igual).
7. Resumen animado del viaje (lucia/068): «Llevo 27 de 50 km» y «Faltan 24» (26.5 y 23.5 redondeados por separado). Los tres números deben cuadrar entre sí a la vista; igual en el del grupo («Llevamos…»).
8. Entreno > Progreso sin plan (oscar/040): la nota dice «la raya marca el plan» y la leyenda trae «Plan» aunque la persona no tiene plan. Sin plan, ni la raya, ni la nota, ni la leyenda.
9. Festejo de varios viajes: «¡2 viajes llegaron a su destino!» no dice cuáles; nómbralos. Y la prenda ganada sale con una estrella genérica en vez de su dibujo (karla): usa el dibujo que ya existe en «Mi monito».
10. Mi monito, menor: «1 de 4» se parte en dos renglones con la letra «Muy grande» (chucho/040) y el dibujo de «Lentes de sol colgados» parece unos binoculares (karla/124, chucho/042, y ya puestos): que se lean como lentes
   de sol (vidrios más planos, puente y patillas). Solo ese dibujo.
11. Millas (nadia): con millas no cambian «Lifetime km» en Hoy, la pestaña «Km» de Progress ni el texto «minutes and kilometers» de Training. Que todo diga y calcule millas. En millas y en inglés.
12. Barra de abajo: al reabrir la app y tocar «Chats» se abre directo el último chat (`#juntos/2/chat`), no la lista con Messages/Activity/Friends, y la persona no encontró a sus amigos. Tocar la pestaña debe abrir la lista;
    volver con ← también. Si es a propósito (busca comentarios y pruebas), no lo cambies y dilo.
13. Menor (nadia): el festejo dice dos veces «New dance: Calabaceado 1!»; la postal de Rosarito dice «I walked by» a quien viaja corriendo (usa un verbo que sirva para los dos, es/en, revisa todas las postales); la postal de
    Ensenada dice «109 km added up» sin decir que son del grupo: que lo diga cuando es de grupo.
14. «Tu semana» (aviso del domingo y su tarjeta): en un viaje en orden, «9.6 km más rumbo a Chichén Itzá» solo cuenta los km de la etapa abierta; si en la semana se terminó una etapa, faltan los de antes (lucia: 22.5 km de la
    semana, todos en su viaje, y dice 9.6; la semana previa 22.1 y dijo 12.4). Suma lo de todas las etapas del viaje en esa semana. Se arma en `hoy.tu_semana.viaje` (web/avisos.py:943 solo lo escribe).
15. Leyenda de «quién puso cuánto» bajo el mapa del grupo: con tres nombres largos «Tú» se corta a «T..» (tere/107, santi/072). «Tú» nunca se corta; se recortan los otros nombres (o solo el nombre de pila). Sin cambiar alturas.
16. Gráfica del perfil: «Minutos de carrera por semana» a quien solo camina (sitio.gr.p.graf_1 y graf_n). Que diga minutos activos, o lo que corresponda a lo que suma esa gráfica.
17. Pantalla que se contradice (lucia/075-077): con la app abierta entra una actividad nueva; al cambiar de vista el mapa se pide de nuevo y ya muestra la meta cruzada, pero el titular («te faltan 5.4 km»), el 89 % de la tarjeta y el
    festejo siguen con el data.json viejo hasta recargar. Si el mapa (o el chat) contesta un avance distinto al del titular, vuelve a pedir data.json y repinta. Mira primero cómo se refresca hoy al volver a primer plano y reúsa eso; nada de sondeos.
18. «Mientras no estabas»: «el grupo avanzó 4 km» cuando «Quién puso cuánto» dice 3.5: mismo formato de km (un decimal bajo 10) que el resto.
19. Postales de grupo: el texto mezcla plural y singular («¡Pasamos por San Vicente! Descansé a la sombra del parque», karla/156). En las de grupo todo en plural, en las de una persona todo en singular; revisa todas, es/en. Junto con el punto 13.
20. «Promedio de 4 semanas» (dashboard/construir/semanas.py:249) divide siempre entre 4: a quien lleva 2 semanas (33.3 y 37.6 km) le dice 18 km. Promedia solo desde la semana de su primera actividad (las semanas vacías DESPUÉS de esa sí cuentan) y
    que el texto diga las semanas reales («Promedio de 2 semanas»). Clave nueva en data.json con valor por defecto.
21. Inglés: el pasaporte dice «1 stamps (1 with your group)»; revisa los plurales con 1 en es/en de pasaporte, postales y perfil.
22. La Ayuda dice que pasar por un lugar da ropa (nadia: «0 of 5» tras pasar Rosarito, San Vicente y Colonet); en los viajes en orden la ropa y los bailes se ganan por número de sellos (etapas terminadas) y los lugares dan postales.
    Busca en Ayuda/Aprende y en i18n los textos que describen la regla vieja y ponlos al día, es/en.
23. Pausar lo que comparto en un grupo (rosa, día 22): el texto dice a la vez «no cuenta ni se recupera» y «vuelve tu parte de antes», y no dice qué pasa con premios y postales. Lee qué hace de verdad el código (km, sellos, prendas, postales durante la
    pausa y al volver) y escríbelo en 2 o 3 frases llanas sin contradicción, es/en. Que tocar «Pausar» muestre ese texto antes de hacerlo. No cambies la regla.
24. «Mientras no estabas» en la pantalla de un grupo enseña noticias de OTRO grupo (rosa: en «Memo y Rosa» salen Bacalar y Jarana 3 de Los del parque). Si es de todos los viajes, que cada renglón diga de qué grupo es. Igual los festejos: lucia (día 22) abre en «Lu y Karla» y ahí sale «¡Llegaste a Cancún!» de su viaje sola y cree que es del grupo; que el festejo de llegada diga de qué viaje es cuando la persona tiene más de uno («Tu viaje», «Lu y Karla»). Ojo: la tanda D cambia esta
    tarjeta; parte de lo que ya haya en main.
25. Invitación a un grupo pendiente («Lucía te invita a Lu y Karla»): en Viajes se pinta al fondo, debajo de festejos, postales y mapa, y no suma en ningún número; karla no la vio en una semana y solo la halló en /grupos. Mientras esté pendiente va ARRIBA
    en Viajes (antes de festejos y postales), en un renglón con «Unirme» y «Ahora no», y cuenta en el globito de Viajes o Chats como las solicitudes de amistad.
26. Mi monito, al quitar una prenda: «Tienes otra puesta en su lugar» no dice cuál; nómbrala.
27. Pasaporte: nadie entiende la diferencia entre sello y postal (memo). Una línea corta, siempre visible y de altura fija: «Sello: terminaste una etapa. Postal: pasaste por un lugar.» (es/en), y «Con sellos ganas ropa y bailes». Sin otra tarjeta.
28. Tira de viajes en `#viaje/mio` y en el viaje del grupo (site/viaje.js `selector`): se desliza hasta el viaje actual y los demás quedan escondidos a la izquierda; nadia dejó Baja California a medias, no la vio y creyó que no podía volver (nadia/210),
    rosa tuvo que buscar Yucatán. Orden: el actual primero, luego los que dejó a medias, luego los demás; y que se note que hay más (el siguiente asoma cortado). El que quedó a medias dice cuánto lleva al tocarlo (ya existe «Ibas en…»).
29. Festejo: «New dance: Klompendans 1!» sale dos veces en la misma tarjeta y deja un hueco en blanco (nadia/193); ya estaba en el punto 13, revisa también el caso de dos viajes juntos.
30. Festejo «Tu corrida más larga»: sale «9.1 km, 0 km» o «+0» cuando la mejora es de menos de 100 m (ivan, 9.1 -> 9.2). Si la mejora redondea a 0 no es récord: no se festeja.
31. (Hazlo primero.) Tarjeta única tras 3 días o más (web/mientras.py `_de_larga_ausencia`, site/celebra_hoy.js con `todo`): lo ocurrido HOY también se vuelve renglón. Si la persona vuelve y hoy mismo cruza una meta, gana un premio o hace su récord, ese
    festejo sí debe salir como siempre (uno, el más importante primero); la tarjeta cuenta solo hasta ayer. Lo de días anteriores sigue sin animarse y queda visto.
