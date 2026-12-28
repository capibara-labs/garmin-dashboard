"""Walk the emulator through the watch connection of someone who still uses the old GitHub way.

Usage: old_way_check.py <server_log> <output_dir>   (same server, APK and emulator as capture.py)
Signs in, gets the steps of the watch, really connects to Health Connect, disconnects GitHub from the dialog, then signs out and
in again: the watch is asked for again and the diagnosis is always there.
"""

import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import capture as c  # noqa: E402

HEALTH = ("READ_EXERCISE", "READ_HEART_RATE", "READ_DISTANCE", "READ_RESTING_HEART_RATE", "READ_SLEEP", "READ_HEART_RATE_VARIABILITY",
          "READ_HEALTH_DATA_IN_BACKGROUND")


def demo(path: str) -> None:
    assert b"ok" in urllib.request.urlopen(f"http://127.0.0.1:8001/_demo/{path}", timeout=10).read()


def text(*wanted):
    return lambda n: n.get("text", "").replace("&#39;", "'") in wanted


def press(*wanted, timeout=30) -> None:
    c.tap(c.wait_node(text(*wanted), timeout))


def enter(log: Path, first: bool) -> None:
    c.tap(c.wait_node(lambda n: "email" in n.get("text", "").lower()))
    c.tap(c.wait_node(lambda n: n.get("class", "").endswith("EditText")))
    c.shell("input", "text", c.EMAIL)
    c.shell("input", "keyevent", "KEYCODE_BACK")
    seen = len(c.codes_in(log))
    c.tap([n for n in c.ui_nodes() if n.get("class", "").endswith("Button")][0])
    time.sleep(3)
    c.tap(c.wait_node(lambda n: n.get("class", "").endswith("EditText")))
    c.shell("input", "text", c.new_code(log, seen))
    c.shell("input", "keyevent", "KEYCODE_BACK")
    c.tap([n for n in c.ui_nodes() if n.get("class", "").endswith("Button")][0])
    if first:
        press("Not now")   # notifications


def click(selector_text: str, timeout=40) -> None:
    """Clicks a button of the page by its text."""
    c.wait_anchor(selector_text, timeout)
    found = c.cdp("(() => { const b = [...document.querySelectorAll('button,a')].find(e => e.textContent.includes("
                  f"{selector_text!r}) && e.offsetParent); if (b) b.click(); return !!b; }})()")
    assert found, selector_text


def main() -> None:
    log, out = Path(sys.argv[1]), Path(sys.argv[2])

    def shot(name: str) -> None:
        time.sleep(1.5)
        (out / f"android-{name}.png").write_bytes(c.adb("exec-out", "screencap", "-p", binary=True))
        print("ok", name, flush=True)

    c.shell("pm", "clear", c.PACKAGE)
    c.shell("cmd", "locale", "set-app-locales", c.PACKAGE, "--locales", "en-US")
    demo("old-way")
    c.launch()
    time.sleep(4)
    enter(log, first=True)

    # The question, the watch and its steps.
    press("Yes, connect it")
    press("Garmin")
    c.wait_node(lambda n: "Health Connect" in n.get("text", "") and "Garmin Connect" in n.get("text", ""))
    shot("1-steps")
    press("Continue without a watch")
    c.wait_web()
    c.wait_anchor("Connect my watch")
    shot("2-card")

    # From the card, with the permissions given (the system's own sheet is not driven here).
    for permission in HEALTH:
        c.shell("pm", "grant", c.PACKAGE, f"android.permission.health.{permission}")
    click("Connect my watch")
    c.wait_node(text("Diagnosis", "Status"))
    shot("3-diagnosis")
    c.tap(c.wait_node(lambda n: n.get("text", "") in ("Connect", "Give all permissions")))
    time.sleep(5)
    shot("4-connected")
    c.shell("input", "keyevent", "KEYCODE_BACK")

    # The app sees the watch: the dialog, and out of GitHub.
    demo("watch-seen")
    c.launch()
    time.sleep(4)
    c.wait_web()
    c.wait_anchor("Your watch is connected!")
    shot("5-dialog")
    click("Yes, disconnect GitHub")
    c.wait_anchor("How to delete your GitHub copy")
    shot("6-delete")

    # Signing out disconnects it, so signing in asks again.
    c.cdp("location.href = '/salir'; true")
    click("Sign out")
    time.sleep(3)
    enter(log, first=False)
    c.wait_node(text("Connect your watch again"))
    shot("7-again")
    press("Not now")
    c.wait_web()
    c.cdp("location.href = '/ajustes/inicio'; true")
    c.wait_anchor("Connect your watch and diagnosis")
    shot("8-settings")
    click("Connect your watch and diagnosis")
    c.wait_node(text("Your watch is not connected: your workouts are not arriving."))
    shot("9-diagnosis-off")


if __name__ == "__main__":
    main()
