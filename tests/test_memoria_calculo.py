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
