"""Find the rule that applies to an element, and describe rules together."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydicom.datadict import dictionary_VR
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset

from dicognito._selectors import PRIVATE, VR, Selector, TagPattern

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from dicognito.rules import Rule


class RuleList:
    """Rules in order, of which only the first that matches an element applies to it."""

    def __init__(self, rules: Iterable[Rule]) -> None:
        """Create a new RuleList."""
        self.rules = list(rules)

        # Most selectors are single tags, so look those up instead of trying each one on every element.
        self._first_by_tag: dict[int, tuple[int, Rule]] = {}
        self._others: list[tuple[int, Selector, Rule]] = []
        for position, rule in enumerate(self.rules):
            for selector in rule.selectors:
                if isinstance(selector, TagPattern) and selector.is_one_tag:
                    self._first_by_tag.setdefault(selector.value, (position, rule))
                else:
                    self._others.append((position, selector, rule))

    def find(self, dataset: Dataset, data_element: DataElement) -> Rule | None:
        """Return the first rule that matches data_element, which is in dataset."""
        tag_position, tag_rule = self._first_by_tag.get(data_element.tag, (len(self.rules), None))
        for position, selector, rule in self._others:
            if position >= tag_position:
                break
            if selector.matches(dataset, data_element):
                return rule
        return tag_rule

    def describe(self) -> Iterator[str]:
        """Describe the rules, leaving out the attributes that an earlier rule covers."""
        earlier: list[Selector] = []
        for rule in self.rules:
            names = [str(selector) for selector in rule.selectors if not _is_covered(selector, earlier)]
            earlier += rule.selectors
            if not rule.heading:
                yield from map(rule.action.describe, names)
            elif names:
                yield f"{rule.heading}: {', '.join(names)}"


def _is_covered(selector: Selector, earlier: list[Selector]) -> bool:
    if selector in earlier:
        return True
    if not isinstance(selector, TagPattern) or not selector.is_one_tag:
        return False
    try:
        vr = dictionary_VR(selector.value)
    except KeyError:
        vr = "UN"
    dataset, data_element = Dataset(), DataElement(selector.value, vr, None)
    # A custom selector may depend on the real dataset or value, so it can't be asked what it covers.
    built_in = [other for other in earlier if other is PRIVATE or isinstance(other, (TagPattern, VR))]
    return any(other.matches(dataset, data_element) for other in built_in)
