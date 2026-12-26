"""Y1 (docs/PLAN_VIAJES_EN_ORDEN.md): Yucatán and Holanda as circuits in the app: the big map names the place where the trip closes once, coming BACK
on an old route is not the last stage (only the old loop route is), the old loop route delivers what it passed, and the new lap after the last stage."""
from datetime import date, timedelta

import sqlalchemy as sa

from viaje import orden
from web import viaje_etapas
from web.modelos import PasoLugar, Sello, Usuario
from ayudas import csrf_de
from test_pantallas_node import Mundo, pintar
from test_sitio_viaje import con_node
from test_viaje_etapas import D0, correr, elegir, persona, prender, revisar, sellos, viaje_de
from test_viaje_orden_pantalla import GRABA_POST

YUCATAN, HOLANDA = "yucatan_orden", "holanda_orden"
VIEJO = {YUCATAN: "yucatan", HOLANDA: "holanda"}


def viaje_json(cl):
    return cl.get("/api/viaje").json()


def trip(d, zona):
    return next(x for x in d["orden"]["viajes"] if x["pais"] == zona)


def terminar(web_ctx, uid, dia, zona):
    """One activity that finishes the stage under way (its remaining km plus a bit less than a km); the day after the last one counts."""
    with web_ctx.sesiones() as db:
        estado = next(x for x in viaje_etapas.estado(db, db.get(Usuario, uid), viaje_de(db, uid), D0)["viajes"] if x["pais"] == zona)
        falta = next(e for e in estado["etapas"] if e["id"] == estado["ruta_actual"])["faltan"]
        correr(db, uid, dia, falta + 0.05)
    return revisar(web_ctx, uid, dia)


def sembrar_viejo(web_ctx, uid, zona, ruta, clave="p", dias=30, idas=1, regresos=0, nombre=None):
    with web_ctx.sesiones() as db:
        fecha = D0 - timedelta(days=dias)
        db.add(Sello(usuario_id=uid, pais=VIEJO[zona], ruta=ruta, clave=clave, grupo_nombre=nombre, fecha=fecha, idas=idas, regresos=regresos, ultima=fecha))
        db.commit()


def entregado(web_ctx, uid, zona):
    with web_ctx.sesiones() as db:
        return sorted({s.ruta for s in db.scalars(sa.select(Sello).where(Sello.usuario_id == uid, Sello.pais == zona))})


# ---- The big map of a circuit ----
@con_node
def test_the_big_map_of_a_circuit_names_the_place_where_it_closes_once_and_the_small_map_of_each_piece_names_its_two_ends(web_ctx):
    resultados = {}
    for zona, inicio in ((YUCATAN, "Mérida"), (HOLANDA, "La Haya")):
        m = Mundo(web_ctx)
        uid, cl = m.persona("Circuito " + zona, con_datos=True)
        prender(web_ctx, uid)
        csrf = csrf_de(cl.get("/grupos/nuevo").text)
        assert cl.post("/api/viaje/elegir", data={"csrf": csrf, "pais": zona, "ruta": ""}).status_code == 200
        res = pintar(m.capturar(cl), ["#viaje/mio"], guion=GRABA_POST + """
const nombres = (box) => [...box.querySelectorAll("text")].map((t) => t.textContent);
const big = MAPA_GRANDE.ultimo;   // the piece map lives in Tu viaje and in the group screen: one is put on this page to look at it
const made = MAPA_GRANDE.pieza(big.trip, big.trip.pieza_actual, { ...big.ops, estado: {} });
document.querySelector(".vo-card").append(made.box);
if (!made.built) made.build();   // the shim's IntersectionObserver never fires
const mapas = q(".mg-caja");
const pieza = mapas.find((b) => b.className.includes("mg-pieza"));
const grande = mapas.find((b) => !b.className.includes("mg-pieza"));
return { cuantos: mapas.length, chico: nombres(pieza), grande: nombres(grande) };
""")
        assert res["errores"] == [], res["errores"]
        resultados[zona] = (res["guion"], inicio)
    for zona, (out, inicio) in resultados.items():
        assert out["cuantos"] >= 2
        assert out["chico"][0:1] == [inicio] or inicio in out["chico"]   # the first piece starts at the start place
        assert out["grande"].count(inicio) == 1, (zona, out["grande"])   # the big map says it once: the last stage names the place the circuit closes on


# ---- The backfill of a circuit ----
def test_coming_back_on_an_old_route_is_not_the_last_stage_but_the_old_loop_route_is(web_ctx):
    for zona, ruta_regreso, ruta_vuelta, esperado_regreso, esperado_vuelta in (
            (YUCATAN, "chichen", "vuelta", ["yu_chichen_itza"], "yu_merida"),
            (HOLANDA, "keukenhof", "vuelta_holanda", ["ho_keukenhof"], "ho_la_haya")):
        uid, cl = persona(web_ctx, f"y1reg-{zona}@x.com", encendido=False)
        sembrar_viejo(web_ctx, uid, zona, ruta_regreso, idas=1, regresos=2)   # went and came back to the start: the start is not a stage
        prender(web_ctx, uid)
        viaje_json(cl)
        assert entregado(web_ctx, uid, zona) == esperado_regreso, zona
        uid2, cl2 = persona(web_ctx, f"y1vuelta-{zona}@x.com", encendido=False)
        sembrar_viejo(web_ctx, uid2, zona, ruta_vuelta)   # the loop: its last stop is the start itself
        prender(web_ctx, uid2)
        viaje_json(cl2)
        assert esperado_vuelta in entregado(web_ctx, uid2, zona), zona


def test_the_old_loop_route_of_yucatan_delivers_what_it_passed_and_not_what_it_did_not(web_ctx):
    uid, cl = persona(web_ctx, "y1loop@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, YUCATAN, "vuelta", clave="g3", nombre="Los de Mérida", dias=20)
    with web_ctx.sesiones() as db:   # what the old code writes when a loop is done: its places passed, day by day
        for i, lugar in enumerate(("campeche", "bacalar", "tulum", "cancun", "chichen_itza", "merida")):
            db.add(PasoLugar(usuario_id=uid, pais="yucatan", ruta="vuelta", clave="g3", lugar=lugar, fecha=D0 - timedelta(days=20 - i)))
        for i, ruta in ((0, "campeche"), (1, "bacalar"), (3, "cancun"), (4, "chichen")):   # and the «de paso» stamps of the old routes that end at those places
            db.add(Sello(usuario_id=uid, pais="yucatan", ruta=ruta, clave="g3", grupo_nombre="Los de Mérida", fecha=D0 - timedelta(days=20 - i), idas=1,
                         de_paso=True, ultima=D0 - timedelta(days=20 - i)))
        db.commit()
    prender(web_ctx, uid)
    d = trip(viaje_json(cl), YUCATAN)
    hechas = {e["id"] for e in d["etapas"] if e["hecha"]}
    assert hechas == {"yu_campeche", "yu_bacalar", "yu_playa_del_carmen", "yu_cancun", "yu_holbox", "yu_chichen_itza", "yu_merida"}   # not Progreso, not Izamal
    with web_ctx.sesiones() as db:
        por = sellos(db, uid)
        assert por["yu_holbox"].fecha == por["yu_cancun"].fecha and por["yu_holbox"].grupo_nombre == "Los de Mérida"   # it came with Cancún
        assert por["yu_playa_del_carmen"].fecha == por["yu_bacalar"].fecha


def test_holbox_takes_the_day_and_group_of_cancun_not_the_earliest_stamp_of_the_person(web_ctx):
    uid, cl = persona(web_ctx, "y1holbox@x.com", encendido=False)
    sembrar_viejo(web_ctx, uid, YUCATAN, "progreso", dias=80, nombre="Los primeros")
    sembrar_viejo(web_ctx, uid, YUCATAN, "cancun", dias=10, nombre="Los de Cancún")
    prender(web_ctx, uid)
    viaje_json(cl)
    with web_ctx.sesiones() as db:
        por = sellos(db, uid)
        assert (por["yu_holbox"].fecha, por["yu_holbox"].grupo_nombre) == (D0 - timedelta(days=10), "Los de Cancún")
        assert (por["yu_progreso"].fecha, por["yu_progreso"].grupo_nombre) == (D0 - timedelta(days=80), "Los primeros")
        assert "yu_playa_del_carmen" not in por and "yu_bacalar" not in por


# ---- The new lap ----
def test_after_the_last_stage_the_trip_goes_on_with_the_first_and_the_stamps_say_x2(web_ctx):
    for zona, primera, ultima in ((YUCATAN, "yu_progreso", "yu_merida"), (HOLANDA, "ho_kinderdijk", "ho_la_haya")):
        uid, cl = persona(web_ctx, f"y1lap-{zona}@x.com")
        for etapa in orden.stage_ids(zona):
            with web_ctx.sesiones() as db:
                db.add(Sello(usuario_id=uid, pais=zona, ruta=etapa, clave="p", fecha=D0 - timedelta(days=30), idas=1, ultima=D0 - timedelta(days=30)))
                db.commit()
        d = trip(viaje_json(cl), zona)
        assert d["completo"] is True and all(e["accion"] == "repeat" for e in d["etapas"])
        assert elegir(cl, ultima, pais=zona).status_code == 200   # repeat the last one (the circuit's closing stage)
        terminar(web_ctx, uid, date(2026, 12, 1), zona)
        with web_ctx.sesiones() as db:
            assert viaje_de(db, uid).ruta == primera   # after the last one, the first
            assert sellos(db, uid)[ultima].idas == 2
        terminar(web_ctx, uid, date(2026, 12, 2), zona)
        with web_ctx.sesiones() as db:
            assert sellos(db, uid)[primera].idas == 2
        assert trip(viaje_json(cl), zona)["etapas"][0]["veces"] == 2


def test_the_goal_stamps_have_gold_edge_and_medal_in_both_trips(web_ctx):
    for zona, meta, otra in ((YUCATAN, "yu_bacalar", "yu_izamal"), (HOLANDA, "ho_giethoorn", "ho_utrecht")):
        uid, cl = persona(web_ctx, f"y1meta-{zona}@x.com")
        with web_ctx.sesiones() as db:
            for ruta in (meta, otra):
                db.add(Sello(usuario_id=uid, pais=zona, ruta=ruta, clave="p", fecha=D0, idas=1, ultima=D0))
            db.commit()
        hoja = next(h for h in cl.get("/api/viaje").json()["pasaporte"]["hojas"] if h["pais"] == zona)
        por = {s["ruta"]: s for s in hoja["sellos"]}
        assert por[meta]["meta"] is True and por[meta]["medalla"]["nombre"] and not por[otra]["meta"] and "medalla" not in por[otra]
