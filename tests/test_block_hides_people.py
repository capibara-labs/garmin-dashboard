"""After blocking or reporting a person, nothing that names or shows people for this viewer includes them: chat header, mentions picker,
group page, push text and the open chat itself. The English text names the real English menu."""
import json
import re
from pathlib import Path

from ayudas import post_grupos as post
from test_chat_optimista import RED
from test_pantallas_node import caso_d, pintar
from test_web_avisos_grupo import suscribir
from test_web_moderation_block import bloquear, chat, escribe
from test_web_viaje_grupo import Mundo
from web import viajes_orden
from web.modelos import MiembroGrupo

ROOT = Path(__file__).resolve().parent.parent


def report_person(cl, uid):
    assert post(cl, "/api/reportes", tipo="persona", id=str(uid), motivo="spam").status_code == 200


def test_chat_members_leave_out_blocked_and_reported(web_ctx):
    m = Mundo(web_ctx)
    me = m.cl["Carla"]
    assert {x["nombre"] for x in chat(me, m.gid)["miembros"]} == {"Ana", "Beto"}
    assert bloquear(me, m.ids["Beto"]).status_code == 200
    assert [x["nombre"] for x in chat(me, m.gid)["miembros"]] == ["Ana"]
    report_person(me, m.ids["Ana"])
    assert chat(me, m.gid)["miembros"] == []


def group_page_rows(html):
    return re.findall(r"<li[ >].*?</li>", html.split('class="pila" aria-label=')[1].split("</ul>")[0], re.S)


def test_group_page_hides_them_but_an_admin_can_still_remove_them(web_ctx):
    m = Mundo(web_ctx)
    member, admin = m.cl["Carla"], m.cl["Ana"]
    bloquear(member, m.ids["Beto"])
    page = member.get(f"/grupos/{m.gid}").text
    assert "Beto" not in page and len(group_page_rows(page)) == 2
    bloquear(admin, m.ids["Beto"])
    page = admin.get(f"/grupos/{m.gid}").text
    rows = [r for r in group_page_rows(page) if f"/grupos/{m.gid}/quitar/{m.ids['Beto']}" in r]
    assert len(rows) == 1
    assert "/juntos/persona/" not in rows[0] and "avatar" not in rows[0] and f"/admin/{m.ids['Beto']}" not in rows[0]
    assert post(admin, f"/grupos/{m.gid}/quitar/{m.ids['Beto']}").status_code == 303
    assert "Beto" not in admin.get(f"/grupos/{m.gid}").text


def test_push_never_names_a_reported_or_blocked_person(web_ctx):
    m = Mundo(web_ctx)
    for i, name in enumerate(m.ids):
        suscribir(web_ctx, m.ids[name], "abc"[i])
    received = lambda: sorted(e.endpoint[-1] for e in web_ctx.push_enviados)   # noqa: E731
    report_person(m.cl["Carla"], m.ids["Ana"])
    web_ctx.push_enviados.clear()
    escribe(m.cl["Ana"], m.gid, "hola a todos")
    assert received() == ["b"]
    bloquear(m.cl["Carla"], m.ids["Beto"])
    web_ctx.push_enviados.clear()
    escribe(m.cl["Ana"], m.gid, f"@{{{m.ids['Beto']}}} ven")   # Carla reported Ana: nothing for Carla; Beto reads their own name
    assert received() == ["b"]


def test_push_text_does_not_name_a_blocked_person_who_is_mentioned(web_ctx, monkeypatch):
    m = Mundo(web_ctx)
    for i, name in enumerate(m.ids):
        suscribir(web_ctx, m.ids[name], "abc"[i])
    bloquear(m.cl["Carla"], m.ids["Beto"])
    sent = []
    from web import push
    monkeypatch.setattr(push, "notificar_varios", lambda db, settings, avisos, mandar=None: sent.extend(avisos) or len(avisos))
    escribe(m.cl["Ana"], m.gid, f"@{{{m.ids['Beto']}}} ven")
    texts = {a.usuario.id: a.texto_de("es")[1] for a in sent}
    assert "Beto" in texts[m.ids["Beto"]] and "Beto" not in texts[m.ids["Carla"]]


def test_trip_headline_does_not_name_a_hidden_admin(web_ctx):
    m = Mundo(web_ctx)
    with web_ctx.sesiones() as db:
        db.query(MiembroGrupo).filter_by(grupo_id=m.gid, usuario_id=m.ids["Ana"]).update({"rol": "admin"})
        db.commit()
        assert viajes_orden._nombres_de_admin(db, [m.gid], m.ids["Carla"]) == {m.gid: "Ana"}
    bloquear(m.cl["Carla"], m.ids["Ana"])
    with web_ctx.sesiones() as db:
        assert viajes_orden._nombres_de_admin(db, [m.gid], m.ids["Carla"]) == {}


# --- the open chat, without reloading (the whole site in node) ---

def test_open_chat_drops_the_person_from_header_messages_and_list_at_once(web_ctx):
    m, cl, _, _ = caso_d(web_ctx)
    captured = m.capturar(cl)
    url = f"/api/grupos/{m.gid}/chat"
    before = chat(cl, m.gid)
    after = json.dumps({**before, "miembros": [], "mensajes": []})
    result = pintar(captured, [f"#juntos/{m.gid}/chat"], guion=RED + f"""
const out = {{}};
const header = () => chatS.sub.textContent;
out.before = header();
const other = chatS.msgs.find((x) => x.autor && !x.yo).autor;
const asked = [];
const previous = globalThis.fetch;
globalThis.fetch = (address, options = {{}}) => {{
  asked.push(String(address));
  if (String(address) === "{url}") {{
    return Promise.resolve({{ ok: true, status: 200, headers: {{ get: () => "application/json" }}, json: async () => ({after}) }});
  }}
  if (String(address) === "/api/bloqueos") {{
    return Promise.resolve({{ ok: true, status: 200, headers: {{ get: () => "application/json" }}, json: async () => ({{}}) }});
  }}
  return previous(address, options);
}};
modBloquear(other.id, other.nombre, () => chatQuitarDe(chatS, other.id));
document.querySelector("dialog .botones .boton").click();
await asentar(30);
out.after = header();
out.mine = chatS.msgs.filter((x) => x.autor && x.autor.id === other.id).length;
out.asked = asked;
return out;
""")
    assert result["errores"] == [], "\n".join(result["errores"])[:3000]
    out = result["guion"]
    assert "Beto" in out["before"] and "Beto" not in out["after"]
    assert out["mine"] == 0
    assert url in out["asked"] and "/api/grupos" in out["asked"] and "/api/amigos/chats" in out["asked"]


def test_english_texts_name_the_english_menus():
    english = (ROOT / "i18n" / "en.yaml").read_text(encoding="utf-8")
    values = [line.split(":", 1)[1] for line in english.splitlines() if ":" in line and not line.startswith("#")]
    assert [v for v in values if re.search(r"\b(Ajustes|Entreno|Viajes|Perfil|Grupos|Mensajes|Notificaciones)\b", v)] == []
