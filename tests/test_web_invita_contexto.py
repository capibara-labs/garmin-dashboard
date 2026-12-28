"""Sign-up through a group invitation keeps saying who invites and to which group; the name step proposes a handle."""
from tests.ayudas import crear, liga, sesion_grupos
from tests.test_web_cuenta_nueva import con_correo, responder
from web import usuario_nombre
from web.modelos import Usuario


def test_landing_names_inviter_and_group_through_the_steps(web_ctx):
    a = sesion_grupos(web_ctx, "dueno@x.com")
    token = liga(a, crear(a, "Los Ancona"))
    cl = web_ctx.cliente()
    assert cl.get(f"/grupos/unirse/{token}").status_code == 303
    page = cl.get("/entrar").text
    assert "te invita al grupo «Los Ancona»" in page and "Ana te invita" in page
    assert "Prueba" not in page.split("te invita")[0][-40:]   # first name only, never the surname
    url = con_correo(web_ctx, cl, "invitado@x.com")
    assert "te invita al grupo «Los Ancona»" in cl.get(url).text
    responder(cl, url, "crear")
    assert "te invita al grupo «Los Ancona»" in cl.get("/perfil").text


def test_no_invitation_no_line(web_ctx):
    assert "te invita" not in web_ctx.cliente().get("/entrar").text


def test_handle_suggestion_follows_the_name(web_ctx):
    a = sesion_grupos(web_ctx, "dueno@x.com")
    from tests.ayudas import crear_usuario
    crear_usuario(web_ctx, "otro@x.com")
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo="otro@x.com").update({"usuario": "ramon.ancona"})
        db.commit()
    g = lambda n, ap: a.get("/api/usuario/sugerir", params={"n": n, "a": ap}).json()["usuario"]   # noqa: E731
    assert g("Ramón", "Ancona") == "ramon.ancona2"   # taken by someone else: a number is appended
    assert g("Luz", "Rey") == "luz.rey"
    assert g("", "") == ""
    assert usuario_nombre.valido(g("Ramón", "Ancona"))


def test_privacy_leads_with_two_plain_sentences_and_keeps_the_consent(web_ctx):
    cl = web_ctx.cliente()
    url = con_correo(web_ctx, cl, "nuevo@x.com")
    responder(cl, url, "crear")
    page = cl.get("/perfil").text
    assert page.index("solo lo ve quien tú decidas") < page.index("Leer el detalle") < page.index("datos personales sensibles")
    assert 'name="acepto"' in page and "acepto expresamente" in page


def _lleno(ctx, gid, n=6):
    from web.modelos import MiembroGrupo
    with ctx.sesiones() as db:
        for i in range(n - db.query(MiembroGrupo).filter_by(grupo_id=gid).count()):
            u = Usuario(correo=f"rel{i}@x.com", nombre=f"Rel{i}", apellido="P")
            db.add(u)
            db.flush()
            db.add(MiembroGrupo(grupo_id=gid, usuario_id=u.id))
        db.commit()


def test_a_full_group_says_so_from_the_first_screen_and_still_lets_you_sign_up(web_ctx):
    a = sesion_grupos(web_ctx, "dueno@x.com")
    gid = crear(a, "Los Ancona")
    token = liga(a, gid)
    cl = web_ctx.cliente()
    assert cl.get(f"/grupos/unirse/{token}").status_code == 303
    assert "ya está lleno" not in cl.get("/entrar").text   # room for one more: nothing to warn about
    _lleno(web_ctx, gid)
    page = cl.get("/entrar").text
    assert "te invita al grupo «Los Ancona»" in page and "ya está lleno" in page and "6 personas" in page
    assert "puedes registrarte" in page.lower() and "crear el tuyo" in page.lower()   # still signs up; the way out is to make their own
    assert "Los Ancona" in page and "Rel0" not in page and "dueno" not in page   # nothing more about the group than its name
    url = con_correo(web_ctx, cl, "invitado@x.com")
    assert "ya está lleno" in cl.get(url).text
    responder(cl, url, "crear")
    perfil = cl.get("/perfil").text
    assert "ya está lleno" in perfil and "Al terminar entras" not in perfil   # no promise of entering a group that has no room


def test_the_invitation_page_of_a_full_group_has_no_join_button(web_ctx):
    a, b = sesion_grupos(web_ctx, "dueno@x.com"), sesion_grupos(web_ctx, "otra@x.com")
    gid = crear(a, "Los Ancona")
    token = liga(a, gid)
    _lleno(web_ctx, gid)
    r = b.get(f"/grupos/unirse/{token}")
    assert r.status_code == 200 and "ya está lleno" in r.text and "/grupos/nuevo" in r.text and f'action="/grupos/unirse/{token}"' not in r.text
    r = b.get(f"/grupos/unirse/{token}?auto=1")   # the arrival of a new account: no silent attempt, the same honest page
    assert r.status_code == 200 and "ya está lleno" in r.text


def test_the_sign_up_says_where_you_will_land_and_what_the_group_will_see(web_ctx):
    a = sesion_grupos(web_ctx, "dueno@x.com")
    token = liga(a, crear(a, "Los Ancona"))
    cl = web_ctx.cliente()
    assert cl.get(f"/grupos/unirse/{token}").status_code == 303
    page = cl.get("/entrar").text
    assert "Al terminar entras a «Los Ancona»" in page
    assert "verán tu nombre, tu foto, tus actividades y tu plan" in page and "Ajustes" in page
    url = con_correo(web_ctx, cl, "invitado@x.com")
    responder(cl, url, "crear")
    assert "Al terminar entras a «Los Ancona»" in cl.get("/perfil").text
    assert "Al terminar entras" not in web_ctx.cliente().get("/entrar").text   # no invitation, no line
