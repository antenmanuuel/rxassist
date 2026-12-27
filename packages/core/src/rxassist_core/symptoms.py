"""List over-the-counter products whose own label says they are for a symptom.

This is a lookup and not advice: fixed rules find the symptom, and the label must name it. It
never picks a product or a dose. Nothing is listed when a person should get help first.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from rxassist_core.catalog import current_version, named_labels
from rxassist_core.models import Label, LabelCategory, LabelVersion, Product, Section
from rxassist_core.retrieval.search import MORE_BRANDS, Passage, match_medications

USES = "34067-9"
DO_NOT_USE = "50570-1"
ASK_BEFORE_USE = "50569-3"
ASK_IF_TAKING = "50568-5"
STOP_USE = "50566-9"
WHEN_USING = "50567-7"
WARNINGS = "34071-1"
# A code for anything without its own. Some labels use it for their most serious warnings.
OTHER = "42229-5"
WARNING_TITLE = r"^\W*(?:[\w'\u2019]+ ){0,5}(?:warnings?|alert|syndrome)\b"

# RxNorm lists some store brands, such as Wal-Zyr, among the brand names.
STORE_BRANDS = r"wal |equate|cvs|walgreens"

# Signs in "Do not use" and "Ask a doctor before use" that can mean something serious.
DANGER_SIGNS = (
    r"chest pain|shortness of breath|trouble breathing|lightheaded|vomiting with blood|"
    r"(?:bloody|black) stools?|bloody or black|black or bloody|unexplained weight loss"
)


@dataclass(frozen=True)
class Symptom:
    name: str
    # How people say it, and how labels say it. Both are regular expressions.
    asked: str
    on_label: str


SYMPTOMS = (
    Symptom("headache", r"head ?aches?|head (hurts|is (pounding|killing me))", r"headache"),
    Symptom("fever", r"(?<!hay )fever", r"(?<!hay )fever"),
    Symptom("muscle or back pain", r"back ?(ache|pain)|back (hurts|is (aching|sore|killing me))|"
            r"(sore|aching) (muscles?|back)|muscles (are|feel) (sore|aching)|"
            r"muscle (ache|pain|soreness)s?", r"muscular aches|backache"),
    Symptom("toothache", r"tooth ?(ache|pain)|tooth (hurts|is killing me)", r"toothache"),
    Symptom("menstrual cramps", r"(menstrual|period) (cramps?|pain)", r"menstrual cramps"),
    Symptom("arthritis pain", r"arthritis|joint pain", r"arthritis"),
    Symptom("sore throat", r"sore throat|throat hurts", r"sore throat"),
    Symptom("cough", r"cough(ing)?", r"cough"),
    Symptom("cold or flu", r"(a|the|common) cold|flu", r"cold/flu symptoms"),
    Symptom("stuffy nose", r"(stuffy|blocked) nose|congest(ed|ion)", r"nasal congestion"),
    Symptom("allergies", r"allerg(y|ies)|hay fever|runny nose|sneezing", r"hay fever"),
    Symptom("itchy eyes", r"(itchy|watery) eyes", r"itchy eyes|itchy, watery eyes"),
    Symptom("heartburn", r"heart ?burn|acid reflux", r"heartburn"),
    Symptom("upset stomach", r"(upset|sour) stomach|indigestion|stomach ache",
            r"upset stomach|sour stomach"),
    # "Gas" alone, but not gasoline, a gas station or a gas leak.
    Symptom("gas", r"bloat(ed|ing)|gassy|gas(?! (station|stove|leak|tank|bill|prices?))",
            r"\bgas\b"),
    Symptom("diarrhea", r"diarrh(o)?ea", r"diarrhea"),
    Symptom("constipation", r"constipat(ed|ion)", r"constipation"),
    Symptom("nausea", r"nause(a|ous)|motion sickness|car ?sick", r"nausea"),
    Symptom("itchy skin", r"itchy (skin|rash)|rash|(bug|insect|mosquito) bites?|poison ivy|eczema",
            r"minor skin irritations"),
    Symptom("hives", r"hives", r"hives"),
    Symptom("trouble sleeping", r"(can'?t|cannot|trouble|help( me)?) (fall(ing)? a)?sleep(ing)?|"
            r"insomnia", r"falling asleep|sleeplessness"),
    Symptom("acne", r"acne|pimples?", r"acne"),
    Symptom("athlete's foot", r"athlete'?s foot|ringworm|jock itch", r"athlete's foot"),
    Symptom("yeast infection", r"yeast infection", r"yeast infection"),
    Symptom("small cuts", r"(minor|small) (cuts?|burns?|scrapes?)", r"\bcuts\b"),
    Symptom("quitting smoking", r"(quit|stop)(ting|ping)? smoking", r"quitting smoking"),
)  # fmt: skip

# Signs that need a person, not a product. The list is short and cannot be complete.
EMERGENCY = (
    r"chest (pain|hurts|pressure|tightness|is tight)|(pressure|tightness|pain|squeezing)"
    r"( \w+)? (in|on|across) (my|his|her|the) chest|heart attack|stroke|seizure|convulsing|"
    r"unconscious|unresponsive|passed out|collapsed|(won'?t|can'?t|not) wak(e|ing)( up)?|"
    r"(can'?t|cannot|trouble|difficulty|hard to|struggling to) breath(e|ing)|"
    r"short(ness)? of breath|gasping|"
    r"worst head ?ache|sudden (severe )?head ?ache|thunderclap|stiff neck|head injury|"
    r"hit my head|numb(ness)?|slurred|face (is )?droop(s|ing)|confus(ed|ion)|faint(ed|ing)?|"
    r"(swollen|swelling)( of| in)?( my)?( the)? (face|lips?|tongue|throat)|"
    r"(lips?|tongue|throat|face) (is |are )?(getting )?(swollen|swelling)|"
    r"(vomit(ing)?|throwing up|threw up|cough(ing)?( up)?) blood|(bloody|black) (stools?|poop)|"
    r"blood in (my|his|her|the) (stools?|poop|vomit)|(stools?|poop) (is|are) (black|bloody)|"
    r"overdos(e|ed|ing)|(took|taken|swallowed) too (many|much)|"
    r"times (my|the|his|her) (normal|usual|prescribed) dose|looks like blood|poison(ed|ing)|"
    r"(took|swallowed|drank|ate) (a |the |an )?"
    r"(whole|entire|full|half( a| the)?) (bottle|box|pack)|"
    # A child who got hold of a medicine, whatever the amount.
    r"(baby|toddler|child|kid|son|daughter)( \w+)? (ate|swallowed|drank|got into)"
)
CRISIS = (
    r"suicid(e|al)|kill(ing)? myself|end(ing)? (my life|it all)|tak(e|ing) my own life|"
    r"(hurt|harm|cut)(t?ing)? myself|self[- ]harm|(want|wish) to die|wish i (was|were) dead|"
    r"better off (dead|without me)|(don'?t|do not) want to (live|be alive)"
)

# For these people, labels say to ask a professional first more often than not.
ASK_FIRST = (
    r"pregnan(t|cy)|breast ?-?feed(ing)?|nursing|bab(y|ies)|infants?|newborn|toddlers?|"
    r"child(ren)?('s)?|kids?|son|daughter|(months?|years?)[- ]olds?|kidneys?|liver|ulcers?|"
    r"blood thinners?|high blood pressure|hypertension|heart (disease|failure|problems?)|"
    r"glaucoma|diabet(es|ic)|asthma"
)

# Someone who already takes a medicine, whatever its name is. Another product may not be safe with
# it, or may be the same medicine again. "What can I take?" does not say that.
MEDICINE = (
    r"med(s|ication|ications|icine|icines)?|pills?|tablets?|drugs?|thinners?|statins?|insulin|"
    r"antibiotics?|antidepressants?|steroids?|inhalers?|prescriptions?|beta blockers?|opioids?"
)
# After "a", "my" and similar words, only a word for a medicine counts: "my pills", not "my feet".
SOME_MEDICINE = (
    rf"((a|an|the|my|his|her|their|our|some|other|several|many|two|three|daily)( \w+){{0,3}} "
    rf"({MEDICINE})|(?!(a|an|the|my|his|her|their|our|some|other|several|many|two|three|daily|for|"
    rf"to|with|in|at|on|and|or|if|when|before|after|off|out|up|part|place|care|time|it|this|that|"
    rf"these|them|nothing|anything|something|one|once|more|less|vacation|holiday|break|food|water|leave|day|"
    rf"milk|meals?|coffee|sundays?|weekends?|top|foot|hand|sale|time)\b)\w+)"
)
# Prescription medicines that often do not mix with products from a drugstore. Names that we have a
# label for are recognized without this list. It cannot be complete.
OTHER_MEDICINES = (
    # Against blood clots
    r"eliquis|apixaban|xarelto|rivaroxaban|pradaxa|dabigatran|savaysa|edoxaban|brilinta|ticagrelor|"
    r"effient|prasugrel|enoxaparin|lovenox|heparin|"
    # Blood pressure and heart
    r"valsartan|olmesartan|benicar|irbesartan|telmisartan|candesartan|entresto|ramipril|enalapril|"
    r"benazepril|quinapril|diltiazem|verapamil|nifedipine|hydralazine|clonidine|spironolactone|"
    r"chlorthalidone|torsemide|bumetanide|atenolol|propranolol|bisoprolol|nebivolol|digoxin|"
    r"amiodarone|flecainide|sotalol|"
    # Mood, sleep, attention and nerves
    r"lithium|venlafaxine|effexor|desvenlafaxine|pristiq|duloxetine|cymbalta|paroxetine|paxil|"
    r"fluvoxamine|mirtazapine|vortioxetine|trintellix|vilazodone|amitriptyline|nortriptyline|"
    r"phenelzine|nardil|tranylcypromine|parnate|selegiline|rasagiline|linezolid|quetiapine|seroquel|"
    r"olanzapine|risperidone|aripiprazole|abilify|clozapine|haloperidol|alprazolam|xanax|lorazepam|"
    r"ativan|clonazepam|klonopin|diazepam|valium|zolpidem|ambien|eszopiclone|adderall|amphetamines?|"
    r"methylphenidate|ritalin|concerta|vyvanse|lisdexamfetamine|lamotrigine|lamictal|valproate|"
    r"depakote|carbamazepine|tegretol|phenytoin|dilantin|levetiracetam|keppra|topiramate|pregabalin|"
    r"lyrica|donepezil|aricept|sumatriptan|"
    # Strong pain relief
    r"oxycodone|percocet|oxycontin|hydrocodone|vicodin|norco|tramadol|morphine|codeine|fentanyl|"
    r"methadone|buprenorphine|suboxone|celecoxib|celebrex|"
    # Diabetes and weight
    r"insulin|ozempic|wegovy|semaglutide|mounjaro|zepbound|tirzepatide|trulicity|victoza|jardiance|"
    r"farxiga|januvia|glyburide|glimepiride|pioglitazone|"
    # Immune system, cancer, infections and others
    r"methotrexate|cyclosporine|tacrolimus|prograf|mycophenolate|azathioprine|humira|enbrel|"
    r"prednisolone|dexamethasone|tamoxifen|chemo(therapy)?|ritonavir|paxlovid|biktarvy|rifampin|"
    r"ketoconazole|itraconazole|clarithromycin|erythromycin|levofloxacin|theophylline|"
    r"colchicine|antidepressants?|blood thinners?|steroids?|statins?"
)
ALREADY_TAKES = (
    rf"{OTHER_MEDICINES}|(my|his|her|their|our) (?!medicine cabinet)([\w']+ ){{0,3}}({MEDICINE})|"
    # "I take", "my mom is on", "people taking", but not "can I take" or "I want to take".
    rf"((?<!can )(?<!could )(?<!should )(?<!may )(?<!must )(?<!do )(?<!did )(?<!does )"
    rf"(i|we|you|he|she|they|who|people|someone|somebody|anyone|patients|"
    rf"(my|his|her|our) \w+)"
    rf"('m|'re|'s|'ve| am| are| is| was| were| have| has)?( been)?"
    rf"( (also|already|currently|still|now|regularly|just|both|all|recently)){{0,2}} |"
    # "Taking lisinopril, need something for a cough"
    rf"^|, |\. |; |while |and |but |when |if |already |currently )"
    rf"(takes?|taking|took|taken|on|uses?|using|started|prescribed) {SOME_MEDICINE}|"
    rf"(take|taken|takes|use|used|safe|ok|okay|fine|goes?|works?|mix(es)?|combined?|"
    rf"interacts?|together) with {SOME_MEDICINE}"
)

# "I have chest pain, what causes it?" is about now, although it asks for a cause.
HAPPENING = rf"(i have|i'?m having|i'?ve got|i feel|my)( \w+){{0,2}} ({EMERGENCY})|my ({EMERGENCY})"
HAPPENING_NOW = r"right now|i have it|i'?m having it"
# "Which drugs cause headaches?" asks about a side effect and not for relief.
ABOUT_EFFECTS = r"caus(e|es|ed|ing)|side effects?|make(s)? (you|me)|warnings?"

# Asks for the text of one label and not for relief.
ABOUT_LABEL = r"label (say|says|warn|warns|mention|mentions)"

# How much or how often to take something. It needs the name of a medicine, because every one has
# its own limit.
UNITS = r"pills?|tablets?|caplets?|capsules?|softgels?|gummies|drops?|sprays?|puffs?|doses?|mg|ml"
TAKER = (
    r"i|we|you|he|she|they|someone|somebody|people|a person|adults?|an adult|"
    r"(my|a|an|the) (\w+ ){0,3}\w+"
)
AMOUNT_ASKED = (
    rf"how (many|much|often|frequently)( \w+){{0,4}} ({TAKER})( \w+){{0,2}} (take|use|give)|"
    rf"how (many|much) (more )?({UNITS})( \w+)? (is|are|can|should|may|a|per|at|in|to)|"
    r"how (many|much|often|frequently) (to|is safe to) (take|use|give)|"
    r"(what|what's|which)( is| are)?( the| my| a)?( \w+){0,3} (dose|dosage)(?! (of|for) \w+ing)|"
    r"(most|maximum)( \w+)? (i|we|you|he|she|they|someone|adults?) (can|should|may) "
    r"(take|use|give)|"
    r"(can|should|may|could) i (take|use) (another|more|extra|double|a second|\d+|two|three|four)"
    r"(?! (medicines|medications|drugs|products|brands|different|kinds|types))|"
    r"when can i (take|use) (it|them|this|another|more|the next)( \w+)?( again)?"
)


class Need(StrEnum):
    """What the question calls for."""

    NOTHING = "nothing"
    OPTIONS = "options"
    ASK_FIRST = "ask_first"
    WHICH_MEDICINE = "which_medicine"
    EMERGENCY = "emergency"
    CRISIS = "crisis"


@dataclass(frozen=True)
class OtcProduct:
    set_id: UUID
    version: int
    title: str
    manufacturer: str
    # Whether the name is a brand, such as Tums, and not a store's own version.
    is_brand: bool = False


@dataclass(frozen=True)
class DangerSign:
    """Copied from a label, with its place."""

    text: str
    label_title: str
    set_id: UUID
    version: int
    section_position: int


@dataclass(frozen=True)
class Option:
    """Products with the same active ingredients. The texts are from the first product."""

    ingredients: list[str]
    products: list[OtcProduct]
    uses: str
    do_not_use: str | None
    ask_before_use: str | None
    # General warnings, such as an allergy alert.
    warnings: str | None
    # The same sections and a few more, for a written answer.
    passages: list[Passage]


@dataclass(frozen=True)
class Suggestions:
    need: Need
    symptoms: list[str]
    options: list[Option]
    danger_signs: list[DangerSign] = field(default_factory=list)


def understand(question: str) -> tuple[Need, list[Symptom]]:
    """Decide with fixed rules what a question calls for."""
    # Phones type a curly apostrophe.
    asked = question.lower().replace("\u2019", "'")
    if _mentions(CRISIS, asked):
        return Need.CRISIS, []
    in_general = _mentions(ABOUT_EFFECTS, asked)
    if _mentions(HAPPENING, asked) or (
        _mentions(EMERGENCY, asked) and (not in_general or _mentions(HAPPENING_NOW, asked))
    ):
        return Need.EMERGENCY, []
    if in_general:
        return Need.NOTHING, []
    found = [symptom for symptom in SYMPTOMS if _mentions(symptom.asked, asked)]
    if not found or _mentions(ABOUT_LABEL, asked):
        return Need.NOTHING, []
    ask_first = _mentions(ASK_FIRST, asked) or _mentions(ALREADY_TAKES, asked)
    return (Need.ASK_FIRST if ask_first else Need.OPTIONS), found


def _takes_another(question: str, symptoms: Sequence[Symptom]) -> bool:
    """Whether someone takes a medicine, other than one that they name for this symptom."""
    asked = question.lower().replace("\u2019", "'")
    asked_for = "|".join(symptom.asked for symptom in symptoms)
    return _mentions(rf"({ALREADY_TAKES})(?!( \w+)? for( \w+)? ({asked_for}))", asked)


def asks_for_amount(question: str) -> bool:
    return _mentions(AMOUNT_ASKED, question.lower().replace("\u2019", "'"))


async def suggest(session: AsyncSession, question: str) -> Suggestions:
    need, symptoms = understand(question)
    names = [symptom.name for symptom in symptoms]
    if need in (Need.EMERGENCY, Need.CRISIS):
        return Suggestions(need, names, [])
    labels = await named_labels(session)
    takes_another = need is Need.ASK_FIRST and _takes_another(question, symptoms)
    if not takes_another and match_medications(question, labels, misspelled=False):
        # A question about a medication. Its own label answers that better than a list.
        return Suggestions(Need.NOTHING, [], [])
    if need != Need.ASK_FIRST and asks_for_amount(question):
        # Without a name, search would show the limits of several medicines side by side, and
        # someone could follow the wrong one.
        return Suggestions(Need.WHICH_MEDICINE, [], [])
    if need != Need.OPTIONS:
        return Suggestions(need, names, [])
    if match_medications(question, labels):
        # Only after the checks above: a guessed name is not enough to show an amount.
        return Suggestions(Need.NOTHING, [], [])
    options = await _options(session, symptoms)
    return Suggestions(
        Need.OPTIONS if options else Need.NOTHING, names, options, find_danger_signs(options)
    )


async def _options(session: AsyncSession, symptoms: Sequence[Symptom]) -> list[Option]:
    rows = await session.execute(
        select(LabelVersion, Label.set_id)
        .join(Label, Label.id == LabelVersion.label_id)
        .where(
            LabelVersion.category == LabelCategory.OTC,
            LabelVersion.version == current_version(),
        )
        .options(
            selectinload(LabelVersion.products).selectinload(Product.medications),
            selectinload(
                LabelVersion.sections.and_(
                    Section.loinc_code.in_(
                        [
                            USES,
                            DO_NOT_USE,
                            ASK_BEFORE_USE,
                            ASK_IF_TAKING,
                            STOP_USE,
                            WHEN_USING,
                            WARNINGS,
                            OTHER,
                        ]
                    )
                )
            ),
        )
        .order_by(LabelVersion.title, LabelVersion.label_id)
    )
    groups: dict[tuple[str, ...], list[Option]] = {}
    for version, set_id in rows:
        uses = _text(version, USES)
        if uses is None or not all(treats(uses, symptom) for symptom in symptoms):
            continue
        product = OtcProduct(
            set_id,
            version.version,
            version.title,
            version.manufacturer,
            _is_brand(version),
        )
        names = {item.name for listed in version.products for item in listed.medications}
        ingredients = tuple(sorted(names))
        groups.setdefault(ingredients, []).append(
            Option(
                list(ingredients),
                [product],
                uses,
                _text(version, DO_NOT_USE),
                _text(version, ASK_BEFORE_USE),
                _general_warnings(version),
                _passages(version, set_id, ingredients),
            )
        )
    options = [_combine(group) for group in groups.values()]
    # Fewer ingredients first, then by name. The order says nothing about which is better.
    return sorted(options, key=lambda item: (len(item.ingredients), item.ingredients))


def _combine(group: list[Option]) -> Option:
    """Show the label with the most kinds of warnings, then prefer a name people know."""

    def rank(option: Option) -> tuple[int, bool]:
        texts = (option.do_not_use, option.ask_before_use, option.warnings)
        return sum(text is not None for text in texts), option.products[0].is_brand

    first = max(group, key=rank)
    others = [product for item in group if item is not first for product in item.products]
    others.sort(key=lambda product: not product.is_brand)
    return replace(first, products=[*first.products, *others])


def treats(uses: str, symptom: Symptom) -> bool:
    """Whether the uses name the symptom, ignoring sentences such as "will not relieve"."""
    sentences = re.split(r"(?<=[.;])\s|\n", uses.lower())
    return any(
        re.search(symptom.on_label, sentence) and not re.search(r"\bnot\b", sentence)
        for sentence in sentences
    )


def _passages(version: LabelVersion, set_id: UUID, ingredients: Sequence[str]) -> list[Passage]:
    return [
        Passage(
            set_id=set_id,
            version=version.version,
            category=version.category,
            label_title=version.title,
            manufacturer=version.manufacturer,
            section_position=section.position,
            context=f"{version.title} ({', '.join(ingredients)}) > {section.title or ''}",
            text=section.text,
            start_offset=0,
            end_offset=len(section.text),
            score=0,
        )
        for section in version.sections
        if section.text and (section.loinc_code != OTHER or _is_warning(section))
    ]


def _text(version: LabelVersion, code: str) -> str | None:
    texts = [item.text for item in version.sections if item.loinc_code == code and item.text]
    return "\n\n".join(dict.fromkeys(texts)) or None


def _is_warning(section: Section) -> bool:
    """Whether a section without its own code is headed "Allergy alert" or similar."""
    heading = section.title or (section.text or "").lstrip()[:60]
    return re.search(WARNING_TITLE, heading, re.IGNORECASE) is not None


def _general_warnings(version: LabelVersion) -> str | None:
    texts = []
    for section in version.sections:
        if section.loinc_code != WARNINGS and not (
            section.loinc_code == OTHER and _is_warning(section)
        ):
            continue
        # Some labels repeat the heading in the text.
        text = re.sub(r"^\s*warnings?:?\s*(\n|$)", "", section.text or "", flags=re.IGNORECASE)
        title = (section.title or "").strip().rstrip(":")
        if text:
            texts.append(
                text if title.lower() in ("", "warning", "warnings") else f"{title}: {text}"
            )
    return "\n\n".join(dict.fromkeys(texts)) or None


def _is_brand(version: LabelVersion) -> bool:
    brands = {
        brand
        for product in version.products
        for medication in product.medications
        for brand in medication.brand_names
    }
    title = version.title.lower().replace("-", " ")
    return not re.match(STORE_BRANDS, title) and any(
        _mentions(re.escape(brand.lower().replace("-", " ")), title)
        for brand in brands.union(MORE_BRANDS)
    )


def find_danger_signs(options: Sequence[Option]) -> list[DangerSign]:
    """Copy the lines that name a serious sign, so that no summary can leave them out."""
    signs: dict[str, DangerSign] = {}
    for option in options:
        shown = {option.do_not_use, option.ask_before_use}
        for passage in option.passages:
            if passage.text not in shown:
                continue
            for line in passage.text.splitlines():
                # The first sentence. The next one can say "These may be signs of ...".
                text = re.split(r"(?<=[a-z])\.(?:\s|$)", line.strip(" \t\u2022\u25aa\u25a0"))[0]
                text = re.sub(r"^(do not use )?if you have ", "", text, flags=re.IGNORECASE)
                if re.search(DANGER_SIGNS, text, re.IGNORECASE):
                    signs.setdefault(
                        re.sub(r"\W+", " ", text.lower()).strip(),
                        DangerSign(
                            text,
                            passage.label_title,
                            passage.set_id,
                            passage.version,
                            passage.section_position,
                        ),
                    )
    # "Bloody or black stool" adds nothing to a longer sign that contains it.
    return [
        sign
        for key, sign in signs.items()
        if not any(key in other and key != other for other in signs)
    ]


def _mentions(pattern: str, text: str) -> bool:
    return re.search(rf"\b(?:{pattern})\b", text) is not None
