"""The in-process copy of each person's computed data.json (web/memoria.py): never another person's data, huella decides."""
import pytest
from sqlalchemy import event

from web import calculo, cuenta, memoria
from web.modelos import Ajustes, CacheData, Usuario
from ayudas import crear_usuario, listo


def contar_lecturas_de_cache(motor):
    vistas = []

    def antes(conn, cursor, statement, *a):
        if "FROM cache_data" in statement:
            vistas.append(statement)
    event.listen(motor, "before_cursor_execute", antes)
    return vistas


def test_store_decodes_a_fresh_object_each_time():
    s = memoria.Store()
    s.put(1, "h", "t", {"a": [1, 2]})
    primero, _ = s.get(1, "h")
    primero["a"].append(99)
    segundo, _ = s.get(1, "h")
    assert segundo == {"a": [1, 2]}


def test_store_other_huella_is_a_miss_and_drops_the_copy():
    s = memoria.Store()
    s.put(1, "h", "t", {"a": 1})
    assert s.get(1, "otra") is None
    assert s.get(1, "h") is None


def test_store_is_bounded_and_evicts_least_recently_used():
    import random
    azar = random.Random(1)
    datos = {"x": "".join(chr(33 + azar.randrange(90)) for _ in range(4000))}   # random text does not compress to nothing
    s = memoria.Store(max_bytes=9000)
    for uid in (1, 2, 3):
        s.put(uid, "h", "t", datos)
        s.get(1, "h")   # person 1 stays the most recent
    assert s.size() <= 9000
    assert s.get(1, "h") is not None
    assert s.get(2, "h") is None


def test_second_read_does_not_touch_cache_data_and_never_mixes_people(web_ctx):
    a, _ = listo(web_ctx, "a@x.com")
    b, _ = listo(web_ctx, "b@x.com")
    vistas = contar_lecturas_de_cache(web_ctx.motor)
    with web_ctx.sesiones() as db:
        da = calculo.calcular_base(db, db.get(Usuario, a))
        db_b = calculo.calcular_base(db, db.get(Usuario, b))
    with web_ctx.sesiones() as db:
        vistas.clear()
        calculo.precargar(db, [a, b])
        da2 = calculo.calcular_base(db, db.get(Usuario, a))
        db2 = calculo.calcular_base(db, db.get(Usuario, b))
        assert not vistas   # nothing read from cache_data
        assert da2 == da and db2 == db_b
        da2["ui"] = "changed by a caller"
    with web_ctx.sesiones() as db:
        assert calculo.calcular_base(db, db.get(Usuario, a)) == da   # the shared copy is intact
        # another person's entry is only ever served for that person's id and huella
        store = memoria.de(db)
        assert store.get(b, "huella-de-a") is None


def test_changed_huella_is_seen_at_once_and_old_copy_goes(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        calculo.calcular_base(db, db.get(Usuario, uid))
        fila = db.get(CacheData, uid)
        huella_vieja = fila.huella
        db.get(Ajustes, uid).version += 1
        db.commit()
        calculo.calcular_base(db, db.get(Usuario, uid))
        assert db.get(CacheData, uid).huella != huella_vieja
        assert memoria.de(db).get(uid, huella_vieja) is None   # the old copy is gone


def test_account_deletion_drops_the_copy(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        calculo.calcular_base(db, db.get(Usuario, uid))
        assert memoria.de(db).size() > 0
        cuenta.borrar_cuenta(db, db.get(Usuario, uid))
        assert memoria.de(db).size() == 0


def test_two_apps_do_not_share_copies(web_ctx):
    from web.db import crear_motor, crear_sesiones
    from web.modelos import Base
    otro = crear_motor("sqlite://")
    Base.metadata.create_all(otro)
    with web_ctx.sesiones() as db:
        memoria.de(db).put(1, "h", "t", {"a": 1})
    with crear_sesiones(otro)() as db2:
        assert memoria.de(db2).get(1, "h") is None


def test_precargar_rows_are_not_read_again_one_by_one(web_ctx):
    ids = [listo(web_ctx, f"p{i}@x.com")[0] for i in range(4)]
    with web_ctx.sesiones() as db:
        for uid in ids:
            calculo.calcular_base(db, db.get(Usuario, uid))
        memoria.de(db).clear()
    with web_ctx.sesiones() as db:
        usuarios = [db.get(Usuario, uid) for uid in ids]
        vistas = contar_lecturas_de_cache(web_ctx.motor)
        calculo.precargar(db, ids)
        for u in usuarios:
            calculo.calcular_base(db, u)
        assert len(vistas) == 1   # one IN query for all, no read per person


def test_an_hour_later_nothing_is_read_again_but_new_heart_rate_samples_are_seen_at_once(web_ctx, monkeypatch):
    """Recomputing reads the person's whole history from the database: it happens when something changed, not every half hour."""
    from datetime import timedelta
    from web.modelos import ActividadManual
    from web.sources import store
    uid, _ = listo(web_ctx, "a@x.com")
    armados = []
    original = calculo._armar
    monkeypatch.setattr(calculo, "_armar", lambda *a, **k: armados.append(1) or original(*a, **k))

    def leer():
        with web_ctx.sesiones() as db:
            calculo.calcular_base(db, db.get(Usuario, uid))
        return len(armados)
    assert leer() == 1
    real = calculo.ahora
    monkeypatch.setattr(calculo, "ahora", lambda: real() + timedelta(hours=1))
    assert leer() == 1
    monkeypatch.setattr(calculo, "ahora", lambda: real() + timedelta(hours=7))
    assert leer() == 2   # the safety net
    monkeypatch.setattr(calculo, "ahora", real)
    actividad = {**{k: None for k in (*store.FIELDS, *store.PAUSE_FIELDS, *store.RAW_FIELDS)}, "id": "s1", "fc": None, "tipo": "correr",
                 "fecha": real().date(), "duracion_s": 1800, "distancia_m": 5000}
    with web_ctx.sesiones() as db:
        store.upsert_activity(db, uid, "health_connect", actividad)
        db.commit()
    assert leer() == 3
    with web_ctx.sesiones() as db:
        fila = db.query(ActividadManual).filter_by(usuario_id=uid, source_id="s1").one()
        antes = fila.actualizada
        con_latidos = {**actividad, "fc": [[0, 120], [60, 150]], "fc_prom": 135}
        fila.fc_prom = 135   # the average was already there: only the samples are new
        db.commit()
        store.upsert_activity(db, uid, "health_connect", con_latidos)
        db.commit()
        assert fila.actualizada > antes
        antes = fila.actualizada
        assert store.upsert_activity(db, uid, "health_connect", con_latidos) == "same"
        db.commit()
        assert fila.actualizada == antes   # the phone re-sends the same samples: nothing is redone
    assert leer() == 4
