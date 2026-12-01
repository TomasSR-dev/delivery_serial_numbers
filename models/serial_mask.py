"""Tvar (maska) sériového čísla.

Zástupné znaky:
    x / X  = písmeno alebo číslica
    9      = číslica
    A / a  = písmeno
    \\c    = znak c doslova (napr. \\x, \\9, \\A)
Všetky ostatné znaky (/ . - medzera …) sú pevné a musia sa zhodovať.

Príklad: "xxxxx/xx" → 12345/67 ; "xxx.x" → 123.4
"""

_PLACEHOLDERS = {"x": "any", "X": "any", "9": "digit", "A": "alpha", "a": "alpha"}


def parse_mask(mask):
    """Vráti zoznam tokenov (druh, znak); druh je any/digit/alpha/lit."""
    tokens = []
    escape = False
    for ch in mask or "":
        if escape:
            tokens.append(("lit", ch))
            escape = False
        elif ch == "\\":
            escape = True
        elif ch in _PLACEHOLDERS:
            tokens.append((_PLACEHOLDERS[ch], None))
        else:
            tokens.append(("lit", ch))
    return tokens


def _char_ok(kind, ch):
    if kind == "any":
        return ch.isalnum()
    if kind == "digit":
        return ch.isdigit()
    if kind == "alpha":
        return ch.isalpha()
    return False


def apply_mask(value, mask):
    """Overí hodnotu voči maske.

    Vráti hodnotu v správnom tvare alebo None, ak nesedí.
    Ak chýbajú pevné znaky (napr. skener pošle 1234567 namiesto 12345/67),
    doplní ich.
    """
    tokens = parse_mask(mask)
    if not tokens:
        return value

    # 1) presná zhoda
    if len(value) == len(tokens) and all(
        (ch == c) if kind == "lit" else _char_ok(kind, ch)
        for (kind, c), ch in zip(tokens, value)
    ):
        return value

    # 2) hodnota bez pevných znakov → doplniť ich
    literals = {c for kind, c in tokens if kind == "lit"}
    raw = [ch for ch in value if ch not in literals]
    slots = [kind for kind, _c in tokens if kind != "lit"]
    if len(raw) != len(slots) or not all(_char_ok(k, ch) for k, ch in zip(slots, raw)):
        return None
    result = []
    it = iter(raw)
    for kind, c in tokens:
        result.append(c if kind == "lit" else next(it))
    return "".join(result)
