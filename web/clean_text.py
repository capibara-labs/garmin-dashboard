"""Names people choose (theirs, a group's) end up in other people's screens and notifications: one plain line, without invisible characters."""
import unicodedata

_EMOJI_JOINER = "\u200d"   # the only invisible one kept: many emojis (families, professions) are made with it


def one_line(text, limit: int = 60) -> str:
    """Line breaks become spaces; control, direction-changing and zero-width characters go (they let a name pass for another one)."""
    spaced = " ".join(str(text or "").split())
    kept = "".join(c for c in spaced if c == _EMOJI_JOINER or unicodedata.category(c) not in ("Cc", "Cf", "Zl", "Zp"))
    return " ".join(kept.strip(_EMOJI_JOINER + " ").split())[:limit]
