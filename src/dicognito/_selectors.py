"""Select attributes by keyword, tag, tag pattern, or value representation, or because they are private."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from pydicom.datadict import dictionary_has_tag, keyword_dict, keyword_for_tag

from dicognito.exceptions import TagError

if TYPE_CHECKING:
    from pydicom.dataelem import DataElement
    from pydicom.dataset import Dataset

_EXACT = 0xFFFFFFFF


class Selector(Protocol):
    """Chooses the elements that a rule applies to. A custom selector is a class with these methods."""

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:
        """Whether this chooses data_element, which is in dataset."""

    def __str__(self) -> str:
        """Return a description of the matching elements."""


@dataclass(frozen=True)
class TagPattern:
    """Matches elements by tag, comparing only the digits that are set in the mask."""

    value: int
    mask: int = _EXACT

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        """Whether data_element, which is in dataset, has a matching tag."""
        return (data_element.tag & self.mask) == self.value

    @property
    def is_one_tag(self) -> bool:
        """Whether this matches a single tag."""
        return self.mask == _EXACT

    def __str__(self) -> str:
        """Return the keyword of a single tag that has one, or else the tag or pattern, such as "7FEx,0010"."""
        # keyword_for_tag also knows repeating groups, whose keyword names many tags, but dictionary_has_tag doesn't.
        if self.is_one_tag and dictionary_has_tag(self.value) and (keyword := keyword_for_tag(self.value)):
            return keyword
        digits = "".join(
            digit if mask_digit == "F" else "x"
            for digit, mask_digit in zip(f"{self.value:08X}", f"{self.mask:08X}", strict=True)
        )
        return f"{digits[:4]},{digits[4:]}"


@dataclass(frozen=True)
class VR:
    """Matches elements by value representation."""

    name: str

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        """Whether data_element, which is in dataset, has this value representation."""
        return self.name == data_element.VR

    def __str__(self) -> str:
        """Return a description of the matching elements."""
        return f"all {self.name} elements"


@dataclass(frozen=True)
class _Private:
    """Matches every private element, including private creators."""

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        """Whether data_element, which is in dataset, is private."""
        return data_element.tag.is_private

    def __str__(self) -> str:
        """Return a description of the matching elements."""
        return "all private attributes"


PRIVATE = _Private()


def parse_selector(text: str) -> TagPattern:
    """Parse a keyword, a tag, or a tag with x wildcards, or raise TagError."""
    tag = "([0-9A-Fa-fXx]{4}),([0-9A-Fa-fXx]{4})"
    match = re.fullmatch(tag, text) or re.fullmatch(rf"\({tag}\)", text)
    if match:
        digits = (match[1] + match[2]).lower()
        value = int(digits.replace("x", "0"), 16)
        mask = int("".join("0" if digit == "x" else "F" for digit in digits), 16)
        return TagPattern(value, mask)
    try:
        return TagPattern(keyword_dict[text])
    except KeyError:
        raise TagError(text) from None
