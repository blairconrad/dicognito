"""Defines Anonymizer, the principle class used to anonymize DICOM objects."""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

import pydicom

from dicognito._dataset_updater import (
    DatasetUpdater,
    DeidentificationMethodUpdater,
    LongitudinalTemporalInformationModifiedUpdater,
    PatientIdentityRemovedUpdater,
)
from dicognito._default_rules import ReplaceActions, default_rules
from dicognito._rule_list import RuleList
from dicognito._walker import Walker
from dicognito.randomizer import Randomizer
from dicognito.rules import PRIVATE, Keep, Rule

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, MutableSequence, Sequence

    from dicognito.element_anonymizer import ElementAnonymizer

__all__ = ["Anonymizer"]

logger = logging.getLogger(__name__)


class Anonymizer:
    """
    The main class responsible for anonymizing pydicom datasets.

    New instances will anonymize instances differently, so when
    anonymizing instances from the same series, study, or patient,
    reuse an Anonymizer.

    Examples
    --------
    Anonymizing a single instance:

    >>> anonymizer = Anonymizer()
    >>> with load_instance() as dataset:
    >>>     anonymizer.anonymize(dataset)
    >>>     dataset.save_as("new filename")

    Anonymizing several instances:

    >>> anonymizer = Anonymizer()
    >>> for filename in filenames:
    >>>     with load_instance(filename) as dataset:
    >>>         anonymizer.anonymize(dataset)
    >>>         dataset.save_as("new-" + filename)

    Keeping one attribute and removing another:

    >>> anonymizer = Anonymizer(rules=[Rule(Keep(), "InstitutionName"), Rule(Remove(), "PatientAge")])

    """

    def __init__(
        self,
        id_prefix: str = "",
        id_suffix: str = "",
        seed: str | None = None,
        *,
        rules: Iterable[Rule] = (),
        keep_private: bool = False,
    ) -> None:
        """
        Create a new Anonymizer.

        Parameters
        ----------
        id_prefix : str
            A prefix to add to all unstructured ID fields, such as Patient
            ID, Accession Number, etc.
        id_suffix : str
            A prefix to add to all unstructured ID fields, such as Patient
            ID, Accession Number, etc.
        seed : Optional[str]
            Seeds the data randomizer, which will produce consistent results when
            invoked with the same seed.
        rules : Iterable[dicognito.rules.Rule]
            Rules that override the default treatment of the attributes they match.
            If several rules match an attribute, the first one applies.
        keep_private : bool
            If True, keep every private attribute, including private creator
            elements, exactly as it is. By default, private attributes are removed.

        """
        seed = str(os.urandom(20)) if seed is None else str(seed)
        self._randomizer = Randomizer(seed)

        self._element_handlers: MutableSequence[ElementAnonymizer] = []
        self._user_rules = [*rules, *([Rule(Keep(), PRIVATE)] if keep_private else [])]
        self._default_rules = default_rules(ReplaceActions(seed, id_prefix, id_suffix))
        self._walker = Walker(
            self._randomizer, self._element_handlers, RuleList(self._user_rules), RuleList(self._default_rules)
        )

        self._dataset_updaters: Sequence[DatasetUpdater] = [
            DeidentificationMethodUpdater(),
            PatientIdentityRemovedUpdater(),
            LongitudinalTemporalInformationModifiedUpdater(),
        ]

    @property
    def randomizer(self) -> Randomizer:
        """The randomizer that the built-in replacers use, for custom handlers to derive consistent values from."""
        return self._randomizer

    def anonymize(self, dataset: pydicom.dataset.Dataset) -> None:
        """
        Anonymize a dataset in place.

        Replaces all PNs, UIs, dates, and
        known identifying elements with other values.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            A DICOM dataset to anonymize.

        """
        if _was_anonymized_by_dicognito(dataset):
            filename = getattr(dataset, "filename", None)
            logger.warning(
                "%s was already anonymized by dicognito. Anonymizing it again.",
                filename if isinstance(filename, str) else "Dataset",
            )
        self._walker.walk(dataset.file_meta)
        self._walker.walk(dataset)
        for updater in self._dataset_updaters:
            updater(dataset)

    def describe_actions(self) -> str:
        """Describe all the actions this anonymizer performs."""

        def actions() -> Iterator[str]:
            for handler in self._element_handlers:
                yield from handler.describe_actions()
            yield from RuleList([*self._user_rules, *self._default_rules]).describe()
            for updater in self._dataset_updaters:
                yield from updater.describe_actions()

        return "* " + "\n* ".join(sorted(actions()))

    def add_element_handler(self, handler: ElementAnonymizer) -> None:
        """
        Add a new element handler to the beginning of registered handlers.

        The new handler will be invoked before any previously-added handlers, and before the default's rules.

        Parameters
        ----------
        handler : dicognito.element_anonymizer.ElementAnonymizer
            The new element handler.

        """
        self._element_handlers.insert(0, handler)


def _was_anonymized_by_dicognito(dataset: pydicom.dataset.Dataset) -> bool:
    # DeidentificationMethodUpdater adds "DICOGNITO" to every dataset it anonymizes.
    method = dataset.get("DeidentificationMethod")
    values = method if isinstance(method, pydicom.multival.MultiValue) else [method]
    return "DICOGNITO" in values
