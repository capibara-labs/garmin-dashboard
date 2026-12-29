"""Every place where someone writes text others can see refuses filtered content and says it was not sent or saved."""
import json

from ayudas import post_grupos as post, tres
from test_apple_name_terms import account, apple_app
from web.modelos import ChatMensaje, Comentario, Grupo, Usuario

BAD = "eres un maricón"


def test_chat_send_and_edit(web_ctx):
    a, b, c, gid = tres(web_ctx)
    r = post(a, f"/api/grupos/{gid}/chat", texto=BAD)
    assert r.status_code == 400 and r.json()["codigo"] == "filtro" and "No se envió" in r.json()["error"]
    mid = post(a, f"/api/grupos/{gid}/chat", texto="no mames güey").json()["id"]
    assert post(a, f"/api/grupos/{gid}/chat/{mid}/editar", texto=BAD).status_code == 400
    with web_ctx.sesiones() as db:
        assert [m.texto for m in db.query(ChatMensaje).filter_by(tipo="persona")] == ["no mames güey"]


def test_feed_comment(web_ctx, monkeypatch):
    from web import feed
    a, b, c, gid = tres(web_ctx)
    monkeypatch.setattr(feed, "_actividad", lambda *args, **kwargs: {"clave": "k"})
    with web_ctx.sesiones() as db:
        owner = db.query(Usuario).filter_by(correo="a@x.com").one().id
    r = post(b, "/api/juntos/comentar", dueno=str(owner), clave="k", texto=BAD)
    assert r.status_code == 400 and "No se envió" in r.json()["error"]
    with web_ctx.sesiones() as db:
        assert db.query(Comentario).count() == 0


def test_profile_name_handle_and_tagline(web_ctx):
    a, b, c, gid = tres(web_ctx)
    for fields in ({"nombre": "nigger", "apellido": "Ruiz"}, {"nombre": "Ana", "apellido": "Ruiz", "usuario": "faggot99"}):
        r = post(a, "/perfil", **fields)
        assert r.status_code == 400 and "No se guardó" in r.text
    r = post(a, "/api/perfil", frase=BAD)
    assert r.status_code == 400 and "No se guardó" in r.json()["error"]
    assert a.get("/api/usuario/disponible?u=faggot99").json() == {"estado": "invalido"}
    with web_ctx.sesiones() as db:
        u = db.query(Usuario).filter_by(correo="a@x.com").one()
        assert (u.nombre, u.frase) == ("Ana", None)


def test_group_name_on_create_and_rename(web_ctx):
    a, b, c, gid = tres(web_ctx)
    r = post(a, "/grupos/nuevo", nombre="Los faggots")
    assert r.status_code == 400 and "No se guardó" in r.text and 'value="Los faggots"' in r.text
    r = post(a, f"/grupos/{gid}/nombre", nombre="Los faggots")
    assert r.status_code == 400 and "No se guardó" in r.text and 'value="Los faggots"' in r.text
    with web_ctx.sesiones() as db:
        assert db.query(Grupo).filter(Grupo.nombre.contains("faggot")).count() == 0


def test_a_bad_apple_name_is_dropped_without_blocking_the_sign_in(web_ctx):
    r = apple_app(web_ctx, web_ctx.cliente(), nombre="faggot", apellido="López")
    assert r.status_code == 200 and json.loads(r.text)["sesion"]
    u = account(web_ctx)
    assert u.nombre is None and u.apellido == "López"
