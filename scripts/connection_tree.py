"""Writes apps/shared/connection_tree.json, what the tree of several sources shows (docs/PLAN_ARBOL.md section 3): the table that
the `SourceTree` function of Android and of iOS is tested against.
Run: .venv/bin/python scripts/connection_tree.py > apps/shared/connection_tree.json"""
import json

MAX_SHOWN = 3
GOOD = ("ok", "live")
TO_CONNECT = ("step1", "step2", "connect_failed", "permission_denied", "permission_distance", "connect_health", "choose")


def is_good(source: dict) -> bool:
    """Its runs get to the server as far as anyone knows: a run stuck on the way is not good."""
    return source["first"] in GOOD and source["second"] != "broken"


def word(source: dict) -> str:
    case, first, minutes = source["case"], source["first"], source["minutes"]
    if case == "old":
        return "old"   # «Last one: 3 months ago», grey: it may be disconnected or just unused
    if case == "ready":
        return "connected"
    if case == "on_the_way":
        return "on_the_way"
    if case == "checking":
        return "looking"
    if case == "step2" and minutes is not None:
        return "paused"   # it arrived before: signing out or disconnecting stopped the reading for all of them
    if case in TO_CONNECT or case.startswith("health_"):
        return "to_connect"
    if first in GOOD and source["second"] == "broken":
        return "stuck"
    if first in GOOD:
        return "arrives"
    return "cut" if first == "broken" else "run"


def source_tree(sources: list[dict], focused: str | None) -> dict:
    """`sources` in the order of the tree; `focused` is one of them (else the first one counts as focused)."""
    ids = [s["source"] for s in sources]
    pending = [s["source"] for s in sources if not is_good(s) and s["case"] != "old"]
    chosen = next((s for s in sources if s["source"] == focused), sources[0] if sources else None)
    visible = ids
    if len(ids) > MAX_SHOWN:
        other = chosen["source"]
        if other == ids[0]:
            other = next((i for i in pending if i != ids[0]), ids[1])
        visible = [ids[0], other]
    trunk = chosen["second"] if chosen else "off"
    if trunk in ("off", "assumed"):
        seen = [s["second"] for s in sources if s["second"] in GOOD]
        if seen:
            trunk = "live" if "live" in seen else "ok"
    return {"visible": visible, "more": len(ids) - len(visible), "hidden_pending": any(i not in visible for i in pending),
            "trunk": trunk, "words": {s["source"]: word(s) for s in sources}}


def at(source: str, case: str, first: str, second: str, minutes: int | None = None) -> dict:
    return {"source": source, "case": case, "first": first, "second": second, "minutes": minutes}


def arrived(source, minutes=60):
    return at(source, "arrived", "live", "live", minutes)


def old(source, minutes=130000):
    return at(source, "old", "assumed", "ok", minutes)


def step1(source, second="ok"):
    return at(source, "step1", "off", second)


def waiting(source):
    return at(source, "waiting", "assumed", "ok")


def ready(source, minutes=5760):
    return at(source, "ready", "ok", "ok", minutes)


def not_seen(source):
    return at(source, "ran_not_seen", "broken", "ok")


ROWS: list[dict] = []


def row(name: str, sources: list[dict], focused: str | None) -> None:
    ROWS.append({"name": name, "sources": sources, "focused": focused, **source_tree(sources, focused)})


row("nothing in the tree yet", [], None)
row("one source that arrives", [arrived("garmin")], "garmin")
row("one source added before connecting Health", [at("adidas", "step2", "off", "off")], "adidas")
row("one source, step 1 to do", [step1("adidas")], "adidas")
row("Garmin arrives, adidas just added", [arrived("garmin"), step1("adidas")], "adidas")
row("Garmin arrives, looking for adidas runs", [arrived("garmin"), at("adidas", "checking", "assumed", "assumed")], "adidas")
row("Garmin arrives, adidas waiting for its first run", [arrived("garmin"), waiting("adidas")], "adidas")
row("Garmin arrives, the adidas run does not show", [arrived("garmin"), not_seen("adidas")], "adidas")
row("Garmin arrives, adidas has runs from before", [arrived("garmin"), ready("adidas")], "adidas")
row("Garmin arrives, an adidas run is on its way", [arrived("garmin"), at("adidas", "on_the_way", "live", "ok", 5)], "adidas")
row("both arrive", [arrived("adidas", 30), arrived("garmin", 1500)], "adidas")
row("only an old one", [old("garmin")], "garmin")
row("Garmin old, adidas waiting for its first run", [old("garmin"), waiting("adidas")], "adidas")
row("four with an old one hidden: it is not pending", [arrived("garmin"), arrived("adidas", 90), arrived("samsung", 200), old("strava")], "garmin")
row("the focused one is not confirmed and another is: the trunk is the other's", [arrived("garmin"), step1("adidas", "assumed")], "adidas")
row("the focused one has a broken trunk: it always shows", [arrived("garmin"), at("adidas", "stuck_unknown", "live", "broken", 90)], "adidas")
row("the stuck one is hidden: the first focused brings it along",
    [arrived("garmin"), arrived("adidas", 90), arrived("samsung", 200), at("strava", "stuck_offline", "live", "broken", 40)], "garmin")
row("signed in again, nothing connected yet: what had arrived is paused",
    [at("garmin", "step2", "assumed", "off", 300), at("adidas", "step2", "assumed", "off", 90000), at("strava", "step2", "assumed", "off")], "garmin")
row("three: all of them show", [arrived("garmin"), arrived("adidas", 90), waiting("strava")], "strava")
row("four, all good, a hidden one focused", [arrived("garmin"), arrived("adidas", 90), arrived("samsung", 200), ready("strava")], "samsung")
FIVE = [arrived("garmin"), arrived("adidas", 90), arrived("samsung", 200), arrived("polar", 300), arrived("coros", 400)]
row("five, all good, the first focused: the first two", FIVE, "garmin")
MIXED = [arrived("garmin"), arrived("adidas", 90), arrived("samsung", 200), waiting("strava"), step1("polar")]
row("five, a hidden one focused: the first and it", [*FIVE[:3], ready("strava"), arrived("coros", 6000)], "strava")
row("five, the first focused: the first one that is not good comes along", MIXED, "garmin")
row("five, a pending one focused and another pending hidden", MIXED, "strava")
row("five, the second focused and two pending hidden", MIXED, "adidas")

if __name__ == "__main__":
    about = ("One row per situation of the tree of several sources. Read by the tests of Android and iOS (`SourceTree`). `sources` come "
             "in the order of the tree; `minutes` is the age of its newest arrived run (null = none). See docs/PLAN_ARBOL.md section 3.")
    head = json.dumps({"about": about, "rows": "@"}, ensure_ascii=False, indent=1)
    print(head.replace('"@"', "[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in ROWS) + "\n ]"))
