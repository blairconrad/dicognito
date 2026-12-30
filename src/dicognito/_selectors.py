"""Select attributes by keyword or tag."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pydicom.datadict import keyword_dict, keyword_for_tag

from dicognito.exceptions import TagError

if TYPE_CHECKING:
    from pydicom.dataelem import DataElement
    from pydicom.dataset import Dataset


@dataclass(frozen=True)
class TagPattern:
    """Matches elements by tag."""

    value: int

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        """Whether data_element, which is in dataset, has a matching tag."""
        return int(data_element.tag) == self.value

    def __str__(self) -> str:
        """Return the keyword of the tag, or the tag itself if it has none."""
        return keyword_for_tag(self.value) or f"{self.value >> 16:04X},{self.value & 0xFFFF:04X}"


def parse_selector(text: str) -> TagPattern:
    """Parse a keyword or a tag, or raise TagError."""
    tag = "([0-9A-Fa-f]{4}),([0-9A-Fa-f]{4})"
    match = re.fullmatch(tag, text) or re.fullmatch(rf"\({tag}\)", text)
    if match:
        return TagPattern(int(match[1] + match[2], 16))
    try:
        return TagPattern(keyword_dict[text])
    except KeyError:
        raise TagError(text) from None
