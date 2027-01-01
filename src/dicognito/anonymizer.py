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

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from dicognito.rules import Rule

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

        """
        seed = str(os.urandom(20)) if seed is None else str(seed)
        self._user_rules = list(rules)
        self._default_rules = default_rules(ReplaceActions(seed, id_prefix, id_suffix))
        self._walker = Walker(Randomizer(seed), RuleList(self._user_rules), RuleList(self._default_rules))

        self._dataset_updaters: Sequence[DatasetUpdater] = [
            DeidentificationMethodUpdater(),
            PatientIdentityRemovedUpdater(),
            LongitudinalTemporalInformationModifiedUpdater(),
        ]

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
            yield from RuleList([*self._user_rules, *self._default_rules]).describe()
            for updater in self._dataset_updaters:
                yield from updater.describe_actions()

        return "* " + "\n* ".join(sorted(actions()))


def _was_anonymized_by_dicognito(dataset: pydicom.dataset.Dataset) -> bool:
    # DeidentificationMethodUpdater adds "DICOGNITO" to every dataset it anonymizes.
    method = dataset.get("DeidentificationMethod")
    values = method if isinstance(method, pydicom.multival.MultiValue) else [method]
    return "DICOGNITO" in values
