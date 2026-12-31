"""Select attributes by keyword, tag, or tag pattern."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pydicom.datadict import dictionary_has_tag, keyword_dict, keyword_for_tag

from dicognito.exceptions import TagError

if TYPE_CHECKING:
    from pydicom.dataelem import DataElement
    from pydicom.dataset import Dataset

_EXACT = 0xFFFFFFFF


@dataclass(frozen=True)
class TagPattern:
    """Matches elements by tag, comparing only the digits that are set in the mask."""

    value: int
    mask: int = _EXACT

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        """Whether data_element, which is in dataset, has a matching tag."""
        return (data_element.tag & self.mask) == self.value

    def __str__(self) -> str:
        """Return the keyword of a single tag that has one, or else the tag or pattern, such as "7FEx,0010"."""
        # keyword_for_tag also knows repeating groups, whose keyword names many tags, but dictionary_has_tag doesn't.
        if self.mask == _EXACT and dictionary_has_tag(self.value) and (keyword := keyword_for_tag(self.value)):
            return keyword
        digits = "".join(
            digit if mask_digit == "F" else "x"
            for digit, mask_digit in zip(f"{self.value:08X}", f"{self.mask:08X}", strict=True)
        )
        return f"{digits[:4]},{digits[4:]}"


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
