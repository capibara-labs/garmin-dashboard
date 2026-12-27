"""The backfill notice speaks in the singular when it moved exactly one town sticker (found by the dress rehearsal of PARA_TODOS: «con 1 estampitas»)."""
from datetime import timedelta

import pytest

from test_viaje_etapas import D0, persona
from web import lecturas, viaje_relleno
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


def test_two_screens_at_once_deliver_the_old_stamps_once(web_ctx):
    """The app asks several screens at once: the second one had read the stamps before the first delivered them."""
    uid, _ = persona(web_ctx, "dos@x.com", encendido=False)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="camino_primitivo", ruta="salas", clave="p", fecha=D0 - timedelta(days=9), idas=1, ultima=D0 - timedelta(days=9)))
        db.commit()
    with web_ctx.sesiones() as tarde, web_ctx.sesiones() as pronto:
        assert len(lecturas.sellos_de(tarde, uid)) == 1
        assert viaje_relleno.entregar(pronto, uid, "camino_santiago")
        pronto.commit()
        assert viaje_relleno.entregar(tarde, uid, "camino_santiago") == []
        tarde.commit()
        assert len([x for x in lecturas.sellos_de(tarde, uid) if x.pais == "camino_santiago"]) == 1
