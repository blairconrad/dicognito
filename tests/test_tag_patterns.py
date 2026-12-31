"""The notation that names attributes: a keyword, a tag, or a tag with x wildcards (docs/adr/0011-keep-tag-patterns.md)."""

import re

import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset
from pydicom.sequence import Sequence

from dicognito.anonymizer import Anonymizer
from dicognito.exceptions import TagError
from dicognito.value_keeper import ValueKeeper


def tags_kept_by(name: str, tags: list[int]) -> list[int]:
    keeper = ValueKeeper(name)
    dataset = Dataset()
    return [tag for tag in tags if keeper(dataset, DataElement(tag, "LO", "value"))]


@pytest.mark.parametrize("name", ["0020,000e", "(0020,000E)", "(0020,000e)"])
def test_tag_may_have_lower_case_digits_and_parentheses(name: str) -> None:
    assert tags_kept_by(name, [0x0020000D, 0x0020000E]) == [0x0020000E]


@pytest.mark.parametrize("name", ["(0020,000E", "0020,000E)", "((0020,000E))", "(PatientName)", "()"])
def test_parentheses_must_be_one_pair_around_a_tag(name: str) -> None:
    with pytest.raises(TagError):
        ValueKeeper(name)


@pytest.mark.parametrize(
    ("pattern", "matching", "others"),
    [
        ("60xx,3000", [0x60003000, 0x60023000, 0x601E3000], [0x50003000, 0x60003010, 0x60004000]),
        ("0005,10xx", [0x00051000, 0x000510FF], [0x00050FFF, 0x00051100]),
        ("0005,1x00", [0x00051000, 0x00051F00], [0x00051001, 0x00052000]),
        ("xxxx,0010", [0x00080010, 0x00100010], [0x00100020, 0x00101010]),
        ("60xx,30xx", [0x60003000, 0x601E3010], [0x50003000, 0x60004000]),
        ("60XX,3000", [0x60003000, 0x60023000], [0x60003010]),
        ("7fex,0010", [0x7FE00010, 0x7FEF0010], [0x7FD00010]),
        ("(60xx,3000)", [0x60003000, 0x60023000], [0x60003010]),
        ("xxxx,xxxx", [0x00020010, 0x00100010, 0x7FE00010], []),
    ],
)
def test_wildcard_matches_any_one_digit(pattern: str, matching: list[int], others: list[int]) -> None:
    assert tags_kept_by(pattern, matching + others) == matching


@pytest.mark.parametrize(
    "name",
    [
        "PatientNa*",
        "PatientNaxx",
        "60x,3000",
        "60xxx,3000",
        "60xx,300",
        "60xx,30000",
        "60xx3000",
        "60yx,3000",
        "60xx,3000\n",
    ],
)
def test_malformed_name_is_rejected_with_a_message_that_describes_patterns(name: str) -> None:
    expected_message = (
        f"Bad tag name '{name}'. Must be a well-known DICOM element name or a tag in the form 'gggg,eeee', "
        "where each character is a hexadecimal digit or 'x' to match any digit "
        "(for example, '0010,0020' or '60xx,3000')."
    )
    with pytest.raises(TagError, match=re.escape(expected_message)):
        ValueKeeper(name)


def test_pattern_keeps_matching_elements_at_every_level() -> None:
    def add_private_elements(dataset: Dataset) -> None:
        for tag in (0x00050FFF, 0x00051000, 0x000510FF, 0x00051100):
            dataset.add_new(tag, "LO", "value")

    dataset, item = Dataset(), Dataset()
    dataset.ensure_file_meta()
    add_private_elements(dataset)
    add_private_elements(item)
    dataset.ReferencedStudySequence = Sequence([item])

    anonymizer = Anonymizer()
    anonymizer.add_element_handler(ValueKeeper("0005,10xx"))
    anonymizer.anonymize(dataset)

    assert [element.tag for element in dataset if element.tag.is_private] == [0x00051000, 0x000510FF]
    assert [element.tag for element in item] == [0x00051000, 0x000510FF]


def test_pattern_that_matches_nothing_is_not_an_error() -> None:
    dataset = Dataset()
    dataset.ensure_file_meta()
    dataset.PatientName = "SMITH^JOHN"

    anonymizer = Anonymizer()
    anonymizer.add_element_handler(ValueKeeper("60xx,3000"))
    anonymizer.anonymize(dataset)

    assert dataset.PatientName != "SMITH^JOHN"


@pytest.mark.parametrize(
    ("pattern", "normal_form"),
    [("60XX,3000", "60xx,3000"), ("(7fex,00X0)", "7FEx,00x0"), ("xxxx,xxxx", "xxxx,xxxx")],
)
def test_pattern_is_described_in_its_normal_form(pattern: str, normal_form: str) -> None:
    anonymizer = Anonymizer()
    anonymizer.add_element_handler(ValueKeeper(pattern))

    assert f"* Keep {normal_form} values" in anonymizer.describe_actions().splitlines()


@pytest.mark.parametrize("tag", ["6000,3000", "6002,3000", "5000,3000"])
def test_one_tag_of_a_repeating_group_is_described_by_its_tag(tag: str) -> None:
    assert list(ValueKeeper(tag).describe_actions()) == [f"Keep {tag} values"]
