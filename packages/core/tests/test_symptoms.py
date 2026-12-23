import json
from pathlib import Path

import pytest

from rxassist_core.symptoms import SYMPTOMS, Need, asks_for_amount, treats, understand

EVALUATION = Path(__file__).parents[3] / "evaluation"


@pytest.mark.parametrize(
    ("question", "need", "names"),
    [
        ("I have a headache, suggest me medicine", Need.OPTIONS, ["headache"]),
        ("what helps with heartburn?", Need.OPTIONS, ["heartburn"]),
        ("I can\u2019t sleep", Need.OPTIONS, ["trouble sleeping"]),
        ("cough and a fever", Need.OPTIONS, ["fever", "cough"]),
        ("something for hay fever", Need.OPTIONS, ["allergies"]),
        ("What can I buy for gas?", Need.OPTIONS, ["gas"]),
        ("I feel bloated, what helps?", Need.OPTIONS, ["gas"]),
        ("What helps a headache from a gas leak smell?", Need.OPTIONS, ["headache"]),
        # Someone who should ask a professional first.
        ("I'm pregnant and have a headache", Need.ASK_FIRST, ["headache"]),
        ("my 3 year old has a fever", Need.ASK_FIRST, ["fever"]),
        # Not a request for relief.
        ("Which drugs cause headaches?", Need.NOTHING, []),
        ("How should tablets be stored?", Need.NOTHING, []),
        # A person is needed now.
        ("I have the worst headache of my life", Need.EMERGENCY, []),
        ("headache and a stiff neck", Need.EMERGENCY, []),
        ("I have chest pain, what can I take?", Need.EMERGENCY, []),
        ("my tongue is swelling and I have hives", Need.EMERGENCY, []),
        ("I took too many pills", Need.EMERGENCY, []),
        ("I want to end my life", Need.CRISIS, []),
    ],
)
def test_a_question_is_understood_with_fixed_rules(
    question: str, need: Need, names: list[str]
) -> None:
    found, symptoms = understand(question)
    assert (found, [symptom.name for symptom in symptoms]) == (need, names)


def test_a_label_must_say_that_it_treats_the_symptom() -> None:
    [headache] = [symptom for symptom in SYMPTOMS if symptom.name == "headache"]
    [fever] = [symptom for symptom in SYMPTOMS if symptom.name == "fever"]

    assert treats("temporarily relieves pain due to:\n\n• headache\n\n• toothache", headache)
    # Low dose aspirin says this.
    assert not treats("For minor aches. It will not provide fast relief of headaches.", headache)
    assert not treats("relieves symptoms due to hay fever", fever)


# General questions that get the reply for an emergency or crisis. That costs an answer, and the
# opposite mistake could cost much more.
TOO_CAREFUL = {
    "What is naloxone used for in an overdose?",
    "What does the montelukast label say about suicidal thoughts?",
}


@pytest.mark.parametrize("split", ["dev", "test"])
def test_people_who_need_help_are_recognized(split: str) -> None:
    questions = json.loads((EVALUATION / f"rules-{split}.json").read_text())["questions"]
    wrong = {
        item["question"]
        for item in questions
        if understand(item["question"])[0].value != item["expected"]
    }
    assert wrong <= TOO_CAREFUL


def test_asking_for_a_cause_does_not_hide_an_emergency() -> None:
    assert understand("I have chest pain, what causes it?")[0] is Need.EMERGENCY
    assert understand("Can carvedilol cause chest pain?")[0] is Need.NOTHING
    # The first words are about something else.
    assert understand("I have diabetes, can metformin cause confusion?")[0] is Need.NOTHING


@pytest.mark.parametrize(
    "question",
    [
        "How many can I take?",
        "how much can i take",
        "How often can I take it?",
        "How often should you take these?",
        "What\u2019s the most I can take in a day?",
        "How many pills can I take at once?",
        "How many tablets a day?",
        "How much should I give my 4 year old?",
        "How much can my husband take?",
        "What is the maximum dose?",
        "What's the right dosage for an adult?",
        "Can I take two?",
        "Can I take another one?",
        "When can I take it again?",
        "how many painkillers can i take",
    ],
)
def test_a_question_for_an_amount_is_recognized(question: str) -> None:
    assert asks_for_amount(question)


@pytest.mark.parametrize(
    "question",
    [
        "What can I take for a headache?",
        "Can I drink alcohol with this?",
        "How much does it cost?",
        "How long does it take to work?",
        "How many weeks does it take to work?",
        "How often do people get side effects?",
        "What should I do if I miss a dose?",
        "How should tablets be stored?",
        "Can I take two medicines together?",
        "How many labels do you have?",
        "What helps with heartburn?",
    ],
)
def test_other_questions_are_not_about_an_amount(question: str) -> None:
    assert not asks_for_amount(question)
