"""Tanda D point 4: the first activity of an account is celebrated once («¡Tus primeros 3.4 km!»), never with old history nor for who already had activities."""
from datetime import date, datetime, timedelta

from ayudas import listo
from test_build import _act
from web.modelos import ActividadManual, DatoGarmin

HOY = date(2026, 11, 25)   # the local day of `ayudas.HOY`


def by_hand(ctx, uid, day, km=3.4, tipo="correr", origin="mano"):
    with ctx.sesiones() as db:
        db.add(ActividadManual(usuario_id=uid, fecha=day, tipo=tipo, distancia_m=round(km * 1000) if km else None, duracion_s=1200, origen=origin,
                               source_id=f"{origin}{day}{km}{tipo}", inicio=datetime.combine(day, datetime.min.time()) + timedelta(hours=13)))
        db.commit()


def garmin(ctx, uid, day, km=5.0, n=0):
    with ctx.sesiones() as db:
        clave = f"g{n}{day}"
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=clave, contenido=_act(clave, day.isoformat(), "running", minutos=30, distance=km * 1000.0)))
        db.commit()


def hoy_list(cl):
    return cl.get("/data.json").json()["celebraciones"]["hoy"]


def test_the_first_activity_of_today_is_the_first_festejo(web_ctx):
    uid, cl = listo(web_ctx)
    by_hand(web_ctx, uid, HOY)
    assert hoy_list(cl)[0] == {"id": f"primera:{HOY}", "tipo": "primera", "fecha": str(HOY), "km": 3.4}


def test_yesterday_counts_and_a_second_activity_changes_nothing(web_ctx):
    uid, cl = listo(web_ctx)
    by_hand(web_ctx, uid, HOY - timedelta(days=1), km=2.0)
    by_hand(web_ctx, uid, HOY, km=8.0, origin="apple")
    primera = [x for x in hoy_list(cl) if x["tipo"] == "primera"]
    assert primera == [{"id": f"primera:{HOY - timedelta(days=1)}", "tipo": "primera", "fecha": str(HOY - timedelta(days=1)), "km": 2.0}]   # the same id: seen once


def test_old_history_arriving_at_once_or_activities_from_before_never_celebrate(web_ctx):
    uid, cl = listo(web_ctx)
    by_hand(web_ctx, uid, HOY - timedelta(days=60), km=5.0, origin="apple")   # the history of the health app
    by_hand(web_ctx, uid, HOY, km=3.4, origin="apple")
    assert not [x for x in hoy_list(cl) if x["tipo"] == "primera"]
    uid2, cl2 = listo(web_ctx, "b@x.com")
    garmin(web_ctx, uid2, HOY - timedelta(days=30))
    by_hand(web_ctx, uid2, HOY)
    assert not [x for x in hoy_list(cl2) if x["tipo"] == "primera"]   # somebody who already had activities does not see it on updating


def test_it_goes_after_the_window_and_a_first_one_with_no_distance_is_no_festejo(web_ctx):
    uid, cl = listo(web_ctx)
    by_hand(web_ctx, uid, HOY - timedelta(days=2))
    assert not [x for x in hoy_list(cl) if x["tipo"] == "primera"]   # two days ago: already past
    uid2, cl2 = listo(web_ctx, "b@x.com")
    by_hand(web_ctx, uid2, HOY, km=None, tipo="crossfit")
    by_hand(web_ctx, uid2, HOY, km=5.0, origin="apple")
    assert not [x for x in hoy_list(cl2) if x["tipo"] == "primera"]


def test_an_account_with_garmin_activities_gets_none_and_the_hidden_ones_do_not_count(web_ctx):
    uid, cl = listo(web_ctx)
    garmin(web_ctx, uid, HOY, km=7.25)
    by_hand(web_ctx, uid, HOY, km=2.0)
    assert not [x for x in hoy_list(cl) if x["tipo"] == "primera"]   # the Garmin tube is closed to new people: that account is not starting
    uid2, cl2 = listo(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:   # a hidden (not counted) old row is not an activity of the account
        by_hand(web_ctx, uid2, HOY - timedelta(days=40))
        db.query(ActividadManual).filter(ActividadManual.usuario_id == uid2).update({"oculta": True})
        db.commit()
    by_hand(web_ctx, uid2, HOY, km=1.5)
    assert [x["km"] for x in hoy_list(cl2) if x["tipo"] == "primera"] == [1.5]


def test_a_coach_reading_the_athlete_does_not_get_it(web_ctx):
    uid, cl = listo(web_ctx)
    by_hand(web_ctx, uid, HOY)
    from web import calculo
    with web_ctx.sesiones() as db:
        from web.modelos import Usuario
        salida = calculo.calcular(db, db.get(Usuario, uid), pref=f"/a/{uid}", idioma="es")
    assert not [x for x in salida["celebraciones"]["hoy"] if x["tipo"] == "primera"]
