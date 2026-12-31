import json
import os

from pydicom.datadict import dictionary_VR
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset

from dicognito._default_rules import ReplaceActions, default_rules
from dicognito._rules import AnonymizeItems, Empty, Keep, Remove, Replace, RuleList
from dicognito.randomizer import Randomizer

from .expected_output import assert_matches_expected_file, format_entries

TABLE_PATH = os.path.join(os.path.dirname(__file__), "ps315_table_2024b.json")

REPLACE = ReplaceActions(Randomizer("ps315"), "ps315", "", "")
RULES = RuleList(default_rules(REPLACE))
ACTION_NAMES = {
    AnonymizeItems: "anonymize items",
    Empty: "empty",
    Keep: "keep",
    Remove: "remove",
    Replace: "replace",
}

# What the default may do to follow each code of Table E.1-1a. A compound code allows what any of its parts does.
# Shifting a date follows none of them: it belongs to an option of the standard, and not to Basic.
FOLLOWING_ACTIONS = {
    "D": {"replace", "anonymize items"},
    "U": {"replace"},
    "U*": {"replace", "anonymize items"},
    "X": {"remove"},
    "Z": {"empty", "replace"},
}


def test_attributes_that_the_default_does_not_handle_as_basic_does_match_expected_list():
    with open(TABLE_PATH, encoding="utf-8") as table_file:
        attributes = json.load(table_file)["attributes"]

    differences = []
    for attribute in sorted(attributes, key=lambda a: a["id"]):
        action = default_action(attribute["id"])
        following_actions = set().union(*(FOLLOWING_ACTIONS[code] for code in attribute["basicProfile"].split("/")))
        if action not in following_actions:
            differences.append(
                {
                    "tag": attribute["tag"],
                    "name": attribute["name"],
                    "basic": attribute["basicProfile"],
                    "default": action,
                }
            )

    assert_matches_expected_file(
        format_entries(differences), "ps315_differences", "The list of differences from the PS3.15 Basic Profile"
    )


def default_action(table_id: str) -> str:
    # For a row that covers many tags, look at one of them.
    tag = 0x00091001 if table_id.startswith("gggg") else int(table_id.replace("x", "0"), 16)
    try:
        vr = dictionary_VR(tag)
    except KeyError:
        vr = "UN"

    rule = RULES.find(Dataset(), DataElement(tag, vr, None))
    if rule is None:
        return "anonymize items" if vr == "SQ" else "keep"
    if rule.action in (REPLACE.earlier_date, REPLACE.earlier_datetime):
        return "shift"
    return ACTION_NAMES[type(rule.action)]
