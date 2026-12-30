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
            A string that identifies the DICOM elements to preserve.
            Must be the well-known name of a DICOM element or a tag in the
            form "gggg,eeee", where each character is a hexadecimal digit or
            "x" to match any digit (for example, "0010,0020" or "60xx,3000").
            Only the tag is matched, so a private tag is preserved whichever
            private creator it belongs to.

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
            matches the name or tag given when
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
