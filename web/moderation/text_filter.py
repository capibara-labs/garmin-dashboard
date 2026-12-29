"""Objectionable content filter (App Store guideline 1.2) for text other people will read. Pure: one function, `blocked`.

Refused: hate slurs, threats of violence or telling someone to kill themselves, and explicit sexual content (es + en).
Allowed on purpose: everyday swearing among friends (güey, cabrón, pinche, no mames, chingar, puta madre, fuck, shit).
Only whole words and phrases match, after folding case, accents, invisible characters, digit/symbol look-alikes, repeated letters
and letters typed apart. Words that are also names, places or running talk stay out («Kike», «Niger», «negro», «Dick»)."""
import re
import unicodedata

# Each entry is a word or a phrase (already without accents or apostrophes). A doubled letter must appear at least twice.
_WORDS = """
maricon maricones joto jotos jotito sudaca sudacas mongolico mongolica mongolicos
nigger niggers nigga niggas faggot faggots fag fags chink chinks spics wetback wetbacks beaner beaners gook gooks
tranny trannies retard retards retarded cunt cunts whore whores slut sluts
porn porno pornografia pornography blowjob blowjobs handjob cumshot
chupamela mamamela follame cogeme masturbate masturbating masturbation masturbarte masturbarme masturbandome masturbandose
suicidate kys
""".split()

_PHRASES = (
    # hate
    "pata rajada", "indio asqueroso", "pinche indio", "negro de mierda", "pinche negro", "retrasado mental", "retrasada mental",
    # threats and self-harm
    "te voy a violar", "los voy a matar", "voy a matarte", "voy a violarte", "ojala te mueras", "kill urself", "go kill yourself",
    "you should kill yourself", "i will kill you", "ill kill you", "im going to kill you", "im gonna kill you", "i am going to kill you",
    "i will rape you", "ill rape you", "hope you die",
    # explicit sexual
    "chupame la verga", "mamame la verga", "chupa mi verga", "te voy a coger", "quiero cogerte", "manda nudes", "mandame nudes",
    "enviame nudes", "ensename las tetas", "foto de tu verga",
    "sexo oral", "sexo anal", "oral sex", "anal sex", "send nudes", "send me nudes", "dick pic", "dick pics", "blow job",
    "suck my dick", "suck my cock", "eat my pussy", "want to fuck you", "wanna fuck you",
)

# The ones that need their surroundings: «te voy a matar de risa», «don't kill yourself on that hill» are not threats.
_GUARDED = (
    r"\bte+ voy a matar+\b(?! de (?:risa|envidia|hambre|gusto))",
    r"\bmuerete+\b(?! de\b| que\b)",
    r"\b(?:ma+nda+|pa+sa+) (?:e+l+|tu+) pa+c+k+\b(?! (?:de|del|con|para)\b)",   # «manda el pack de geles» is a real pack
    r"(?<!dont )(?<!not )(?<!to )\bkil{2,} yourself\b(?! (?:on|in|out|with|trying|over)\b)",
)

_LOOKALIKES = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})


def _pattern(phrase: str) -> str:
    """Every letter may be repeated; a doubled one has to stay at least doubled («Niger» is not the slur)."""
    out = []
    for run in re.finditer(r"(.)\1*", phrase):
        letter, times = run.group(1), len(run.group(0))
        out.append(" " if letter == " " else letter + ("+" if times == 1 else "{%d,}" % times))
    return "".join(out)


_BANNED = re.compile("|".join([r"\b(?:%s)\b" % "|".join(_pattern(p) for p in (*_WORDS, *_PHRASES)), *_GUARDED]))


def _tokens(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", text)
    folded = "".join(c for c in folded if unicodedata.category(c) not in ("Mn", "Cf")).lower()
    folded = re.sub(r"@\{\d+\}", " ", folded).replace("'", "").replace("’", "")
    return [t for t in (raw.strip("!").lstrip("@") for raw in re.split(r"[^a-z0-9@$!]+", folded)) if t]


def _join_spaced(tokens: list[str]) -> list[str]:
    """«p o r n» / «p.o.r.n» -> porn (three or more single letters in a row)."""
    out, run = [], []
    for token in [*tokens, ""]:
        if len(token) == 1:
            run.append(token)
            continue
        out += ["".join(run)] if len(run) >= 3 else run
        run = []
        if token:
            out.append(token)
    return out


def blocked(text: str | None) -> bool:
    """True if `text` must not be published."""
    tokens = _join_spaced(_tokens(str(text or "")))
    read_as_letters = [t.translate(_LOOKALIKES) if any(c.isalpha() for c in t) else t for t in tokens]
    without_numbers = [t.rstrip("0123456789").translate(_LOOKALIKES) for t in tokens]
    return any(_BANNED.search(" ".join(t for t in words if t)) for words in (read_as_letters, without_numbers))
