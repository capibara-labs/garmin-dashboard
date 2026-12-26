"""The queries of the group trip do not grow with the members or the laps (the database is far: every query is a round trip)."""
import pytest
import sqlalchemy as sa

from test_web_demo import CORREO, entrar_web, mundo  # noqa: F401 - the demo world fixture
from test_web_viaje_grupo import Mundo
from web.modelos import Grupo


def con_escucha(ctx, cl, ruta) -> int:
    consultas = []

    def escuchar(conn, cur, st, *resto):
        consultas.append(st)

    sa.event.listen(ctx.motor, "before_cursor_execute", escuchar)
    try:
        assert cl.get(ruta).status_code == 200
    finally:
        sa.event.remove(ctx.motor, "before_cursor_execute", escuchar)
    return len(consultas)


def armar(ctx, n: int, vueltas: int):
    nombres = [f"P{i}" for i in range(n)]
    m = Mundo(ctx, nombres)
    for v in range(vueltas):
        m.dia(21 + v)
        m.elegir("progreso", "P0")
        for q in nombres:
            m.corre(q, 21 + v, 40 // n + 1, clave=f"c{v}-{q}")
        if v < vueltas - 1:
            m.ver("P0")
    return m


def estable(ctx, m) -> int:
    ruta = f"/api/grupos/{m.gid}/viaje"
    for _ in range(2):   # the first reads may settle an arrival or fill what is kept (writes once)
        con_escucha(ctx, m.cl["P0"], ruta)
    return con_escucha(ctx, m.cl["P0"], ruta)


CUENTAS: dict = {}


@pytest.mark.parametrize("n,vueltas", [(2, 1), (5, 1), (10, 1), (5, 6), (10, 6), (2, 6)])
def test_group_trip_queries_stay_under_25_and_do_not_grow(web_ctx, n, vueltas):
    CUENTAS[(n, vueltas)] = estable(web_ctx, armar(web_ctx, n, vueltas))
    assert CUENTAS[(n, vueltas)] < 25
    if (2, 1) in CUENTAS:   # the same number (a couple of settings/cache reads may differ) for 2, 5 and 10 members and 1 and 6 laps
        assert CUENTAS[(n, vueltas)] <= CUENTAS[(2, 1)] + 3


def test_demo_world_group_trip_is_under_25_queries(mundo):   # noqa: F811
    cl = mundo.cliente()
    entrar_web(cl)
    with mundo.sesiones() as db:
        gid = db.scalars(sa.select(Grupo)).one().id
    ruta = f"/api/grupos/{gid}/viaje"
    cl.get(ruta)
    assert con_escucha(mundo, cl, ruta) < 25
    cl.get("/api/viaje")
    assert con_escucha(mundo, cl, "/api/viaje") <= 16
