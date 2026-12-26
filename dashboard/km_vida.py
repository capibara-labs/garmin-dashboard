"""V1 «Km de toda la vida» (docs/PLAN_VIAJES_EN_ORDEN.md): pure rules, no database.

A person's lifetime km are running and walking kept as two separate numbers; the comparison and the badges use their sum. The activities come
already de-duplicated from `web/viaje_km.py` (`con_clase`); this module only adds up, compares and decides what is new.
"""
from datetime import date

# Real distances, ascending. `km` is rounded to the km; `fuente` is the public page the number comes from. The ids are the keys of the texts
# `sitio.vida.ref.<id>` (i18n/es.yaml and en.yaml). Nothing about going around the Earth, on purpose.
REFERENCIAS = (
    {"id": "maraton", "km": 42.195,
     "fuente": "World Athletics, Technical Rule 55: the marathon is 42.195 km (https://en.wikipedia.org/wiki/Marathon)"},
    {"id": "muralla_adriano", "km": 135.0,
     "fuente": "National Trails UK, Hadrian's Wall Path: 84 miles / 135 km (https://www.nationaltrail.co.uk/en_GB/trails/hadrians-wall-path/)"},
    {"id": "camino_frances", "km": 780.0,
     "fuente": "Camino Francés, Saint-Jean-Pied-de-Port to Santiago, about 780 km (https://en.wikipedia.org/wiki/Camino_Franc%C3%A9s)"},
    {"id": "peninsula_baja", "km": 1247.0,
     "fuente": "Baja California peninsula, about 1,247 km long (https://en.wikipedia.org/wiki/Baja_California_peninsula)"},
    {"id": "sendero_apalaches", "km": 3536.0,
     "fuente": "Appalachian Trail, 2,197.4 miles = 3,536 km in 2024 (https://en.wikipedia.org/wiki/Appalachian_Trail)"},
    {"id": "ruta_66", "km": 3940.0,
     "fuente": "U.S. Route 66, 2,448 miles = 3,940 km (https://en.wikipedia.org/wiki/U.S._Route_66)"},
    {"id": "sendero_pacifico", "km": 4265.0,
     "fuente": "Pacific Crest Trail, about 2,650 miles = 4,265 km (https://www.pcta.org/discover-the-trail/)"},
    {"id": "transiberiano", "km": 9289.0,
     "fuente": "Trans-Siberian Railway, Moscow to Vladivostok, 9,289 km (https://en.wikipedia.org/wiki/Trans-Siberian_Railway)"},
    {"id": "gran_muralla", "km": 21196.0,
     "fuente": "Great Wall of China, 21,196 km in total, State Administration of Cultural Heritage 2012 (https://en.wikipedia.org/wiki/Great_Wall_of_China)"},
)
INSIGNIAS = (500, 1000, 2500, 5000)   # km of running + walking
EMPIEZA = date(1970, 1, 1)   # «all the app holds»


def totales(actividades) -> tuple[float, float]:
    """(running km, walking km) from `[(date, "correr"|"caminar", km)]`."""
    correr = sum(km for _, clase, km in actividades if clase == "correr")
    caminar = sum(km for _, clase, km in actividades if clase == "caminar")
    return round(correr, 1), round(caminar, 1)


def comparacion(total_km: float) -> dict:
    """{"paso": the largest reference already passed (or None), "sigue": the next one with how far it is (None after the last)}."""
    paso = None
    for ref in REFERENCIAS:
        if total_km >= ref["km"]:
            paso = ref
    sigue = next((r for r in REFERENCIAS if r["km"] > total_km), None)
    return {"paso": {"id": paso["id"], "km": paso["km"]} if paso else None,
            "sigue": {"id": sigue["id"], "km": sigue["km"], "faltan": round(sigue["km"] - total_km, 1)} if sigue else None}


def insignia_lograda(total_km: float) -> int:
    """The highest badge reached (0 = none)."""
    return max((n for n in INSIGNIAS if total_km >= n), default=0)


def insignias(total_km: float) -> list[dict]:
    return [{"km": n, "lograda": total_km >= n} for n in INSIGNIAS]


def nueva_insignia(total_km: float, anunciada: int) -> int:
    """The single badge to announce now: the highest reached if it is above the last one announced, else 0. With several passed at once only the
    highest is named."""
    lograda = insignia_lograda(total_km)
    return lograda if lograda > anunciada else 0


def total_grupo(km_de_tramos) -> float | None:
    """What a group has added together in all its trips: the sum of the km of every tramo (closed or open, any lap). It only grows (people who
    paused or left stay in it), so nobody can work out one person's number from it. None when the group has no tramo at all."""
    kms = list(km_de_tramos)
    return round(sum(kms), 1) if kms else None
