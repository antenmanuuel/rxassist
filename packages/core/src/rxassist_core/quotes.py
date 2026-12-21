"""Check that a quote is really in a label."""

import re

# Shorter quotes, such as "the", are in every passage and prove nothing.
MIN_QUOTE_CHARACTERS = 8

_PLAIN = str.maketrans("\u2018\u2019\u201c\u201d\u2010\u2011\u2013\u2014", "''\"\"----")


def find_quote(quote: str, text: str) -> tuple[int, int] | None:
    """Find where a quote is. Only spacing, quotation marks and dashes may differ."""
    words = quote.translate(_PLAIN).split()
    if len("".join(words)) < MIN_QUOTE_CHARACTERS:
        return None
    match = re.search(r"\s+".join(map(re.escape, words)), text.translate(_PLAIN))
    return match.span() if match else None
