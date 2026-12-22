import pytest

from rxassist_core.symptoms import SYMPTOMS, Need, treats, understand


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
