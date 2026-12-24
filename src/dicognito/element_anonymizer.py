"""Base class for element anonymizers."""

from collections.abc import Iterator

from pydicom import DataElement
from pydicom.dataset import Dataset

__all__ = ["ElementAnonymizer"]


class ElementAnonymizer:
    """
    Base class for element anonymizers.

    Typically will alter (remove or change) the value of a supplied
    data_element to obscure patient identifiers. Where a DICOM element
    is linked to another in the same dataset (such as Study Date and Study
    Time), may alter additional elements.

    Anonymizers form a chain of responsibility: each is offered an element
    in turn until one handles it.
    """

    def __call__(self, dataset: Dataset, data_element: DataElement) -> bool:
        """
        Anonymize an element (or related elements) to protect patient identity.

        Returns
        -------
        True if this anonymizer took responsibility for the element, whether it
        removed, replaced or deliberately kept the value, so no later anonymizer
        should see it. False if the element is not this anonymizer's concern.

        """
        raise NotImplementedError

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        raise NotImplementedError
