"""The first-start welcome (`/empezar`, web/empezar.py): who sees it, what it ends with and where each answer goes."""
from tests.ayudas import codigo_de, con_codigo, crear, crear_usuario, csrf_de, dar, entrar, liga, listo, post, sesion_grupos
from web import grupos, oauth
from web.modelos import Consentimiento, MiembroGrupo, Usuario
from web.privacidad import VERSION_AVISO


def person(ctx, email="n@x.com", pending=True, complete=True):
    uid = crear_usuario(ctx, email)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).bienvenida_pendiente = pending
        if complete:
            db.add(Consentimiento(usuario_id=uid, version_aviso=VERSION_AVISO))
        db.commit()
    return uid, entrar(ctx, ctx.cliente(), email)


def pending(ctx, uid):
    with ctx.sesiones() as db:
        return db.get(Usuario, uid).bienvenida_pendiente


def answer(client, **fields):
    token = csrf_de(client.get("/empezar").text)
    return client.post("/empezar", data={"csrf": token, **fields})


def location(response):
    assert response.status_code == 303, response.text
    return response.headers["location"]


def invited(ctx, client):
    """`client` opens a group invitation: the link stays in its cookie. Returns (group id, link path)."""
    owner = sesion_grupos(ctx, "owner@x.com")
    group_id = crear(owner)
    path = f"/grupos/unirse/{liga(owner, group_id)}"
    client.cookies.set(oauth.COOKIE_VOLVER, path, domain="ahilallevas.test", path="/")
    return group_id, path


def test_existing_account_never_sees_it(web_ctx):
    _, client = person(web_ctx, pending=False)
    assert client.get("/").status_code == 200
    assert location(client.get("/empezar")) == "/"


def test_inicio_sends_a_new_account_to_the_welcome_after_the_profile(web_ctx):
    _, client = person(web_ctx, complete=False)
    assert location(client.get("/")) == "/perfil"
    _, client = person(web_ctx, "m@x.com")
    assert location(client.get("/")) == "/empezar"


def test_question_screen(web_ctx):
    uid, client = person(web_ctx)
    html = client.get("/empezar").text
    assert "¿Qué quieres hacer primero?" in html and 'value="amigos"' in html and 'value="solo"' in html
    assert "Unirme" not in html
    assert pending(web_ctx, uid) is True


def test_english_texts(web_ctx):
    _, client = person(web_ctx)
    html = client.get("/empezar", headers={"Accept-Language": "en"}).text
    assert "What do you want to do first?" in html and "empezar." not in html.replace("/estaticos/empezar.", "")


def test_each_answer_turns_it_off_and_goes_to_its_place(web_ctx):
    cases = {"amigos": "/grupos/nuevo", "solo": "/#viaje/mio", "ver": "/", "https://evil.example": "/"}
    for number, (wish, destination) in enumerate(cases.items()):
        uid, client = person(web_ctx, f"n{number}@x.com")
        assert location(answer(client, quiero=wish)) == destination
        assert pending(web_ctx, uid) is False


def test_post_needs_csrf(web_ctx):
    uid, client = person(web_ctx)
    assert client.post("/empezar", data={"quiero": "ver"}).status_code == 403
    assert pending(web_ctx, uid) is True


def test_no_session_goes_to_sign_in(web_ctx):
    client = web_ctx.cliente()
    assert location(client.get("/empezar")) == "/entrar"
    assert location(client.get("/empezar?otra=1")) == "/entrar"


def test_invitation_replaces_the_question_and_joins(web_ctx):
    uid, client = person(web_ctx)
    group_id, path = invited(web_ctx, client)
    assert location(client.get("/")) == "/empezar"
    html = client.get("/empezar").text
    assert "Ana te invita a Los Fieras" in html and "Unirme" in html and "¿Qué quieres hacer primero?" not in html
    assert location(answer(client)) == "/"
    assert location(client.get("/")) == f"{path}?auto=1"
    client.get(f"{path}?auto=1")
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).filter_by(grupo_id=group_id, usuario_id=uid).count() == 1


def test_full_group_asks_the_question(web_ctx, monkeypatch):
    _, client = person(web_ctx)
    invited(web_ctx, client)
    monkeypatch.setattr(grupos, "MAX_MIEMBROS", 1)
    html = client.get("/empezar").text
    assert "¿Qué quieres hacer primero?" in html and "Unirme" not in html
    assert location(answer(client, quiero="amigos")) == "/grupos/nuevo"   # the answer counts: the full group is not where it leads


def test_seeing_it_again_changes_nothing(web_ctx):
    for email, flag in (("n@x.com", False), ("m@x.com", True)):
        uid, client = person(web_ctx, email, pending=flag)
        response = client.get("/empezar?otra=1")
        assert response.status_code == 200
        assert "Listo" in response.text and "¿Qué quieres hacer primero?" not in response.text and 'action="/empezar"' not in response.text
        assert pending(web_ctx, uid) is flag


def sign_up(ctx, client, email):
    post(client, "/entrar", correo=email)
    url = location(con_codigo(client, email, codigo_de(ctx)))
    token = csrf_de(client.get(url).text)
    client.post(url + "/crear", data={"csrf": token})
    with ctx.sesiones() as db:
        return db.query(Usuario).filter_by(correo=email).one()


def test_real_sign_up_turns_it_on(web_ctx):
    user = sign_up(web_ctx, web_ctx.cliente(), "brand.new@x.com")
    assert user.bienvenida_pendiente is True


def test_signing_in_to_an_existing_account_leaves_it_off(web_ctx):
    uid = crear_usuario(web_ctx, "old@x.com")
    entrar(web_ctx, web_ctx.cliente(), "old@x.com")
    assert pending(web_ctx, uid) is False


def test_settings_offers_to_see_it_again_only_on_ones_own(web_ctx):
    athlete_id, athlete = listo(web_ctx, "athlete@x.com")
    _, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    dar(athlete, "coach@x.com")
    assert 'href="/empezar?otra=1"' in athlete.get("/ajustes").text
    other = coach.get(f"/a/{athlete_id}/ajustes")
    assert other.status_code == 200 and "/empezar" not in other.text
    _, without_plan = person(web_ctx, pending=False)
    assert 'href="/empezar?otra=1"' in without_plan.get("/ajustes").text
