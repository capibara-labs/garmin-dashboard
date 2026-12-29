"""site/actualizar.js: the open app moves to a new version without asking (pull to refresh, or back after 15 minutes), run in node."""
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORLD = """
const log = []; let now = 1e12, perf = 60000, online = true;
Date.now = () => now;
globalThis.performance = { now: () => perf };
const on = {}; const add = (n, f) => { (on[n] = on[n] || []).push(f); };
const fire = (n, e = {}) => (on[n] || []).forEach((f) => f(e));
let dialog = null, app = {};
globalThis.document = { currentScript: { dataset: { actualizando: "Actualizando", buscando: "Buscando", alDia: "Al dia" } }, hidden: false, addEventListener: add,
  querySelector: () => dialog, getElementById: () => app };
globalThis.window = globalThis; globalThis.scrollY = 240;
const box = {}; globalThis.sessionStorage = { setItem: (k, v) => { box[k] = v; } };
globalThis.location = { reload: () => log.push("reload") };
const sw = {}; const reg = { waiting: null, installing: null, updates: 0,
  update: () => { reg.updates++; return online ? Promise.resolve() : Promise.reject(new Error("offline")); }, addEventListener: (n, f) => { sw[n] = f; } };
const worker = () => ({ state: "installed", addEventListener: (n, f) => { worker.done = f; },
  postMessage: (m) => { log.push(m); reg.waiting = null; if (m === "SKIP_WAITING") setTimeout(() => sw.controllerchange(), 1); } });
Object.defineProperty(globalThis, "navigator", { configurable: true, value: { get onLine() { return online; }, serviceWorker: { controller: {},
  register: () => Promise.resolve(reg), addEventListener: (n, f) => { sw[n] = f; } } } });
eval(process.argv[1]);
const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
const arrive = () => { const w = worker(); reg.installing = w; sw.updatefound(); reg.installing = null; reg.waiting = w; worker.done(); };
const away = async (minutes) => { document.hidden = true; fire("visibilitychange"); now += minutes * 60000; document.hidden = false; fire("visibilitychange"); await wait(230); };
(async () => { await wait(1); %s console.log(JSON.stringify(out)); process.exit(0); })();
"""


def run(steps: str):
    r = subprocess.run(["node", "-e", WORLD % steps, (ROOT / "site/actualizar.js").read_text(encoding="utf-8")], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_new_version_waits_until_the_person_was_away_fifteen_minutes():
    assert run("arrive(); await wait(5); const a = [...log]; await away(14); const b = [...log]; await away(15); const out = [a, b, log, box];") == [
        [], [], ["SKIP_WAITING", "reload"], {"afterUpdate": "240"}]


def test_coming_back_only_looks_when_nothing_is_waiting_and_the_next_time_applies():
    assert run("await away(60); const a = [...log, reg.updates]; arrive(); await away(60); const out = [a, log];") == [[1], ["SKIP_WAITING", "reload"]]


def test_pull_to_refresh_applies_it_at_once():
    assert run("const none = await AhiVersion.apply(); arrive(); const ok = await AhiVersion.apply(); const early = [...log]; await wait(230); const out = [none, ok, early, log];") == [
        False, True, [], ["SKIP_WAITING", "reload"]]


@pytest.mark.parametrize("obstacle", [
    "online = false;", "dialog = {};", "app = null;",
    "fire('input', { target: { type: 'text', value: 'a medias', defaultValue: '', isConnected: true } });",
    "fire('input', { target: { type: 'checkbox', checked: true, defaultChecked: false, defaultValue: 'on', isConnected: true } });"])
def test_it_never_reloads_offline_or_in_the_middle_of_something(obstacle):
    assert run(f"arrive(); {obstacle} await away(30); const out = log;") == []


def test_a_touch_while_checking_the_connection_stops_it():
    assert run("arrive(); document.hidden = true; fire('visibilitychange'); now += 3e6; document.hidden = false; fire('visibilitychange'); fire('pointerdown'); await wait(230); const out = log;") == []


def test_a_page_just_opened_takes_the_worker_without_reloading():
    assert run("perf = 2000; arrive(); await wait(20); await away(30); const out = log;") == ["SKIP_WAITING"]


def test_another_tab_moved_on_so_this_one_reloads_when_the_person_returns():
    assert run("sw.controllerchange(); await wait(5); const a = [...log]; await away(20); const out = [a, log];") == [[], ["reload"]]


def test_the_number_in_the_footer_looks_and_applies():
    tap = "const b = { textContent: 'v1', dataset: {}, closest: () => b }; fire('click', { target: b }); await wait(1); const first = b.textContent;"
    assert run(f"{tap} await wait(480); const out = [first, b.textContent, log];") == ["Buscando", "Al dia", []]
    assert run(f"arrive(); {tap} await wait(700); const out = [first, b.textContent, log];") == ["Buscando", "Actualizando", ["SKIP_WAITING", "reload"]]


def test_no_dialog_is_left_and_the_apps_pull_uses_it():
    js = (ROOT / "site/actualizar.js").read_text(encoding="utf-8")
    assert "showModal" not in js and "createElement" not in js
    assert "version.ready() ? version.apply()" in (ROOT / "site/vistas.js").read_text(encoding="utf-8")
