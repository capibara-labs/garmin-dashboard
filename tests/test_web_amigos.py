"""Friends, phase 1: requests, rules, visibility (a friend sees what a group mate sees), blocks, silent decline, deletion, merge."""
import io
import json
import zipfile
from datetime import timedelta

import pytest
import sqlalchemy as sa

from ayudas import act, csrf_de, falso_calcular
from test_web_avisos_grupo import suscribir
from test_web_viaje_grupo import Mundo
from web import amigos, cuenta, feed, fusion, fotos_chat, permisos, push
from web.modelos import (Amistad, ChatLeido, ChatMensaje, ChatReaccion, FotoPerfil, Grupo, MiembroGrupo, NotificacionApagada,
                         Usuario, ahora)


@pytest.fixture
def m(web_ctx):
    return Mundo(web_ctx)


def fuera(m, nombre, **kw):
    """A person with a session and no group; returns their id."""
    with m.ctx.sesiones() as db:
        uid = m.nuevo(db, nombre, unir=False)
        for k, v in kw.items():
            setattr(db.get(Usuario, uid), k, v)
        db.commit()
    return uid


def accion(m, quien, que, otro):
    cl = m.cl[quien]
    return cl.post(f"/api/amigos/{m.ids[otro]}/{que}", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text)})


def rel(m, quien, que, otro):
    r = accion(m, quien, que, otro)
    assert r.status_code == 200, r.text
    return r.json()["relacion"]


def hacer_amigos(m, a, b):
    assert rel(m, a, "pedir", b) == "enviada"
    assert rel(m, b, "aceptar", a) == "amigo"


def fila(m):
    with m.ctx.sesiones() as db:
        return [(f.a_id, f.b_id, f.estado) for f in db.scalars(sa.select(Amistad).order_by(Amistad.id))]


def lista(m, quien):
    r = m.cl[quien].get("/api/amigos")
    assert r.status_code == 200
    return r.json()


def ids_de(filas):
    return sorted(p["id"] for p in filas)


# --- rules ---

def test_request_accept_and_lists(m):
    fuera(m, "Dani")
    assert rel(m, "Dani", "pedir", "Ana") == "enviada"
    assert ids_de(lista(m, "Ana")["solicitudes"]) == [m.ids["Dani"]]
    assert ids_de(lista(m, "Dani")["enviadas"]) == [m.ids["Ana"]]
    assert lista(m, "Dani")["max"] == 60
    assert rel(m, "Ana", "aceptar", "Dani") == "amigo"
    assert ids_de(lista(m, "Ana")["amigos"]) == [m.ids["Dani"]] and ids_de(lista(m, "Dani")["amigos"]) == [m.ids["Ana"]]
    assert lista(m, "Ana")["amigos"][0]["chat"] is None
    assert [e for _, _, e in fila(m)] == ["aceptada"]
    assert all(a < b for a, b, _ in fila(m))


def test_group_mates_are_not_friends_but_are_suggested(m):
    sug = lista(m, "Ana")["sugeridas"]
    assert ids_de(sug) == sorted([m.ids["Beto"], m.ids["Carla"]]) and {p["grupo"] for p in sug} == {"Los Fieras"}
    assert lista(m, "Ana")["amigos"] == []
    hacer_amigos(m, "Ana", "Beto")
    assert ids_de(lista(m, "Ana")["sugeridas"]) == [m.ids["Carla"]]


def test_asking_back_is_accepting_and_asking_twice_is_idempotent(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    assert rel(m, "Dani", "pedir", "Ana") == "enviada" and len(fila(m)) == 1
    assert rel(m, "Ana", "pedir", "Dani") == "amigo"
    assert [e for _, _, e in fila(m)] == ["aceptada"]


def test_stranger_cannot_be_asked_and_hidden_cases_are_404(m):
    d = fuera(m, "Dani")
    with m.ctx.sesiones() as db:
        db.get(Usuario, d).suspendido = ahora()
        db.commit()
    assert accion(m, "Ana", "pedir", "Dani").status_code == 404
    fuera(m, "Elena")
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Elena"]).nombre = ""
        db.commit()
    assert accion(m, "Ana", "pedir", "Elena").status_code == 404
    assert accion(m, "Ana", "pedir", "Ana").status_code == 404
    assert m.cl["Ana"].post("/api/amigos/99999/pedir", data={"csrf": csrf_de(m.cl["Ana"].get("/grupos/nuevo").text)}).status_code == 404


def test_cannot_accept_what_you_asked_or_what_does_not_exist(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    assert accion(m, "Dani", "aceptar", "Ana").status_code == 404
    assert accion(m, "Dani", "rechazar", "Ana").status_code == 404
    assert accion(m, "Ana", "cancelar", "Dani").status_code == 404
    assert accion(m, "Beto", "aceptar", "Dani").status_code == 404


def test_cancel_and_ask_again(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    assert rel(m, "Dani", "cancelar", "Ana") == "ninguna"
    assert lista(m, "Ana")["solicitudes"] == []
    assert rel(m, "Dani", "pedir", "Ana") == "enviada"
    assert len(fila(m)) == 1


def test_daily_limit_and_friend_cap(m, monkeypatch):
    monkeypatch.setattr(amigos, "MAX_PEDIDOS_DIA", 2)
    for n in ("D1", "D2", "D3"):
        fuera(m, n)
    assert rel(m, "Ana", "pedir", "D1") == "enviada" and rel(m, "Ana", "pedir", "D2") == "enviada"
    assert accion(m, "Ana", "pedir", "D3").status_code == 429
    assert rel(m, "Ana", "pedir", "D1") == "enviada"   # repeating an existing request is not a new one
    monkeypatch.setattr(amigos, "MAX_PEDIDOS_DIA", 20)
    monkeypatch.setattr(amigos, "MAX_AMIGOS", 1)
    assert rel(m, "D1", "aceptar", "Ana") == "amigo"
    assert accion(m, "D2", "aceptar", "Ana").status_code == 409        # Ana is full: also at accepting
    assert accion(m, "Ana", "pedir", "D3").status_code == 409          # and at asking
    assert lista(m, "Ana")["max"] == 1


def test_unfriend_is_silent_and_can_become_friends_again(m):
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    assert rel(m, "Ana", "quitar", "Dani") == "ninguna"
    assert lista(m, "Dani")["amigos"] == [] and lista(m, "Dani")["enviadas"] == [] and lista(m, "Dani")["solicitudes"] == []
    assert accion(m, "Ana", "quitar", "Dani").status_code == 404
    hacer_amigos(m, "Dani", "Ana")
    assert [e for _, _, e in fila(m)] == ["aceptada"] and len(fila(m)) == 1


# --- silent decline ---

def test_decline_is_silent_everywhere_for_the_asker(m):
    d = fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    antes = (lista(m, "Dani"), m.cl["Dani"].get("/api/personas/buscar", params={"q": "Ana"}).json())
    assert rel(m, "Ana", "rechazar", "Dani") == "ninguna"
    assert lista(m, "Ana")["solicitudes"] == []
    despues = (lista(m, "Dani"), m.cl["Dani"].get("/api/personas/buscar", params={"q": "Ana"}).json())
    assert despues == antes                                            # not a single byte tells
    assert [p["id"] for p in despues[0]["enviadas"]] == [m.ids["Ana"]]
    assert rel(m, "Dani", "pedir", "Ana") == "enviada"                 # asking again: same answer, nothing happens
    assert [e for _, _, e in fila(m)] == ["rechazada"]
    with m.ctx.sesiones() as db:   # after 30 days the asker can ask for real, and the answer was «enviada» all along
        db.execute(sa.update(Amistad).values(respondida=ahora() - timedelta(days=31)))
        db.commit()
    assert lista(m, "Dani")["enviadas"] == []
    assert rel(m, "Dani", "pedir", "Ana") == "enviada"
    assert [e for _, _, e in fila(m)] == ["pendiente"] and ids_de(lista(m, "Ana")["solicitudes"]) == [d]


def test_decliner_can_ask_and_the_decline_sends_no_push(m):
    fuera(m, "Dani")
    suscribir(m.ctx, m.ids["Dani"], "d")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "rechazar", "Dani")
    assert m.ctx.push_enviados == []   # asking and declining: no push to the asker
    assert rel(m, "Ana", "pedir", "Dani") == "enviada"
    assert lista(m, "Dani")["solicitudes"][0]["id"] == m.ids["Ana"]
    assert rel(m, "Dani", "aceptar", "Ana") == "amigo"


def test_cancelling_a_declined_request_looks_like_any_cancel(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "rechazar", "Dani")
    assert rel(m, "Dani", "cancelar", "Ana") == "ninguna"
    assert lista(m, "Dani")["enviadas"] == []


# --- visibility ---

def test_friend_without_group_sees_what_a_group_mate_sees_and_a_stranger_gets_404(m, monkeypatch):
    d = fuera(m, "Dani")
    fuera(m, "Elena")
    ids = m.ids
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ids["Ana"]: [(1, act())], ids["Beto"]: [(1, act())], d: [(1, act())]}))
    with m.ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=ids["Ana"], contenido=b"x"))
        db.commit()
    quienes = lambda q: sorted(x["usuario_id"] for x in m.cl[q].get("/api/juntos/feed").json()["items"])   # noqa: E731
    assert quienes("Dani") == [d] and m.cl["Dani"].get(f"/api/juntos/persona/{ids['Ana']}").json().get("limitada") is True   # findable by name: only who she is
    assert m.cl["Dani"].get(f"/perfil/foto/{ids['Ana']}").status_code == 404
    hacer_amigos(m, "Dani", "Ana")
    assert quienes("Dani") == sorted([d, ids["Ana"]])
    assert quienes("Elena") == []                                      # a stranger still sees nothing
    assert m.cl["Dani"].get(f"/api/juntos/persona/{ids['Ana']}").status_code == 200
    assert m.cl["Dani"].get(f"/perfil/foto/{ids['Ana']}").status_code == 200
    assert m.cl["Elena"].get(f"/api/juntos/persona/{ids['Ana']}").json().get("limitada") is True
    assert m.cl["Elena"].get(f"/perfil/foto/{ids['Ana']}").status_code == 404
    assert m.cl["Elena"].get(f"/api/juntos/feed?persona={ids['Ana']}").json()["items"] == []
    assert quienes("Ana") == sorted([d, ids["Ana"], ids["Beto"]])
    # `feed?amigos=1`: only friends (and oneself)
    amigos_feed = sorted(x["usuario_id"] for x in m.cl["Ana"].get("/api/juntos/feed?amigos=1").json()["items"])
    assert amigos_feed == [d]   # friends only: not even the viewer


def test_friend_respects_both_switches_like_a_group_mate(m, monkeypatch):
    fuera(m, "Dani")
    ids = m.ids
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ids["Ana"]: [(1, act())], ids["Beto"]: [(1, act())]}))
    hacer_amigos(m, "Dani", "Ana")
    hacer_amigos(m, "Dani", "Beto")
    with m.ctx.sesiones() as db:
        db.get(Usuario, ids["Ana"]).compartir_actividades = False
        db.get(Usuario, ids["Beto"]).compartir_plan = False
        db.commit()
    mate = lambda q, u: m.cl[q].get(f"/api/juntos/persona/{u}").json()   # noqa: E731
    assert {x["usuario_id"] for x in m.cl["Dani"].get("/api/juntos/feed").json()["items"]} == {ids["Beto"]}   # Ana does not share activities
    assert {x["usuario_id"] for x in m.cl["Carla"].get("/api/juntos/feed").json()["items"]} == {ids["Beto"]}
    for campo in ("plan", "actividades"):   # the same «comparte» a group mate gets
        assert mate("Dani", ids["Ana"])["comparte"][campo] == mate("Carla", ids["Ana"])["comparte"][campo]
        assert mate("Dani", ids["Beto"])["comparte"][campo] == mate("Carla", ids["Beto"])["comparte"][campo]


def test_group_pause_does_not_silence_a_friend(m, monkeypatch):
    ids = m.ids
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ids["Beto"]: [(1, act())]}))
    with m.ctx.sesiones() as db:
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == ids["Beto"]).values(pausado=True))
        db.commit()
    assert [x for x in m.cl["Ana"].get("/api/juntos/feed").json()["items"] if x["usuario_id"] == ids["Beto"]] == []
    hacer_amigos(m, "Ana", "Beto")
    assert [x for x in m.cl["Ana"].get("/api/juntos/feed").json()["items"] if x["usuario_id"] == ids["Beto"]]
    assert m.cl["Ana"].get(f"/api/juntos/persona/{ids['Beto']}").json()["pausa"] is False


def test_react_and_comment_check_that_person_alone_beyond_the_cap(m, monkeypatch):
    d = fuera(m, "Dani")
    monkeypatch.setattr(feed, "MAX_PERSONAS", 1)
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({d: [(1, act())]}))
    hacer_amigos(m, "Ana", "Dani")
    items = m.cl["Dani"].get("/api/juntos/feed").json()["items"]
    clave = items[0]["clave"]
    cl = m.cl["Ana"]
    tk = csrf_de(cl.get("/grupos/nuevo").text)
    assert cl.post("/api/juntos/reaccionar", data={"csrf": tk, "dueno": d, "clave": clave, "emoji": "🔥"}).status_code == 200
    assert cl.post("/api/juntos/comentar", data={"csrf": tk, "dueno": d, "clave": clave, "texto": "bien"}).status_code == 200
    tk = csrf_de(m.cl["Beto"].get("/grupos/nuevo").text)
    assert m.cl["Beto"].post("/api/juntos/reaccionar", data={"csrf": tk, "dueno": d, "clave": clave, "emoji": "🔥"}).status_code == 404


def test_search_shows_relation_and_friend_photo(m):
    d = fuera(m, "Dani")
    with m.ctx.sesiones() as db:
        db.add(FotoPerfil(usuario_id=d, contenido=b"x"))
        db.commit()
    buscar = lambda: {p["id"]: p for p in m.cl["Ana"].get("/api/personas/buscar", params={"q": "Dani"}).json()["personas"]}   # noqa: E731
    assert buscar()[d]["relacion"] == "ninguna" and buscar()[d]["foto"] is None
    rel(m, "Ana", "pedir", "Dani")
    assert buscar()[d]["relacion"] == "enviada"
    rel(m, "Dani", "aceptar", "Ana")
    assert buscar()[d]["relacion"] == "amigo" and buscar()[d]["foto"]


def test_permission_functions_agree(m):
    d = fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    with m.ctx.sesiones() as db:
        dani, ana, elena = db.get(Usuario, d), db.get(Usuario, m.ids["Ana"]), db.get(Usuario, m.ids["Beto"])
        assert permisos.puede_ver_social(db, dani, ana.id) and permisos.puede_ver_social(db, ana, dani.id)
        assert not permisos.puede_ver_social(db, dani, elena.id)
        assert set(permisos.ve_social(db, dani, [ana.id, elena.id, dani.id])) == {ana.id, dani.id}
        ana.suspendido = ahora()
        db.flush()
        assert not permisos.puede_ver_social(db, dani, ana.id) and ana.id not in permisos.ve_social(db, dani, [ana.id])


# --- blocks ---

def test_blocking_ends_friendship_and_requests_and_unblocking_does_not_bring_it_back(m):
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    cl = m.cl["Ana"]
    r = cl.post("/api/bloqueos", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "id": m.ids["Dani"]})
    assert r.status_code == 200
    assert [e for _, _, e in fila(m)] == ["terminada"]
    assert lista(m, "Dani")["amigos"] == [] and lista(m, "Ana")["amigos"] == []
    assert accion(m, "Dani", "pedir", "Ana").status_code == 404
    cl.post(f"/ajustes/bloqueos/{m.ids['Dani']}/quitar", data={"csrf": csrf_de(cl.get("/ajustes").text)})
    assert lista(m, "Ana")["amigos"] == []
    fuera(m, "Elena")
    rel(m, "Elena", "pedir", "Ana")
    r = cl.post("/api/bloqueos", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "id": m.ids["Elena"]})   # a requester can be blocked (visible by search)
    assert r.status_code == 200 and [e for *_, e in fila(m) if e == "pendiente"] == []


def test_blocking_a_friend_without_group_works(m):
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    cl = m.cl["Dani"]
    assert cl.post("/api/bloqueos", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "id": m.ids["Ana"]}).status_code == 200
    assert m.cl["Ana"].get("/api/juntos/persona/%d" % m.ids["Dani"]).status_code == 404


def test_a_person_who_asked_me_can_be_reported_a_stranger_cannot(m):
    fuera(m, "Elena")
    fuera(m, "Luis")
    rel(m, "Elena", "pedir", "Ana")
    cl = m.cl["Ana"]
    datos = {"tipo": "persona", "motivo": "spam"}
    r = cl.post("/api/reportes", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "id": m.ids["Elena"], **datos})
    assert r.status_code == 200 and r.json()["ok"]
    r = cl.post("/api/reportes", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "id": m.ids["Luis"], **datos})
    assert r.status_code == 404


# --- CSRF / session ---

def test_csrf_and_session(m, web_ctx):
    fuera(m, "Dani")
    for que in ("pedir", "cancelar", "aceptar", "rechazar", "quitar"):
        assert m.cl["Dani"].post(f"/api/amigos/{m.ids['Ana']}/{que}", data={"csrf": "mal"}).status_code == 403
        assert web_ctx.cliente().post(f"/api/amigos/{m.ids['Ana']}/{que}", data={}).status_code in (401, 403)
    assert web_ctx.cliente().get("/api/amigos").status_code == 401
    assert fila(m) == []


# --- push ---

def test_push_for_request_and_accept_with_its_switch(m):
    fuera(m, "Dani")
    suscribir(m.ctx, m.ids["Ana"], "a")
    suscribir(m.ctx, m.ids["Dani"], "d")
    assert "amigos" in push.TIPOS
    rel(m, "Dani", "pedir", "Ana")
    assert len(m.ctx.push_enviados) == 1
    rel(m, "Ana", "aceptar", "Dani")
    assert len(m.ctx.push_enviados) == 2
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=m.ids["Beto"], tipo="amigos"))
        db.commit()
    fuera(m, "Elena")
    suscribir(m.ctx, m.ids["Beto"], "b")
    rel(m, "Elena", "pedir", "Beto")
    assert len(m.ctx.push_enviados) == 2   # Beto has the type off


# --- deletion, merge, my data ---

def test_account_deletion_removes_friendships(m):
    d = fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    fuera(m, "Elena")
    rel(m, "Elena", "pedir", "Dani")
    with m.ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, d))
        assert db.scalar(sa.select(sa.func.count()).select_from(Amistad)) == 0
    assert lista(m, "Ana")["amigos"] == []


def test_my_data_includes_friends(m):
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    fuera(m, "Elena")
    rel(m, "Ana", "pedir", "Elena")
    with m.ctx.sesiones() as db:
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, db.get(Usuario, m.ids["Ana"]))))
        datos = json.loads(z.read("amigos.json"))
    assert [p["persona"] for p in datos["amigos"]] == ["Dani P"] and [p["persona"] for p in datos["solicitudes_enviadas"]] == ["Elena P"]
    assert "correo" not in json.dumps(datos)


def test_merge_joins_friendships_without_duplicates_or_self_friend(m):
    fuera(m, "Dani")
    fuera(m, "Dani2")
    fuera(m, "Elena")
    fuera(m, "Fer")
    hacer_amigos(m, "Dani", "Elena")          # both accounts are friends of Elena: one row must remain
    rel(m, "Dani2", "pedir", "Elena")
    hacer_amigos(m, "Dani2", "Fer")           # only the absorbed account
    hacer_amigos(m, "Dani", "Dani2")          # friends of each other: nobody is a friend of themselves
    with m.ctx.sesiones() as db:
        queda, absorbida = db.get(Usuario, m.ids["Dani"]), db.get(Usuario, m.ids["Dani2"])
        fusion.fusionar(db, queda, absorbida, "admin", por_admin=True)
    d = m.ids["Dani"]
    estados = {(a, b): e for a, b, e in fila(m)}
    assert all(a < b and a != b for a, b in estados)
    assert estados[amigos.par(d, m.ids["Elena"])] == "aceptada" and estados[amigos.par(d, m.ids["Fer"])] == "aceptada"
    assert len(estados) == 2
    assert ids_de(lista(m, "Dani")["amigos"]) == sorted([m.ids["Elena"], m.ids["Fer"]])


def test_two_simultaneous_requests_make_one_row(m, monkeypatch):
    """The second one looked before the first was saved: its insert hits the unique pair, it reads the winner and becomes an acceptance."""
    fuera(m, "Dani")
    ids = m.ids
    with m.ctx.sesiones() as db:
        assert amigos.pedir(db, db.get(Usuario, ids["Dani"]), ids["Ana"])[0] == "enviada"
        db.commit()
    real, vistas = amigos._fila, []

    def no_la_vio(db, a, b, bloquear=False):
        vistas.append(1)
        return None if len(vistas) == 1 else real(db, a, b, bloquear)
    monkeypatch.setattr(amigos, "_fila", no_la_vio)
    with m.ctx.sesiones() as db:
        assert amigos.pedir(db, db.get(Usuario, ids["Ana"]), ids["Dani"])[0] == "amigo"
        db.commit()
    assert len(vistas) == 2 and len(fila(m)) == 1 and fila(m)[0][2] == "aceptada"


def test_sequential_mutual_requests_become_friends_once(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "pedir", "Dani")
    assert len(fila(m)) == 1 and fila(m)[0][2] == "aceptada"


# --- phase 1 fixes ---

def test_cancel_after_a_silent_decline_keeps_the_30_day_lock(m):
    fuera(m, "Dani")
    suscribir(m.ctx, m.ids["Ana"], "a")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "rechazar", "Dani")
    with m.ctx.sesiones() as db:
        declinada = ahora() - timedelta(days=10)
        db.execute(sa.update(Amistad).values(respondida=declinada))
        db.commit()
    m.ctx.push_enviados.clear()
    assert rel(m, "Dani", "cancelar", "Ana") == "ninguna"
    assert lista(m, "Dani")["enviadas"] == []
    assert m.cl["Dani"].get("/api/personas/buscar", params={"q": "Ana"}).json()["personas"][0]["relacion"] == "ninguna"
    assert rel(m, "Dani", "pedir", "Ana") == "enviada"                  # looks like any request...
    assert lista(m, "Ana")["solicitudes"] == [] and m.ctx.push_enviados == []   # ...but the other person gets nothing
    assert [p["id"] for p in lista(m, "Dani")["enviadas"]] == [m.ids["Ana"]]
    assert rel(m, "Dani", "cancelar", "Ana") == "ninguna"               # cancel and ask once more: still locked
    assert rel(m, "Dani", "pedir", "Ana") == "enviada" and lista(m, "Ana")["solicitudes"] == []
    with m.ctx.sesiones() as db:                                        # the 30 days keep counting from the original decline
        assert abs((db.scalar(sa.select(Amistad.respondida)) - declinada).total_seconds()) < 1
        db.execute(sa.update(Amistad).values(respondida=ahora() - timedelta(days=31)))
        db.commit()
    rel(m, "Dani", "cancelar", "Ana")
    assert rel(m, "Dani", "pedir", "Ana") == "enviada"
    assert len(lista(m, "Ana")["solicitudes"]) == 1   # a real request again (its push key is the day's, already used)


def test_the_one_who_declined_can_ask_while_the_lock_holds(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "rechazar", "Dani")
    rel(m, "Dani", "cancelar", "Ana")
    assert rel(m, "Ana", "pedir", "Dani") == "enviada"
    assert [p["id"] for p in lista(m, "Dani")["solicitudes"]] == [m.ids["Ana"]]
    assert rel(m, "Dani", "aceptar", "Ana") == "amigo"


def test_blocking_clears_a_held_request_and_nothing_breaks_in_lists(m):
    fuera(m, "Dani")
    rel(m, "Dani", "pedir", "Ana")
    rel(m, "Ana", "rechazar", "Dani")
    rel(m, "Dani", "cancelar", "Ana")
    with m.ctx.sesiones() as db:
        amigos.terminar_con(db, m.ids["Ana"], m.ids["Dani"])
        db.commit()
    assert [e for _, _, e in fila(m)] == ["retenida"]   # the lock of the silent decline (and its date) stays through a block


def test_my_data_does_not_leak_the_date_of_a_declined_request(m):
    fuera(m, "Dani")
    fuera(m, "Elena")
    hacer_amigos(m, "Dani", "Ana")
    rel(m, "Dani", "pedir", "Elena")
    rel(m, "Elena", "rechazar", "Dani")
    with m.ctx.sesiones() as db:
        datos = cuenta._amigos(db, db.get(Usuario, m.ids["Dani"]))
    assert datos["amigos"][0]["respondida"] is not None
    assert [p["persona"] for p in datos["solicitudes_enviadas"]] == ["Elena P"] and "respondida" not in datos["solicitudes_enviadas"][0]


def _direct(db, a, b, textos):
    """A direct container between two people with its messages (phase 2 creates them through the API; here by hand)."""
    g = Grupo(nombre="", directo=True)
    db.add(g)
    db.flush()
    x, y = amigos.par(a, b)
    db.scalar(sa.select(Amistad).where(Amistad.a_id == x, Amistad.b_id == y)).chat_id = g.id
    db.flush()
    out = []
    for autor, texto in textos:
        mm = ChatMensaje(grupo_id=g.id, autor_id=autor, tipo="persona", texto=texto)
        db.add(mm)
        db.flush()
        out.append(mm)
    return g, out


def test_merge_of_two_conversations_keeps_photos_reads_reactions_replies_and_pin(m, tmp_path):
    m.ctx.settings.fotos_dir = str(tmp_path)
    fuera(m, "Dani")
    fuera(m, "Dani2")
    fuera(m, "Elena")
    hacer_amigos(m, "Dani", "Elena")
    hacer_amigos(m, "Dani2", "Elena")
    d, d2, e = m.ids["Dani"], m.ids["Dani2"], m.ids["Elena"]
    jpeg = io.BytesIO()
    from PIL import Image
    Image.new("RGB", (30, 20), (9, 9, 9)).save(jpeg, "JPEG")
    with m.ctx.sesiones() as db:
        g1, (a1, a2) = _direct(db, d, e, [(e, "hola"), (d, "que tal")])
        g2, (b1, b2) = _direct(db, d2, e, [(e, "foto"), (d2, "mira esa")])
        b1.foto_clave, b1.foto_ancho, b1.foto_alto = fotos_chat.guardar(m.ctx.settings, g2.id, jpeg.getvalue()), 30, 20
        b2.respuesta_a = b1.id
        g2.chat_fijado = b1.id
        db.add_all([ChatReaccion(mensaje_id=b1.id, usuario_id=d2, emoji="👍"), ChatLeido(grupo_id=g1.id, usuario_id=e, ultimo_id=a2.id),
                    ChatLeido(grupo_id=g2.id, usuario_id=e, ultimo_id=b1.id, silenciado=True),
                    ChatLeido(grupo_id=g2.id, usuario_id=d2, ultimo_id=b2.id)])
        db.commit()
        ids = (g1.id, g2.id, b1.id, b2.id, a2.id)
        clave = b1.foto_clave
        queda, absorbida = db.get(Usuario, d), db.get(Usuario, d2)
        fusion.fusionar(db, queda, absorbida, "admin", por_admin=True)
    g1, g2, b1, b2, a2 = ids
    with m.ctx.sesiones() as db:
        assert db.get(Grupo, g2) is None and db.get(Grupo, g1).chat_fijado == b1       # one container, the pin passed
        assert [x.grupo_id for x in db.scalars(sa.select(ChatMensaje))] == [g1] * 4
        moved = db.get(ChatMensaje, b1)
        assert moved.foto_clave == f"{g2}/{clave}" and db.get(ChatMensaje, b2).respuesta_a == b1
        assert fotos_chat.leer(m.ctx.settings, g1, moved.foto_clave) is not None       # the photo still opens
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatReaccion).where(ChatReaccion.mensaje_id == b1)) == 1
        marca = db.scalar(sa.select(ChatLeido).where(ChatLeido.grupo_id == g1, ChatLeido.usuario_id == e))
        assert marca.ultimo_id == b2 - 1 and marca.silenciado is True                  # Elena had not read the last message of the second one
        assert db.scalar(sa.select(ChatLeido).where(ChatLeido.grupo_id == g1, ChatLeido.usuario_id == d)) is not None
        from web import chat
        chat.borrar_mensaje(db, moved)                                                 # deleting it removes the object from its real folder
        db.commit()
    assert fotos_chat.leer(m.ctx.settings, g1, f"{g2}/{clave}") is None


def test_photo_keys_with_a_folder_are_validated_strictly():
    assert fotos_chat._nombre(5, "abc_-9") == "chat/5/abc_-9.jpg"
    assert fotos_chat._nombre(5, "12/abc_-9") == "chat/12/abc_-9.jpg"
    for malo in ("../x", "1/../x", "a/b/c", "1//x", "x y", "", "1/", "/x", "..", "12/ab.c"):
        with pytest.raises(ValueError):
            fotos_chat._nombre(5, malo)


def test_a_group_mate_keeps_their_photo_while_a_request_waits(m):
    """The row turned into initials the moment the request was sent. A stranger still shows none: their photo is not visible yet."""
    from web.modelos import FotoPerfil
    dani = fuera(m, "Dani")
    with m.ctx.sesiones() as db:
        db.add_all([FotoPerfil(usuario_id=u, tipo="image/png", contenido=b"x", huella=f"h{u}") for u in (*m.ids.values(),) if u is not None])
        db.commit()
    rel(m, "Ana", "pedir", "Beto")
    rel(m, "Ana", "pedir", "Dani")
    enviadas = {p["id"]: p["foto"] for p in m.cl["Ana"].get("/api/amigos").json()["enviadas"]}
    assert enviadas[m.ids["Beto"]] and enviadas[dani] is None
    assert m.cl["Ana"].get(enviadas[m.ids["Beto"]]).status_code == 200
    recibidas = m.cl["Beto"].get("/api/amigos").json()["solicitudes"]
    assert recibidas[0]["foto"] and m.cl["Beto"].get(recibidas[0]["foto"]).status_code == 200


def test_the_spinner_wins_over_the_touch_area():
    from pathlib import Path
    css = (Path(__file__).resolve().parents[1] / "site" / "componentes.css").read_text()
    area, giro = css.index(".boton.chico::after"), css.index(".en-espera.en-espera::after { inset: calc(50% - 8px)")
    assert giro > area   # same pseudo-element: without this the small buttons drew it in the corner
