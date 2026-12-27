"""With everything on, the pet won in an ordered trip is also reminded on Hoy until it is chosen (it only was for the old zones)."""
from datetime import date

import pytest

from ayudas import listo
from web import pendientes
from web.modelos import Premio, Usuario

pytestmark = pytest.mark.para_todos


@pytest.mark.parametrize("zona,nombre", [("baja_california", "Baja California"), ("camino_santiago", "Camino de Santiago"),
                                         ("yucatan_orden", "Yucatán"), ("holanda_orden", "Holanda")])
def test_a_pet_won_in_an_ordered_trip_is_reminded_until_chosen(web_ctx, zona, nombre):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona=zona, clave="mascota", fecha=date(2026, 11, 20)))
        db.commit()
        linea = pendientes.de(db, db.get(Usuario, uid), date(2026, 11, 25), "es", None, None)
    assert linea is not None and linea["tipo"] == "mascota" and linea["href"] == f"#monito/{zona}"
    assert linea["texto"].startswith("Ganaste una mascota en ")
    with web_ctx.sesiones() as db:   # once chosen, the reminder goes away
        db.query(Premio).filter_by(usuario_id=uid, zona=zona, clave="mascota").one().eleccion = "x"
        db.commit()
        assert pendientes.de(db, db.get(Usuario, uid), date(2026, 11, 25), "es", None, None) is None
