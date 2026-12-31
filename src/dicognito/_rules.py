"""Rules that say what to do with each attribute. See docs/adr/0013-rules-and-walker.md."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from pydicom.datadict import dictionary_VR
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset
from pydicom.multival import MultiValue

from dicognito._selectors import Selector, TagPattern, parse_selector

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from dicognito.randomizer import Randomizer


@dataclass(frozen=True)
class Context:
    """What a replacer can use to make a new value."""

    randomizer: Randomizer
    # Only for person names, which depend on PatientSex until ADR 0003 is implemented.
    _dataset: Dataset


class Action(Protocol):
    """What a rule does with the elements it matches."""

    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:
        """Act on data_element, which is in dataset."""

    def describe(self, what: str) -> str:
        """Describe what this action does to some attributes."""


class Keep:
    """Leaves an element as it is."""

    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:
        """Do nothing."""

    def describe(self, what: str) -> str:
        """Describe what this action does to some attributes."""
        return f"Keep {what} unchanged"


class Remove:
    """Removes an element, with any items."""

    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:  # noqa: ARG002
        """Remove data_element from dataset."""
        del dataset[data_element.tag]

    def describe(self, what: str) -> str:
        """Describe what this action does to some attributes."""
        return f"Remove {what}"


class Empty:
    """Leaves an element with no value, or with zero items."""

    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:  # noqa: ARG002
        """Remove the value of data_element."""
        data_element.value = data_element.empty_value

    def describe(self, what: str) -> str:
        """Describe what this action does to some attributes."""
        return f"Empty {what}"


class Replace:
    """Replaces each value that is not empty."""

    def __init__(self, function: Callable[[Any, Context], object], description: str) -> None:
        """
        Create a new Replace.

        Parameters
        ----------
        function
            Returns the new value for one original value, which is never empty.
        description
            What the values are replaced with, such as "anonymized values".

        """
        self._function = function
        self._description = description

    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:  # noqa: ARG002
        """Replace each value of data_element."""
        if data_element.VR == "SQ":
            message = "Replace cannot be applied to a sequence."
            raise TypeError(message)
        if data_element.is_empty:
            return
        value = data_element.value
        if isinstance(value, MultiValue):
            data_element.value = [v if v in ("", None) else self._function(v, context) for v in value]
        else:
            data_element.value = self._function(value, context)

    def describe(self, what: str) -> str:
        """Describe what this action does to some attributes."""
        return f"Replace {what} with {self._description}"


class AnonymizeItems:
    """Keeps a sequence, and anonymizes its items with some rules ahead of the default's."""

    def __init__(self, *rules: Rule) -> None:
        """Create a new AnonymizeItems, whose rules apply in the sequence at any depth."""
        self.rules = RuleList(rules)

    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:  # noqa: ARG002
        """Check that data_element is a sequence. The walker applies the rules."""
        if data_element.VR != "SQ":
            message = "AnonymizeItems can be applied only to a sequence."
            raise TypeError(message)

    def describe(self, what: str) -> str:
        """Describe what this action does to some attributes."""
        rules = "; ".join(self.rules.describe())
        return f"Keep {what}, and anonymize its items" + (f": {rules}" if rules else "")


class Rule:
    """An action, and the attributes that it applies to."""

    def __init__(self, action: Action, *selectors: str | Selector, heading: str | None = None) -> None:
        """
        Create a new Rule.

        Parameters
        ----------
        action
            What to do with each matching element.
        selectors
            Which elements the rule matches. A string is a keyword, a tag, or a tag with x wildcards.
        heading
            Describes the action when the rule has too many attributes to describe one by one.

        """
        self.action = action
        self.selectors = [parse_selector(s) if isinstance(s, str) else s for s in selectors]
        self.heading = heading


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
    return any(other.matches(dataset, data_element) for other in earlier)
