"""Second security sweep (2026-12-27): sign-up codes, what removing a way in must cut, merged accounts, absurd dates."""
import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from ayudas import codigo_de, crear_usuario, csrf_de, listo, post
from web import auth, fusion, permisos, plan_vivo, registro_nuevo
from web.modelos import Bloqueo, ClienteOAuth, Coach, CorreoCuenta, RegistroPendiente, TokenOAuth, Usuario, ahora


def _browser(ctx):
    return TestClient(ctx.app, base_url="https://ahilallevas.test", follow_redirects=False)


def _code(cl, correo, code):
    return cl.post("/entrar/codigo", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": correo, "codigo": code})


def test_a_stranger_can_neither_replace_nor_spend_the_sign_up_code(web_ctx):
    me, stranger, no_cookie = _browser(web_ctx), _browser(web_ctx), _browser(web_ctx)
    post(me, "/entrar", correo="nueva@gmail.com")
    code = codigo_de(web_ctx)
    post(stranger, "/entrar", correo="nueva@gmail.com")
    for cl in (stranger, no_cookie):
        for _ in range(registro_nuevo.INTENTOS + 1):
            assert _code(cl, "nueva@gmail.com", "000000").status_code == 400
    r = _code(me, "nueva@gmail.com", code)
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")


def test_sign_up_codes_are_capped_per_day_and_open_in_another_browser(web_ctx):
    with web_ctx.sesiones() as db:
        for i in range(auth.CODIGOS_POR_DIA):
            db.add(RegistroPendiente(metodo="correo", correo="n@gmail.com", expira=ahora(), creado=ahora() - auth.timedelta(hours=2 + i)))
        db.commit()
        assert registro_nuevo.pedir_codigo(db, "k", "n@gmail.com") is None
        code = registro_nuevo.pedir_codigo(db, "k", "otra@gmail.com", navegador="a" * 20)
        assert registro_nuevo.gastar_codigo(db, "k", "otra@gmail.com", code, navegador="b" * 20)


def test_one_place_cannot_use_up_all_the_codes_of_an_address(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    for _ in range(auth.LIGAS_POR_HORA + 3):
        post(_browser(web_ctx), "/entrar", correo="a@x.com")   # a new browser every time, the same IP
    assert len(web_ctx.enviados) == auth.LIGAS_POR_HORA - 1
    with web_ctx.sesiones() as db:
        assert auth.crear_codigo(db, "k", db.scalar(sa.select(Usuario).where(Usuario.correo == "a@x.com"))) is not None   # one left for the owner


def test_an_ipv6_home_counts_as_one():
    assert auth.una_por_casa("2001:db8:1:2:aaaa::1") == auth.una_por_casa("2001:db8:1:2:bbbb::9") != auth.una_por_casa("2001:db8:1:3::1")
    assert auth.una_por_casa("203.0.113.7") == auth.una_por_casa("::ffff:203.0.113.7") == "203.0.113.7"
    assert auth.una_por_casa("testclient") == "testclient" and auth.una_por_casa("") == ""


def test_removing_an_email_kills_the_undo_link_and_the_connected_ais(web_ctx):
    a, cl = listo(web_ctx, "keep@x.com")
    b = crear_usuario(web_ctx, "old@work.com")
    with web_ctx.sesiones() as db:
        token = fusion.fusionar(db, db.get(Usuario, a), db.get(Usuario, b), "correo", settings=web_ctx.settings).token
        fila = db.query(CorreoCuenta).filter_by(correo="old@work.com").one().id
        db.add(ClienteOAuth(client_id="c", nombre="IA", redirect_uris=["https://x.com/cb"]))
        db.flush()
        for uid in (a, b):
            db.add(TokenOAuth(client_id="c", usuario_id=uid, acceso_hash=f"t{uid}", refresh_hash=f"r{uid}", expira_acceso=ahora(), expira_refresh=ahora()))
        db.commit()
        assert fusion.fusion_por_token(db, token) is not None
    r = cl.post("/cuenta/formas/quitar", data={"csrf": csrf_de(cl.get("/cuenta/formas").text), "id": str(fila)}, follow_redirects=False)
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert fusion.fusion_por_token(db, token) is None
        assert db.scalars(sa.select(TokenOAuth.usuario_id)).all() == [b]


def test_a_coach_loses_the_account_that_was_merged_away(web_ctx):
    coach, a, b = (crear_usuario(web_ctx, c) for c in ("coach@x.com", "a@x.com", "b@x.com"))
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=b, coach_id=coach))
        db.commit()
        yo = db.get(Usuario, coach)
        assert permisos.puede_editar(db, yo, b)
        fusion.fusionar(db, db.get(Usuario, a), db.get(Usuario, b), "correo", settings=web_ctx.settings)
        assert not permisos.puede_ver(db, db.get(Usuario, coach), b)


@pytest.mark.parametrize("desde, hasta", [("2026-12-01", "9999-12-31"), ("0001-01-01", None)])
def test_an_event_with_an_absurd_date_is_refused(desde, hasta):
    with pytest.raises(ValueError):
        plan_vivo.agregar_evento({}, "viaje" if hasta else "lesion", desde, hasta)


def test_giving_access_to_a_coach_tells_little_and_respects_a_block(web_ctx):
    uid, cl = listo(web_ctx, "a@x.com")
    coach, other = crear_usuario(web_ctx, "main.secret@x.com"), crear_usuario(web_ctx, "blocked@x.com")
    with web_ctx.sesiones() as db:
        db.add(CorreoCuenta(usuario_id=coach, correo="extra@x.com"))
        db.add(Bloqueo(bloqueador_id=other, bloqueado_id=uid))
        db.commit()
    dar = lambda c: cl.post("/coach/dar", data={"csrf": csrf_de(cl.get("/coach").text), "correo": c}, follow_redirects=False)   # noqa: E731
    assert dar("extra@x.com").status_code == 303 == dar("blocked@x.com").status_code
    page = cl.get("/coach").text
    assert "main.secret" not in page and "m•••@x.com" in page
    with web_ctx.sesiones() as db:
        assert db.scalars(sa.select(Coach.coach_id)).all() == [coach]
    assert [dar(f"n{i}@x.com").status_code for i in range(9)][-2:] == [303, 429]


def test_the_invitation_of_a_suspended_person_is_gone(web_ctx):
    from datetime import timedelta

    from web import invitaciones_persona as ip
    from web.modelos import Grupo, InvitacionPersona
    a, b = crear_usuario(web_ctx, "a@x.com"), crear_usuario(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=a)
        db.add(g)
        db.flush()
        inv = InvitacionPersona(grupo_id=g.id, de_id=a, para_id=b, creada=ahora(), vence=ahora() + timedelta(days=5))
        db.add(inv)
        db.commit()
        yo = db.get(Usuario, b)
        assert ip.pendientes_de(db, yo) and ip.cuantas_pendientes(db, yo) == 1 and ip.propia_pendiente(db, yo, inv.id)
        db.get(Usuario, a).suspendido = ahora()
        db.commit()
        assert ip.pendientes_de(db, yo) == [] and ip.cuantas_pendientes(db, yo) == 0 and ip.propia_pendiente(db, yo, inv.id) is None


def test_names_are_one_plain_line():
    from web.clean_text import one_line
    assert one_line("Ana\n\nAhí la Llevas:\tentra") == "Ana Ahí la Llevas: entra"
    assert one_line("\u202eanA\u200b\ufeff") == "anA" and one_line("\u200b \u200d") == "" and one_line(None) == ""
    assert one_line("Los 👨‍👩‍👧 Ñandú") == "Los 👨‍👩‍👧 Ñandú" and len(one_line("x" * 99)) == 60
