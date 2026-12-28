"""Round trips with everything on (production's mode): the screens of the new trips ask the database for about what the old ones did.
Before this was tightened (stamps and places read once per request, not once per trip) /api/viaje took 39 queries and the group trip 29."""
from datetime import date

import pytest

from test_web_consultas_viaje import Mundo, _contar
from web import datos_prueba
from web.modelos import DatoGarmin, Usuario

pytestmark = pytest.mark.para_todos


def _group_of_four(web_ctx):
    m = Mundo(web_ctx, ("Ana", "Beto", "Carla", "Dani"))
    with web_ctx.sesiones() as db:
        for uid in m.ids.values():
            u = db.get(Usuario, uid)
            datos_prueba.completar_perfil(db, u, "P")
            datos_prueba.llenar(db, u, "constante", set(datos_prueba.PARTES), date(2026, 11, 20), "P")
        db.commit()
    assert m.elegir("", pais="yucatan_orden").status_code == 200
    m.dia(22)
    with web_ctx.sesiones() as db:
        for i, quien in enumerate(("Ana", "Beto", "Carla")):
            db.add(DatoGarmin(usuario_id=m.ids[quien], tipo="actividad", clave=f"x{i}", contenido={
                "startTimeLocal": "2026-11-21T07:00:00", "activityType": {"typeKey": "running"}, "distance": (3 + i) * 1000, "duration": 1800}))
        db.commit()
    return m


def test_the_new_trip_screens_cost_about_what_the_old_ones_did(web_ctx):
    m = _group_of_four(web_ctx)
    cl = m.cl["Ana"]
    for url in (f"/api/grupos/{m.gid}/viaje", "/api/viaje", "/data.json", f"/api/grupos/{m.gid}"):
        cl.get(url)   # the first read settles what is pending (places, prizes, caches)
    group_trip = _contar(web_ctx, cl, f"/api/grupos/{m.gid}/viaje")
    assert len(group_trip) <= 24, len(group_trip)   # old screens: 18
    assert not any(s.startswith(("COMMIT", "INSERT", "UPDATE", "DELETE")) for s in group_trip)
    assert len(_contar(web_ctx, cl, "/api/viaje")) <= 21   # old: 14; the four trips used to cost 39
    assert len(_contar(web_ctx, cl, "/data.json")) <= 52   # +1: group invitations waiting (the Chats number); +1: `ui.sin_pulso`; old: 44 (lifetime km, plus one for `ui.vistos` and one for `ui.postales`)
    assert len(_contar(web_ctx, cl, f"/api/grupos/{m.gid}")) <= 36   # old: 35
