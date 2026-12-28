"""`web.cli modo-viejo-reporte`: counts only, read-only; it says whether anybody is still in the old trips mode."""
from datetime import date

import viaje
from test_web_premios import grupo, usuario, viaje_personal
from web import cli
from web.modelos import Grupo, Premio, Sello, Usuario, Viaje

HOY = date(2026, 12, 1)


def _salida(web_ctx, capsys) -> dict:
    assert cli.main(["modo-viejo-reporte"], web_ctx.settings, web_ctx.motor) == 0
    lineas = capsys.readouterr().out.splitlines()
    return {l.rsplit(": ", 1)[0]: l.rsplit(": ", 1)[1] for l in lineas}


def _cifra(salida: dict, empieza: str) -> str:
    return next(v for k, v in salida.items() if k.startswith(empieza))


def test_nobody_in_the_old_mode_says_it_can_be_removed(web_ctx, capsys):
    with web_ctx.sesiones() as db:
        usuario(db, "Ana")
        db.commit()
    salida = _salida(web_ctx, capsys)
    assert _cifra(salida, "personas con viajes_en_orden") == "0" and _cifra(salida, "personas con diseno_grupos") == "0"
    assert _cifra(salida, "grupos con viajes_en_orden") == "0" and _cifra(salida, "cuentas que aún usan el tubo") == "0"
    assert _cifra(salida, "se puede quitar") == "sí"


def test_every_remaining_use_of_the_old_mode_is_counted_without_names(web_ctx, capsys):
    ruta_vieja = viaje.cargar("yucatan")["rutas"][0]["id"]
    with web_ctx.sesiones() as db:
        ana, beto, cora = usuario(db, "Ana"), usuario(db, "Beto"), usuario(db, "Cora")
        db.get(Usuario, ana).viajes_en_orden = False
        db.get(Usuario, beto).diseno_grupos = False
        db.get(Usuario, cora).borrado = date(2026, 12, 2)   # deleted: nobody counts them
        db.get(Usuario, cora).viajes_en_orden = False
        viaje_personal(db, ana, "yucatan", ruta_vieja, HOY)
        g, _ = grupo(db, [beto], "holanda", viaje.cargar("holanda")["rutas"][0]["id"], HOY)
        g.viajes_en_orden = False
        db.add(Grupo(nombre="Directo", directo=True, viajes_en_orden=False))   # a direct chat is not a group
        db.add(Premio(usuario_id=ana, zona="yucatan", clave="baile1", fecha=HOY))
        db.add(Sello(usuario_id=beto, pais="yucatan", ruta=ruta_vieja, clave="p", fecha=HOY, idas=1))
        db.commit()
    texto_antes = _salida(web_ctx, capsys)
    assert _cifra(texto_antes, "personas con viajes_en_orden") == "1" and _cifra(texto_antes, "personas con diseno_grupos") == "1"
    assert _cifra(texto_antes, "grupos con viajes_en_orden") == "1"
    assert _cifra(texto_antes, "viajes en curso").endswith("personales 1, de grupo 1")
    assert _cifra(texto_antes, "personas con premios") == "1" and _cifra(texto_antes, "personas con sellos") == "1"
    assert _cifra(texto_antes, "se puede quitar") == "no"
    assert cli.main(["modo-viejo-reporte"], web_ctx.settings, web_ctx.motor) == 0
    crudo = capsys.readouterr().out
    assert "x.com" not in crudo and "Ana" not in crudo and "Beto" not in crudo
    with web_ctx.sesiones() as db:   # read-only: nothing changed
        assert db.query(Viaje).count() == 2 and db.query(Premio).count() == 1
