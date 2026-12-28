"""What was already seen is remembered on the account (web/vistos.py, phase 1 of docs/PLAN_POSTALES_Y_RESUMEN.md)."""
import io
import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

from ayudas import csrf_de, listo
from dashboard import validar
from web import cuenta, fusion, vistos
from web.modelos import Coach, PasoLugar, Sello, Usuario, Visto

ROOT = Path(__file__).parent.parent
DAY = date(2026, 12, 1)


def _send(cl, changes):
    token = csrf_de(cl.get("/ajustes").text)
    return cl.post("/api/vistos", data={"csrf": token, "cambios": changes if isinstance(changes, str) else json.dumps(changes)})


def _rows(ctx, uid) -> dict:
    with ctx.sesiones() as db:
        return {r.clave: (r.primera, r.cerrada, r.valor) for r in db.scalars(sa.select(Visto).where(Visto.usuario_id == uid))}


def _note(ctx, uid, changes, day=DAY):
    with ctx.sesiones() as db:
        vistos.anotar(db, uid, changes, day)


def test_save_and_read_back(web_ctx):
    uid, cl = listo(web_ctx)
    keys = ["c:record:5000:2026-12-20", "c:g12-yu_izamal-ida-1", "p:yucatan_orden/yu_izamal/g12", "h:g12-yu_izamal", "c:premio_yucatan_baile1",
            "i:monito-menu", "i:subido"]
    r = _send(cl, [{"k": k} for k in keys] + [{"k": "m:p:yucatan_orden", "valor": "yu_izamal:31.5"}, {"k": "v:yucatan|¡Chichén Itzá!"}])
    assert r.status_code == 200 and r.json() == {"ok": True}
    data = cl.get("/data.json").json()["ui"]["vistos"]
    assert data["subido"] is True
    assert set(data["marcas"]) == {*keys, "m:p:yucatan_orden"}   # the `v:` keys do not travel in data.json
    primera, cerrada, valor = data["marcas"]["m:p:yucatan_orden"]
    assert date.fromisoformat(primera) and cerrada is None and valor == "yu_izamal:31.5"
    assert cl.get("/api/viaje").json()["encontradas"] == ["yucatan|¡Chichén Itzá!"]


def test_first_day_never_changes_closed_stays_and_last_value_wins(web_ctx):
    uid, _ = listo(web_ctx)
    _note(web_ctx, uid, [{"k": "p:a", "valor": "abierta"}])
    _note(web_ctx, uid, [{"k": "p:a", "cerrada": True}], DAY + timedelta(days=1))
    _note(web_ctx, uid, [{"k": "p:a", "valor": "otra"}], DAY + timedelta(days=2))
    _note(web_ctx, uid, [{"k": "p:a", "cerrada": True}], DAY + timedelta(days=3))
    assert _rows(web_ctx, uid) == {"p:a": (DAY, DAY + timedelta(days=1), "otra")}


def test_needs_session_and_csrf(web_ctx):
    uid, cl = listo(web_ctx)
    body = json.dumps([{"k": "i:x"}])
    assert cl.post("/api/vistos", data={"cambios": body}).status_code == 403
    stranger = web_ctx.cliente()
    stranger.get("/entrar")
    assert stranger.post("/api/vistos", data={"csrf": csrf_de(stranger.get("/entrar").text), "cambios": body}).status_code == 401
    assert _rows(web_ctx, uid) == {}


def test_wrong_changes_are_refused_whole(web_ctx):
    uid, cl = listo(web_ctx)
    bad = ["no json", "{}", "[]", [{"k": "i:ok"}, {"k": "x:nope"}], [{"k": "c:"}], [{"k": "c:" + "a" * 98}], [{"k": "c:a\nb"}], [{"k": "c:<b>"}],
           [{"k": "c:a", "valor": "x" * 61}], [{"k": "c:a", "valor": 3}], [{"k": "c:a", "valor": "http://x.test"}], [{"k": "c:a", "valor": "a\x00"}],
           [{"k": "c:a", "cerrada": False}], [{"valor": "x"}], ["c:a"], [{"k": f"i:{n}"} for n in range(51)]]
    for changes in bad:
        assert _send(cl, changes).status_code == 422, changes
    assert _rows(web_ctx, uid) == {}
    assert _send(cl, [{"k": f"i:{n}"} for n in range(50)]).status_code == 200 and len(_rows(web_ctx, uid)) == 50


def test_two_phones_at_once(web_ctx, monkeypatch):
    uid, _ = listo(web_ctx)
    _note(web_ctx, uid, [{"k": "c:a"}])
    with web_ctx.sesiones() as db:
        real = db.scalars
        calls = []

        def first_read_sees_nothing(query):   # the other phone's row lands between our read and our insert
            calls.append(query)
            return iter(()) if len(calls) == 1 else real(query)
        monkeypatch.setattr(db, "scalars", first_read_sees_nothing)
        vistos.anotar(db, uid, [{"k": "c:a", "cerrada": True}], DAY + timedelta(days=1))
    assert _rows(web_ctx, uid) == {"c:a": (DAY, DAY + timedelta(days=1), None)}


def test_old_cards_and_postcards_are_deleted(web_ctx):
    uid, _ = listo(web_ctx)
    _note(web_ctx, uid, [{"k": k} for k in ("c:old", "p:old", "m:old", "h:old", "v:old", "i:old")])
    _note(web_ctx, uid, [{"k": "c:new"}], DAY + timedelta(days=60))
    assert {"c:old", "p:old"} <= set(_rows(web_ctx, uid))
    _note(web_ctx, uid, [{"k": "c:new"}], DAY + timedelta(days=61))
    assert set(_rows(web_ctx, uid)) == {"m:old", "h:old", "v:old", "i:old", "c:new"}


def test_cap_drops_the_oldest_cards_first(web_ctx, monkeypatch):
    uid, _ = listo(web_ctx)
    monkeypatch.setattr(vistos, "MAX_ROWS", 3)
    _note(web_ctx, uid, [{"k": "m:a"}, {"k": "c:old"}])
    _note(web_ctx, uid, [{"k": "p:mid"}], DAY + timedelta(days=1))
    _note(web_ctx, uid, [{"k": "c:new"}], DAY + timedelta(days=2))
    assert set(_rows(web_ctx, uid)) == {"m:a", "p:mid", "c:new"}
    _note(web_ctx, uid, [{"k": f"v:{n}"} for n in range(4)] + [{"k": "i:subido"}], DAY + timedelta(days=3))
    assert len(_rows(web_ctx, uid)) == 3 and {"m:a", "i:subido"} <= set(_rows(web_ctx, uid))


def test_coach_does_not_get_it(web_ctx):
    uid, _ = listo(web_ctx)
    coach_id, coach_cl = listo(web_ctx, "coach@x.com")
    _note(web_ctx, uid, [{"k": "i:secret"}])
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=coach_id))
        db.commit()
    r = coach_cl.get(f"/a/{uid}/data.json")
    assert r.status_code == 200 and "vistos" not in r.json()["ui"] and "i:secret" not in r.text


def test_white_list():
    base = {"generado": "", "zonas": {}, "hoy": {}, "plan": {}, "progreso": {}, "detalles": {}, "semanas_hoy": []}

    def problems(seen):
        return [p for p in validar.problemas({**base, "ui": {"vistos": seen}}) if "vistos" in p]
    assert not problems({"subido": False, "marcas": {"c:a": ["2026-12-01", None, None]}})
    assert problems({"subido": False, "marcas": {"v:a": ["2026-12-01", None, None]}})
    assert problems({"subido": False, "marcas": {"c:a": ["ayer", None, None]}})
    assert problems({"subido": False, "marcas": {}, "extra": 1})


def test_export_and_delete(web_ctx):
    uid, _ = listo(web_ctx)
    _note(web_ctx, uid, [{"k": "p:a", "cerrada": True, "valor": "abierta"}])
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan_orden", ruta="yu_izamal", clave="p", fecha=DAY, postal_desde=DAY))
        db.add(PasoLugar(usuario_id=uid, pais="yucatan_orden", ruta="yu_izamal", clave="p", lugar="hoctun", fecha=DAY))
        db.commit()
        u = db.get(Usuario, uid)
        files = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, u)))
        assert json.loads(files.read("vistos.json")) == [{"clave": "p:a", "primera": "2026-12-01", "cerrada": "2026-12-01", "valor": "abierta"}]
        trip = json.loads(files.read("viaje.json"))
        assert trip["sellos"][0]["postal_desde"] == "2026-12-01" and trip["lugares"][0]["postal_desde"] is None
        cuenta.borrar_cuenta(db, u)
        assert db.scalars(sa.select(Visto)).all() == []


def test_merging_accounts_joins_what_was_seen(web_ctx):
    keeps, _ = listo(web_ctx)
    absorbed, _ = listo(web_ctx, "b@x.com", con_plan=False)
    _note(web_ctx, keeps, [{"k": "c:both", "valor": "mine"}], DAY + timedelta(days=5))
    _note(web_ctx, absorbed, [{"k": "c:both", "cerrada": True, "valor": "theirs"}, {"k": "m:only", "valor": "e:1"}])
    with web_ctx.sesiones() as db:
        fusion.fusionar(db, db.get(Usuario, keeps), db.get(Usuario, absorbed), "correo")
    assert _rows(web_ctx, keeps) == {"c:both": (DAY, DAY, "mine"), "m:only": (DAY, None, "e:1")}


def test_migration_0095_up_and_down(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(ROOT / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "web" / "alembic"))

    def shape(con):
        inspector = sa.inspect(con)
        return inspector.has_table("vistos"), [{c["name"] for c in inspector.get_columns(t)} & {"postal_desde", "postal_avisada"}
                                               for t in ("sellos", "pasos_lugar")]
    both = {"postal_desde", "postal_avisada"}
    with engine.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0095")
        assert shape(con) == (True, [both, both])
        command.downgrade(cfg, "0094")
        assert shape(con) == (False, [set(), set()])
        command.upgrade(cfg, "head")
        assert shape(con) == (True, [both, both])
