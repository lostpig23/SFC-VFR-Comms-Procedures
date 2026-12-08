import re

NATO_ALPHABET = {
    "alpha": "a", "alfa": "a",
    "bravo": "b",
    "charlie": "c",
    "delta": "d",
    "echo": "e",
    "foxtrot": "f",
    "golf": "g",
    "hotel": "h",
    "india": "i",
    "juliett": "j", "juliet": "j",
    "kilo": "k",
    "lima": "l",
    "mike": "m",
    "november": "n",
    "oscar": "o",
    "papa": "p",
    "quebec": "q",
    "romeo": "r",
    "sierra": "s",
    "tango": "t",
    "uniform": "u",
    "victor": "v",
    "whiskey": "w", "whisky": "w",
    "x-ray": "x", "xray": "x",
    "yankee": "y",
    "zulu": "z",
}

DIGIT_WORDS = {
    "zero": "0",
    "one": "1", "wun": "1",
    "two": "2", "too": "2",
    "three": "3", "tree": "3",
    "four": "4", "fower": "4",
    "five": "5", "fife": "5",
    "six": "6",
    "seven": "7",
    "eight": "8", "ait": "8",
    "nine": "9", "niner": "9",
}


def normalize_aviation_text(text: str) -> str:
    """Normalize transcribed pilot speech for deterministic aviation grading."""
    if not text:
        return ""

    t = text.lower().strip()
    t = re.sub(r"[^\w\s]", " ", t)
    t = re.sub(r"\s+", " ", t)

    # Common STT aviation mishearings
    replacements = {
        "q and h": "qnh",
        "q n h": "qnh",
        "p o b": "pob",
        "i f t t": "iftt",
        "if tt": "iftt",
        "wilco": "wilco",
        "will co": "wilco",
        "touch and go": "touch and go",
        "full stop": "full stop",
        "fullstop": "full stop",
        "hold short": "hold short",
        "line up and wait": "line up and wait",
        "cleared to land": "cleared to land",
        "cleared for takeoff": "cleared for takeoff",
        "cleared for take off": "cleared for takeoff",
        "take off": "takeoff",
        "jandakot": "jandakot",
        "janda cot": "jandakot",
        "yangebup": "yangebup",
        "forrestdale": "forrestdale",
        "forest dale": "forrestdale",
        "duri gap": "duri gap",
        "jury gap": "duri gap",
    }
    for k, v in replacements.items():
        t = t.replace(k, v)

    # Collapse 3-letter phonetic callsigns like "yankee golf whiskey" -> "ygw"
    words = t.split()
    collapsed = []
    i = 0
    while i < len(words):
        if (
            i + 2 < len(words)
            and words[i] in NATO_ALPHABET
            and words[i + 1] in NATO_ALPHABET
            and words[i + 2] in NATO_ALPHABET
        ):
            code = (
                NATO_ALPHABET[words[i]]
                + NATO_ALPHABET[words[i + 1]]
                + NATO_ALPHABET[words[i + 2]]
            )
            collapsed.append(code)
            i += 3
        else:
            collapsed.append(words[i])
            i += 1

    t = " ".join(collapsed)

    # Convert spoken digits to numerals
    tokens = [DIGIT_WORDS.get(tok, tok) for tok in t.split()]
    t = " ".join(tokens)

    # Normalize runways: "runway 0 6 left" -> "runway 06l", "runway 1 2 right" -> "runway 12r"
    def _rw_sub(match: re.Match) -> str:
        d1, d2, side = match.group(1), match.group(2), match.group(3)
        suffix = {"left": "l", "right": "r", "centre": "c", "center": "c"}.get(side, "")
        return f"runway {d1}{d2}{suffix}"

    t = re.sub(
        r"runway\s+(\d)\s*(\d)\s*(left|right|centre|center)?",
        _rw_sub,
        t,
    )

    # Collapse separated multi-digit altitudes/QNH: "1 5 0 0" -> "1500", "1 0 1 3" -> "1013"
    t = re.sub(r"\b(\d)\s+(\d)\s+(\d)\s+(\d)\b", r"\1\2\3\4", t)
    t = re.sub(r"\b(\d)\s+(\d)\b", r"\1\2", t)

    # Normalize taxiways with numbers: "bravo 1" -> "bravo 1", "b 1" -> "bravo 1"
    t = re.sub(r"\bb\s*([1-4])\b", r"bravo \1", t)

    return re.sub(r"\s+", " ", t).strip()
