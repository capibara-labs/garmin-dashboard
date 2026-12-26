"""Round trips: the database is far from the server, so the cost of a request is its number of queries. These pin the trip endpoints and the group
page (the numbers were 34, 26 and 64 before `web/lecturas.py`) and check that a read that changed nothing does not write or commit."""
from datetime import date

import sqlalchemy as sa

from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401  (autouse fixture of that file)
from web import datos_prueba
from web.modelos import Usuario


def _contar(ctx, cl, ruta):
    sentencias = []
    antes = lambda conn, cur, st, *a: sentencias.append(st)   # noqa: E731
    sa.event.listen(ctx.motor, "before_cursor_execute", antes)
    try:
        r = cl.get(ruta)
    finally:
        sa.event.remove(ctx.motor, "before_cursor_execute", antes)
    assert r.status_code == 200
    return sentencias


def _mundo(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto", "Carla", "Dani"))
    with web_ctx.sesiones() as db:   # every member with settings and data, as in production (the cache of their base data.json is then used)
        for n in m.ids:
            u = db.get(Usuario, m.ids[n])
            datos_prueba.completar_perfil(db, u, "P")
            datos_prueba.llenar(db, u, "constante", set(datos_prueba.PARTES), date(2026, 11, 20), "P")
        db.commit()
    m.elegir("izamal")
    m.dia(22)
    from web.modelos import DatoGarmin
    with web_ctx.sesiones() as db:
        for i, q in enumerate(("Ana", "Beto", "Carla")):
            db.add(DatoGarmin(usuario_id=m.ids[q], tipo="actividad", clave=f"x{i}", contenido={
                "startTimeLocal": "2026-11-21T07:00:00", "activityType": {"typeKey": "running"}, "distance": (3 + i) * 1000, "duration": 1800}))
        db.commit()
    return m


def test_consultas_del_viaje_de_grupo_y_del_personal(web_ctx):
    m = _mundo(web_ctx)
    cl = m.cl["Ana"]
    cl.get(f"/api/grupos/{m.gid}/viaje")   # the first one writes whatever is pending (places, prizes)
    viaje = _contar(web_ctx, cl, f"/api/grupos/{m.gid}/viaje")
    assert len(viaje) <= 18, len(viaje)
    assert not any(s.startswith(("COMMIT", "INSERT", "UPDATE", "DELETE")) for s in viaje)
    personal = _contar(web_ctx, cl, "/api/viaje")
    assert len(personal) <= 14, len(personal)
    cl.get(f"/api/grupos/{m.gid}")   # the first one fills the caches of every member's base data.json
    pagina = _contar(web_ctx, cl, f"/api/grupos/{m.gid}")
    print("GRUPO", len(pagina))
    assert len(pagina) <= 45, len(pagina)


def test_lo_que_se_pide_dos_veces_se_pide_una(web_ctx):
    m = _mundo(web_ctx)
    cl = m.cl["Ana"]
    cl.get(f"/api/grupos/{m.gid}/viaje")
    texto = [" ".join(s.split()) for s in _contar(web_ctx, cl, f"/api/grupos/{m.gid}/viaje")]
    for fragmento in ("FROM reportes", "FROM bloqueos", "FROM viajes WHERE viajes.grupo_id", "FROM miembros_grupo JOIN usuarios", "FROM fotos_perfil"):
        assert sum(fragmento in s for s in texto) <= 1, fragmento
    assert sum("FROM sellos" in s and "DISTINCT" in s for s in texto) <= 1
    assert sum("FROM pasos_lugar" in s for s in texto) <= 1


def test_una_escritura_en_la_peticion_invalida_lo_recordado(web_ctx):
    from web import lecturas
    from web.modelos import Premio
    m = _mundo(web_ctx)
    with web_ctx.sesiones() as db:
        uid = m.ids["Ana"]
        antes = lecturas.premios_de(db, [uid])[uid]
        db.add(Premio(usuario_id=uid, zona="yucatan", clave="oro", fecha=date(2026, 11, 22)))
        assert len(lecturas.premios_de(db, [uid])[uid]) == len(antes) + 1   # the pending row is flushed first and the memo forgets
        db.execute(sa.delete(Premio).where(Premio.usuario_id == uid))
        assert lecturas.premios_de(db, [uid])[uid] == []
        db.rollback()
        assert len(lecturas.premios_de(db, [uid])[uid]) == len(antes)


def test_la_respuesta_del_viaje_trae_huella_y_da_304_con_la_misma(web_ctx):
    m = _mundo(web_ctx)
    cl = m.cl["Ana"]
    for url in (f"/api/grupos/{m.gid}/viaje", "/api/viaje"):
        r = cl.get(url)
        etag = r.headers["etag"]
        assert r.status_code == 200 and etag.startswith('"') and r.headers["cache-control"] == "no-store"
        assert cl.get(url).headers["etag"] == etag   # the same answer, the same hash
        igual = cl.get(url, headers={"If-None-Match": etag})
        assert igual.status_code == 304 and igual.content == b"" and igual.headers["etag"] == etag
        otra = cl.get(url, headers={"If-None-Match": '"viejo"'})
        assert otra.status_code == 200 and otra.content == r.content
    url = f"/api/grupos/{m.gid}/viaje"
    etag = cl.get(url).headers["etag"]
    m.dia(23)
    m.corre("Ana", 22, 9)
    nuevo = cl.get(url, headers={"If-None-Match": etag})
    assert nuevo.status_code == 200 and nuevo.headers["etag"] != etag   # something changed: a new answer with a new hash
    assert web_ctx.cliente().get(url, headers={"If-None-Match": etag}).status_code == 401   # no session: never a 304
