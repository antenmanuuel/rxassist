"""Ways to narrow the list of medications, worked out from what the labels say.

Labels state a dosage form and a manufacturer, but in dozens of spellings, and never say
whether a product is a brand. These rules turn that into a few groups people know.
"""

from enum import StrEnum

from sqlalchemy import ColumnElement, String, case, func, literal

from rxassist_core.models import LabelVersion, Medication, Product
from rxassist_core.stores import CHAINS


class ProductKind(StrEnum):
    BRAND = "brand"
    GENERIC = "generic"
    """Sold under the name of its own ingredient, such as "Ibuprofen"."""
    STORE = "store"
    """Sold by a pharmacy chain under its own name."""


class FormGroup(StrEnum):
    TABLET = "tablet"
    CAPSULE = "capsule"
    LIQUID = "liquid"
    """Solutions, suspensions, and powders to dissolve, whichever way they are taken."""
    SKIN = "skin"
    PATCH = "patch"
    SPRAY = "spray"
    LOZENGE = "lozenge"
    SUPPOSITORY = "suppository"
    OTHER = "other"


# In this order, as "TABLET, FILM COATED" and "POWDER, FOR SOLUTION" name two things.
_FORMS = [
    (r"\mtablet", FormGroup.TABLET),
    (r"\mcapsule", FormGroup.CAPSULE),
    (r"\mpatch", FormGroup.PATCH),
    (r"\m(spray|aerosol)", FormGroup.SPRAY),
    (r"\msuppository", FormGroup.SUPPOSITORY),
    (r"\m(lozenge|gum)", FormGroup.LOZENGE),
    (r"\m(cream|gel|ointment|lotion)", FormGroup.SKIN),
    (r"\m(solution|suspension|syrup|liquid|powder)", FormGroup.LIQUID),
]


def form_group() -> ColumnElement[str]:
    return case(
        *(
            (Product.dosage_form.regexp_match(pattern, flags="i"), literal(group.value, String))
            for pattern, group in _FORMS
        ),
        else_=FormGroup.OTHER.value,
    )


def company() -> ColumnElement[str]:
    """The manufacturer, with every spelling of a pharmacy chain joined into one name."""
    return case(
        *(
            (LabelVersion.manufacturer.regexp_match(rf"\m{chain}\M", flags="i"), chain)
            for chain in CHAINS
        ),
        else_=func.rtrim(LabelVersion.manufacturer, ". "),
    )


def product_kind() -> ColumnElement[str]:
    """Needs the medication joined, for products whose label gives no generic name."""
    first_word = func.lower(func.split_part(Product.name, " ", 1))
    ingredient = func.lower(func.coalesce(Product.generic_name, Medication.name))
    return case(
        (company().in_(list(CHAINS)), ProductKind.STORE.value),
        (func.strpos(ingredient, first_word) > 0, ProductKind.GENERIC.value),
        else_=ProductKind.BRAND.value,
    )
