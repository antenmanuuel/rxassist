import json
import math
from pathlib import Path
from uuid import UUID

import pytest

from rxassist_core.evaluation import Dataset, measure

A, B, C, D = ((UUID(int=1), position) for position in range(1, 5))


def test_perfect_results_score_one_except_for_unused_places() -> None:
    result = measure([A, B], {A, B})
    assert (result.recall, result.hit, result.reciprocal_rank, result.ndcg) == (1, 1, 1, 1)
    assert result.precision == 2 / 5


def test_later_answers_score_less() -> None:
    result = measure([C, A, D], {A, B})
    assert result.recall == 0.5
    assert result.reciprocal_rank == 0.5
    assert result.ndcg == pytest.approx((1 / math.log2(3)) / (1 + 1 / math.log2(3)))


def test_only_the_first_five_results_count() -> None:
    result = measure([B, B, B, B, B, A], {A})
    assert (result.recall, result.hit, result.reciprocal_rank, result.ndcg) == (0, 0, 0, 0)


@pytest.mark.parametrize("split", ["dev", "validation"])
def test_questions_are_complete(split: str) -> None:
    path = Path(__file__).parents[3] / "evaluation" / f"questions-{split}.json"
    dataset = Dataset.model_validate(json.loads(path.read_text()))

    assert dataset.split == split
    assert len({question.id for question in dataset.questions}) == 30
    for question in dataset.questions:
        assert (question.category == "unanswerable") == (not question.evidence)
        assert {item.label for item in question.evidence} <= dataset.labels.keys()
