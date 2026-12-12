"""Replace UIs with a new value."""

import uuid
from collections.abc import Iterator

import pydicom
import pydicom.dataelem
from pydicom.tag import BaseTag, Tag
from pydicom.uid import UID

from dicognito.element_anonymizer import ElementAnonymizer
from dicognito.randomizer import Randomizer

# Fixed namespace for dicognito's name-based UUIDs. Never change it, or the same
# seed will stop producing the same UIs.
DICOGNITO_NAMESPACE = uuid.UUID("220d81d1-0385-470f-9194-f7c213aa7490")

# Attributes that name a SOP class, a transfer syntax or an implementation. Their values say nothing about the
# patient, even if vendor-defined, and the object can't be interpreted without them. The tags are written out so
# the behavior doesn't depend on the installed pydicom's dictionary. See docs/adr/0006-replace-uids-by-value.md.
KEPT_TAGS = frozenset(
    Tag(tag)
    for tag in (
        (0x0000, 0x0002),  # AffectedSOPClassUID
        (0x0000, 0x0003),  # RequestedSOPClassUID
        (0x0002, 0x0002),  # MediaStorageSOPClassUID
        (0x0002, 0x0010),  # TransferSyntaxUID
        (0x0002, 0x0012),  # ImplementationClassUID
        (0x0002, 0x0032),  # RTVCommunicationSOPClassUID
        (0x0004, 0x1510),  # ReferencedSOPClassUIDInFile
        (0x0004, 0x1512),  # ReferencedTransferSyntaxUIDInFile
        (0x0004, 0x151A),  # ReferencedRelatedGeneralSOPClassUIDInFile
        (0x0008, 0x0016),  # SOPClassUID
        (0x0008, 0x001A),  # RelatedGeneralSOPClassUID
        (0x0008, 0x001B),  # OriginalSpecializedSOPClassUID
        (0x0008, 0x0062),  # SOPClassesInStudy
        (0x0008, 0x040E),  # StoredInstanceTransferSyntaxUID
        (0x0008, 0x1150),  # ReferencedSOPClassUID
        (0x0008, 0x115A),  # SOPClassesSupported
        (0x0008, 0x3002),  # AvailableTransferSyntaxUID
        (0x0034, 0x0003),  # FlowTransferSyntaxUID
        (0x0400, 0x0010),  # MACCalculationTransferSyntaxUID
        (0x0400, 0x0510),  # EncryptedContentTransferSyntaxUID
        (0x3010, 0x0052),  # PertinentSOPClassesInStudy
        (0x3010, 0x0053),  # PertinentSOPClassesInSeries
    )
)


class UIAnonymizer(ElementAnonymizer):
    """
    UI anonymizer.

    Any non-empty UI will be replaced unless it is assigned by DICOM (starts with "1.2.840.10008.")
    or its attribute names a SOP class, a transfer syntax or an implementation.
    UIs in private attributes are always replaced.
    """

    def __init__(self, randomizer: Randomizer) -> None:
        """Create a new UIAnonymizer."""
        self._randomizer = randomizer
        self._seed_namespace = uuid.uuid5(DICOGNITO_NAMESPACE, randomizer.seed)

    def __call__(
        self,
        dataset: pydicom.dataset.Dataset,  # noqa: ARG002
        data_element: pydicom.DataElement,
    ) -> bool:
        """
        Replace instance UIs with a new value.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            The dataset to operate on.

        data_element : pydicom.dataset.DataElement
            The current element. Will be anonymized if its VR is UI.
            If multi-valued, each item will be kept or anonymized
            independently.

        Returns
        -------
        True if the element was anonymized, or False if not.

        """
        if data_element.VR != "UI" or not data_element.value or data_element.tag in KEPT_TAGS:
            return False

        if isinstance(data_element.value, pydicom.multival.MultiValue):
            new_value: str | list[str] = [self._replace_ui(data_element.tag, v) for v in data_element.value]
        else:
            new_value = self._replace_ui(data_element.tag, data_element.value)

        if new_value == data_element.value:
            return False

        data_element.value = new_value
        return True

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        yield (
            "Replace all UI elements with anonymized values, except values assigned by DICOM and"
            " SOP class, transfer syntax and implementation class attributes"
        )

    def _replace_ui(self, tag: BaseTag, ui: str) -> str:
        # For a UID, is_private only means that it's not under the DICOM root, "1.2.840.10008.".
        if not tag.is_private and not UID(ui).is_private:
            return ui
        return self._new_ui(ui)

    def _new_ui(self, ui: str) -> str:
        # A UID made from a UUID, as described in DICOM PS3.5 section B.2.
        return f"2.25.{uuid.uuid5(self._seed_namespace, ui).int}"
