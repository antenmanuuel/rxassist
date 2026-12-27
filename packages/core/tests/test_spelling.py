import pytest

from rxassist_core.retrieval.spelling import correct

NAMES = [
    *("acetaminophen", "amlodipine", "amoxicillin", "aspirin", "citalopram", "escitalopram"),
    *("esomeprazole", "ibuprofen", "iron", "metformin", "omeprazole", "pravastatin"),
    *("dimethicone", "prednisone", "warfarin"),
]


@pytest.mark.parametrize(
    ("word", "name"),
    [
        ("ibuprofin", "ibuprofen"),
        ("ibuprophen", "ibuprofen"),
        ("buprofen", "ibuprofen"),
        ("acetominophen", "acetaminophen"),
        ("acetaminofen", "acetaminophen"),
        ("amoxycilin", "amoxicillin"),
        ("metformine", "metformin"),
        ("warfrain", "warfarin"),
        ("asprin", "aspirin"),
        ("omeprazol", "omeprazole"),
    ],
)
def test_one_wrong_letter_is_corrected(word: str, name: str) -> None:
    assert correct(word, NAMES) == name


@pytest.mark.parametrize(
    "word",
    [
        # Other medicines, which are not stored.
        *("prednisolone", "ampicillin", "pitavastatin", "nifedipine", "simethicone"),
        # Could be citalopram or escitalopram.
        "scitalopram",
        # Ordinary words.
        *("irons", "inspiring", "perform", "medicine"),
    ],
)
def test_another_medicine_or_word_is_left_alone(word: str) -> None:
    assert correct(word, NAMES) is None
