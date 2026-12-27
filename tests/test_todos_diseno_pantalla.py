"""The redesigned group screens (chats tab, group map, chat, sheets, stage change, leave and pause) with a group on a NEW trip, in node.
The scenes of `test_diseno_grupos_pantalla.py` are reused with the group started on `yucatan_orden`."""
import pytest

import test_diseno_grupos_pantalla as base
from ayudas import post_grupos
from test_diseno_grupos_pantalla import (  # noqa: F401 - the tests themselves (collected here, run on the new trip)
    test_a_sheet_over_the_full_screen_map_owns_escape_and_back_and_inert_is_restored, test_chat_header_has_back_and_map_button_and_back_goes_where_it_came_from,
    test_contribution_sheet_lists_the_same_people_as_the_bar, test_more_sheet_lists_everything_and_settings_only_for_the_admin,
    test_pulling_down_in_the_chat_scrolls_the_messages_and_never_refreshes_the_page,
    test_unread_number_is_on_the_chats_tab_and_the_list_has_every_group)

pytestmark = pytest.mark.para_todos


@pytest.fixture(autouse=True)
def _on_the_new_trip(monkeypatch):
    original = base._montar
    monkeypatch.setattr(base, "_montar", lambda ctx, *args, **kw: original(ctx, *args, **{**kw, "orden": True, "pais": "yucatan_orden"}))


def test_full_screen_map_of_a_new_trip_opens_and_closes_with_the_button_escape_and_back(web_ctx):
    m, uid, cl = base._montar(web_ctx)
    out = base._correr(m, cl, """
await go("#viaje"); await asentar(60);
const dentro = () => q(".dg-mapa-dentro .mg-caja").length;
const out = { dentroAntes: dentro() };
window.scrollY = 240;
q(".dg-mapa-toque")[0].click();
out.pleno = q(".dg-pleno").length; out.enPleno = q(".dg-pleno .mg-caja").length; out.dentroAbierto = dentro();
q(".dg-pleno .dg-cerrar")[0].click(); await asentar(10);
out.cerradoPleno = q(".dg-pleno").length; out.devuelto = dentro(); out.scroll = window.scrollY;
q(".dg-mapa-toque")[0].click();
const tecla = new window.Event("keydown", { bubbles: true }); tecla.key = "Escape";
document.dispatchEvent(tecla); await asentar(10);
out.trasEscape = q(".dg-pleno").length; out.devuelto2 = dentro();
q(".dg-mapa-toque")[0].click();
window.dispatchEvent(new window.Event("popstate")); await asentar(10);
out.trasAtras = q(".dg-pleno").length; out.devuelto3 = dentro(); out.inerte = q("body > *").filter((e) => e.inert).length;
return out;
""")
    assert out["dentroAntes"] == 1 and out["pleno"] == 1 and out["enPleno"] == 1, out   # (the new map is built again in full screen: the small one stays)
    assert out["cerradoPleno"] == 0 and out["devuelto"] == 1 and out["scroll"] == 240, out
    assert out["trasEscape"] == 0 and out["devuelto2"] == 1, out
    assert out["trasAtras"] == 0 and out["devuelto3"] == 1 and out["inerte"] == 0, out


def test_the_chat_tab_and_the_group_screen_of_a_new_trip_show_the_goal_and_the_stage(web_ctx):
    m, uid, cl = base._montar(web_ctx)
    out = base._correr(m, cl, """
await go("#viaje"); await asentar(60);
const viajes = { meta: txt(".dg-meta"), mapa: q(".dg-mapa").length, barra: q(".aporte").length, titular: txt(".dg-titular") };
await go("#chats"); await asentar(30);
return { viajes, chats: q(".fila-chat").length };
""")
    assert out["viajes"]["mapa"] == 1 and out["viajes"]["barra"] == 1 and out["chats"] == 1, out
    assert out["viajes"]["meta"] and out["viajes"]["meta"][0].startswith("Etapa 1 de 9 · Meta:"), out


def test_pausing_and_leaving_from_a_new_trip_group_screen_keeps_the_screens_working(web_ctx):
    m, uid, cl = base._montar(web_ctx)
    assert post_grupos(cl, f"/grupos/{m.gid}/pausar", pausado="1").status_code in (200, 303)
    out = base._correr(m, cl, """
await go("#viaje"); await asentar(30);
return { mapa: q(".dg-mapa").length, ultimo: q(".dg-ultimo").length };
""")
    assert out["mapa"] == 0 and out["ultimo"] == 1, out
    assert post_grupos(cl, f"/grupos/{m.gid}/pausar", pausado="0").status_code in (200, 303)
    assert post_grupos(m.cb, f"/grupos/{m.gid}/salir").status_code in (200, 303)
    out = base._correr(m, cl, """
await go("#viaje"); await asentar(30);
return { mapa: q(".dg-mapa").length, barra: q(".aporte").length };
""")
    assert out["mapa"] == 1 and out["barra"] == 1, out
