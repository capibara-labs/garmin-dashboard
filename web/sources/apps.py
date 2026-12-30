"""The sources a person can pick in «connect» (docs/PLAN_CONECTAR.md) and the package (Android) or bundle (iOS) prefixes of
the app that writes their workouts to Health Connect / Apple Health. Used by the 10 km rule (`dedupe`) and the connection report."""

PREFIXES: dict[str, tuple[str, ...]] = {
    "strava": ("com.strava",),                              # com.strava, com.strava.stravaride
    "adidas": ("com.runtastic",),                           # com.runtastic.android, com.runtastic.Runtastic
    "apple": ("com.apple.health",),                         # iOS adds a device id: com.apple.health.<UUID>
    "garmin": ("com.garmin",),
    "samsung": ("com.sec.android.app.shealth",),
    "pixel": ("com.fitbit", "com.google.android.apps.health", "com.google.android.apps.fitness"),
    "fitbit": ("com.fitbit",),
    "huawei": ("com.huawei",),
    "xiaomi": ("com.xiaomi", "com.mi.health"),
    "amazfit": ("com.huami", "HM.wristband"),
    "polar": ("fi.polar",),
    "coros": ("com.yf.smart.coros", "com.coros"),
    "suunto": ("com.stt.android", "com.sports-tracker.suunto"),
}
OTHER = "other"   # a watch we do not list: any app that is none of the above
SOURCES = (*PREFIXES, OTHER)
RUNNING_APPS = ("strava", "adidas")   # they record runs with the phone alone, so often with no heart rate


def _starts(app: str, prefix: str) -> bool:
    """Only at a dot boundary or exact: `com.stravafake` is not Strava."""
    return app == prefix or app.startswith(prefix + ".")


def is_from(app: str | None, source: str) -> bool:
    """True when `app` (a package or bundle id) is the app of the source `source`."""
    if not app:
        return False
    if source == OTHER:
        return not any(_starts(app, p) for prefixes in PREFIXES.values() for p in prefixes)
    return any(_starts(app, p) for p in PREFIXES.get(source, ()))


def owners(app: str | None, platform: str, preferred: set[str]) -> list[str]:
    """The listed sources whose own app is `app`; none for an unknown one (`other` owns nothing). Fitbit's app is both `pixel` and
    `fitbit`: the ones the person has win, else the one the platform offers (Android has no `fitbit`)."""
    found = [source for source in PREFIXES if is_from(app, source)]
    if len(found) < 2:
        return found
    return [s for s in found if s in preferred] or ["pixel" if platform == "android" else "fitbit"]


def is_running_app(app: str | None) -> bool:
    return any(is_from(app, source) for source in RUNNING_APPS)
