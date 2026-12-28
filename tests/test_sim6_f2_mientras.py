"""Sim6 F2 item 1: «Mientras no estabas»: what was earned after the previous visit and is older than the festejo window (`ui.mientras`)."""
from datetime import date, datetime, timedelta, timezone

from ayudas import listo
from test_build import _act
from web.modelos import DatoGarmin, Premio, Sello, UsoDiario

HOY = date(2026, 11, 25)   # the local day of `ayudas.HOY`


def dia(n: int) -> date:
    return HOY - timedelta(days=n)


def visita(ctx, uid: int, d: date) -> None:
    with ctx.sesiones() as db:
        db.add(UsoDiario(usuario_id=uid, dia=d, evento="abrir", veces=1))
        db.commit()


def sello(ctx, uid: int, d: date, ruta="progreso", clave="p", **extra) -> None:
    with ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta=ruta, clave=clave, fecha=d, ultima=d, idas=1, **extra))
        db.commit()


def premio(ctx, uid: int, d: date, clave="oro", zona="yucatan") -> None:
    with ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona=zona, clave=clave, fecha=d))
        db.commit()


def datos(cl) -> dict:
    return cl.get("/data.json").json()


def test_no_previous_visit_means_no_card(web_ctx):
    uid, cl = listo(web_ctx)
    sello(web_ctx, uid, dia(5))
    assert "mientras" not in datos(cl)["ui"]


def test_arrival_after_the_last_visit_and_older_than_the_window_is_listed(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    sello(web_ctx, uid, dia(5))
    m = datos(cl)["ui"]["mientras"]
    assert m["titulo"] == "Mientras no estabas"
    assert len(m["filas"]) == 1 and m["filas"][0].startswith("Llegaste a Progreso · ") and m["mas"] is None
    assert m["href"] == "#viaje/mio/pasaporte"
    assert datos(cl)["ui"]["avisos"]["mientras"]   # the fingerprint that «Ocultar» stores


def test_a_long_absence_tells_even_what_would_still_play_and_not_what_was_seen(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(6))
    sello(web_ctx, uid, dia(2), "izamal")   # its third day: with six days away the card tells it (the site plays no festejo then)
    sello(web_ctx, uid, dia(7), "chichen")   # before the last visit: it was seen
    m = datos(cl)["ui"]["mientras"]
    assert [f.split(" · ")[0] for f in m["filas"]] == ["Llegaste a Izamal"] and m["todo"] is True


def test_under_three_days_the_festejos_play_by_themselves_and_no_card(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(2))
    sello(web_ctx, uid, dia(1), "izamal")
    assert "mientras" not in datos(cl)["ui"]


def test_prize_row_and_newest_first_with_a_cap_of_eight(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(30))
    premio(web_ctx, uid, dia(4))
    for n, ruta in enumerate(("progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"), start=3):
        sello(web_ctx, uid, dia(n + 2), ruta)
    m = datos(cl)["ui"]["mientras"]
    assert len(m["filas"]) == 8 and m["filas"][0].startswith("Ganaste: ") and m["mas"] is None
    assert "¡" not in m["filas"][0] and "Ganaste: Ganaste" not in " ".join(m["filas"])   # plain rows, never the word twice


def test_it_goes_away_on_the_next_days_visit(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    sello(web_ctx, uid, dia(5))
    assert "mientras" in datos(cl)["ui"]
    visita(web_ctx, uid, HOY)   # today's open is recorded: the same day it still shows
    assert "mientras" in datos(cl)["ui"]
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 26, 18, 0, tzinfo=timezone.utc)   # tomorrow: today's visit is the previous one
    assert "mientras" not in datos(cl)["ui"]


def test_a_group_arrival_names_the_group(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="g99", grupo_nombre="Los Pech", fecha=dia(4), ultima=dia(4), idas=1))
        db.commit()
    fila = datos(cl)["ui"]["mientras"]["filas"][0]
    assert fila.startswith("Los Pech llegó a Progreso · ")


# --- the return line: no rows, but a group advanced while the person was away ---------------------------------------------------

def _mundo_con_viaje(web_ctx, visita_dia=20, hoy_dia=25):
    from test_web_viaje_grupo import Mundo
    m = Mundo(web_ctx)
    m.elegir("campeche")   # 3 people: 250 km, so nobody arrives
    visita(web_ctx, m.ids["Ana"], date(2026, 11, visita_dia))
    m.dia(hoy_dia)
    return m


def test_return_line_names_the_group_that_advanced_without_the_persons_own_km(web_ctx):
    m = _mundo_con_viaje(web_ctx)
    m.corre("Beto", 22, 20.0)
    m.corre("Carla", 23, 3.4)
    with m.ctx.sesiones() as db:   # her own km are not told to her (her data.json needs a full activity)
        db.add(DatoGarmin(usuario_id=m.ids["Ana"], tipo="actividad", clave="suya", contenido={
            "startTimeLocal": "2026-11-22T07:00:00", "activityType": {"typeKey": "running"}, "distance": 50000.0, "duration": 3000.0}))
        db.commit()
    m.corre("Beto", 19, 40.0)   # before the trip began: it does not count
    r = m.cl["Ana"].get("/data.json").json()["ui"]
    assert r["mientras"]["filas"] == ["Los Fieras avanzó 23 km"] and r["mientras"]["mas"] is None
    assert r["mientras"]["href"] == f"#juntos/{m.gid}/viaje" and r["mientras"]["enlace"] == "Ver el viaje"
    assert "huella" not in r["mientras"] and r["avisos"]["mientras"]


def test_return_line_needs_three_days_km_from_people_who_share_and_a_group(web_ctx):
    m = _mundo_con_viaje(web_ctx, visita_dia=23)   # only two days away
    m.corre("Beto", 24, 20.0)
    assert "mientras" not in m.cl["Ana"].get("/data.json").json()["ui"]
    m.post("Beto", f"/grupos/{m.gid}/pausar", pausado="1")   # a paused member's km are not shared
    m.post("Carla", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        db.add(UsoDiario(usuario_id=m.ids["Ana"], dia=date(2026, 11, 20), evento="abrir", veces=1))
        db.commit()
    assert "mientras" not in m.cl["Ana"].get("/data.json").json()["ui"]   # nobody left sharing with km: no card


def test_return_line_with_rows_keeps_the_rows_and_the_line_does_not_come_back_hidden(web_ctx):
    m = _mundo_con_viaje(web_ctx)
    m.corre("Beto", 22, 20.0)
    ui = m.cl["Ana"].get("/data.json").json()["ui"]
    huella = ui["avisos"]["mientras"]
    m.corre("Beto", 23, 5.0)   # more km later the same day of use: same fingerprint, a hidden card stays hidden
    assert m.cl["Ana"].get("/data.json").json()["ui"]["avisos"]["mientras"] == huella
    visita(web_ctx, m.ids["Ana"], date(2026, 11, 25))
    m.dia(26)   # the next day's visit moves the previous one forward: under three days, no card
    assert "mientras" not in m.cl["Ana"].get("/data.json").json()["ui"]


def test_return_line_in_miles(web_ctx):
    m = _mundo_con_viaje(web_ctx)
    m.corre("Beto", 22, 23.0)
    with m.ctx.sesiones() as db:
        from web.modelos import Usuario
        db.get(Usuario, m.ids["Ana"]).unidades = "mi"
        db.commit()
    assert m.cl["Ana"].get("/data.json").json()["ui"]["mientras"]["filas"] == ["Los Fieras avanzó 14.3 mi"]


# --- the big things of the trainings, and the edge with what still plays by itself ----------------------------------------------

def corrida(ctx, uid: int, n: int, km: float, s5k: float | None = None, tipo="running", evento=None) -> None:
    with ctx.sesiones() as db:
        clave = f"c{n}{tipo}{km}"
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=clave, contenido=_act(clave, dia(n).isoformat(), tipo, minutos=round(km * 6), distance=km * 1000.0,
               **({"fastestSplit_5000": s5k} if s5k else {}), **({"eventType": {"typeKey": evento}} if evento else {}))))
        db.commit()


def test_two_weeks_away_tell_the_big_things_newest_first_and_no_sessions(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(14))
    for n, km, t in ((60, 6.0, 1800), (50, 7.0, 1790), (40, 5.5, 1810), (12, 8.0, 1700), (9, 9.5, 1650), (6, 5.0, 1900)):   # two records in a row: only the last stands
        corrida(web_ctx, uid, n, km, t)
    sello(web_ctx, uid, dia(8), "progreso")
    d = datos(cl)
    filas = d["ui"]["mientras"]["filas"]
    assert [f.split(" · ")[0] for f in filas] == ["Llegaste a Progreso", "Récord en 5K: 27:30", "Tu corrida más larga: 9.5 km"]
    assert "pasadas" not in d["celebraciones"] and d["celebraciones"]["hoy"] == []
    assert d["ui"]["mientras"]["href"] == "#viaje/mio/pasaporte"


def test_what_was_done_yesterday_is_told_once_in_the_card_and_not_in_the_festejo_list_twice(web_ctx):
    """Away three days: the longest run of yesterday (still in `celebraciones.hoy`) and an arrival go in the ONE card, each once; the sessions and weeks never."""
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(3))
    for n, km in ((60, 6.0), (50, 7.0), (40, 5.5)):
        corrida(web_ctx, uid, n, km)
    corrida(web_ctx, uid, 2, 8.0)
    sello(web_ctx, uid, dia(2), "izamal")
    corrida(web_ctx, uid, 1, 9.0)   # yesterday's beats it: it is in `hoy`, the 8 km no longer stands
    d = datos(cl)
    filas = [f.split(" · ")[0] for f in d["ui"]["mientras"]["filas"]]
    assert filas == ["Tu corrida más larga: 9 km", "Llegaste a Izamal"] and len(set(filas)) == len(filas)
    assert d["ui"]["mientras"]["href"] == "#viaje/mio/pasaporte"


def test_the_big_things_alone_point_to_progress(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(4))
    for n, km in ((60, 6.0), (50, 7.0), (40, 5.5)):
        corrida(web_ctx, uid, n, km)
    corrida(web_ctx, uid, 1, 9.0)
    m = datos(cl)["ui"]["mientras"]
    assert [f.split(" · ")[0] for f in m["filas"]] == ["Tu corrida más larga: 9 km"]
    assert m["href"] == "#progreso" and m["enlace"] == "Ver mi progreso" and m["todo"] is True


def test_the_cap_cuts_the_oldest_and_keeps_the_postcards_and_the_group_line(web_ctx, monkeypatch):
    from web import calculo, mientras
    monkeypatch.setattr(mientras, "MAXIMO_TODO", 3)
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(20))
    for n, ruta in enumerate(("progreso", "izamal", "chichen", "campeche"), start=3):
        sello(web_ctx, uid, dia(n), ruta)
    salida = {"ui": {"postales": [{"id": "a", "lugar": "Mérida", "abierta": False}]}}
    with web_ctx.sesiones() as db:
        calculo._ui_mientras(db, uid, salida, HOY, "es")
    m = salida["ui"]["mientras"]
    assert len(m["filas"]) == 3 and m["filas"][-1] == "Te llegó una postal: Mérida" and m["mas"] == "y 2 más"


def test_postcards_that_came_move_into_the_card_and_leave_hoy(web_ctx):
    from web import calculo
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    cartas = [{"id": "a", "lugar": "Mérida", "abierta": False}, {"id": "b", "lugar": "Progreso", "abierta": False}, {"id": "c", "lugar": "Izamal", "abierta": True}]
    salida = {"ui": {"postales": list(cartas)}}
    with web_ctx.sesiones() as db:
        calculo._ui_mientras(db, uid, salida, HOY, "es")
    assert salida["ui"]["mientras"]["filas"] == ["Te llegaron 2 postales: Mérida y Progreso"] and salida["ui"]["mientras"]["todo"] is True
    assert salida["ui"]["postales"] == [cartas[2]]   # the opened one stays where it was
    corta = {"ui": {"postales": cartas[:1]}}
    with web_ctx.sesiones() as db:   # under three days nothing moves
        db.execute(UsoDiario.__table__.delete())
        db.add(UsoDiario(usuario_id=uid, dia=dia(1), evento="abrir", veces=1))
        db.commit()
        calculo._ui_mientras(db, uid, corta, HOY, "es")
    assert "mientras" not in corta["ui"] and corta["ui"]["postales"] == cartas[:1]


def test_somebody_who_comes_daily_sees_no_card_and_costs_no_query(web_ctx, monkeypatch):
    from web import mientras
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(1))
    for n, km in ((60, 6.0), (50, 7.0), (40, 5.5), (2, 9.0)):
        corrida(web_ctx, uid, n, km)
    sello(web_ctx, uid, dia(3))
    monkeypatch.setattr(mientras, "_filas", lambda *a: 1 / 0)
    assert "mientras" not in datos(cl)["ui"]


def test_races_walks_and_the_plan_in_miles_and_english():
    from web import mientras
    pasadas = [{"tipo": "carrera", "fecha": "2026-11-20", "km": 10.0, "tiempo_s": 3605}, {"tipo": "plan", "fecha": "2026-11-15", "semanas": 4, "hechas": 9, "total": 12},
               {"tipo": "larga", "fecha": "2026-11-18", "clase": "caminata", "km": 8.0}, {"tipo": "record", "fecha": "2026-11-01", "marca": "10k", "ahora_s": 3000}]
    filas = [t for _, _, t in mientras._de_entreno(pasadas, date(2026, 11, 10), "en", "mi")]
    assert filas == ["You ran your race: 6.2 mi in 1:00:05 · Fri Nov 20", "You finished your plan · Sun Nov 15", "Your longest walk: 5 mi · Wed Nov 18"]


def test_a_plan_finished_is_told_when_its_own_celebration_is_over():
    from dashboard.celebraciones import celebraciones
    semanas = [{"inicio": "2026-11-02", "estado": "pasada", "plan": {"hechas": 3, "total": 3},
                "sesiones": [{"id": "a", "name": "F", "estado": "hecha", "fecha": "2026-11-04", "minutos": 30}]}]
    viva, despues = (celebraciones(date(2026, 11, d), semanas, inicio_plan="2026-11-02") for d in (15, 16))
    assert any(x["tipo"] == "plan" for x in viva["hoy"]) and "pasadas" not in viva
    assert not any(x["tipo"] == "plan" for x in despues["hoy"]) and [(x["tipo"], x["fecha"]) for x in despues["pasadas"]] == [("plan", "2026-11-08")]


def test_both_tabs_paint_the_card():
    from pathlib import Path
    app = (Path(__file__).resolve().parent.parent / "site" / "app.js").read_text(encoding="utf-8")
    sin_plan = app[app.index("function renderHoySinPlan("):app.index("function renderHoy(d)")]
    con_plan = app[app.index("function renderHoy(d)"):app.index("function slotSemanaPasada(")]
    assert "    tarjetaMientras(),\n" in sin_plan and "    tarjetaMientras(),\n" in con_plan


def test_a_long_absence_card_counts_only_up_to_yesterday_and_names_today(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(6))
    sello(web_ctx, uid, dia(2), "izamal")
    sello(web_ctx, uid, HOY, "chichen")   # earned today: it plays as a festejo, the card never lists it
    m = datos(cl)["ui"]["mientras"]
    assert [f.split(" · ")[0] for f in m["filas"]] == ["Llegaste a Izamal"]
    assert m["todo"] is True and m["hoy"] == HOY.isoformat()


def test_the_postcards_row_names_the_first_two():
    from web import mientras
    lugares = [{"lugar": x} for x in ("Mérida", "Uxmal", "Izamal", "Progreso")]
    assert mientras._fila_postales(lugares, "es") == "Te llegaron 4 postales: Mérida, Uxmal y 2 más"
    assert mientras._fila_postales(lugares, "en") == "4 postcards came: Mérida, Uxmal and 2 more"
    assert mientras._fila_postales([{"lugar": ""}, {"lugar": "x"}], "es") == "Te llegaron 2 postales"
