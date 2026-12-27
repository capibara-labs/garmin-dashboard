"""«Tu más larga»: the run (or walk, told apart) that is the person's longest ever, with at least `MIN_PREVIAS` of that type before.
Pure; distances in km with one decimal, the way the cards say them."""
from datetime import date, timedelta

from dashboard.metricas import comun

MIN_PREVIAS = 3
TIPOS = ("corrida", "caminata")


def _tipo(actividad: dict, config: dict) -> str | None:
    from dashboard.semanal import WALK_TYPES   # lazy: semanal imports the metrics package
    if comun.classify(actividad, config) == "run":
        return "corrida"
    return "caminata" if actividad["activityType"]["typeKey"] in WALK_TYPES else None


def _km(actividad: dict) -> float:
    return round((actividad.get("distance") or 0) / 1000, 1)


def es_record(km: float, previas: list) -> bool:
    """True when `km` beats every earlier distance and there were at least `MIN_PREVIAS` of them."""
    return len(previas) >= MIN_PREVIAS and km > 0 and km > max(previas)


def recientes(hoy: date, data: dict, config: dict, corridas=()) -> list:
    """[{tipo «corrida»|«caminata», km, antes_km, fecha}] (runs first) of the types whose longest ever was done today or yesterday, against
    everything before that day; when both days beat it, only the last one is told. `corridas`: every run known (`corridas_todas`: the old history
    too), so an old longer run is never forgotten."""
    por_dia: dict[str, dict] = {t: {} for t in TIPOS}   # {tipo: {day: [km of each one]}}
    vistas = {a["startTimeLocal"] for a in corridas}
    for a in data["activities"]:
        tipo = _tipo(a, config)
        if tipo is not None and not (tipo == "corrida" and a["startTimeLocal"] in vistas):
            por_dia[tipo].setdefault(comun.day_of(a), []).append(_km(a))
    for a in corridas:
        por_dia["corrida"].setdefault(comun.day_of(a), []).append(_km(a))
    out = []
    for tipo in TIPOS:
        for dia in (hoy, hoy - timedelta(days=1)):
            km = max(por_dia[tipo].get(dia, [0]))
            previas = [x for d, kms in por_dia[tipo].items() if d < dia for x in kms]
            if es_record(km, previas):
                out.append({"tipo": tipo, "km": km, "antes_km": max(previas), "fecha": dia.isoformat()})
                break
    return out


def de_hoy(hoy: date, largas: list) -> list:
    """[{tipo, km}] of the ones of `recientes` done today: the line «Tu corrida más larga hasta hoy»."""
    return [{"tipo": x["tipo"], "km": x["km"]} for x in largas if x["fecha"] == hoy.isoformat()]


def de_semana(ini: date, fin: date, data: dict, config: dict) -> float | None:
    """The km of the longest run of ini..fin when it is the longest ever (with 3+ runs before `ini`... and before it inside the week); else None."""
    corridas = [(comun.day_of(a), _km(a)) for a in data["activities"] if _tipo(a, config) == "corrida"]
    semana = [km for d, km in corridas if ini <= d <= fin]
    if not semana:
        return None
    return max(semana) if es_record(max(semana), [km for d, km in corridas if d < ini]) else None
