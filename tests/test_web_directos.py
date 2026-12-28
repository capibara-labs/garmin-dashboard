"""Friends, phase 2: direct messages on the server. A conversation is a hidden `grupos` row (`directo`) opened only by the two people of an
accepted friendship; every chat route works in it (nobody is admin, no mentions, no automatic lines) and nothing else treats it as a group."""
import io
import threading
from datetime import timedelta

import pytest
import sqlalchemy as sa
from PIL import Image
from sqlalchemy import event

from ayudas import csrf_de
from test_web_amigos import accion, fuera, hacer_amigos, rel
from test_web_avisos_grupo import suscribir
from test_web_viaje_grupo import Mundo
from web import admin, admin_panel_health, amigos, chat, cuenta, fusion, grupos, push, viaje_grupo
from web.modelos import (Amistad, ChatLeido, ChatMensaje, ChatReaccion, Grupo, MiembroGrupo, NotificacionApagada, Reporte, Usuario, ahora)


@pytest.fixture
def m(web_ctx, monkeypatch):
    mu = Mundo(web_ctx)
    mu.textos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (mu.textos.append((t, c, u, g)), real(t, c, u, g))[1])
    web_ctx.settings.fotos_dir = None
    return mu


@pytest.fixture(autouse=True)
def _fotos(web_ctx, tmp_path):
    web_ctx.settings.fotos_dir = str(tmp_path)


def png() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 20), (0, 0, 255)).save(b, "PNG")
    return b.getvalue()


def abrir(m, quien, otro):
    cl = m.cl[quien]
    r = cl.post(f"/api/amigos/{m.ids[otro]}/chat", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text)})
    return r


def par(m, a="Dani", b="Ana"):
    """Dani (no group) and Ana (in the group) as friends; returns the container id."""
    if "Dani" not in m.ids and "Dani" in (a, b):
        fuera(m, "Dani")
    hacer_amigos(m, a, b)
    r = abrir(m, a, b)
    assert r.status_code == 200, r.text
    return r.json()["chat"]


def post(m, quien, url, **campos):
    cl = m.cl[quien]
    return cl.post(url, data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), **campos})


def enviar(m, quien, chat_id, texto="hola", foto=None, **extra):
    cl = m.cl[quien]
    r = cl.post(f"/api/grupos/{chat_id}/chat", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "texto": texto, **extra},
                files={"foto": ("f.png", foto)} if foto else None)
    return r


def leer(m, quien, chat_id, **q):
    return m.cl[quien].get(f"/api/grupos/{chat_id}/chat", params=q)


def a_quienes(m):
    return sorted(e.endpoint[-1] for e in m.ctx.push_enviados)


# --- opening ---

def test_open_is_idempotent_and_listed_in_friends(m):
    fuera(m, "Dani")
    assert abrir(m, "Dani", "Ana").status_code == 404                    # not friends yet
    hacer_amigos(m, "Dani", "Ana")
    assert [a["chat"] for a in m.cl["Dani"].get("/api/amigos").json()["amigos"]] == [None]
    c = abrir(m, "Dani", "Ana").json()["chat"]
    assert abrir(m, "Ana", "Dani").json()["chat"] == c == abrir(m, "Dani", "Ana").json()["chat"]
    assert [a["chat"] for a in m.cl["Dani"].get("/api/amigos").json()["amigos"]] == [c]
    assert [a["chat"] for a in m.cl["Ana"].get("/api/amigos").json()["amigos"]] == [c]
    with m.ctx.sesiones() as db:
        g = db.get(Grupo, c)
        assert g.directo and db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == c)) == 0
    assert abrir(m, "Ana", "Ana").status_code == 404
    assert m.cl["Dani"].post(f"/api/amigos/{m.ids['Ana']}/chat", data={}).status_code == 403   # CSRF
    assert m.ctx.cliente().post(f"/api/amigos/{m.ids['Ana']}/chat", data={}).status_code in (401, 403)


def test_two_simultaneous_openings_make_one_container(m):
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    ids, out = m.ids, []

    def abre(quien, otro):
        with m.ctx.sesiones() as db:
            try:
                out.append(amigos.abrir_chat(db, db.get(Usuario, ids[quien]), ids[otro]))
                db.commit()
            except Exception as e:   # noqa: BLE001
                db.rollback()
                out.append(repr(e))
    hilos = [threading.Thread(target=abre, args=("Dani", "Ana")), threading.Thread(target=abre, args=("Ana", "Dani"))]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Grupo).where(Grupo.directo.is_(True))) == 1
        chat_id = db.scalar(sa.select(Amistad.chat_id))
    assert out and all(o == chat_id for o in out), out


# --- every chat function works in a direct chat ---

def test_every_chat_function_in_a_direct_chat(m):
    c = par(m)
    suscribir(m.ctx, m.ids["Ana"], "a")
    r = enviar(m, "Dani", c, "hola @{%d} ¿qué tal?" % m.ids["Ana"])
    assert r.status_code == 200, r.text
    primero = r.json()
    assert primero["yo"] is True and "menciones" not in primero and "@{" not in primero["texto"]       # no mentions
    j = leer(m, "Ana", c).json()
    assert j["directo"]["persona"]["id"] == m.ids["Dani"] and j["miembros"] == [] and [x["tipo"] for x in j["mensajes"]] == ["persona"]
    assert "directo" not in m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json()                          # groups carry no `directo`
    # photo + route to read it
    f = enviar(m, "Ana", c, "mira", png()).json()
    assert f["foto"]["url"] == f"/api/grupos/{c}/chat/foto/{f['id']}"
    assert m.cl["Dani"].get(f["foto"]["url"]).status_code == 200
    # quoted reply, edit, search
    resp = enviar(m, "Dani", c, "claro", respuesta_a=str(f["id"])).json()
    assert resp["respuesta"]["id"] == f["id"]
    assert post(m, "Dani", f"/api/grupos/{c}/chat/{primero['id']}/editar", texto="hola de nuevo").json()["editado"] is True
    assert [x["id"] for x in m.cl["Ana"].get(f"/api/grupos/{c}/chat/buscar", params={"q": "nuevo"}).json()["resultados"]] == [primero["id"]]
    # reaction (one per person), pin
    e = j["emojis"][0]
    assert post(m, "Ana", f"/api/grupos/{c}/chat/{primero['id']}/reaccion", emoji=e).json()["reacciones"][0]["n"] == 1
    assert post(m, "Ana", f"/api/grupos/{c}/chat/{primero['id']}/fijar", fijar="1").json()["fijado"]["id"] == primero["id"]
    assert leer(m, "Dani", c).json()["fijado"]["id"] == primero["id"]
    # typing shows the other person's name
    leer(m, "Dani", c, escribiendo=1)
    assert leer(m, "Ana", c).json()["escribiendo"] == ["Dani"]
    # read mark
    assert post(m, "Ana", f"/api/grupos/{c}/chat/leido", ultimo_id=str(resp["id"])).json() == {"ultimo_id": resp["id"]}
    assert post(m, "Ana", f"/api/grupos/{c}/chat/leido", fuera="1").json() == {"fuera": True}
    # mute lives in chat_leido
    assert post(m, "Ana", f"/api/grupos/{c}/chat/silenciar", silenciado="1").json() == {"silenciado": True}
    assert leer(m, "Ana", c).json()["silenciado"] is True and leer(m, "Dani", c).json()["silenciado"] is False
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(ChatLeido.silenciado).where(ChatLeido.grupo_id == c, ChatLeido.usuario_id == m.ids["Ana"]))
        assert db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == c)) == 0
    assert post(m, "Ana", f"/api/grupos/{c}/chat/silenciar", silenciado="0").json() == {"silenciado": False}
    # delete: nobody is admin, each one deletes only their own
    assert post(m, "Ana", f"/api/grupos/{c}/chat/{primero['id']}/borrar").status_code == 403
    assert [x["puede_borrar"] for x in leer(m, "Ana", c).json()["mensajes"]] == [False, True, False]
    assert post(m, "Dani", f"/api/grupos/{c}/chat/{primero['id']}/borrar").json() == {"id": primero["id"], "borrado": True}
    # `cambios` poll
    reloj = leer(m, "Ana", c).json()["reloj"]
    post(m, "Dani", f"/api/grupos/{c}/chat/{resp['id']}/borrar")
    assert leer(m, "Ana", c, despues=resp["id"], cambios=reloj).status_code == 200
    with m.ctx.sesiones() as db:   # no automatic lines were ever written
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatMensaje).where(ChatMensaje.tipo == "auto", ChatMensaje.grupo_id == c)) == 0


# --- nobody else gets in ---

def test_a_third_person_gets_404_on_every_route(m):
    c = par(m)
    fuera(m, "Elena")
    msg = enviar(m, "Dani", c, "secreto", png()).json()
    for quien in ("Elena", "Beto"):                       # a stranger and someone who shares a group with Ana
        cl = m.cl[quien]
        assert cl.get(f"/api/grupos/{c}/chat").status_code == 404
        assert cl.get(f"/api/grupos/{c}/chat", params={"escribiendo": 1}).status_code == 404
        assert enviar(m, quien, c, "hola").status_code == 404
        assert cl.get(f"/api/grupos/{c}/chat/foto/{msg['id']}").status_code == 404
        assert cl.get(f"/api/grupos/{c}/chat/buscar", params={"q": "secreto"}).status_code == 404
        for ruta, datos in (("leido", {"ultimo_id": "1"}), ("silenciar", {"silenciado": "1"}), (f"{msg['id']}/borrar", {}),
                            (f"{msg['id']}/reaccion", {"emoji": "👍"}), (f"{msg['id']}/editar", {"texto": "x"}), (f"{msg['id']}/fijar", {"fijar": "1"})):
            assert post(m, quien, f"/api/grupos/{c}/chat/{ruta}", **datos).status_code == 404, ruta
        assert cl.get(f"/api/grupos/{c}").status_code == 404 and cl.get(f"/grupos/{c}").status_code == 404
        assert cl.get(f"/api/grupos/{c}/viaje").status_code == 404
        assert post(m, quien, f"/api/grupos/{c}/invitar-persona", usuario="ana").status_code == 404
        assert post(m, quien, f"/grupos/{c}/invitar").status_code == 404 and post(m, quien, f"/grupos/{c}/salir").status_code == 404
        assert post(m, quien, "/api/reportes", tipo="chat_mensaje", id=str(msg["id"]), motivo="spam").status_code == 404


def test_unfriend_closes_it_and_befriending_again_brings_it_back(m):
    c = par(m)
    enviar(m, "Dani", c, "uno")
    assert rel(m, "Ana", "quitar", "Dani") == "ninguna"
    for quien in ("Dani", "Ana"):
        assert leer(m, quien, c).status_code == 404 and enviar(m, quien, c, "dos").status_code == 404
    assert abrir(m, "Dani", "Ana").status_code == 404
    hacer_amigos(m, "Dani", "Ana")
    assert abrir(m, "Ana", "Dani").json()["chat"] == c
    assert [x["texto"] for x in leer(m, "Dani", c).json()["mensajes"]] == ["uno"]


def test_block_and_suspension_close_it(m):
    c = par(m)
    fuera(m, "Elena")
    c2 = par(m, "Elena", "Ana")
    m.cl["Ana"].post("/api/bloqueos", data={"csrf": csrf_de(m.cl["Ana"].get("/grupos/nuevo").text), "id": str(m.ids["Dani"])})
    for quien in ("Dani", "Ana"):
        assert leer(m, quien, c).status_code == 404 and enviar(m, quien, c).status_code == 404
    assert abrir(m, "Dani", "Ana").status_code == 404
    assert leer(m, "Elena", c2).status_code == 200
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Elena"]).suspendido = ahora()
        db.commit()
    assert leer(m, "Ana", c2).status_code == 404 and enviar(m, "Ana", c2).status_code == 404
    assert m.cl["Ana"].get("/api/amigos/chats").json() == []
    with m.ctx.sesiones() as db:                      # a blocked-then-unblocked pair is not friends again
        assert db.scalar(sa.select(Amistad.estado).where(Amistad.chat_id == c)) == "terminada"


# --- containers are never groups ---

def test_a_container_is_never_listed_or_counted_as_a_group(m):
    c = par(m)
    enviar(m, "Dani", c, "hola")
    with m.ctx.sesiones() as db:
        ana = m.ids["Ana"]
        assert [g.id for g in grupos.grupos_de(db, ana)] == [m.gid]
        assert [g.id for g in grupos.grupos_de(db, m.ids["Dani"])] == []
        assert all(c != g[0] for g in admin.viajes_de(db, m.ctx.settings)["grupos"]) and c not in [g["id"] for g in admin.viajes_de(db, m.ctx.settings)["con"] if g["tipo"] == "grupo"]
        assert viaje_grupo.reporte(db).splitlines()[0] == "grupos: 1"
        sumas = {x["key"]: x["people"] for x in admin_panel_health.feature_use(db, ahora().date(), {ana, m.ids["Dani"]})}
        assert sumas["groups"] == 0
    assert m.cl["Dani"].get(f"/api/grupos/{c}/viaje").status_code == 404


# --- push ---

def test_push_of_a_direct_message(m):
    c = par(m)
    suscribir(m.ctx, m.ids["Ana"], "a")
    suscribir(m.ctx, m.ids["Dani"], "d")
    m.ctx.push_enviados.clear()
    enviar(m, "Dani", c, "¿Salimos mañana?")
    assert a_quienes(m) == ["a"]
    t = m.textos[-1]
    assert t[0] == "Ahí la Llevas" and t[1] == "Dani: ¿Salimos mañana?" and t[2] == f"/#juntos/{c}/chat" and t[3] == f"chat-{c}"
    assert "Fieras" not in t[1]
    enviar(m, "Dani", c, "mira", png())
    assert m.textos[-1][1] == "Dani: 📷 mira"
    # English
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Ana"]).idioma = "en"
        db.commit()
    enviar(m, "Dani", c, "again")
    assert m.textos[-1][1] == "Dani: again"


def test_push_respects_mute_open_chat_and_the_switch(m):
    c = par(m)
    suscribir(m.ctx, m.ids["Ana"], "a")
    post(m, "Ana", f"/api/grupos/{c}/chat/silenciar", silenciado="1")
    m.ctx.push_enviados.clear()
    enviar(m, "Dani", c)
    assert a_quienes(m) == []
    post(m, "Ana", f"/api/grupos/{c}/chat/silenciar", silenciado="0")
    leer(m, "Ana", c)                                   # opens the chat: present for 30 s
    enviar(m, "Dani", c)
    assert a_quienes(m) == []
    with m.ctx.sesiones() as db:
        db.execute(sa.update(ChatLeido).values(visto=ahora() - timedelta(seconds=40)))
        db.commit()
    enviar(m, "Dani", c)
    assert a_quienes(m) == ["a"]
    m.ctx.push_enviados.clear()
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=m.ids["Ana"], tipo="chat"))
        db.commit()
    enviar(m, "Dani", c)
    assert a_quienes(m) == []


def test_no_push_when_blocked_or_unfriended(m):
    c = par(m)
    suscribir(m.ctx, m.ids["Ana"], "a")
    rel(m, "Ana", "quitar", "Dani")
    m.ctx.push_enviados.clear()
    with m.ctx.sesiones() as db:   # even writing straight to the function: nothing goes to someone who is no longer a friend
        from web import avisos
        assert avisos.chat_mensaje(db, m.ctx.settings, db.get(Usuario, m.ids["Dani"]), c, "hola", mandar=m.ctx.app.state.mandar_push) == 0
    assert m.ctx.push_enviados == []


# --- reports and the moderation queue ---

def test_report_and_queue_of_a_direct_message(m):
    c = par(m)
    with m.ctx.sesiones() as db:
        z = Usuario(correo="zed@x.com", nombre="Zed", es_admin=True)
        db.add(z)
        db.commit()
    from ayudas import entrar
    zed = entrar(m.ctx, m.ctx.cliente(), "zed@x.com")
    msg = enviar(m, "Dani", c, "grosería", png()).json()
    assert post(m, "Ana", "/api/reportes", tipo="chat_mensaje", id=str(msg["id"]), motivo="ofensivo").status_code == 200
    assert post(m, "Beto", "/api/reportes", tipo="chat_mensaje", id=str(msg["id"]), motivo="ofensivo").status_code == 404
    assert [x["texto"] for x in leer(m, "Ana", c).json()["mensajes"]] == []                    # hidden for the reporter
    pag = zed.get("/admin/reportes")
    assert pag.status_code == 200 and "grosería" in pag.text and "Mensaje directo" in pag.text and "Sacar de" not in pag.text
    with m.ctx.sesiones() as db:
        rid = db.scalar(sa.select(Reporte.id))
    assert zed.get(f"/admin/reportes/{rid}/foto").status_code == 200
    assert post_admin(zed, f"/admin/reportes/{rid}/sacar", grupo_id=str(c)).status_code == 404
    assert post_admin(zed, f"/admin/reportes/{rid}/borrar").status_code in (200, 303)
    assert [x["borrado"] for x in leer(m, "Dani", c).json()["mensajes"]] == [True]
    assert zed.get("/admin/reportes").status_code == 200


def post_admin(cl, url, **campos):
    return cl.post(url, data={"csrf": csrf_de(cl.get("/admin/reportes").text), **campos})


# --- deletion and merge ---

def test_deleting_an_account_removes_its_direct_conversations(m):
    c = par(m)
    enviar(m, "Dani", c, "adiós", png())
    with m.ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, m.ids["Dani"]))
        assert db.get(Grupo, c) is None and db.scalar(sa.select(sa.func.count()).select_from(ChatMensaje).where(ChatMensaje.grupo_id == c)) == 0
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatLeido).where(ChatLeido.grupo_id == c)) == 0
    assert leer(m, "Ana", c).status_code == 404 and m.cl["Ana"].get("/api/amigos/chats").json() == []


def test_merge_with_two_conversations_of_the_same_pair(m):
    fuera(m, "Dani")
    fuera(m, "Dani2")
    fuera(m, "Elena")
    c1 = par(m, "Dani", "Elena")
    c2 = par(m, "Dani2", "Elena")
    enviar(m, "Elena", c1, "uno")
    foto = enviar(m, "Dani2", c2, "foto", png()).json()
    enviar(m, "Elena", c2, "dos")
    post(m, "Elena", f"/api/grupos/{c1}/chat/silenciar", silenciado="1")
    with m.ctx.sesiones() as db:
        fusion.fusionar(db, db.get(Usuario, m.ids["Dani"]), db.get(Usuario, m.ids["Dani2"]), "admin", por_admin=True)
    for quien in ("Dani", "Elena"):
        j = leer(m, quien, c1).json()
        assert [x["texto"] for x in j["mensajes"]] == ["uno", "foto", "dos"]
        assert m.cl[quien].get(f"/api/grupos/{c1}/chat/foto/{foto['id']}").status_code == 200
    assert leer(m, "Elena", c2).status_code == 404
    assert leer(m, "Elena", c1).json()["silenciado"] is True
    assert [x["chat"] for x in m.cl["Elena"].get("/api/amigos/chats").json()] == [c1]
    # Dani had read nothing in the first conversation: the three messages of Elena and Dani2 count, the marks only ever move back to «unread»
    assert m.cl["Dani"].get("/api/amigos/chats").json()[0]["sin_leer"] == 3


# --- the list ---

def test_chats_list_orders_counts_unread_and_hides_the_gone(m):
    fuera(m, "Dani")
    fuera(m, "Elena")
    fuera(m, "Fer")
    c1 = par(m, "Dani", "Ana")
    hacer_amigos(m, "Elena", "Ana")
    hacer_amigos(m, "Fer", "Ana")
    c3 = abrir(m, "Fer", "Ana").json()["chat"]
    enviar(m, "Dani", c1, "viejo")
    enviar(m, "Dani", c1, "nuevo", png())
    enviar(m, "Fer", c3, "ola")
    enviar(m, "Ana", c3, "respuesta mía")                              # writing marks everything before as read
    enviar(m, "Fer", c3, "otra")
    lst = m.cl["Ana"].get("/api/amigos/chats").json()
    assert [(x["persona"]["nombre"], x["chat"]) for x in lst] == [("Fer P", c3), ("Dani P", c1), ("Elena P", None)]
    assert lst[0]["ultimo"]["yo"] is False and lst[0]["ultimo"]["texto"] == "otra" and lst[0]["sin_leer"] == 1
    assert lst[1]["ultimo"]["foto"] is True and lst[1]["sin_leer"] == 2 and lst[2]["ultimo"] is None and lst[2]["sin_leer"] == 0
    assert set(lst[0]["persona"]) == {"id", "usuario", "nombre", "foto"}
    post(m, "Ana", f"/api/grupos/{c1}/chat/leido", ultimo_id="9999")
    assert m.cl["Ana"].get("/api/amigos/chats").json()[1]["sin_leer"] == 0
    assert m.cl["Dani"].get("/api/amigos/chats").json()[0]["sin_leer"] == 0 and m.cl["Fer"].get("/api/amigos/chats").json()[0]["sin_leer"] == 0
    assert m.cl["Fer"].get("/api/amigos/chats").json()[0]["ultimo"]["yo"] is True
    m.cl["Ana"].post("/api/bloqueos", data={"csrf": csrf_de(m.cl["Ana"].get("/grupos/nuevo").text), "id": str(m.ids["Dani"])})
    assert [x["persona"]["nombre"] for x in m.cl["Ana"].get("/api/amigos/chats").json()] == ["Fer P", "Elena P"]
    assert m.ctx.cliente().get("/api/amigos/chats").status_code == 401


def test_the_list_uses_a_fixed_number_of_queries(m):
    def consultas() -> int:
        n = []
        cuenta_ = lambda *a: n.append(1)   # noqa: E731
        event.listen(m.ctx.motor, "before_cursor_execute", cuenta_)
        try:
            assert m.cl["Ana"].get("/api/amigos/chats").status_code == 200
        finally:
            event.remove(m.ctx.motor, "before_cursor_execute", cuenta_)
        return len(n)
    for i in range(2):
        fuera(m, f"P{i}")
        c = par(m, f"P{i}", "Ana")
        enviar(m, f"P{i}", c, "hola")
    pocas = consultas()
    assert pocas > 3   # the counter really counts
    for i in range(2, 9):
        fuera(m, f"P{i}")
        c = par(m, f"P{i}", "Ana")
        enviar(m, f"P{i}", c, "hola")
        enviar(m, "Ana", c, "qué tal")
    assert consultas() == pocas
