"""Tanda D point 1: a phone run/walk that does not count because it came with no heart rate is told to its owner only (`ui.sin_pulso`)."""
from datetime import datetime, timedelta

from ayudas import listo
from web.modelos import ActividadManual, DatoGarmin
from web.sources import dedupe

START = datetime(2026, 11, 25, 13, 0)   # UTC; the local day of `ayudas.HOY`


def add(ctx, uid, km=11.7, hr=None, origin="hc", offset=0, tipo="correr", extras=None, minutes=80, day_back=0):
    start = START + timedelta(minutes=offset) - timedelta(days=day_back)
    with ctx.sesiones() as db:
        row = ActividadManual(usuario_id=uid, fecha=start.date(), tipo=tipo, distancia_m=round(km * 1000), duracion_s=minutes * 60, origen=origin,
                              source_id=f"{origin}{offset}{day_back}{km}", inicio=start, fin=start + timedelta(minutes=minutes), fc_prom=hr,
                              zona="America/Mexico_City", extras=extras)
        db.add(row)
        db.commit()
        dedupe.hide_duplicates(db, uid)
        return row.id


def data(cl):
    return cl.get("/data.json").json()["ui"]


def test_a_long_run_with_no_pulse_is_told_to_its_owner(web_ctx):
    uid, cl = listo(web_ctx)
    add(web_ctx, uid)
    note = data(cl)["sin_pulso"]
    assert note["filas"] == ["Tu corrida de 11.7 km no se sumó porque llegó sin pulso. Revisa el permiso de pulso en tu app de salud. Si sales sin reloj, grábala con ▶ en esta app y sí cuenta."]
    assert data(cl)["avisos"]["sin_pulso"]   # the fingerprint that ✕ stores
    assert "10" not in str(note)   # never the limit


def test_the_text_follows_the_unit_and_the_kind(web_ctx):
    uid, cl = listo(web_ctx)
    add(web_ctx, uid, km=16.09, tipo="caminar", minutes=200)
    assert "Tu caminata de 16.1 km" in data(cl)["sin_pulso"]["filas"][0]


def test_nothing_when_it_counts_or_when_the_pulse_arrives(web_ctx):
    uid, cl = listo(web_ctx)
    rid = add(web_ctx, uid, km=8)   # under the limit: it counts
    assert "sin_pulso" not in data(cl)
    add(web_ctx, uid, km=12, offset=300)
    assert "sin_pulso" in data(cl)
    with web_ctx.sesiones() as db:
        db.query(ActividadManual).filter(ActividadManual.id != rid).update({"fc_prom": 150})   # the pulse arrives later
        dedupe.hide_duplicates(db, uid)
    assert "sin_pulso" not in data(cl)


def test_not_for_impossible_pace_typed_or_duplicates(web_ctx):
    uid, cl = listo(web_ctx)
    add(web_ctx, uid, km=12, minutes=30, offset=0)   # impossible pace: nobody is told how the rule works
    add(web_ctx, uid, km=12, origin="apple", offset=300, extras={"HKWasUserEntered": True})   # typed in Apple Health
    garmin_start = START + timedelta(minutes=600)
    add(web_ctx, uid, km=12, offset=600)
    with web_ctx.sesiones() as db:   # a Garmin run over the same hours already counts
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="g",
                          contenido={"startTimeLocal": (garmin_start - timedelta(hours=6)).isoformat(), "duration": 4800,
                                     "activityType": {"typeKey": "running"}, "distance": 12000}))
        db.commit()
        dedupe.hide_duplicates(db, uid)
    assert "sin_pulso" not in data(cl)


def test_a_run_that_is_the_duplicate_of_a_counted_one_is_not_told(web_ctx):
    uid, cl = listo(web_ctx)
    add(web_ctx, uid, km=12, hr=150, origin="apple")   # the counted one
    add(web_ctx, uid, km=12, offset=2)   # the same run from another app, with no pulse: duplicate, hidden, silent
    assert "sin_pulso" not in data(cl)


def test_the_hidden_row_stays_out_of_the_km_and_is_listed_once(web_ctx):
    """The notice is only text: the row stays hidden (no km anywhere) and the same row is never listed twice."""
    uid, cl = listo(web_ctx)
    add(web_ctx, uid, km=11.7)
    with web_ctx.sesiones() as db:
        assert [r.oculta for r in db.query(ActividadManual).all()] == [True]
        assert len(dedupe.no_pulse_rows(db, uid)) == 1
    assert len(data(cl)["sin_pulso"]["filas"]) == 1


def test_only_the_owner_sees_it(web_ctx):
    uid, cl = listo(web_ctx)
    add(web_ctx, uid)
    other, cl2 = listo(web_ctx, "otra@x.com")
    assert "sin_pulso" not in data(cl2)
    assert "sin_pulso" not in str(cl2.get(f"/a/{uid}/data.json").text)   # nobody else's data.json carries it


def test_old_ones_are_left_out_and_the_hide_button_stores_the_fingerprint(web_ctx):
    uid, cl = listo(web_ctx)
    add(web_ctx, uid, day_back=45)
    assert "sin_pulso" not in data(cl)
    add(web_ctx, uid, km=13, offset=0)
    ui = data(cl)
    assert "13 km" in ui["sin_pulso"]["filas"][0] and len(ui["sin_pulso"]["filas"]) == 1
