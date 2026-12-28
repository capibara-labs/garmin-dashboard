"""Second security sweep (2026-12-27): one account must not be able to slow down the others, fill the database or mail strangers."""
import json
from datetime import timedelta

import pytest
import sqlalchemy as sa

from ayudas import crear_usuario, crudo, csrf_de, listo
from dashboard.metricas import zonas as mz
from web import app as web_app, auth, cambios, cuentas_limpieza, registro_nuevo
from web.modelos import ActivityHeartRate, Cambio, ClienteOAuth, ConexionFuente, RegistroPendiente, TokenOAuth, Usuario, ahora
from web.sources import routes, standard

ZONES = [("Z1", 95, 114), ("Z2", 114, 133), ("Z3", 133, 152), ("Z4", 152, 171), ("Z5", 171, 190)]


@pytest.mark.parametrize("seconds, every", [(3600, 1), (4 * 3600, 5), (23 * 3600, 5)])
def test_thinned_heart_rate_keeps_the_minutes_per_zone(seconds, every):
    samples = [[t, 120 + round(50 * abs((t % 1800) / 900 - 1))] for t in range(0, seconds, every)]
    thin = standard.thin(samples)
    assert len(thin) <= max(standard.KEPT_SAMPLES, seconds // standard.MAX_SLICE_S + 1)
    before, after = mz.minutos_zona_muestras(samples, ZONES), mz.minutos_zona_muestras(thin, ZONES)
    assert all(abs(before[z] - after[z]) <= 0.02 * seconds / 60 for z in before)
    assert standard.thin(samples[:700]) == samples[:700]


def test_an_upload_of_20000_samples_is_stored_thin(web_ctx):
    _, cl = listo(web_ctx)
    a = {"id": "a", "inicio": "2026-11-25T07:00:00-06:00", "fin": "2026-11-25T11:00:00-06:00", "tipo": "correr", "distancia_m": 5000, "duracion_s": 14000,
         "fc_prom": 150, "fc_max": 170, "fc": [[j % 14000, 100 + j % 50] for j in range(20_000)]}
    assert cl.post("/api/app/actividades", content=json.dumps({"fuente": "hc", "actividades": [a]})).status_code == 200
    with web_ctx.sesiones() as db:
        assert len(db.scalar(sa.select(ActivityHeartRate.samples))) <= standard.KEPT_SAMPLES


def test_changes_per_person_and_day_have_a_limit(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        yo, cfg = db.get(Usuario, uid), crudo(web_ctx, uid)
        db.add_all([Cambio(atleta_id=uid, autor_id=uid, via="web", descripcion="x") for _ in range(cambios.CAMBIOS_POR_DIA)])
        db.commit()
        with pytest.raises(cambios.DemasiadosCambios):
            cambios.aplicar_cambio(db, yo, yo, "web", "x", {"ajustes": cfg})
        cambios.aplicar_cambio(db, yo, None, "sistema", "x", {"ajustes": cfg})   # the system's own are not the person's
        db.execute(sa.update(Cambio).values(fecha=ahora() - timedelta(hours=25)))
        db.commit()
        cambios.aplicar_cambio(db, yo, yo, "web", "x", {"ajustes": cfg})


def test_writes_of_one_session_have_a_limit_and_reads_do_not(web_ctx, monkeypatch):
    _, cl = listo(web_ctx)
    _, other = listo(web_ctx, "b@x.com")
    monkeypatch.setattr(web_app, "WRITES_PER_HOUR", 3)
    layer = web_ctx.app.middleware_stack
    while not isinstance(layer, web_app._WriteCap):
        layer = layer.app
    layer.limit = auth.LimitePorIp(tope=3)
    codes = [cl.post("/idioma", data={"csrf": csrf_de(cl.get("/perfil").text), "idioma": "es"}, follow_redirects=False).status_code for _ in range(5)]
    assert codes[-2:] == [429, 429] and 429 not in codes[:3]
    assert cl.get("/perfil").status_code == 200 and other.post("/idioma", data={"idioma": "es"}).status_code != 429


def test_connection_keys_per_account_are_bounded_and_the_newest_works(web_ctx):
    _, cl = listo(web_ctx)
    keys = [cl.post("/api/app/conexion").json()["conexion"] for _ in range(routes.MAX_CONNECTIONS + 3)]
    with web_ctx.sesiones() as db:
        kept = set(db.scalars(sa.select(ConexionFuente.key_hash)))
    assert kept == {auth.hash_token(k) for k in keys[-routes.MAX_CONNECTIONS:]}


def test_codes_to_strangers_have_one_hourly_budget_and_signing_in_stays_apart(web_ctx):
    uid = crear_usuario(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        db.add_all([RegistroPendiente(metodo="correo", correo=f"s{i}@gmail.com", expira=ahora()) for i in range(registro_nuevo.NUEVOS_POR_HORA)])
        db.commit()
        assert registro_nuevo.pedir_codigo(db, "k", "one.more@gmail.com") is None
        assert auth.crear_codigo(db, "k", db.get(Usuario, uid)) is not None


def test_ais_nobody_connected_are_cleaned_after_a_day(web_ctx):
    uid = crear_usuario(web_ctx, "a@x.com")
    old = ahora() - timedelta(days=2)
    with web_ctx.sesiones() as db:
        for c, when in (("unused", old), ("used", old), ("new", ahora())):
            db.add(ClienteOAuth(client_id=c, nombre="IA", redirect_uris=["https://x.com/cb"], creado=when))
        db.flush()
        db.add(TokenOAuth(client_id="used", usuario_id=uid, acceso_hash="a", refresh_hash="r", expira_acceso=old, expira_refresh=old))
        db.commit()
        cuentas_limpieza.limpiar_sin_verificar(db)
        assert set(db.scalars(sa.select(ClienteOAuth.client_id))) == {"used", "new"}


def test_a_number_no_id_can_have_is_not_found(web_ctx):
    _, cl = listo(web_ctx)
    for url in ("/actividad/9999999999999999999", "/api/grupos/9999999999999999999", "/grupos/99999999999999999999999"):
        assert cl.get(url).status_code == 404, url


def test_typing_a_heart_rate_does_not_make_a_phone_run_count(web_ctx):
    from web.modelos import ActividadManual
    uid, cl = listo(web_ctx)
    a = {"id": "a", "inicio": "2026-11-25T07:00:00-06:00", "fin": "2026-11-25T10:20:00-06:00", "tipo": "correr", "distancia_m": 30_000, "duracion_s": 12_000}
    cl.post("/api/app/actividades", json={"fuente": "hc", "actividades": [a]})
    with web_ctx.sesiones() as db:
        aid = db.scalar(sa.select(ActividadManual.id))
    r = cl.post(f"/actividad/{aid}", data={"csrf": csrf_de(cl.get(f"/actividad/{aid}").text), "tipo": "correr", "fecha": "2026-11-25", "distancia": "30",
                                           "tiempo": "3:20:00", "fc_prom": "130"}, follow_redirects=False)
    assert r.status_code == 303
    b = {**a, "id": "b", "distancia_m": 3000, "duracion_s": 1500, "inicio": "2026-11-24T07:00:00-06:00", "fin": "2026-11-24T07:25:00-06:00"}
    cl.post("/api/app/actividades", json={"fuente": "hc", "actividades": [b]})
    with web_ctx.sesiones() as db:
        row = db.get(ActividadManual, aid)
        assert row.fc_prom is None and row.oculta is True


def _log(cl, km, tiempo, fecha="2026-11-25", tipo="correr", url="/actividad/nueva"):
    return cl.post(url, data={"csrf": csrf_de(cl.get(url).text), "tipo": tipo, "fecha": fecha, "distancia": km, "tiempo": tiempo}, follow_redirects=False)


def test_by_hand_at_most_10_km_a_day_counting_every_entry(web_ctx):
    from web.modelos import ActividadManual
    uid, cl = listo(web_ctx)
    assert _log(cl, "6", "40:00").status_code == 303
    r = _log(cl, "4.5", "30:00", tipo="caminar")
    assert r.status_code == 400 and "10 km por día" in r.text
    walk = cl.post("/caminata/nueva", data={"csrf": csrf_de(cl.get("/caminata/nueva").text), "dia": "otro", "fecha": "2026-11-25", "km": "5", "h": "1", "min": "0"},
                   follow_redirects=False)
    assert walk.status_code == 400 and "10 km por día" in walk.text
    assert _log(cl, "4", "50:00", tipo="caminar").status_code == 303
    assert _log(cl, "10", "1:10:00", fecha="2026-11-24").status_code == 303   # another day
    with web_ctx.sesiones() as db:
        first = db.scalar(sa.select(ActividadManual).where(ActividadManual.distancia_m == 6000)).id
    assert _log(cl, "7", "45:00", url=f"/actividad/{first}").status_code == 400   # an edit cannot get around it
    assert _log(cl, "5", "35:00", url=f"/actividad/{first}").status_code == 303


@pytest.mark.parametrize("km, seconds, counts", [(43, 7200, False), (5.2, 5.2 * 178, False), (5.2, 5.2 * 185, True), (4.9, 4.9 * 170, True), (21.1, 21.1 * 200, True)])
def test_over_5_km_nobody_runs_faster_than_3_minutes_per_km(km, seconds, counts):
    """Two hours by bike with the app's GPS counted as a 43 km run."""
    from web.modelos import ActividadManual
    from web.sources import dedupe
    row = ActividadManual(tipo="correr", distancia_m=round(km * 1000), duracion_s=round(seconds), origen="app", fc_prom=150)
    assert dedupe.not_credible(row) is not counts
