import pytest

from rxassist_core.catalog import NamedLabel, familiar_brands
from rxassist_core.retrieval.search import candidates_for, fuse, match_medications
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
    NamedLabel(1, "warfarin", "Jantoven", ["Jantoven"]),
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


STORE = [
    NamedLabel(1, "acetaminophen", "Tylenol Extra Strength", ["Tylenol", "Panadol"]),
    NamedLabel(2, "acetaminophen", "Equate Pain Reliever", ["Tylenol", "Panadol"]),
    NamedLabel(3, "sertraline", "Sertraline", ["Zoloft"]),
    NamedLabel(4, "doxylamine", "Vicks NyQuil Cold and Flu"),
]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        # Its own label is stored.
        ("Can I take Tylenol twice?", {"acetaminophen": {1}}),
        # Only the ingredient is stored.
        ("Is Panadol safe?", {"acetaminophen": {1, 2}}),
        ("Zoloft with Tylenol?", {"acetaminophen": {1}, "sertraline": {3}}),
        ("What about Percocet?", {}),
        # A combination, which RxNorm does not list for one ingredient.
        ("NyQuil with Zoloft?", {"doxylamine": {4}, "sertraline": {3}}),
        # A store or a description is not a medication.
        ("What is in Equate Pain Reliever?", {}),
    ],
)
def test_brands_lead_to_their_own_label_or_to_the_ingredient(
    question: str, expected: dict[str, set[int]]
) -> None:
    assert match_medications(question, STORE) == expected


def test_a_misspelled_ingredient_is_found_next_to_a_correct_one() -> None:
    question = "Is sertralin safe with Tylenol?"
    assert match_medications(question, STORE) == {"acetaminophen": {1}, "sertraline": {3}}
    assert match_medications(question, STORE, misspelled=False) == {"acetaminophen": {1}}


def test_a_known_word_is_not_a_misspelling() -> None:
    labels = [NamedLabel(1, "trimazone", "Alpha"), NamedLabel(2, "zinc", "Beta", ["Trimazole"])]
    assert match_medications("Is Trimazole safe?", labels) == {"zinc": {2}}


def test_only_helpful_brands_are_shown() -> None:
    brands = ["Acephen", "Feverall", "Mapap", "Tylenol"]
    assert familiar_brands(brands, ["TYLENOL Extra Strength", "Pain relief"]) == ["Tylenol"]
    assert familiar_brands(brands, ["Pain relief"]) == []
    assert familiar_brands(["Finjozy", "Zoloft"], ["Sertraline"]) == ["Finjozy", "Zoloft"]


def test_fewer_sections_are_reranked_only_for_a_few_results_from_chosen_labels() -> None:
    assert candidates_for(5, narrowed=True) == 8
    assert candidates_for(5, narrowed=False) == 20
    # Written answers use eight sources, which was not measured with fewer.
    assert candidates_for(8, narrowed=True) == 20
