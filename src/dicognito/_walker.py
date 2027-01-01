"""Apply rules to every element of an object. See docs/adr/0013-rules-and-walker.md."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydicom.tag import tag_in_exception

from dicognito.rules import AnonymizeItems, Context, Rule

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydicom.dataelem import DataElement
    from pydicom.dataset import Dataset

    from dicognito._rule_list import RuleList
    from dicognito.element_anonymizer import ElementAnonymizer
    from dicognito.randomizer import Randomizer


class Walker:
    """Visits every element, including those in sequence items, and applies the first rule that matches."""

    def __init__(
        self,
        randomizer: Randomizer,
        handlers: Sequence[ElementAnonymizer],
        user_rules: RuleList,
        default_rules: RuleList,
    ) -> None:
        """
        Create a new Walker.

        Parameters
        ----------
        randomizer
            Passed to replacers.
        handlers
            Offered each element in turn, before any rule.
        user_rules
            Tried first.
        default_rules
            Tried last, after the rules of any AnonymizeItems whose sequence holds the element.

        """
        self._randomizer = randomizer
        self._handlers = handlers
        self._user_rules = user_rules
        self._default_rules = default_rules

    def walk(self, dataset: Dataset) -> None:
        """Anonymize a dataset in place."""
        self._walk(dataset, ())

    def _walk(self, dataset: Dataset, item_rules: tuple[RuleList, ...]) -> None:
        context = Context(self._randomizer, dataset)
        rule_lists = (self._user_rules, *item_rules, self._default_rules)
        for tag in sorted(dataset.keys()):
            with tag_in_exception(tag):
                data_element = dataset[tag]
                rule = self._find_rule(dataset, data_element, rule_lists)
                if rule:
                    rule.action.apply(dataset, data_element, context)
                if tag in dataset and data_element.VR == "SQ":
                    inner_rules = item_rules
                    if rule and isinstance(rule.action, AnonymizeItems):
                        inner_rules = (rule.action._rules, *item_rules)  # noqa: SLF001
                    for item in data_element.value:
                        self._walk(item, inner_rules)

    def _find_rule(self, dataset: Dataset, data_element: DataElement, rule_lists: tuple[RuleList, ...]) -> Rule | None:
        for handler in self._handlers:
            if handler(dataset, data_element):
                return None
        for rules in rule_lists:
            if rule := rules.find(dataset, data_element):
                return rule
        return None
