"""Recognize a misspelled ingredient, such as "ibuprofin".

Names of medicines are often close to each other, and a wrong guess shows the wrong label. The
rule is therefore strict: one wrong letter, not the first, and only one medicine that it could be.
Otherwise "prednisolone" would become prednisone and "simethicone" dimethicone.
"""

import re
from collections.abc import Collection

SHORTEST = 6
"""Shorter words are too close to ordinary ones."""


def correct(word: str, names: Collection[str]) -> str | None:
    """The one name that this word misspells, if there is exactly one."""
    if len(word) < SHORTEST:
        return None
    close = [
        name
        for name in names
        if len(name) >= SHORTEST and _one_edit_apart(_by_sound(word), _by_sound(name))
    ]
    return close[0] if len(close) == 1 else None


def _by_sound(word: str) -> str:
    """Spell the same sound the same way: "ph" as "f", "y" as "i" and double letters as one."""
    return re.sub(r"(.)\1", r"\1", word.lower().replace("ph", "f").replace("y", "i"))


def _one_edit_apart(first: str, second: str) -> bool:
    """Equal, or one letter added, missing, replaced or swapped with the next."""
    if first == second:
        return True
    if len(first) == len(second) and first[0] != second[0]:
        return False
    start = 0
    while start < min(len(first), len(second)) and first[start] == second[start]:
        start += 1
    a, b = first[start:], second[start:]
    return a[1:] == b[1:] or a[1:] == b or a == b[1:] or (a[:2] == b[:2][::-1] and a[2:] == b[2:])
