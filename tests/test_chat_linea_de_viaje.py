"""Tanda D point 6: starting, changing or going back to a trip of a group, or picking another stage by hand, leaves ONE line in the group chat (who and to what)."""
import sqlalchemy as sa

from ayudas import post_grupos
from test_pantallas_node import Mundo
from web import chat, viajes_en_orden
from web.modelos import ChatMensaje

ZONA = "baja_california"


def lineas(ctx, gid, idioma="es"):
    with ctx.sesiones() as db:
        filas = db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == gid, ChatMensaje.tipo == "auto").order_by(ChatMensaje.id)).all()
        out = []
        for f in filas:
            if (f.dato or {}).get("tipo") in ("viaje_empezo", "viaje_cambio", "viaje_volvio", "etapa_cambio"):
                out.append(chat.texto_auto(f.dato, idioma, "Ana"))
        return out


def mundo(web_ctx):
    m = Mundo(web_ctx)
    uid, cl = m.persona("Ana", con_datos=True)
    bid, _ = m.persona("Beto", con_datos=True)
    m.grupo(uid, bid)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    return m, uid, cl


def elegir(cl, gid, pais, ruta=""):
    return post_grupos(cl, f"/api/grupos/{gid}/viaje/elegir", pais=pais, ruta=ruta)


def test_starting_changing_and_going_back_each_write_one_line(web_ctx):
    m, uid, cl = mundo(web_ctx)
    assert elegir(cl, m.gid, ZONA).status_code == 200
    assert lineas(web_ctx, m.gid) == ["Ana empezó el viaje: Baja California"]
    assert elegir(cl, m.gid, ZONA).status_code == 200   # the same again changes nothing: no second line
    assert len(lineas(web_ctx, m.gid)) == 1
    assert elegir(cl, m.gid, "camino_santiago").status_code == 200
    assert lineas(web_ctx, m.gid)[-1] == "Ana cambió el viaje a Camino de Santiago"
    assert elegir(cl, m.gid, ZONA).status_code == 200
    assert lineas(web_ctx, m.gid)[-1] == "Ana volvió a Baja California" and len(lineas(web_ctx, m.gid)) == 3
    assert lineas(web_ctx, m.gid, "en")[-1] == "Ana went back to Baja California"


def test_another_stage_by_hand_writes_its_line_and_nothing_else_does(web_ctx):
    m, uid, cl = mundo(web_ctx)
    elegir(cl, m.gid, ZONA)
    m.corre(uid, 25, 120.0, "g1")   # the first stage done together: the next one is under way
    antes = len(lineas(web_ctx, m.gid))
    assert elegir(cl, m.gid, ZONA, "bc_ensenada").status_code == 200   # repeating a done stage by hand
    assert len(lineas(web_ctx, m.gid)) == antes + 1 and "etapa" in lineas(web_ctx, m.gid)[-1]


def test_the_automatic_next_stage_and_a_member_who_cannot_choose_write_nothing(web_ctx):
    m, uid, cl = mundo(web_ctx)
    elegir(cl, m.gid, ZONA)
    m.corre(uid, 25, 120.0, "g1")
    m.capturar(cl)   # the arrival of stage 1 starts stage 2 by itself
    assert len(lineas(web_ctx, m.gid)) == 1
