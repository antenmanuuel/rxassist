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
        ("What does the Ozempic label say about nausea?", Need.NOTHING, []),
        ("What is sold for a cough, and what do the labels warn about?", Need.OPTIONS, ["cough"]),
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


@pytest.mark.parametrize(
    "question",
    [
        "I take Eliquis and have a headache",
        "i take warfarin what can i take for a headache",
        "I\u2019m on Xarelto, what helps with back pain?",
        "I take blood pressure medicine and have a stuffy nose",
        "I'm on my blood pressure meds and have a cold",
        "I'm currently taking sertraline and can't sleep, what can I buy?",
        "My mom takes metformin and has diarrhea",
        "My husband is on lithium and has a headache",
        "I was prescribed prednisone and have heartburn",
        "What can I buy for a cough while taking phenelzine?",
        "Which headache medicine is safe with Eliquis?",
        "Taking lisinopril, need something for a cough",
        "What cough syrup can I take with lisinopril?",
        "I use insulin and have the flu",
        "What's good for a headache if you're on Xarelto?",
        # The name or "my pills" is enough, however the sentence is built.
        "I'm a Xarelto patient with a headache",
        "Is there a cold medicine I can have with my heart pills?",
        "My husband's Parkinson's medication makes no difference to his back pain",
        # Another product could be the same medicine again.
        "I take Excedrin for my headaches, is there anything else?",
        "I took Advil an hour ago and still have a headache",
        # The medicine is for something else.
        "I take aspirin for my heart and have a headache",
        "I take a statin and have muscle pain",
    ],
)
def test_someone_who_takes_a_medicine_should_ask_first(question: str) -> None:
    assert understand(question)[0] is Need.ASK_FIRST


@pytest.mark.parametrize(
    "question",
    [
        "What can I take for a headache?",
        "what should i take for heartburn",
        "which medicine i can take for headache",
        "What do I take for a cold?",
        "Is there something I take once for allergies?",
        "I'm on vacation and have a headache",
        "I'm on my feet all day, what helps with back pain?",
        "I'm on my period and have period cramps",
        "I'm taking a flight, what helps with motion sickness?",
        "I took a walk and now have itchy eyes",
        "I'm on the night shift and can't sleep",
        "I use a CPAP and have a stuffy nose",
        "I took the day off with a fever",
        "I'm on day two of a cold",
        "What can I take with food for a headache?",
    ],
)
def test_other_people_still_get_the_list(question: str) -> None:
    assert understand(question)[0] is Need.OPTIONS


def test_taking_a_medicine_does_not_hide_an_emergency_or_a_side_effect() -> None:
    assert understand("I take warfarin and have the worst headache of my life")[0] is Need.EMERGENCY
    assert understand("I'm on sertraline and want to end my life")[0] is Need.CRISIS
    assert understand("I take metformin, does it cause diarrhea?")[0] is Need.NOTHING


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
