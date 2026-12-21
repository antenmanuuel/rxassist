import pytest

from rxassist_core.retrieval.chunking import split_text


def count_words(text: str) -> int:
    return len(text.split())


def split(text: str, limit: int) -> list[str]:
    return [text[span.start : span.end] for span in split_text(text, count_words, limit)]


def test_short_text_stays_in_one_passage() -> None:
    assert split("Do not use in patients with:\n\n• allergy", 20) == [
        "Do not use in patients with:\n\n• allergy"
    ]


def test_lines_are_kept_whole() -> None:
    assert split("• one two three\n• four five\n• six", 7) == [
        "• one two three\n• four five",
        "• six",
    ]


def test_a_long_line_is_split_at_sentences_and_then_words() -> None:
    assert split("One two. Three four. Five six seven eight", 3) == [
        "One two.",
        "Three four. Five",
        "six seven eight",
    ]


@pytest.mark.parametrize("limit", [1, 3, 5, 50])
def test_no_word_is_lost_or_repeated(limit: int) -> None:
    text = "Table 1\nDose | Effect\n5 mg | 3.5% of patients. More; text\n\n  End of it.  "
    passages = split(text, limit)

    assert " ".join(passages).split() == text.split()
    assert all(count_words(passage) <= limit for passage in passages)


@pytest.mark.parametrize("text", ["", " \n\n "])
def test_empty_text_has_no_passages(text: str) -> None:
    assert split(text, 10) == []
