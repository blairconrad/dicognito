"""The notation that names attributes: a keyword or a tag (docs/adr/0011-keep-tag-patterns.md)."""

import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset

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
