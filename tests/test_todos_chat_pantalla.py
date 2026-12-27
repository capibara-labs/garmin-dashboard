"""Chat in node (optimistic send, failure, retry, polling, refresh) and the other JS reviews, with the scenes of `test_pantallas_node.py` started on a
NEW trip (production's mode) instead of an old route."""
import pytest

import test_pantallas_node as pantallas
from ayudas import csrf_de
# The tests themselves, collected here and run on the new trip. Left out on purpose: the ones of the small chat and the small group card of the old
# Viajes screen (`.chat-chico`, `.sn-panel .gm-todos`), which the redesigned screens replace (the big chat has its own tab).
from test_chat_optimista import (  # noqa: F401
    test_big_chat_failure_marks_the_bubble_keeps_the_text_and_retry_sends_the_same, test_big_chat_message_shows_at_once_and_becomes_firm_without_a_duplicate,
    test_big_chat_photo_follows_the_same_rule_and_order_is_the_servers, test_big_chat_server_copy_arriving_by_polling_first_does_not_duplicate,
    test_day_separator_only_moves_forward_and_never_repeats_hoy, test_refresh_function_repaints_coalesces_and_answers_false_without_network,
    test_refresh_with_notice_resolves_early_and_vibrates)
from test_revision_js import (  # noqa: F401
    test_a_photo_caption_with_line_breaks_matches_the_server_copy_that_uses_crlf, test_poll_cursor_does_not_jump_over_a_message_from_someone_else_when_mine_is_confirmed,
    test_small_card_summary_says_photo_for_a_photo_and_is_neutral_before_the_list_arrives, test_viajes_skip_path_asks_for_invitations_again)

pytestmark = pytest.mark.para_todos

ZONA = "yucatan_orden"


@pytest.fixture(autouse=True)
def _scenes_on_the_new_trip(monkeypatch):
    def personal(cl, ruta="progreso"):
        data = {"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": ""}
        assert cl.post("/api/viaje/elegir", data=data).status_code == 200

    def de_grupo(self, cl, ruta="progreso"):
        data = {"csrf": csrf_de(cl.get("/grupos/nuevo").text), "pais": ZONA, "ruta": ""}
        assert cl.post(f"/api/grupos/{self.gid}/viaje/elegir", data=data).status_code == 200
    monkeypatch.setattr(pantallas.Mundo, "viaje", staticmethod(personal))
    monkeypatch.setattr(pantallas.Mundo, "viaje_de_grupo", de_grupo)
