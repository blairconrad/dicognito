"""Retains an element's value."""

from collections.abc import Iterator

import pydicom

from dicognito._selectors import parse_selector
from dicognito.element_anonymizer import ElementAnonymizer

__all__ = ["ValueKeeper"]


class ValueKeeper(ElementAnonymizer):
    """Value keeper - keeps existing values."""

    def __init__(self, tag_name: str) -> None:
        """
        Create a new ValueKeeper.

        Parameters
        ----------
        tag_name : str
            A string that identifies the DICOM element to preserve.
            Must be the well-known name of a DICOM element or must represent
            a numeric DICOM tag and be in the form "stuv,wxyz" where each
            of the characters is a hexadecimal digit.

        """
        self._selector = parse_selector(tag_name)

    def __call__(
        self,
        dataset: pydicom.dataset.Dataset,
        data_element: pydicom.DataElement,
    ) -> bool:
        """
        Keep a given element's value as-is.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            The dataset to operate on.

        data_element : pydicom.dataset.DataElement
            The current element. Will be kept if its tag
            is the same as that for the tag referenced when
            creating this "anonymizer".

        Returns
        -------
        True if this anonymizer handled the element by keeping it, or False to leave it
        for another anonymizer.

        """
        return self._selector.matches(dataset, data_element)

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        yield f"Keep {self._selector} values"
