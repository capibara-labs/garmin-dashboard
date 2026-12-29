"""The content filter: what it refuses, what friends may say, and that running talk, places and surnames pass."""
import pytest

from web.moderation.text_filter import blocked


@pytest.mark.parametrize("text", [
    "eres un maricón", "MARICONES", "pinche joto", "negro de mierda", "you nigger", "n1gg3r", "niiiiggerrr", "f a g g o t", "f.a.g.g.o.t",
    "ret\u200bard", "@faggot99", "sl u t".replace(" ", ""), "you cunt", "mátate, suicídate", "suicidate ya", "muérete", "te voy a matar",
    "Te voy a violar", "go kill yourself", "kill yourself", "kys", "I'll kill you", "hope you die", "send nudes", "manda el pack", "pasa el pack", "manda tu pack porfa", "pasa tu pack 🔥",
    "chúpame la verga", "quiero cogerte", "porn", "p0rn", "p o r n", "dick pic", "suck my dick",
])
def test_refused(text):
    assert blocked(text), text


@pytest.mark.parametrize("text", [
    # swearing among friends
    "no mames güey", "cabrón, qué pinche calor", "me lleva la chingada", "a chingar a su madre el entreno", "puta madre qué cuesta",
    "vete a la verga jaja", "qué puto frío", "what the fuck", "holy shit that was hard", "fuck me, that hill", "qué mamada",
    # running and health
    "te voy a matar de risa", "muérete de risa", "me maté en las series", "this hill is gonna kill you", "don't kill yourself on the climb",
    "you'll kill yourself out there", "me violaron el récord", "análisis de sangre", "sexto kilómetro", "ritmo 5:40 en 10k", "zona 2, 45 min",
    "corrí 21.1 km", "dolor en el pubis y la ingle", "pack de geles", "trote suave, sin pasarte", "I came 3rd", "analytics",
    # places and surnames, both languages
    "Niger", "Nigeria", "Kike Negro", "Dick Hancock", "Maria Cuntis", "Scunthorpe", "Chinkultic", "Pornic", "Dzibilchaltún", "Sissons",
    "Marica Jovanovic", "Jotaro", "Fagundes", "Cockburn", "Montenegro", "Peniche", "Verga del Lago", "Spic and span",
    # a real pack: what it is follows
    "manda el pack de geles", "pasa el pack del kit de carrera", "manda tu pack con las fotos de la carrera",
    "pasa tu pack para el domingo", "Manda el pack de fotos del medio maratón",
    "", None, "🏃‍♀️🔥", "@{12} buenísimo",
])
def test_allowed(text):
    assert not blocked(text), text
