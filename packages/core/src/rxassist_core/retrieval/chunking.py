"""Split section text into passages small enough to embed and to show as a result."""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

LINE = re.compile(r"[^\n]+")
SENTENCE = re.compile(r"\S.*?(?:[.!?;](?=\s)|$)", re.DOTALL)
WORD = re.compile(r"\S+")


@dataclass(frozen=True)
class Span:
    """Part of a text. Offsets lead every passage back to its exact source."""

    start: int
    end: int


def split_text(text: str, count_tokens: Callable[[str], int], max_tokens: int) -> list[Span]:
    """Pack whole lines into passages, so list items and table rows stay in one piece.

    Lines that are too long alone are split by sentence, and then by word.
    """
    spans: list[Span] = []
    used = 0
    for piece, tokens in _pieces(text, Span(0, len(text)), count_tokens, max_tokens):
        if spans and used + tokens <= max_tokens:
            spans[-1] = Span(spans[-1].start, piece.end)
            used += tokens
        else:
            spans.append(piece)
            used = tokens
    return spans


def _pieces(
    text: str,
    span: Span,
    count_tokens: Callable[[str], int],
    max_tokens: int,
    patterns: tuple[re.Pattern[str], ...] = (LINE, SENTENCE, WORD),
) -> Iterator[tuple[Span, int]]:
    pattern, *smaller = patterns
    for match in pattern.finditer(text, span.start, span.end):
        piece = Span(match.start(), match.end())
        tokens = count_tokens(match[0])
        if tokens == 0:
            continue
        if tokens <= max_tokens or not smaller:
            yield piece, tokens
        else:
            yield from _pieces(text, piece, count_tokens, max_tokens, tuple(smaller))
