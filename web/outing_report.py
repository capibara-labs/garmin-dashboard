"""Why an outing recorded with the app came out short: how often GPS points arrived and how exact they were. Read-only.

It prints times, accuracies and distances only: never a coordinate, a name or an e-mail (the route belongs to its owner)."""
from sqlalchemy import select

from dashboard.metricas import salida as mt_salida

from .modelos import ActividadManual, RutaSalida

LIMITS_M = (20, 30, 50, 100)   # accuracy limits to compare; the app uses 20, the server 30
GAP_S = 10                     # the app calls it a lost signal after this long without a valid point
APP_LIMIT_M = 20
MAX_GAPS = 25


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _distance_with(points: list, pauses: list, limit: int) -> int:
    """Metres the server rules would give if points up to `limit` metres of error counted."""
    kept = [[p[0], p[1], p[2], 1] for p in points if 0 <= p[3] <= limit]
    return mt_salida.analizar(kept, pauses)["distancia_m"]


def _gaps(points: list, limit: int) -> list[tuple[float, float, int]]:
    """[(from_s, to_s, points received in between but not exact enough)] for each stretch longer than GAP_S without a valid point."""
    out = []
    last = 0.0
    ignored = 0
    for p in points:
        if not 0 <= p[3] <= limit:
            ignored += 1
            continue
        now = p[0] / 1000
        if now - last > GAP_S:
            out.append((last, now, ignored))
        last = now
        ignored = 0
    return out


def lines_of(points: list, pauses: list | None = None) -> list[str]:
    """The report of one outing from its raw points [[t_ms, lat, lon, accuracy_m, alt], ...]. Pure."""
    well_formed = [p for p in points if isinstance(p, list) and len(p) >= 4 and all(isinstance(v, (int, float)) for v in p[:4])]
    points = sorted(well_formed, key=lambda p: p[0])
    if not points:
        return ["sin puntos"]
    errors = sorted(p[3] for p in points)
    middle = errors[len(errors) // 2]
    out = [f"puntos={len(points)} hasta={_clock(points[-1][0] / 1000)} error_mediano={middle:.0f} m error_max={errors[-1]:.0f} m"]
    counts = [f"<={limit} m: {sum(1 for e in errors if 0 <= e <= limit)}" for limit in LIMITS_M]
    out.append("puntos con error " + ", ".join(counts))
    out.append("distancia si se aceptara " + ", ".join(f"<={limit} m: {_distance_with(points, pauses or [], limit)} m" for limit in LIMITS_M))
    gaps = _gaps(points, APP_LIMIT_M)
    total = sum(b - a for a, b, _ in gaps)
    out.append(f"ratos de mas de {GAP_S} s sin punto util para la app: {len(gaps)}, en total {_clock(total)} (incluye pausas)")
    longest = sorted(sorted(gaps, key=lambda g: g[0] - g[1])[:MAX_GAPS])
    out += [f"  de {_clock(a)} a {_clock(b)}: llegaron {n} puntos poco exactos" for a, b, n in longest]
    return out


def recent(db, count: int = 3) -> list[str]:
    """The report of the last `count` outings recorded with the app, of anybody, newest first."""
    rows = db.execute(select(ActividadManual, RutaSalida.puntos).join(RutaSalida, RutaSalida.actividad_id == ActividadManual.id)
                      .order_by(ActividadManual.id.desc()).limit(count)).all()
    out = []
    for activity, points in rows:
        out.append(f"Salida #{activity.id} inicio={activity.inicio:%Y-%m-%d %H:%M} UTC fin={activity.fin:%H:%M} "
                   f"distancia={activity.distancia_m} m movimiento={_clock(activity.duracion_s)}")
        out += [f"  {line}" for line in lines_of(points)]
    return out
