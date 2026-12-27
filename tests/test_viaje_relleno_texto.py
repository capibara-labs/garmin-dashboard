"""The backfill notice speaks in the singular when it moved exactly one town sticker (found by the dress rehearsal of PARA_TODOS: «con 1 estampitas»)."""
from datetime import timedelta

import pytest

from test_viaje_etapas import D0, persona
from web import viaje_relleno
from web.modelos import Sello

pytestmark = pytest.mark.para_todos


@pytest.mark.parametrize("idioma, bien, mal", [("es", "con 1 estampita de un pueblo", "1 estampitas"), ("en", "with 1 town sticker", "1 town stickers")])
def test_one_sticker_is_told_in_the_singular(web_ctx, idioma, bien, mal):
    uid, _ = persona(web_ctx, f"s{idioma}@x.com", encendido=False)
    with web_ctx.sesiones() as db:   # Salas: the stage has two places, so one sticker besides its stamp
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta="salas", clave="p", fecha=D0 - timedelta(days=9), idas=1, ultima=D0 - timedelta(days=9)))
        db.commit()
        viaje_relleno.entregar(db, uid, "camino_santiago")
        db.commit()
        texto = viaje_relleno.aviso(db, uid, "camino_santiago", idioma)["texto"]
    assert bien in texto and mal not in texto, texto
