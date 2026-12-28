"""Chat like WhatsApp, phase 1 (docs/PLAN_CHAT_WHATSAPP.md): quoted replies, edit, pin, one reaction per person, albums, search, typing, changes."""
import io
from datetime import timedelta

import sqlalchemy as sa
from PIL import Image

from ayudas import csrf_de, liga, post_grupos as post, sesion_grupos, tres, uid_de
from web import avisos, chat
from web.modelos import ChatMensaje, ChatReaccion, Grupo, Reporte, ahora


def png() -> bytes:
    b = io.BytesIO()
    Image.new("RGB", (40, 20), (0, 0, 255)).save(b, "PNG")
    return b.getvalue()


def enviar(cl, gid, texto="hola", foto=None, **extra):
    data = {"texto": texto, "csrf": csrf_de(cl.get("/grupos/nuevo").text), **extra}
    return cl.post(f"/api/grupos/{gid}/chat", data=data, files={"foto": ("f.png", foto)} if foto else None)


def leer(cl, gid, **q):
    r = cl.get(f"/api/grupos/{gid}/chat", params=q)
    assert r.status_code == 200, r.text
    return r.json()


def cuatro(web_ctx, tmp_path):
    """a (admin), b and c in a group; d is a stranger."""
    web_ctx.settings.fotos_dir = str(tmp_path)
    a, b, d, gid = tres(web_ctx)
    c = d   # `tres` leaves the third one outside: join them
    post(c, f"/grupos/unirse/{liga(a, gid)}")
    with web_ctx.sesiones() as db:
        db.query(ChatMensaje).delete()
        db.commit()
    return a, b, c, sesion_grupos(web_ctx, "d@x.com"), gid


def reportar(cl, mid):
    return post(cl, "/api/reportes", tipo="chat_mensaje", id=str(mid), motivo="ofensivo")


def bloquear(cl, uid):
    return post(cl, "/api/bloqueos", id=str(uid))


def test_reply_contract(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    orig = enviar(a, gid, "x" * 200).json()
    r = enviar(b, gid, "respondo", respuesta_a=str(orig["id"]))
    assert r.status_code == 200
    j = r.json()
    ua = uid_de(web_ctx, "a@x.com")
    assert j["respuesta"]["id"] == orig["id"] and j["respuesta"]["yo"] is False and j["respuesta"]["autor"]["id"] == ua
    assert len(j["respuesta"]["texto"]) == 120 and j["respuesta"]["foto"] is False and j["respuesta"]["borrado"] is False
    assert "respuesta" not in orig
    foto = enviar(a, gid, "", png()).json()
    r2 = enviar(b, gid, "bonita", respuesta_a=str(foto["id"])).json()
    assert r2["respuesta"]["foto"] is True and r2["respuesta"]["texto"] == ""
    assert leer(a, gid)["mensajes"][1]["respuesta"]["yo"] is True   # the original is a's own
    # bad quotes
    for malo in ("abc", "99999", "-1"):
        assert enviar(b, gid, "x", respuesta_a=malo).status_code == 400
    assert enviar(b, gid, "x", respuesta_a=malo).json()["codigo"] == "respuesta"
    post(a, f"/api/grupos/{gid}/chat/{orig['id']}/borrar")
    assert enviar(b, gid, "x", respuesta_a=str(orig["id"])).status_code == 400   # deleted
    viejo = leer(b, gid)["mensajes"][1]["respuesta"]
    assert viejo["borrado"] is True and viejo["texto"] == "" and viejo["autor"] is None
    # from another group / automatic line
    with web_ctx.sesiones() as db:
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "corrida", "km": 5}, clave="k1"))
        otro = Grupo(nombre="otro")
        db.add(otro)
        db.flush()
        ajeno = ChatMensaje(grupo_id=otro.id, autor_id=ua, tipo="persona", texto="otro grupo")
        db.add(ajeno)
        db.commit()
        auto_id = db.scalar(sa.select(ChatMensaje.id).where(ChatMensaje.clave == "k1"))
        ajeno_id = ajeno.id
    assert enviar(b, gid, "x", respuesta_a=str(auto_id)).status_code == 400
    assert enviar(b, gid, "x", respuesta_a=str(ajeno_id)).status_code == 400


def test_reply_to_hidden_original_has_no_text_or_name(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    ub = uid_de(web_ctx, "b@x.com")
    mb = enviar(b, gid, "secreto de b").json()
    reply_a = enviar(a, gid, "te cito", respuesta_a=str(mb["id"])).json()
    assert reply_a["respuesta"]["texto"] == "secreto de b"
    reply_c = enviar(c, gid, "yo también", respuesta_a=str(mb["id"])).json()
    # c reports b's message: for c the quote is hidden, for others it is not
    assert reportar(c, mb["id"]).status_code == 200
    for m in leer(c, gid)["mensajes"]:
        if m["id"] == reply_c["id"]:
            assert m["respuesta"] == {"id": mb["id"], "oculto": True}
    assert leer(a, gid)["mensajes"][1]["respuesta"]["texto"] == "secreto de b"
    # a blocks b: a's quote of b is hidden both ways
    assert bloquear(a, ub).status_code == 200
    ids = {m["id"]: m for m in leer(a, gid)["mensajes"]}
    assert ids[reply_a["id"]]["respuesta"] == {"id": mb["id"], "oculto": True}
    assert mb["id"] not in ids
    assert reply_a["id"] not in {m["id"] for m in leer(b, gid)["mensajes"]}   # the blocked side no longer sees a's lines
    assert enviar(a, gid, "x", respuesta_a=str(mb["id"])).status_code == 400


def test_edit_rules(web_ctx, tmp_path, monkeypatch):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    llamadas = []
    monkeypatch.setattr(avisos, "chat_mensaje", lambda *x, **k: llamadas.append(1))
    m = enviar(a, gid, "hola").json()
    llamadas.clear()
    assert "editable_hasta" in m and "editado" not in m
    assert "editable_hasta" not in leer(b, gid)["mensajes"][0]
    url = f"/api/grupos/{gid}/chat/{m['id']}/editar"
    assert post(b, url, texto="hackeo").status_code == 403
    assert post(d, url, texto="hackeo").status_code == 404
    assert post(a, url, texto="   ").status_code == 400
    assert post(a, url, texto="x" * 501).json()["codigo"] == "largo"
    r = post(a, url, texto="  hola, mundo ")
    assert r.status_code == 200 and r.json()["texto"] == "hola, mundo" and r.json()["editado"] is True
    assert leer(b, gid)["mensajes"][0]["editado"] is True and llamadas == []
    sin_cambio = enviar(a, gid, "igual").json()
    assert "editado" not in post(a, f"/api/grupos/{gid}/chat/{sin_cambio['id']}/editar", texto="igual").json()
    # mentions are validated as on send: a stranger's token becomes plain text
    ud = uid_de(web_ctx, "d@x.com")
    assert post(a, url, texto=f"hola @{{{ud}}}").json()["texto"] == f"hola @{ud}"
    # 15 minutes
    monkeypatch.setattr(chat, "ahora", lambda: ahora() + timedelta(minutes=16))
    r = post(a, url, texto="tarde")
    assert r.status_code == 400 and r.json()["codigo"] == "tarde"
    assert "editable_hasta" not in leer(a, gid)["mensajes"][0]


def test_edit_photo_may_end_without_text_and_reported_cannot_change(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    f = enviar(a, gid, "con foto", png()).json()
    r = post(a, f"/api/grupos/{gid}/chat/{f['id']}/editar", texto="")
    assert r.status_code == 200 and r.json()["texto"] is None and r.json()["foto"]
    t = enviar(a, gid, "solo texto").json()
    assert post(a, f"/api/grupos/{gid}/chat/{t['id']}/editar", texto="").status_code == 400
    assert reportar(b, t["id"]).status_code == 200
    r = post(a, f"/api/grupos/{gid}/chat/{t['id']}/editar", texto="cambio")
    assert r.status_code == 400 and r.json()["codigo"] == "no_puedes"
    with web_ctx.sesiones() as db:   # once the report is closed it can be edited again
        db.execute(sa.update(Reporte).values(estado="descartado"))
        db.commit()
    assert post(a, f"/api/grupos/{gid}/chat/{t['id']}/editar", texto="cambio").status_code == 200


def test_pin(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    m1, m2 = enviar(a, gid, "uno").json(), enviar(b, gid, "dos").json()
    assert leer(c, gid)["fijado"] is None
    assert post(d, f"/api/grupos/{gid}/chat/{m1['id']}/fijar", fijar="1").status_code == 404
    r = post(c, f"/api/grupos/{gid}/chat/{m1['id']}/fijar", fijar="1").json()
    assert r["fijado"]["id"] == m1["id"] and r["fijado"]["texto"] == "uno" and r["fijado"]["yo"] is False
    assert set(r["fijado"]) == {"id", "yo", "autor", "texto", "foto"}
    assert leer(a, gid)["fijado"]["yo"] is True
    assert post(b, f"/api/grupos/{gid}/chat/{m2['id']}/fijar", fijar="1").json()["fijado"]["id"] == m2["id"]   # one per group
    assert post(b, f"/api/grupos/{gid}/chat/{m2['id']}/fijar", fijar="0").json() == {"fijado": None}
    post(b, f"/api/grupos/{gid}/chat/{m1['id']}/fijar", fijar="1")
    assert post(b, f"/api/grupos/{gid}/chat/{m2['id']}/fijar", fijar="0").json()["fijado"]["id"] == m1["id"]   # not the pinned one: no-op
    # reported by c: hidden for c only
    reportar(c, m1["id"])
    assert leer(c, gid)["fijado"] is None and leer(b, gid)["fijado"]["id"] == m1["id"]
    # deleting the message clears the pin
    post(a, f"/api/grupos/{gid}/chat/{m1['id']}/borrar")
    assert leer(b, gid)["fijado"] is None
    with web_ctx.sesiones() as db:
        assert db.get(Grupo, gid).chat_fijado is None


def test_pin_hidden_when_author_blocked(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    m1 = enviar(b, gid, "de b").json()
    post(a, f"/api/grupos/{gid}/chat/{m1['id']}/fijar", fijar="1")
    bloquear(a, uid_de(web_ctx, "b@x.com"))
    assert leer(a, gid)["fijado"] is None and leer(c, gid)["fijado"]["id"] == m1["id"]


def test_one_reaction_per_person_and_who(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    m = enviar(a, gid, "hola").json()
    url = f"/api/grupos/{gid}/chat/{m['id']}/reaccion"
    emojis = leer(a, gid)["emojis"]
    post(b, url, emoji=emojis[0])
    post(c, url, emoji=emojis[0])
    r = post(b, url, emoji=emojis[1]).json()   # replaces b's reaction
    assert [(x["emoji"], x["n"], x["mia"]) for x in r["reacciones"]] == [(emojis[0], 1, False), (emojis[1], 1, True)]
    quien = r["reacciones"][1]["quien"]
    assert quien == [{"id": uid_de(web_ctx, "b@x.com"), "nombre": quien[0]["nombre"], "yo": True, "foto": None}]
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatReaccion).where(ChatReaccion.usuario_id == uid_de(web_ctx, "b@x.com"))) == 1
    assert post(b, url, emoji=emojis[1]).json()["reacciones"][0]["quien"][0]["id"] == uid_de(web_ctx, "c@x.com")   # same emoji takes it off
    bloquear(a, uid_de(web_ctx, "c@x.com"))
    assert leer(a, gid)["mensajes"][0]["reacciones"] == []   # c's reaction is hidden for a, names too


def test_changes_feed(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    m1, m2, m3 = (enviar(a, gid, t).json() for t in ("uno", "dos", "tres"))
    j = leer(b, gid)
    reloj, tope = j["reloj"], m3["id"]
    assert "cambios" not in j and leer(b, gid, despues=tope, cambios=reloj)["cambios"] == []
    post(a, f"/api/grupos/{gid}/chat/{m1['id']}/editar", texto="uno!")
    post(c, f"/api/grupos/{gid}/chat/{m2['id']}/reaccion", emoji=j["emojis"][0])
    post(a, f"/api/grupos/{gid}/chat/{m3['id']}/borrar")
    r = leer(b, gid, despues=tope, cambios=reloj)
    por_id = {m["id"]: m for m in r["cambios"]}
    assert por_id[m1["id"]]["texto"] == "uno!" and por_id[m1["id"]]["editado"] is True
    assert por_id[m2["id"]]["reacciones"][0]["n"] == 1 and por_id[m3["id"]]["borrado"] is True
    assert len(r["mensajes"]) == 0
    assert leer(b, gid, despues=m1["id"], cambios=reloj)["cambios"] == [por_id[m1["id"]]]   # ids above `despues` are not changes
    assert b.get(f"/api/grupos/{gid}/chat", params={"despues": tope, "cambios": "basura"}).status_code == 400
    # a reported message that changed stays hidden for the reporter; a blocked author's too
    reportar(b, m1["id"])
    assert m1["id"] not in {m["id"] for m in leer(b, gid, despues=tope, cambios=reloj)["cambios"]}
    bloquear(b, uid_de(web_ctx, "c@x.com"))
    assert m2["id"] in {m["id"] for m in leer(b, gid, despues=tope, cambios=reloj)["cambios"]}   # b blocked c, but m2 is a's: still there
    mc = enviar(c, gid, "de c").json()
    post(a, f"/api/grupos/{gid}/chat/{mc['id']}/borrar")   # admin deletion
    assert mc["id"] not in {m["id"] for m in leer(b, gid, despues=mc["id"] + 1, cambios=reloj)["cambios"]}   # hidden: c is blocked by b
    assert any(m["id"] == mc["id"] and m["borrado"] for m in leer(a, gid, despues=mc["id"] + 1, cambios=reloj)["cambios"])


def test_changes_cover_moderation_delete_deleted_auto_and_account(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    m1, m2 = enviar(b, gid, "uno").json(), enviar(b, gid, "dos").json()
    ua = uid_de(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        db.add(ChatMensaje(grupo_id=gid, autor_id=ua, tipo="auto", dato={"tipo": "entro"}, clave="k9"))
        db.commit()
        auto_id = db.scalar(sa.select(ChatMensaje.id).where(ChatMensaje.clave == "k9"))
    tope = auto_id
    reloj = leer(c, gid)["reloj"]
    with web_ctx.sesiones() as db:
        chat.borrar_mensaje(db, db.get(ChatMensaje, m1["id"]))   # what the moderation queue calls
        db.commit()
    post(a, f"/api/grupos/{gid}/chat/{auto_id}/borrar")
    r = {m["id"]: m for m in leer(c, gid, despues=tope, cambios=reloj)["cambios"]}
    assert r[m1["id"]]["borrado"] is True and r[auto_id] == {"id": auto_id, "tipo": "auto", "borrado": True}
    from web import grupos
    reloj = leer(c, gid)["reloj"]
    with web_ctx.sesiones() as db:
        grupos.quitar_de_todos(db, uid_de(web_ctx, "b@x.com"))
        db.commit()
    r = {m["id"]: m for m in leer(c, gid, despues=tope, cambios=reloj)["cambios"]}
    assert r[m2["id"]]["borrado"] is True


def test_album_limits_and_single_push(web_ctx, tmp_path, monkeypatch):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    llamadas = []
    monkeypatch.setattr(avisos, "chat_mensaje", lambda *x, **k: llamadas.append(1))
    alb = "album-0001"
    primera = enviar(a, gid, "viaje", png(), album=alb).json()
    assert primera["album"] == alb and len(llamadas) == 1
    for _ in range(9):
        assert enviar(a, gid, "", png(), album=alb).status_code == 200
    assert len(llamadas) == 1   # only the first photo notifies
    r = enviar(a, gid, "", png(), album=alb)
    assert r.status_code == 400 and r.json()["codigo"] == "album"   # 11th
    assert enviar(b, gid, "", png(), album=alb).json()["codigo"] == "album"   # someone else's album
    assert enviar(a, gid, "", png(), album="corto").json()["codigo"] == "album"
    assert enviar(a, gid, "", png(), album="a" * 37).status_code == 400
    assert enviar(a, gid, "", png(), album="no valido!!").status_code == 400
    assert "album" not in enviar(a, gid, "sin foto", album="album-0002").json()   # an album needs a photo
    assert "album" not in enviar(a, gid, "foto suelta", png()).json()


def test_search(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    ub = uid_de(web_ctx, "b@x.com")
    nombre_b = leer(a, gid)["miembros"][0]["nombre"]
    m1 = enviar(a, gid, "Corrimos en Canción de mañana").json()
    m2 = enviar(b, gid, "cancion nueva").json()
    m3 = enviar(a, gid, f"hola @{{{ub}}} ¿vamos?").json()
    borrado = enviar(a, gid, "cancion borrada").json()
    post(a, f"/api/grupos/{gid}/chat/{borrado['id']}/borrar")
    with web_ctx.sesiones() as db:
        db.add(ChatMensaje(grupo_id=gid, autor_id=None, tipo="auto", dato={"tipo": "ciudad", "lugar": "cancion"}, clave="kk"))
        db.commit()
    ids = lambda cl, q: [x["id"] for x in cl.get(f"/api/grupos/{gid}/chat/buscar", params={"q": q}).json()["resultados"]]   # noqa: E731
    assert ids(c, "CANCIÓN") == [m2["id"], m1["id"]]   # newest first, accents and case ignored; the auto line and the deleted one do not match
    assert ids(c, f"hola @{nombre_b.upper()}") == [m3["id"]]   # mention as people see it
    assert ids(c, "c") == [] and ids(c, " ") == [] and ids(c, "zzz") == []
    assert d.get(f"/api/grupos/{gid}/chat/buscar", params={"q": "cancion"}).status_code == 404
    assert "creado" in c.get(f"/api/grupos/{gid}/chat/buscar", params={"q": "cancion"}).json()["resultados"][0]
    reportar(c, m2["id"])
    assert ids(c, "cancion") == [m1["id"]]
    bloquear(c, uid_de(web_ctx, "a@x.com"))
    assert ids(c, "cancion") == []


def test_typing_state(web_ctx, tmp_path):
    t = [100.0]
    tipo = chat.Typing(clock=lambda: t[0], tope=3)
    tipo.marcar(1, 7)
    t[0] += 6.9
    assert tipo.quienes(1) == [7]
    t[0] += 0.2
    assert tipo.quienes(1) == []
    for u in range(5):   # bounded: the oldest marks go first
        tipo.marcar(1, u)
    assert tipo.quienes(1) == [2, 3, 4]
    tipo.quitar(1, 3)
    assert tipo.quienes(1) == [2, 4]

    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    reloj = [500.0]
    web_ctx.app.state.escribiendo = chat.Typing(clock=lambda: reloj[0])
    assert leer(b, gid)["escribiendo"] == []
    leer(a, gid, despues=0, escribiendo=1)
    j = leer(b, gid, despues=0)
    assert len(j["escribiendo"]) == 1
    assert leer(a, gid)["escribiendo"] == []   # not myself
    reloj[0] += 8
    assert leer(b, gid)["escribiendo"] == []   # expired
    leer(a, gid, previa=1, escribiendo=1)
    assert leer(b, gid)["escribiendo"] == []   # `previa` never marks
    assert d.get(f"/api/grupos/{gid}/chat", params={"escribiendo": 1}).status_code == 404   # members only
    leer(a, gid, escribiendo=1)
    bloquear(b, uid_de(web_ctx, "a@x.com"))
    assert leer(b, gid)["escribiendo"] == [] and len(leer(c, gid)["escribiendo"]) == 1
    enviar(a, gid, "ya")
    assert leer(c, gid)["escribiendo"] == []   # sending clears it


def test_jump_to_old_message(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    with web_ctx.sesiones() as db:
        filas = [ChatMensaje(grupo_id=gid, autor_id=uid_de(web_ctx, "a@x.com"), tipo="persona", texto=f"m{i}") for i in range(70)]
        db.add_all(filas)
        db.commit()
        ids = [f.id for f in filas]
    j = leer(b, gid)
    assert len(j["mensajes"]) == 50 and j["anteriores"] is True
    r = leer(b, gid, antes=j["mensajes"][0]["id"], hasta=ids[2])
    assert [m["id"] for m in r["mensajes"]] == ids[2:20] and r["anteriores"] is True   # ids[0:2] are still older
    r = leer(b, gid, antes=ids[10], hasta=ids[0])
    assert r["anteriores"] is False and len(r["mensajes"]) == 10


def test_old_keys_stay(web_ctx, tmp_path):
    a, b, c, d, gid = cuatro(web_ctx, tmp_path)
    enviar(a, gid, "hola")
    j = leer(b, gid)
    assert {"mensajes", "miembros", "anteriores", "silenciado", "yo", "emojis", "max", "leido"} <= set(j)
    assert {"reloj", "fijado", "escribiendo"} <= set(j)
    assert set(j["mensajes"][0]) == {"id", "tipo", "yo", "autor", "texto", "borrado", "creado", "reacciones", "puede_borrar"}
