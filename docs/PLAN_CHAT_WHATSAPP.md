# Plan: el chat funciona como WhatsApp (2026-12-27)

Pedido por Pedro: todo el mundo ya sabe usar WhatsApp. Aprobó la muestra (`docs/muestras/chat/index.html`): lo que se construya se
comporta como ella. **Fuera:** palomitas o «visto por», notas de voz, videos, stickers, llamadas. Los colores y los avisos
automáticos (carreras, llegadas) se quedan como están.

## Qué hay al terminar

1. Responder con cita: deslizar la burbuja a la derecha o desde el menú; tocar la cita lleva al original.
2. Mantener presionado: reacciones arriba y menú (Responder, Copiar, Fijar arriba, Editar, Borrar, Reportar, Bloquear).
3. Editar lo propio hasta 15 minutos después; dice «editado».
4. Una reacción por persona; tocar la reacción muestra quién fue (y ahí se quita la propia).
5. Ligas que se tocan; nombre de cada quien en su color; piquito en la última burbuja; 1 a 3 emojis solos, en grande.
6. Raya «N mensajes no leídos» y flecha para bajar con el número de nuevos.
7. El borrador se queda (por grupo, en ese teléfono).
8. «Dani está escribiendo…», varias fotos juntas (hasta 10), mensaje fijado y buscar.
9. Lo que cambia en un mensaje viejo (editado, borrado, reacción) llega a los demás sin recargar.

## Acuerdo servidor ↔ pantalla (`web/chat.py`)

Migración 0093, todo nulo por defecto: `chat_mensajes.respuesta_a` (int, sin FK), `.editado` (fecha), `.cambiado` (fecha, índice con
`grupo_id`), `.album` (texto 36); `grupos.chat_fijado` (int, sin FK).

- **Mensaje (JSON), claves nuevas y solo cuando aplican:** `editado: true`; `editable_hasta` (ISO, solo lo propio con texto o foto y dentro de los
  15 min); `album`; `respuesta: {id, yo, autor: {id, nombre} | null, texto (hasta 120, menciones ya en nombre), foto: bool, borrado: bool}` o
  `{id, oculto: true}` si quien mira no debe ver el original (bloqueo, reporte) o ya no existe. `reacciones[]` gana
  `quien: [{id, nombre, foto, yo}]` (sin personas ocultas).
- **`GET .../chat`:** `reloj` (ISO del servidor), `fijado` (`{id, yo, autor, texto, foto}` o null), `escribiendo` (nombres, sin mí ni ocultos).
  `?despues=ID&cambios=RELOJ` agrega `cambios: [mensajes]` con `cambiado > RELOJ - 2 s` e `id <= ID` (tope 100). `&escribiendo=1` en ese mismo
  sondeo dice «estoy escribiendo»: vive en memoria 7 s (una sola instancia); sin peticiones extra. `?antes=ID&hasta=ID2` trae hasta 200 por
  página, para ir a un mensaje viejo.
- **`POST .../chat`:** acepta `respuesta_a` (mensaje de persona, del mismo grupo, visible y no borrado; si no, 400 `respuesta`) y `album` (8 a 36
  letras, números o guiones; tope 10 fotos por álbum y del mismo autor). Solo la primera foto de un álbum manda push.
- **`POST .../chat/{mid}/editar`** (`texto`): autor, no borrado, 15 min según el servidor (si no, 400 `tarde`); mismas reglas de largo y menciones; sin push.
- **`POST .../chat/{mid}/fijar`** (`fijar=1|0`): cualquier miembro; un fijado por grupo; borrar el mensaje lo quita. Devuelve `{fijado}`.
- **`POST .../reaccion`:** elegir otro emoji reemplaza el propio.
- **`GET .../chat/buscar?q=`:** desde 2 letras, sin importar acentos ni mayúsculas, los 50 más nuevos de los últimos 5,000: `{resultados: [{id, creado}]}`.
- Editar, borrar, reaccionar y fijar ponen `cambiado`. Nada de esto enseña algo de una persona bloqueada o un mensaje reportado.

## Fases (un commit cada una)

1. **Servidor:** migración, acuerdo de arriba, textos de error, pruebas.
2. **Pantalla, lo principal:** puntos 1 a 7 y 9.
3. **Pantalla, lo demás:** punto 8.

Opus revisa cada fase, corre todo y publica junto.

## Cuidados

- El chat chico de las tarjetas usa la misma burbuja: enseña la cita en un renglón y no ofrece responder, editar ni fijar.
- Un teléfono con la pantalla vieja en caché sigue funcionando: las claves nuevas se suman, ninguna cambia.
- Altura fija al elegir; la barra de respuesta y la de edición sí crecen (es expandir). Sin librerías; colores de `tokens.css`; `prefers-reduced-motion`.
- Deslizar a la derecha no debe pelear con el gesto «atrás» del iPhone (empieza en la orilla) ni con el scroll vertical.
