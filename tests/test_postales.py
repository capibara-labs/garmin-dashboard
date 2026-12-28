"""The postcards on the server (docs/PLAN_POSTALES_Y_RESUMEN.md, phase 6): the postcard of a stamp or a town, the week on Hoy and the passport. The
content is a folder of the tests' own."""
from datetime import datetime, timedelta

import pytest
import sqlalchemy as sa

from dashboard import validar
from postales_ayudas import content
from test_viaje_etapas import D0, correr
from test_web_consultas_viaje import Mundo
from dashboard.etapas import stage_km
from viaje import orden
from web import viaje_estado, viajes_en_orden, vistos
from web.modelos import Bloqueo, MiembroGrupo, PasoLugar, Sello, Usuario
from ayudas import listo

ZONE = "yucatan_orden"
STAGE = orden.stage_ids(ZONE)[0]   # to Progreso
TOWNS = ["dzibilchaltun", "chicxulub"]


@pytest.fixture(autouse=True)
def postcards(tmp_path, monkeypatch):
    content(tmp_path, monkeypatch, stamps=["progreso", "izamal", "chichen_itza", "merida"], towns=[*TOWNS, "tixkokob"])


def _person(web_ctx, correo="a@x.com"):
    uid, cl = listo(web_ctx, correo, con_plan=False)
    with web_ctx.sesiones() as db:
        viajes_en_orden.poner(db, "persona", uid, True)
    return uid, cl


def _stamp(web_ctx, uid, stage=STAGE, clave="p", day=D0, since=D0, **extra):
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais=ZONE, ruta=stage, clave=clave, fecha=day, idas=1, ultima=day, postal_desde=since, **extra))
        db.commit()


def _pass(web_ctx, uid, place, stage=STAGE, clave="p", day=D0, since=D0):
    with web_ctx.sesiones() as db:
        db.add(PasoLugar(usuario_id=uid, pais=ZONE, ruta=stage, clave=clave, lugar=place, fecha=day, postal_desde=since))
        db.commit()


def _hoy(cl):
    data = cl.get("/data.json").json()
    assert validar.problemas(data) == []
    return data["ui"].get("postales", [])


def _url(stage=STAGE, clave="p", town=None):
    return f"/api/postales/{ZONE}/{stage}/{clave}" + (f"?lugar={town}" if town else "")


def _walk(web_ctx, uid, km=None, day=D0 + timedelta(days=1), tipo="running"):
    """Starts the first stage and does `km` of it (all of it by default)."""
    from web import viaje_etapas
    with web_ctx.sesiones() as db:
        viaje_etapas.elegir(db, db.get(Usuario, uid), ZONE, None, D0, "caminar" if tipo == "walking" else "correr")
    with web_ctx.sesiones() as db:
        correr(db, uid, day, stage_km(orden.load(ZONE)["stages"][0]["km"], alone=True, walking=tipo == "walking") + 0.05 if km is None else km, tipo)
    web_ctx.app.state.reloj = lambda: datetime(day.year, day.month, day.day, 18)
    with web_ctx.sesiones() as db:
        viaje_estado.revisar(db, db.get(Usuario, uid), day)


def test_a_real_arrival_notes_the_stamp_and_the_towns(web_ctx):
    uid, cl = _person(web_ctx)
    _walk(web_ctx, uid)
    day = D0 + timedelta(days=1)
    with web_ctx.sesiones() as db:
        stamp = db.scalar(sa.select(Sello).where(Sello.usuario_id == uid))
        assert stamp.postal_desde == day
        rows = dict(db.execute(sa.select(PasoLugar.lugar, PasoLugar.postal_desde).where(PasoLugar.usuario_id == uid)).all())
    assert rows == {"dzibilchaltun": day, "progreso": None}   # the end of the stage belongs to the stamp
    cards = _hoy(cl)
    assert [c["id"] for c in cards] == [f"{ZONE}/{STAGE}/p", f"{ZONE}/{STAGE}/p/dzibilchaltun"]
    assert cards[0] == {"id": f"{ZONE}/{STAGE}/p", "lugar": "Progreso", "dibujo": cards[0]["dibujo"], "titulo": "Ganaste la postal de Progreso",
                        "de": "Tu viaje", "hasta": "3 de diciembre", "abierta": False, **({"sigue": "#viaje/mio"} if "sigue" in cards[0] else {})}
    data = cl.get("/data.json").json()["ui"]["viaje"]
    assert data["llegada"]["postal"] is True and data["llegada"]["sello"]["postal"] is True


def test_the_arrival_at_a_goal_offers_what_comes_next(web_ctx):
    goal = next(s["id"] for s in orden.load(ZONE)["stages"] if s["goal"])   # to Chichén Itzá
    uid, cl = _person(web_ctx)
    before = orden.stage_ids(ZONE)[:orden.stage_ids(ZONE).index(goal)]
    for stage in before:
        _stamp(web_ctx, uid, stage, day=D0 - timedelta(days=30), since=None)
    from web import viaje_etapas
    with web_ctx.sesiones() as db:
        viaje_etapas.elegir(db, db.get(Usuario, uid), ZONE, goal, D0)
    day = D0 + timedelta(days=1)
    with web_ctx.sesiones() as db:
        km = stage_km(next(s["km"] for s in orden.load(ZONE)["stages"] if s["id"] == goal), alone=True)
        correr(db, uid, day, km + 0.05)
    web_ctx.app.state.reloj = lambda: datetime(day.year, day.month, day.day, 18)
    with web_ctx.sesiones() as db:
        viaje_estado.revisar(db, db.get(Usuario, uid), day)
    card = next(c for c in _hoy(cl) if c["id"] == f"{ZONE}/{goal}/p")
    assert card["sigue"] == "#viaje/mio"
    with web_ctx.sesiones() as db:
        correr(db, uid, day + timedelta(days=1), 2)
    web_ctx.app.state.reloj = lambda: datetime(day.year, day.month, day.day + 1, 18)
    assert "sigue" not in next(c for c in _hoy(cl) if c["id"] == f"{ZONE}/{goal}/p")


def test_without_content_nothing_is_noted(web_ctx, tmp_path, monkeypatch):
    (tmp_path / "empty").mkdir()
    content(tmp_path / "empty", monkeypatch)
    (tmp_path / "empty" / f"{ZONE}.yaml").unlink()
    uid, cl = _person(web_ctx)
    _walk(web_ctx, uid)
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(Sello.postal_desde).where(Sello.usuario_id == uid)) is None
        assert set(db.scalars(sa.select(PasoLugar.postal_desde).where(PasoLugar.usuario_id == uid))) == {None}
    assert _hoy(cl) == [] and cl.get(_url()).status_code == 404
    assert "postal" not in cl.get("/data.json").json()["ui"]["viaje"]["llegada"]


def test_the_postcard_of_a_stamp(web_ctx):
    uid, cl = _person(web_ctx)
    _walk(web_ctx, uid)
    body = cl.get(_url()).json()
    assert body["tipo"] == "lugar" and body["lugar"] == "Progreso" and body["modo"] == "correr" and body["grupo"] is None
    assert body["mensaje"].startswith("¡Ya llegué a Progreso! Nota de progreso. Corrí ") and body["mensaje"].endswith(" km para llegar.")
    assert body["escena"] == "llegada-progreso" and body["resumen"] is True and body["sello"]["hecho"] is True
    assert body["firma"] == ["Ana"] and body["firma_mas"] == 0 and body["resto"] == 0
    assert [r["yo"] for r in body["corredores"]] == [True]
    assert [p["src"] for p in body["fotos"]] == [f"/postales/progreso-{n}.jpg" for n in (1, 2, 3)] and body["historia"] == ["Uno.", "Dos."]


def test_the_postcard_of_a_town(web_ctx):
    uid, cl = _person(web_ctx)
    _walk(web_ctx, uid)
    body = cl.get(_url(town="dzibilchaltun")).json()
    assert body["tipo"] == "pueblo" and body["mensaje"].endswith("! Nota de dzibilchaltun.") and body["mensaje"].startswith("¡Pasé por ")
    assert body["sello"] is None and body["km"] is None and body["escena"] is None and body["resumen"] is False
    assert len(body["fotos"]) == 1 and body["historia"] == []
    assert cl.get(_url(town="progreso")).status_code == 404 and cl.get(_url(town="tixkokob")).status_code == 404


def test_walking_says_so(web_ctx):
    uid, cl = _person(web_ctx)
    _walk(web_ctx, uid, tipo="walking")
    body = cl.get(_url(STAGE + "__caminata")).json()
    assert body["modo"] == "caminar" and " Caminé " in body["mensaje"]


def test_someone_elses_postcard_is_the_same_404(web_ctx):
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid)
    _pass(web_ctx, uid, "chicxulub")
    _, other = _person(web_ctx, "b@x.com")
    mine = other.get(_url("yu_izamal"))
    for url in (_url(), _url(town="chicxulub")):
        assert cl.get(url).status_code == 200
        answer = other.get(url)
        assert answer.status_code == 404 and answer.json() == mine.json()
    assert cl.get("/api/postales/holanda_orden/yu_progreso/p").json() == mine.json()
    assert cl.get(_url(clave="x1")).status_code == 404
    assert web_ctx.cliente().get(_url()).status_code == 401


def test_a_backfilled_stamp_has_a_postcard_and_no_card(web_ctx):
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid, since=None, relleno=False)
    assert _hoy(cl) == []
    body = cl.get(_url()).json()
    assert body["resumen"] is False and body["lugar"] == "Progreso"


def test_the_clothes_are_those_of_the_day_of_the_stamp(web_ctx, monkeypatch):
    from web import vestuario
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid)
    worn = [{"cosa": "gorra", "lugar": None, "ranura": "cabeza", "sobre": False, "fecha": D0},
            {"cosa": "lentes", "lugar": None, "ranura": "cara", "sobre": False, "fecha": D0 + timedelta(days=5)}]
    monkeypatch.setattr(vestuario, "colecciones_de", lambda db, who, zones: {z: worn for z in zones})
    assert cl.get(_url()).json()["corredores"][0]["viste"] == ["gorra"]


@pytest.mark.parametrize("days, shown", [(0, True), (7, True), (8, False)])
def test_a_week_on_hoy(web_ctx, days, shown):
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid, day=D0 - timedelta(days=days), since=D0 - timedelta(days=days))
    assert bool(_hoy(cl)) is shown


def test_dismissed_gone_opened_stays_and_five_at_most(web_ctx):
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid)
    for place in ("dzibilchaltun", "chicxulub"):
        _pass(web_ctx, uid, place, since=D0 - timedelta(days=2))
    _pass(web_ctx, uid, "tixkokob", "yu_izamal", since=D0 - timedelta(days=1))
    assert [c["id"].rsplit("/", 1)[1] for c in _hoy(cl)] == ["p", "tixkokob", "chicxulub", "dzibilchaltun"]
    with web_ctx.sesiones() as db:
        vistos.anotar(db, uid, [{"k": f"p:{ZONE}/{STAGE}/p", "valor": "abierta"}, {"k": f"p:{ZONE}/{STAGE}/p/chicxulub", "cerrada": True}], D0)
    cards = _hoy(cl)
    assert [c["id"].rsplit("/", 1)[1] for c in cards] == ["p", "tixkokob", "dzibilchaltun"]
    assert [c["abierta"] for c in cards] == [True, False, False]
    _pass(web_ctx, uid, "dzibilchaltun", "yu_izamal")
    _pass(web_ctx, uid, "chicxulub", "yu_izamal")
    _pass(web_ctx, uid, "tixkokob", "yu_progreso")
    assert len(_hoy(cl)) == 5


def test_repeating_a_stage_does_not_give_it_back(web_ctx):
    from web import viaje_lugares
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid, since=None)
    with web_ctx.sesiones() as db:
        viaje_lugares.sumar_sello(db, uid, ZONE, STAGE, "p", D0, "ida", postal=True)
        db.commit()
    assert _hoy(cl) == []


def test_the_passport_lists_the_towns_once(web_ctx):
    uid, cl = _person(web_ctx)
    _stamp(web_ctx, uid)
    _pass(web_ctx, uid, "chicxulub", day=D0 - timedelta(days=3), since=None)
    _pass(web_ctx, uid, "chicxulub", clave="g999", day=D0)
    sheet = next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == ZONE)
    assert sheet["pueblos"]["total"] == 3
    assert [(x["id"], x["lugar"]) for x in sheet["pueblos"]["ganadas"]] == [(f"{ZONE}/{STAGE}/p/chicxulub", "Chicxulub")]
    assert sheet["pueblos"]["ganadas"][0]["fecha"] and sheet["pueblos"]["ganadas"][0]["dibujo"]
    assert next(x for x in sheet["sellos"] if x["ruta"] == STAGE)["postal"] is True
    assert all("postal" not in x for x in sheet["sellos"] if not x["hecho"])


# ---- Groups ----
def _group(web_ctx, names=("Ana", "Beto", "Carla", "Dani", "Eva")):
    m = Mundo(web_ctx, names)
    with web_ctx.sesiones() as db:
        for uid in m.ids.values():
            viajes_en_orden.poner(db, "persona", uid, True)
        viajes_en_orden.poner(db, "grupo", m.gid, True)
    assert m.elegir("", pais=ZONE).status_code == 200
    key = f"g{m.gid}"
    for uid in m.ids.values():
        _stamp(web_ctx, uid, clave=key, day=D0, since=D0, grupo_nombre="Old name")
    return m, key


def test_a_group_postcard_keeps_hidden_people_out(web_ctx):
    m, key = _group(web_ctx)
    ana = m.ids["Ana"]
    with web_ctx.sesiones() as db:
        db.add(Bloqueo(bloqueador_id=ana, bloqueado_id=m.ids["Beto"]))
        db.execute(sa.update(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Carla"]).values(pausado=True))
        db.commit()
    body = m.cl["Ana"].get(_url(clave=key)).json()
    assert body["mensaje"].startswith("¡Ya llegamos a Progreso! Juntamos ")
    assert body["firma"] == ["Ana", "Dani", "Eva"] and body["firma_mas"] == 0 and body["resto"] == 0
    assert [r["yo"] for r in body["corredores"]] == [True, False, False] and body["resumen"] is True
    everyone = m.cl["Dani"].get(_url(clave=key)).json()
    assert everyone["firma"] == ["Dani", "Ana", "Beto"] and everyone["firma_mas"] == 1 and everyone["resto"] == 1


def test_who_left_the_group_sees_only_themself(web_ctx):
    m, key = _group(web_ctx)
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == m.ids["Beto"]))
        db.commit()
    body = m.cl["Beto"].get(_url(clave=key)).json()
    assert body["firma"] == ["Beto"] and len(body["corredores"]) == 1 and body["resumen"] is False
    assert "caras" not in body["sello"]


def test_zero_km_in_a_group_trip_has_no_card(web_ctx, monkeypatch):
    from web import premios
    m, key = _group(web_ctx, ("Ana", "Beto"))
    monkeypatch.setattr(premios, "viajes_sin_km", lambda db, uid: set())
    m.dia(25)   # the day of the stamps
    cards = _hoy(m.cl["Ana"])
    assert [c["id"] for c in cards] == [f"{ZONE}/{STAGE}/{key}"] and cards[0]["de"] not in ("Tu viaje", "Old name")
    monkeypatch.setattr(premios, "viajes_sin_km", lambda db, uid: {(m.gid, STAGE)})
    assert _hoy(m.cl["Ana"]) == []
