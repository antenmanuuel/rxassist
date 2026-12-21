import pytest

from rxassist_core.catalog import NamedLabel
from rxassist_core.retrieval.search import fuse, match_medications
from rxassist_core.retrieval.word_index import Candidate


def ranking(*sections: int, chunk: int = 0) -> list[Candidate]:
    return [Candidate(section * 10 + chunk, section, 1.0) for section in sections]


def test_a_section_found_twice_beats_one_found_once() -> None:
    combined = fuse(ranking(1, 2, 3), ranking(4, 3, 5))
    assert combined[0].section_id == 3
    assert {item.section_id for item in combined} == {1, 2, 3, 4, 5}
    assert combined[0].score == pytest.approx(1 / 63 + 1 / 62)


def test_the_passage_with_the_better_rank_is_shown() -> None:
    [first, *_] = fuse(ranking(1, 2, chunk=1), ranking(2, chunk=5))
    assert (first.section_id, first.chunk_id) == (2, 25)


def test_one_ranking_keeps_its_order() -> None:
    assert [item.section_id for item in fuse([], ranking(3, 1, 2))] == [3, 1, 2]


LABELS = [
    NamedLabel(1, "warfarin", "Jantoven"),
    NamedLabel(2, "metformin", "Metformin Hydrochloride ER"),
    NamedLabel(3, "metformin", "Metformin Hydrochloride"),
    NamedLabel(4, "iron", "Iron"),
]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Is JANTOVEN safe?", {"warfarin": {1}}),
        ("metformin, or warfarin?", {"metformin": {2, 3}, "warfarin": {1}}),
        ("Does the environment matter?", {}),
        ("What about Zoloft?", {}),
    ],
)
def test_medications_are_matched_as_whole_words(
    question: str, expected: dict[str, set[int]]
) -> None:
    assert match_medications(question, LABELS) == expected
