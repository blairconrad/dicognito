"""Defines Anonymizer, the principle class used to anonymize DICOM objects."""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

import pydicom

from dicognito._addressanonymizer import AddressAnonymizer
from dicognito._dataset_updater import (
    DatasetUpdater,
    DeidentificationMethodUpdater,
    LongitudinalTemporalInformationModifiedUpdater,
    PatientIdentityRemovedUpdater,
)
from dicognito._datetimeanonymizer import DateTimeAnonymizer
from dicognito._equipmentanonymizer import EquipmentAnonymizer
from dicognito._fixedvalueanonymizer import FixedValueAnonymizer
from dicognito._idanonymizer import IDAnonymizer
from dicognito._pnanonymizer import PNAnonymizer
from dicognito._private_attributes import PrivateAttributeHandler
from dicognito._uianonymizer import UIAnonymizer
from dicognito._unwantedelements import UnwantedElementsStripper
from dicognito.randomizer import Randomizer

if TYPE_CHECKING:
    from collections.abc import Iterator, MutableSequence, Sequence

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

    """

    def __init__(
        self,
        id_prefix: str = "",
        id_suffix: str = "",
        seed: str | None = None,
        *,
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
        keep_private : bool
            If True, keep every private attribute, including private creator
            elements, exactly as it is. By default, private attributes are removed.

        """
        minimum_offset_days = 62
        maximum_offset_days = 730

        seed = str(os.urandom(20)) if seed is None else str(seed)
        randomizer = Randomizer(seed)
        self._randomizer = randomizer

        date_offset_days = -(
            randomizer.to_int("date_offset") % (maximum_offset_days - minimum_offset_days) + minimum_offset_days
        )
        address_anonymizer = AddressAnonymizer(randomizer)

        self._element_handlers: MutableSequence[ElementAnonymizer] = [
            PrivateAttributeHandler(keep=keep_private),
            UnwantedElementsStripper(
                "BranchOfService",
                "Occupation",
                "MedicalRecordLocator",
                "MilitaryRank",
                "PatientInsurancePlanCodeSequence",
                "PatientReligiousPreference",
                "PatientTelecomInformation",
                "PatientTelephoneNumbers",
                "ReferencedPatientPhotoSequence",
                "ReferringPhysicianTelephoneNumbers",
                "ResponsibleOrganization",
            ),
            UIAnonymizer(seed),
            PNAnonymizer(randomizer),
            IDAnonymizer(
                randomizer,
                id_prefix,
                id_suffix,
                "AccessionNumber",
                "AdmissionID",
                "OtherPatientIDs",
                "FillerOrderNumberImagingServiceRequest",
                "FillerOrderNumberImagingServiceRequestRetired",
                "FillerOrderNumberProcedure",
                "PatientID",
                "PerformedProcedureStepID",
                "PlacerOrderNumberImagingServiceRequest",
                "PlacerOrderNumberImagingServiceRequestRetired",
                "PlacerOrderNumberProcedure",
                "RequestedProcedureID",
                "ScheduledProcedureStepID",
                "ServiceEpisodeID",
                "StationName",
                "StudyID",
            ),
            address_anonymizer,
            EquipmentAnonymizer(randomizer, address_anonymizer),
            FixedValueAnonymizer("RequestingService", ""),
            FixedValueAnonymizer("CurrentPatientLocation", ""),
            DateTimeAnonymizer(date_offset_days),
        ]

        self._dataset_updaters: Sequence[DatasetUpdater] = [
            DeidentificationMethodUpdater(),
            PatientIdentityRemovedUpdater(),
            LongitudinalTemporalInformationModifiedUpdater(),
        ]

    @property
    def randomizer(self) -> Randomizer:
        """The randomizer that the built-in handlers use, for custom handlers to derive consistent values from."""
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
        dataset.file_meta.walk(self._anonymize_element)
        dataset.walk(self._anonymize_element)
        for updater in self._dataset_updaters:
            updater(dataset)

    def describe_actions(self) -> str:
        """Describe all the actions this anonymizer performs."""

        def actions() -> Iterator[str]:
            for handler in self._element_handlers:
                yield from handler.describe_actions()
            for updater in self._dataset_updaters:
                yield from updater.describe_actions()

        return "* " + "\n* ".join(sorted(actions()))

    def add_element_handler(self, handler: ElementAnonymizer) -> None:
        """
        Add a new element handler to the beginning of registered handlers.

        The new handler will be invoked before any previously-added (or default) handlers.

        Parameters
        ----------
        handler : dicognito.element_anonymizer.ElementAnonymizer
            The new element handler.

        """
        self._element_handlers.insert(0, handler)

    def _anonymize_element(self, dataset: pydicom.dataset.Dataset, data_element: pydicom.dataelem.DataElement) -> None:
        for handler in self._element_handlers:
            if handler(dataset, data_element):
                return


def _was_anonymized_by_dicognito(dataset: pydicom.dataset.Dataset) -> bool:
    # DeidentificationMethodUpdater adds "DICOGNITO" to every dataset it anonymizes.
    method = dataset.get("DeidentificationMethod")
    values = method if isinstance(method, pydicom.multival.MultiValue) else [method]
    return "DICOGNITO" in values
