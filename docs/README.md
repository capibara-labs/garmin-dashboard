# Documentos

Vigentes:

- `REQUISITOS_NATIVA.md` y `PLAN_NATIVA.md`: apps nativas (Android primero, luego iOS) y registro abierto.
- `PUBLICAR_APPS.md`: subir las apps a TestFlight y a la prueba interna de Play con un comando.
- `CONTRATO_APP.md`: la frontera completa entre las apps nativas y la web/servidor.

- `PLAN_VIAJES_EN_ORDEN.md`: viajes en orden (construido y encendido para todos); sigue vigente su «L1 Limpieza» (quitar el modo viejo; lo decide `web.cli modo-viejo-reporte`).
- `PLAN_SIN_TUBO.md` y `PLAN_FUENTES.md` (+ `REQUISITOS_FUENTES.md`): datos solo desde las apps; el tubo de Garmin aún no se quita (`web.cli tubo-reporte`).
- `PLAN_AMIGOS_PERFIL.md` y `PLAN_CHAT_WHATSAPP.md`: amigos, perfil y chat como WhatsApp (recién construidos).
- `PLAN_CORRER_CON_CELULAR.md`: GPS que no se corta, diagnóstico de cada salida, conectar Adidas y Strava (aprobado 2026-12-30).
- `PLAN_CONECTAR.md`: conectar Strava, Adidas y relojes: casos, dibujo, informe al servidor (aprobado 2026-12-30).
- `PLAN_ARBOL.md`: varias fuentes a la vez en un árbol, sobre el anterior (aprobado 2026-12-30, en construcción).
- `PLAN_COBRO.md`: lluvia de ideas de gratis/premium, sin construir (padrino, línea dorada, 2 grupos gratis).
- `PLAN_JS_LEGIBLE.md`: la regla de JS legible (renglones de 140, base en `tests/js_estilo_base.json`).
- `PLAN_REDISENO.md`: diseño cerrado, sin construir (tema Arena, monito con carita, logo nuevo, primer inicio sin pulso, pantalla de Viajes; fases R1–R6).
- `PLAN_POSTALES_Y_RESUMEN.md`: plan en curso (lo ya visto por cuenta, postales de todos los lugares y resumen animado del viaje).
- `REQUISITOS_V5.md` y `PLAN_V5.md`: la web Ahí la Llevas (cuentas, repos-tubo, coach).
- `DUDAS.md`: decisiones y hallazgos por versión.
- `INVESTIGACION_PLANES.md`: reglas de seguridad y base científica del motor de planes v6.
- `DETALLE_MODULOS.md`: reglas finas de cada módulo (lo que AGENTS.md ya no carga entero; léelo con grep).
- `MAPA_MODULOS.md` y `RECETAS.md`: el mapa de módulos, las recetas, invariantes y pruebas completos (salieron de AGENTS.md el 2026-12-20 para no cargarse en cada turno).
Construidos y comprobados en el código: están en `historial/` (apps y tiendas: GPS, IOS, SALIDA2, TIENDAS, ARRANQUE_APPS, APP_OBEDECE, PAUSAS, SUENO, SUENO_TARJETA, UNIDADES; web: BAILES, VESTUARIO, MAPA, NIVELES_RUTAS, RUTAS_CAMINATA, LLEGADA, COSA_NUEVA, PULIDO, PULIDO_UX, CUENTAS, USUARIOS, USO, FOTOS_CHAT, MENCIONES, CABEZONES, MONITOS_SIN_TAPAR, FORMULARIO_PLAN, INBODY_SUBIR; deuda: DEUDA_TECNICA, DEUDA_Y_SEMANA, LIMPIEZA_2).

El resto (planes y requisitos ya publicados) está en `historial/`.
