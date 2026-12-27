"""The native apps' endpoints (`docs/CONTRATO_APP.md` §3) for somebody on a new trip, alone and in a group, with everything on."""
import json
from datetime import date

import pytest
import sqlalchemy as sa

from ayudas import csrf_de, listo
from test_web_app_monito import URL as MONITO, hash_de
from test_web_app_salida import cuerpo, enviar
from test_web_sources import act, body, send
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401 - autouse fixture of that file
from web.modelos import ChatMensaje, Premio

pytestmark = pytest.mark.para_todos

ZONA = "yucatan_orden"


def _start(cl, zona=ZONA):
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/ajustes").text), "pais": zona, "ruta": ""}).status_code == 200


def _trip(cl):
    return next(t for t in cl.get("/api/viaje").json()["orden"]["viajes"] if t["activo"])


def test_the_monito_package_of_a_person_on_a_new_trip_has_its_zone_clothes_and_the_files(web_ctx):
    uid, cl = listo(web_ctx)
    _start(cl)
    with web_ctx.sesiones() as db:
        db.add_all([Premio(usuario_id=uid, zona=ZONA, clave=c, fecha=date(2026, 11, 20), avisado=True) for c in ("baile1", "lentes", "guayabera")])
        db.commit()
    h0 = hash_de(cl)
    p = cl.get(MONITO + "?bajar=1").json()
    assert p["hash"] == h0 and p["zona_inicial"] == ZONA and p["reloj"] is False
    zona = next(z for z in p["zonas"] if z["id"] == ZONA)
    assert "Yucatán" in zona["nombre"] and set(zona["viste"]) == {"lentes_sol", "guayabera"}
    assert "lentes_sol" in p["archivos"]["vestuario.js"] and ZONA in p["archivos"]["monito_datos.js"]   # the page of the outing can dress it
    with web_ctx.sesiones() as db:   # winning something changes the hash: the phone downloads the package again
        db.add(Premio(usuario_id=uid, zona=ZONA, clave="sombrero", fecha=date(2026, 11, 21), avisado=True))
        db.commit()
    assert hash_de(cl) != h0


def test_the_monito_package_of_somebody_who_is_only_in_a_group_on_a_new_trip_starts_in_its_zone(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto"))
    assert m.elegir("", pais="holanda_orden").status_code == 200
    p = m.cl["Beto"].get(MONITO + "?bajar=1").json()
    assert p["zona_inicial"] == "holanda_orden" and [z["id"] for z in p["zonas"]] == ["holanda_orden"]


def test_an_outing_saved_by_the_app_moves_the_new_trip_and_a_group_trip(web_ctx):
    uid, cl = listo(web_ctx)
    _start(cl)
    r = enviar(cl, cuerpo())   # 5.4 km
    assert r.status_code == 200
    etapa = next(e for e in _trip(cl)["etapas"] if e["estado"] == "en_curso")
    assert etapa["km_hechos"] == pytest.approx(5.4, abs=0.1)


def test_an_outing_crossing_a_town_of_the_group_writes_its_line_in_the_chat_and_counts_for_everybody(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto"))
    assert m.elegir("", pais=ZONA, version="caminar").status_code == 200
    r = m.cl["Ana"].post("/api/app/salida", content=json.dumps({**cuerpo(segundos=4400, v=3.0, inicio="2026-11-20T13:00:00Z"), "celular": {"distancia_m": 12000, "duracion_s": 4400}}))
    assert r.status_code == 200, r.text
    for quien in ("Ana", "Beto"):
        t = next(x for x in m.ver(quien).json()["orden"]["viajes"] if x["activo"])
        assert next(e for e in t["etapas"] if e["estado"] == "en_curso")["km_hechos"] >= 11.0
    with web_ctx.sesiones() as db:
        lineas = [(c.dato or {}).get("tipo") for c in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == m.gid))]
    assert "ciudad" in lineas


def test_activities_from_health_connect_count_in_the_new_trip_and_answer_the_contract(web_ctx):
    uid, cl = listo(web_ctx)
    _start(cl)
    r = send(cl, body(act("hc1")))
    assert r.status_code == 200 and set(r.json()) >= {"nuevas", "actualizadas", "iguales", "borradas", "avisar"}
    assert r.json()["nuevas"] == 1 and r.json()["avisar"] == [{"tipo": "correr", "km": 5.0}]
    assert next(e for e in _trip(cl)["etapas"] if e["estado"] == "en_curso")["km_hechos"] == pytest.approx(5.0, abs=0.1)
    assert send(cl, body(act("hc1"))).json()["nuevas"] == 0   # sending it again changes nothing
    assert send(cl, {"fuente": "hc", "actividades": [], "borradas": ["hc1"]}).json()["borradas"] == 1
    assert next(e for e in _trip(cl)["etapas"] if e["estado"] == "en_curso")["km_hechos"] == 0.0   # deleted at the source: the km go too


def test_the_thursday_nudge_for_somebody_without_plan_names_the_next_town_of_a_new_trip(ctx, monkeypatch):
    from test_web_avisos_canales import _jueves
    from test_web_notificaciones_n4 import suscribir
    from test_web_viaje_hoy import garmin
    from web import push
    from web.modelos import Usuario
    vistos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (vistos.append((t, c, u, g)), real(t, c, u, g))[1])
    uid, cl = listo(ctx, con_plan=False)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).sin_plan = True
        db.commit()
    suscribir(ctx, uid)
    assert cl.post("/api/viaje/elegir", data={"csrf": csrf_de(cl.get("/ajustes").text), "pais": ZONA, "ruta": "", "version": "caminar"}).status_code == 200
    garmin(ctx, uid, "w", "2026-11-25", 8.0, "walking")   # alone and walking the stage is 9.7 km: Progreso is 1.7 km away
    assert _jueves(ctx)["avisadas"] == 1
    assert vistos[-1][1] == "Te faltan 1.7 km para Progreso." and vistos[-1][3] == "semana"
    assert _jueves(ctx)["avisadas"] == 0   # once per week
