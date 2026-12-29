"""Blocking also files a report of kind `bloqueo` in the admin's queue (App Store guideline 1.2)."""
import pytest

from ayudas import liga, post_grupos as post, tres, uid_de
from test_web_moderation import hacer_admin, mensaje, reportar
from web import correo
from web.modelos import Bloqueo, ChatMensaje, Reporte
from web.moderation import reports
from web.moderation.hidden import hidden_for


def block(cl, uid, **extra):
    return post(cl, "/api/bloqueos", id=str(uid), **extra)


def unblock(cl, uid):
    assert post(cl, f"/ajustes/bloqueos/{uid}/quitar").status_code == 303


@pytest.fixture(autouse=True)
def mails(monkeypatch):
    sent = []
    monkeypatch.setattr(correo, "enviar", lambda settings, to, subject, text: sent.append((to, subject, text)))
    return sent


def scene(web_ctx):
    a, b, c, gid = tres(web_ctx)
    hacer_admin(web_ctx, "c@x.com")
    return a, b, c, gid, uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")


def reports_of(web_ctx):
    with web_ctx.sesiones() as db:
        return db.query(Reporte).all()


def test_block_opens_a_report_and_tells_the_admin(web_ctx, mails):
    a, b, c, gid, ua, ub = scene(web_ctx)
    assert block(a, ub).json()["ok"]
    r, = reports_of(web_ctx)
    assert (r.tipo, r.reportante_id, r.reportado_id, r.objetivo_id, r.estado, r.mensaje_id) == ("bloqueo", ua, ub, ub, "abierto", None)
    assert [m[0] for m in mails] == ["c@x.com"]
    html = c.get("/admin/reportes").text
    assert "Persona bloqueada" in html and "Borrar el contenido" not in html and "Suspender la cuenta" in html


def test_unblocking_leaves_nobody_hidden_by_the_report(web_ctx):
    a, b, c, gid, ua, ub = scene(web_ctx)
    block(a, ub)
    unblock(a, ub)
    with web_ctx.sesiones() as db:
        assert not hidden_for(db, ua).people and db.query(Bloqueo).count() == 0


def test_blocking_again_reopens_the_same_row(web_ctx, mails):
    a, b, c, gid, ua, ub = scene(web_ctx)
    block(a, ub)
    rid = reports_of(web_ctx)[0].id
    assert post(c, f"/admin/reportes/{rid}/descartar").status_code == 303
    unblock(a, ub)
    assert block(a, ub).json() == {"ok": True, "repetido": False, "nombre": "Ana Prueba"}
    r, = reports_of(web_ctx)
    assert r.estado == "abierto" and r.resuelto_por is None and len(mails) == 2


def test_block_from_a_message_shows_it_and_deletes_it(web_ctx):
    a, b, c, gid, ua, ub = scene(web_ctx)
    mid = mensaje(web_ctx, b, gid, "eres lo peor")
    block(a, ub, mensaje=str(mid))
    r, = reports_of(web_ctx)
    assert (r.mensaje_id, r.grupo_id) == (mid, gid)
    assert "eres lo peor" in c.get("/admin/reportes").text
    assert post(b, f"/api/grupos/{gid}/chat/{mid}/editar", texto="nada").status_code != 200   # frozen while open
    assert post(c, f"/admin/reportes/{r.id}/borrar").status_code == 303
    with web_ctx.sesiones() as db:
        assert db.get(ChatMensaje, mid).borrado and db.query(Reporte).one().estado == "atendido"


def test_a_message_of_somebody_else_is_not_stored(web_ctx):
    a, b, c, gid, ua, ub = scene(web_ctx)
    mine = mensaje(web_ctx, a, gid, "mío")
    block(a, ub, mensaje=str(mine))
    assert reports_of(web_ctx)[0].mensaje_id is None


def test_the_other_actions_work_on_a_block(web_ctx):
    a, b, c, gid, ua, ub = scene(web_ctx)
    block(a, ub)
    rid = reports_of(web_ctx)[0].id
    assert post(c, f"/admin/reportes/{rid}/borrar").status_code == 404   # nothing to delete
    assert post(c, f"/admin/reportes/{rid}/sacar", grupo_id=str(gid)).status_code == 303
    block(a, ub)   # still blocked: idempotent
    assert reports_of(web_ctx)[0].estado == "atendido"


def test_suspending_from_a_block(web_ctx):
    a, b, c, gid, ua, ub = scene(web_ctx)
    block(a, ub)
    rid = reports_of(web_ctx)[0].id
    assert post(c, f"/admin/reportes/{rid}/suspender").status_code == 303
    assert reports_of(web_ctx)[0].estado == "atendido"


def test_bloqueo_cannot_be_reported_by_hand(web_ctx):
    a, b, c, gid, ua, ub = scene(web_ctx)
    assert reportar(a, "bloqueo", ub).status_code == 404
    assert reports_of(web_ctx) == []


def test_blocks_do_not_count_toward_the_hourly_limit(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub = scene(web_ctx)
    monkeypatch.setattr(reports, "MAX_POR_HORA", 1)
    block(a, ub)
    assert post(c, f"/grupos/unirse/{liga(a, gid)}").status_code == 303
    mid = mensaje(web_ctx, c, gid)
    assert reportar(a, "chat_mensaje", mid).status_code == 200


def test_a_failed_notice_never_breaks_the_block(web_ctx, monkeypatch):
    a, b, c, gid, ua, ub = scene(web_ctx)

    def boom(*args, **kwargs):
        raise RuntimeError("mail down")
    monkeypatch.setattr(reports, "avisar_admins", boom)
    assert block(a, ub).status_code == 200
    with web_ctx.sesiones() as db:
        assert db.query(Bloqueo).count() == 1
