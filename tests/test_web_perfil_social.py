"""Friends, phase 3: the profile (relation, tagline, km, stamps, trip, facts), the privacy matrix, the limited answer, `/@usuario`, `POST /api/perfil`."""
import io
import json
import time
import zipfile
from datetime import date, timedelta

import pytest
import sqlalchemy as sa

from ayudas import csrf_de
from test_web_amigos import fuera, hacer_amigos, rel
from test_web_persona import datos_falsos
from test_web_viaje_grupo import Mundo
from web import calculo, cuenta, fusion, km_vida, oauth, persona
from web.modelos import Amistad, Base, Bloqueo, Coach, Consentimiento, MiembroGrupo, Sello, Usuario, ahora
from web.privacidad import VERSION_AVISO

HOY = date.today()
SECRETOS = ("peso", "80.1", "hrv", "rhr", "composicion", "inbody", "fecha_nacimiento", "birth", "correo", "@x.com", "latitud", "gps",
            "Secreto", "Maraton", "Ruta Secreta", "activityName", "activityId", "startLatitude", "sleep", "sueno")


@pytest.fixture
def m(web_ctx, monkeypatch):
    mundo = Mundo(web_ctx)

    def datos(db, u, *a, **k):
        return {**datos_falsos(u.id, []), "carreras": [{"distancia_km": 10}, {"distancia_km": 5}],
                "celebraciones": {"hoy": [], "vigentes": [{"tipo": "corrida", "km": 12.3, "fecha": "2026-11-02"},
                                                          {"tipo": "caminata", "km": 7.0, "fecha": "2026-11-03"}]}}
    monkeypatch.setattr(calculo, "calcular_base", datos)
    return mundo


def perfil(m, quien, de, **params):
    return m.cl[quien].get(f"/api/juntos/persona/{m.ids[de]}", params=params)


def stamp(m, quien, ruta, clave="p", fecha=None, pais="yucatan"):
    with m.ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids[quien], pais=pais, ruta=ruta, clave=clave, fecha=fecha or date(2026, 11, 20), ultima=fecha or date(2026, 11, 20), idas=1))
        db.commit()


def switches(m, quien, actividades=True, plan=True, **otros):
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, m.ids[quien])
        u.compartir_actividades, u.compartir_plan = actividades, plan
        for k, v in otros.items():
            setattr(u, k, v)
        db.commit()


def tabla_de_cuentas(m):
    """Row counts of EVERY table: looking at somebody must not write a thing."""
    with m.ctx.sesiones() as db:
        return {t.name: db.scalar(sa.select(sa.func.count()).select_from(t)) for t in Base.metadata.sorted_tables}


def viaje_en_camino(m, quien="Ana"):
    cl = m.cl[quien]
    r = cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": "yucatan", "ruta": "progreso"})
    assert r.status_code == 200, r.text


# --- the new shape ---

def test_full_profile_has_the_new_keys_and_the_same_numbers_the_person_sees(m):
    m.corre("Ana", 20, 5.0)
    m.corre("Ana", 21, 3.0, tipo="walking")
    viaje_en_camino(m)
    stamp(m, "Ana", "progreso")
    switches(m, "Ana", frase="Corro por tacos")
    p = perfil(m, "Beto", "Ana").json()
    assert p["relacion"] == "ninguna" and p["frase"] == "Corro por tacos" and p["amigos_n"] == 0
    with m.ctx.sesiones() as db:
        assert p["km_total"] == km_vida.total_de(db, m.ids["Ana"])
    assert p["km_total"] == 8.0
    assert p["viaje"]["zona"] and p["viaje"]["rumbo"] and p["viaje"]["de"] == 30.0 and p["viaje"]["grupo"] is None
    own = m.cl["Ana"].get("/api/viaje").json()
    assert own["km"] > 0 and p["viaje"]["km"] == own["km"]   # the number the person sees on their own trip screen
    assert len(p["sellos"]) == 1 and p["sellos_n"] == 1
    sello = p["sellos"][0]
    assert sello["hecho"] is True and sello["nombre"] and sello["tinta"] and sello["dibujo"] and sello["modo"] == "correr" and sello["grupo"] is False
    assert set(sello) <= {"id", "nombre", "hecho", "fecha", "dibujo", "nivel", "tinta", "modo", "meta", "grupo", "numero", "dorado", "grupo_nombre"}
    assert p["hechos"] == {"racha": 1, "mas_larga_km": 12.3, "mas_larga_tipo": "corrida", "carreras": 2,
                           "proxima": {"fecha": (HOY + timedelta(days=30)).isoformat(), "distancia_km": 10}}
    for viejo in ("usuario_id", "usuario", "nombre", "mia", "pausa", "foto", "nivel", "grupos", "comparte", "interruptores", "semana", "plan",
                  "progreso", "logros", "actividades", "emojis", "yo"):
        assert viejo in p, viejo


def test_stamps_newest_first_and_a_group_stamp_never_carries_names_or_faces(m):
    stamp(m, "Ana", "progreso", fecha=date(2026, 11, 1))
    stamp(m, "Ana", "izamal", fecha=date(2026, 11, 9))
    stamp(m, "Ana", "chichen", clave=f"g{m.gid}", fecha=date(2026, 11, 5))
    stamp(m, "Ana", "campeche", clave="g999", fecha=date(2026, 11, 3))   # a group Beto does not know
    with m.ctx.sesiones() as db:
        db.query(Sello).filter_by(ruta="chichen").update({"grupo_nombre": "Los Fieras"})
        db.query(Sello).filter_by(ruta="campeche").update({"grupo_nombre": "Secretos de otros"})
        db.commit()
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    dentro, fuera_ = perfil(m, "Beto", "Ana").json(), perfil(m, "Dani", "Ana").json()
    assert [s["nombre"] for s in dentro["sellos"]][0] != [s["nombre"] for s in dentro["sellos"]][-1]
    assert [s["grupo"] for s in dentro["sellos"]] == [False, True, True, False]   # izamal, chichen (g), campeche (g), progreso
    assert [s.get("grupo_nombre") for s in dentro["sellos"]] == [None, "Los Fieras", None, None]
    assert [s.get("grupo_nombre") for s in fuera_["sellos"]] == [None] * 4
    for cuerpo in (json.dumps(dentro), json.dumps(fuera_)):
        assert "Secretos" not in cuerpo and "caras" not in cuerpo and "g999" not in cuerpo and f"g{m.gid}" not in cuerpo


def test_trip_of_a_group_names_the_group_only_to_its_members_and_never_other_members(m):
    assert m.elegir("progreso").status_code == 200
    m.corre("Ana", 20, 4.0)
    m.corre("Beto", 20, 2.0)
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    adentro, afuera = perfil(m, "Beto", "Ana").json()["viaje"], perfil(m, "Dani", "Ana").json()["viaje"]
    assert adentro["grupo"] == "Los Fieras" and afuera["grupo"] is None
    assert adentro["km"] > 0 and adentro["km"] == m.ver("Beto").json()["km"]   # the group's own screen says the same
    assert {k: v for k, v in adentro.items() if k != "grupo"} == {k: v for k, v in afuera.items() if k != "grupo"}
    assert set(afuera) == {"zona", "zona_id", "rumbo", "km", "de", "grupo"}
    cuerpo = json.dumps(perfil(m, "Dani", "Ana").json())
    for otro in ("Beto", "Carla", "Los Fieras"):
        assert otro not in cuerpo


def test_every_trip_under_way_is_shown_the_one_that_moved_last_first(m):
    viaje_en_camino(m)   # personal first
    assert perfil(m, "Beto", "Ana").json()["viaje"]["grupo"] is None
    time.sleep(0.01)
    assert m.elegir("izamal").status_code == 200   # then the group's
    v = perfil(m, "Beto", "Ana").json()["viaje"]
    assert v["grupo"] == "Los Fieras" and v["rumbo"] == "Izamal"
    viajes = perfil(m, "Beto", "Ana").json()["viajes"]   # every trip under way, not only the last one
    assert [x["grupo"] for x in viajes] == ["Los Fieras", None] and viajes[0] == v
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    ajenos = perfil(m, "Dani", "Ana").json()["viajes"]
    assert len(ajenos) == 2 and all(x["grupo"] is None for x in ajenos)   # both trips, no group name for somebody outside


# --- privacy ---

def mirada(m, quien, de="Ana"):
    r = perfil(m, quien, de)
    return r.status_code, (r.json() if r.status_code == 200 else None)


def preparar(m):
    m.corre("Ana", 20, 5.0)
    viaje_en_camino(m)
    stamp(m, "Ana", "progreso")
    fuera(m, "Dani")           # friend, no group
    hacer_amigos(m, "Dani", "Ana")
    with m.ctx.sesiones() as db:   # Beto also coaches Ana: sees as today
        db.add(Coach(atleta_id=m.ids["Ana"], coach_id=m.ids["Carla"]))
        db.commit()


ACT = ("km_total", "viaje", "sellos", "actividades")


@pytest.mark.parametrize("quien", ["Beto", "Dani", "Carla", "Ana"])
@pytest.mark.parametrize("act,plan", [(True, True), (False, True), (True, False), (False, False)])
def test_privacy_matrix(m, quien, act, plan):
    preparar(m)
    switches(m, "Ana", actividades=act, plan=plan)
    st, p = mirada(m, quien)
    assert st == 200
    todo = quien in ("Ana", "Carla")   # oneself and the coach see everything (the coach: as today)
    ve_act, ve_plan = todo or act, todo or plan
    for k in ACT:
        assert (p[k] is not None) == ve_act, (k, quien)
    assert (p["hechos"]["mas_larga_km"] is not None) == ve_act and (p["hechos"]["carreras"] is not None) == ve_act
    assert (p["hechos"]["racha"] is not None) == ve_plan and (p["hechos"]["proxima"] is not None) == ve_plan
    assert (p["semana"] is not None and p["semana"]["objetivo"] is not None) == ve_plan
    assert (p["progreso"]["racha"] is not None) == ve_plan
    if quien == "Ana":
        assert p["interruptores"] == {"plan": plan, "actividades": act} and p["comparte"] == {"plan": plan, "actividades": act}
    assert p["frase"] is None and p["relacion"] == {"Ana": "yo", "Dani": "amigo"}.get(quien, "ninguna")


def test_nothing_forbidden_anywhere_in_the_json(m):
    preparar(m)
    for quien in ("Ana", "Beto", "Dani", "Carla"):
        crudo = perfil(m, quien, "Ana").text.lower()
        for prohibido in SECRETOS:
            assert prohibido.lower() not in crudo, (quien, prohibido)
    fuera(m, "Eva")   # a stranger: limited
    assert set(perfil(m, "Eva", "Ana").json()) == {"limitada", "relacion", "id", "usuario", "nombre", "viste", "yo"}
    for prohibido in ("correo", "@x.com", "Maraton"):
        assert prohibido.lower() not in perfil(m, "Eva", "Ana").text.lower()


def test_looking_at_somebody_writes_nothing(m):
    preparar(m)
    m.corre("Beto", 20, 3.0)
    assert m.elegir("progreso").status_code == 200
    stamp(m, "Ana", "izamal", clave=f"g{m.gid}")
    antes = tabla_de_cuentas(m)
    with m.ctx.sesiones() as db:
        filas_antes = [(s.id, s.idas, s.regresos, s.relleno, s.de_paso) for s in db.scalars(sa.select(Sello).order_by(Sello.id))]
    for quien in ("Beto", "Dani", "Carla", "Ana"):
        assert perfil(m, quien, "Ana").status_code == 200
    assert perfil(m, "Ana", "Beto").status_code == 200
    assert tabla_de_cuentas(m) == antes
    with m.ctx.sesiones() as db:
        assert [(s.id, s.idas, s.regresos, s.relleno, s.de_paso) for s in db.scalars(sa.select(Sello).order_by(Sello.id))] == filas_antes


def test_the_profile_costs_a_bounded_number_of_queries(m):
    preparar(m)
    for ruta in ("izamal", "chichen", "campeche"):
        stamp(m, "Ana", ruta)
    consultas = []
    sa.event.listen(m.ctx.motor, "before_cursor_execute", lambda *a: consultas.append(a[2]))
    t = time.perf_counter()
    assert perfil(m, "Beto", "Ana").status_code == 200
    ms = (time.perf_counter() - t) * 1000
    print(f"profile: {len(consultas)} queries, {ms:.0f} ms")
    assert len(consultas) < 110


# --- who gets a 404, and the limited answer ---

def test_404_cases_are_one_answer(m):
    fuera(m, "Dani")
    fuera(m, "Eva")
    switches(m, "Dani", buscable_por_nombre=False)
    desconocido = m.cl["Beto"].get("/api/juntos/persona/987654")
    prohibido = perfil(m, "Eva", "Dani")                       # exists, not allowed, not findable
    assert desconocido.status_code == prohibido.status_code == 404 and desconocido.content == prohibido.content
    with m.ctx.sesiones() as db:   # blocked either way
        db.add(Bloqueo(bloqueador_id=m.ids["Ana"], bloqueado_id=m.ids["Beto"]))
        db.commit()
    assert perfil(m, "Beto", "Ana").status_code == perfil(m, "Ana", "Beto").status_code == 404
    with m.ctx.sesiones() as db:   # suspended, deleted, merged: a group mate and a friend stop seeing them
        db.get(Usuario, m.ids["Carla"]).suspendido = ahora()
        db.commit()
    assert perfil(m, "Beto", "Carla").status_code == 404
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Carla"]).suspendido = None
        db.get(Usuario, m.ids["Carla"]).fusionada_en = m.ids["Dani"]
        db.commit()
    assert perfil(m, "Beto", "Carla").status_code == 404


def test_the_demo_wall(m):
    fuera(m, "Demo", correo="demo@prueba.test")
    with m.ctx.sesiones() as db:   # the same group on both sides of the wall is still a wall
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=m.ids["Demo"], rol="miembro", unido=m.unido))
        db.commit()
    assert perfil(m, "Beto", "Demo").status_code == 404 and perfil(m, "Demo", "Beto").status_code == 404


def test_limited_answer_in_its_three_cases_and_only_those(m):
    fuera(m, "Dani")
    fuera(m, "Eva")
    # 1. findable by name
    p = perfil(m, "Eva", "Dani").json()
    assert p == {"limitada": True, "relacion": "ninguna", "id": m.ids["Dani"], "usuario": p["usuario"], "nombre": "Dani P", "viste": [], "yo": m.ids["Eva"]}
    # not findable: 404 ... unless there is a request between the two, or the exact @ comes along
    switches(m, "Dani", buscable_por_nombre=False)
    assert perfil(m, "Eva", "Dani").status_code == 404
    with m.ctx.sesiones() as db:
        arroba = db.get(Usuario, m.ids["Dani"]).usuario
    assert perfil(m, "Eva", "Dani", usuario="otro").status_code == 404
    assert perfil(m, "Eva", "Dani", usuario=arroba).json()["limitada"] is True                  # 3. the exact @
    assert perfil(m, "Eva", "Dani", usuario="@" + arroba.upper()).json()["limitada"] is True
    assert m.cl["Eva"].get(f"/api/juntos/persona/@{arroba}").json()["id"] == m.ids["Dani"]
    assert m.cl["Eva"].get("/api/juntos/persona/@nadie.existe").status_code == 404
    with m.ctx.sesiones() as db:
        db.get(Usuario, m.ids["Eva"]).buscable_por_nombre = False
        db.commit()
    from test_web_amigos import accion
    assert accion(m, "Dani", "pedir", "Eva").status_code == 200                                 # 2. a request between the two
    pedido = perfil(m, "Eva", "Dani")                                                           # Eva sees the one who asked her
    assert pedido.status_code == 200 and pedido.json()["limitada"] is True and pedido.json()["relacion"] == "pidio"
    asker = perfil(m, "Dani", "Eva").json()
    assert asker["limitada"] is True and asker["relacion"] == "enviada"


def test_the_friend_of_a_friend_stays_a_stranger_and_a_friend_comes_whole(m):
    fuera(m, "Dani")
    hacer_amigos(m, "Dani", "Ana")
    switches(m, "Ana", buscable_por_nombre=False)
    p = perfil(m, "Dani", "Ana").json()
    assert "limitada" not in p and p["relacion"] == "amigo" and p["amigos_n"] == 1


# --- /@usuario ---

def arroba_de(m, quien):
    with m.ctx.sesiones() as db:
        return db.get(Usuario, m.ids[quien]).usuario


def test_arroba_with_session_goes_to_the_profile_and_never_says_if_it_exists(m):
    real, falso = m.cl["Beto"].get(f"/@{arroba_de(m, 'Ana')}"), m.cl["Beto"].get("/@nadie.existe")
    assert real.status_code == falso.status_code == 303
    assert real.headers["location"] == f"/#persona/@{arroba_de(m, 'Ana')}" and falso.headers["location"] == "/#persona/@nadie.existe"
    assert m.cl["Beto"].get("/@x").headers["location"] == "/"                       # not even a valid @
    assert m.cl["Beto"].get("/@a%0d%0ab").headers["location"] == "/"


def test_arroba_without_session_remembers_the_link_and_lands_on_the_profile_after_signing_in(m):
    cl = m.ctx.cliente()
    ok, nada = cl.get("/@ana.real"), m.ctx.cliente().get("/@nadie.existe")
    assert ok.status_code == nada.status_code == 303 and ok.headers["location"] == nada.headers["location"] == "/entrar"
    assert "oauth_volver=/@ana.real" in ok.headers["set-cookie"].replace('"', "") and "httponly" in ok.headers["set-cookie"].lower()
    assert m.cl["Beto"].get("/@..").headers["location"] == "/" and cl.get("/@..").headers["location"] == "/"   # invalid: nothing is kept
    assert oauth.destino_login("/@ana.real", True) == oauth.volver_seguro("/@ana.real") == "/@ana.real"
    for malo in ("//evil.com", "/@ana.real/../x", "https://evil.com/@ana.real", "/@a", "/@ana.real?x=//e.com", "\\\\evil"):
        assert oauth.volver_seguro(malo) == "/"
    assert oauth.liga_guardada("/@ana.real") and not oauth.liga_guardada("/otra")
    # right after signing up Inicio hands the profile back and forgets the cookie
    cb = m.cl["Beto"]
    with m.ctx.sesiones() as db:
        db.add(Consentimiento(usuario_id=m.ids["Beto"], version_aviso=VERSION_AVISO))
        db.commit()
    cb.cookies.set(oauth.COOKIE_VOLVER, "/@ana.real")
    r = cb.get("/")
    assert r.status_code == 303 and r.headers["location"] == "/#persona/@ana.real"
    assert "oauth_volver" in r.headers["set-cookie"] and "max-age=0" in r.headers["set-cookie"].lower()


def test_arroba_is_rate_limited_like_the_search(m, monkeypatch):
    m.cl["Beto"].get("/@nadie.existe")
    limite = m.ctx.app.state.limite_perfiles
    monkeypatch.setattr(limite, "tope", 2)
    estados = [m.cl["Beto"].get("/@nadie.existe").status_code for _ in range(4)]
    assert 429 in estados and estados[0] == 303
    assert m.ctx.cliente().get("/@nadie.existe").status_code in (303, 429)


def test_arroba_does_not_collide_with_the_site_catch_all(m):
    assert m.ctx.cliente().get("/index.html").status_code in (200, 404)
    assert m.ctx.cliente().get("/@otra.persona").status_code == 303
    assert m.ctx.cliente().get("/nada.js").status_code == 404


# --- POST /api/perfil ---

def guardar(m, quien, **campos):
    cl = m.cl[quien]
    return cl.post("/api/perfil", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), **campos})


def test_tagline_is_cleaned_and_only_what_is_sent_changes(m):
    r = guardar(m, "Ana", frase="  Hola\n\u200b\u202emundo \x07 " + "x" * 200)
    assert r.status_code == 200
    with m.ctx.sesiones() as db:
        frase = db.get(Usuario, m.ids["Ana"]).frase
    assert "\n" not in frase and "\u200b" not in frase and "\u202e" not in frase and "\x07" not in frase
    assert frase.startswith("Hola mundo") and len(frase) <= 80
    assert perfil(m, "Beto", "Ana").json()["frase"] == frase
    assert guardar(m, "Ana", compartir_plan="0").json()["interruptores"] == {"plan": False, "actividades": True}   # the tagline untouched
    assert perfil(m, "Beto", "Ana").json()["frase"] == frase
    assert guardar(m, "Ana", compartir_actividades="0", compartir_plan="1").json()["interruptores"] == {"plan": True, "actividades": False}
    assert guardar(m, "Ana", frase="   ").json()["frase"] is None and perfil(m, "Beto", "Ana").json()["frase"] is None


def test_post_perfil_needs_csrf_and_a_session_and_belongs_to_oneself(m):
    assert m.cl["Ana"].post("/api/perfil", data={"frase": "x"}).status_code == 403
    cl = m.ctx.cliente()
    assert cl.post("/api/perfil", data={"csrf": csrf_de(m.cl["Ana"].get("/grupos/nuevo").text), "frase": "x"}).status_code in (401, 403)
    guardar(m, "Ana", frase="mía")
    with m.ctx.sesiones() as db:
        assert db.get(Usuario, m.ids["Beto"]).frase is None


def test_tagline_is_in_my_data_gone_with_the_account_and_kept_sensibly_on_merge(m):
    guardar(m, "Ana", frase="Corro por tacos")
    with m.ctx.sesiones() as db:
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, db.get(Usuario, m.ids["Ana"]))))
        assert json.loads(z.read("cuenta.json"))["frase"] == "Corro por tacos"
    guardar(m, "Beto", frase="La de Beto")
    with m.ctx.sesiones() as db:   # the account that stays keeps its own tagline; one without it takes the absorbed one, and the undo gives it back
        fusion.fusionar(db, db.get(Usuario, m.ids["Beto"]), db.get(Usuario, m.ids["Ana"]), "admin", por_admin=True)
        assert db.get(Usuario, m.ids["Beto"]).frase == "La de Beto"
    fuera(m, "Vacia")
    guardar(m, "Carla", frase="Soy Carla")
    with m.ctx.sesiones() as db:
        g = fusion.fusionar(db, db.get(Usuario, m.ids["Vacia"]), db.get(Usuario, m.ids["Carla"]), "admin", por_admin=True)
        assert db.get(Usuario, m.ids["Vacia"]).frase == "Soy Carla"
        fusion.deshacer(db, g)
        assert db.get(Usuario, m.ids["Vacia"]).frase is None and db.get(Usuario, m.ids["Carla"]).frase == "Soy Carla"
    fuera(m, "Dani")
    guardar(m, "Dani", frase="Adiós")
    with m.ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, m.ids["Dani"]))
        assert db.scalar(sa.select(sa.func.count()).select_from(Usuario).where(Usuario.frase == "Adiós")) == 0


# --- the block must not skip the 30 days ---

def test_block_and_unblock_keep_the_lock_of_a_silent_decline(m):
    assert rel(m, "Beto", "pedir", "Ana") == "enviada"
    assert rel(m, "Ana", "rechazar", "Beto") == "ninguna"
    with m.ctx.sesiones() as db:
        fecha = db.scalar(sa.select(Amistad.respondida))
    assert fecha is not None
    cl = m.cl["Ana"]
    assert cl.post("/api/bloqueos", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "id": m.ids["Beto"]}).status_code == 200
    cl.post(f"/ajustes/bloqueos/{m.ids['Beto']}/quitar", data={"csrf": csrf_de(cl.get("/ajustes").text)})
    with m.ctx.sesiones() as db:
        fila = db.scalars(sa.select(Amistad)).one()
        assert fila.estado == "retenida" and fila.respondida == fecha            # the lock and its date survive
    assert rel(m, "Beto", "pedir", "Ana") == "enviada"                            # looks sent ...
    with m.ctx.sesiones() as db:
        assert db.scalars(sa.select(Amistad)).one().estado == "rechazada"         # ... but nothing reached Ana


def test_signed_out_visitors_do_not_share_one_limit(web_ctx):
    """Behind Cloudflare the peer is always the proxy: the limit goes by the visitor's own address."""
    cl = web_ctx.cliente()
    for _ in range(persona.PERFILES_POR_MINUTO):
        assert cl.get("/@alguien", headers={"x-forwarded-for": "203.0.113.7"}).status_code == 303
    assert cl.get("/@alguien", headers={"x-forwarded-for": "203.0.113.7"}).status_code == 429
    assert cl.get("/@alguien", headers={"x-forwarded-for": "203.0.113.8"}).status_code == 303


@pytest.mark.para_todos
def test_an_old_stamp_is_the_new_one_in_the_profile_too(web_ctx):
    """One stamp per place, like the passport: the new one, with the return trips («⇄») of the old one."""
    m = Mundo(web_ctx, ("Ana", "Beto"))
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=m.ids["Beto"], pais="yucatan", ruta="izamal", clave="p", fecha=date(2026, 11, 1), idas=1, regresos=1, ultima=date(2026, 11, 1)))
        db.commit()
    m.cl["Beto"].get("/api/viaje")   # their own screen delivers the stamp of the new trip
    p = m.cl["Ana"].get(f"/api/juntos/persona/{m.ids['Beto']}").json()
    assert p["sellos_n"] == 1 and [(s["nombre"], s["dorado"]) for s in p["sellos"]] == [("Izamal", True)]


def test_an_ordered_group_trip_in_the_profile_says_what_the_trips_bar_says(m):
    """The profile card and the bar of Viajes share the goal (the end of the piece) and the km: the profile used to give the stage's end."""
    from web import viaje_grupo, viajes_en_orden
    with m.ctx.sesiones() as db:
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert m.elegir("bc_ensenada", pais="baja_california").status_code == 200
    m.corre("Ana", 21, 4.3)
    m.corre("Beto", 21, 1.1)
    m.dia(21)
    with m.ctx.sesiones() as db:
        tarjeta = viaje_grupo.para_hoy(db, db.get(Usuario, m.ids["Ana"]), date(2026, 11, 21))[0]
    v = perfil(m, "Beto", "Ana").json()["viaje"]
    assert (v["rumbo"], v["km"], v["de"]) == (tarjeta["ruta"], tarjeta["km"], tarjeta["total"]), (v, tarjeta)
