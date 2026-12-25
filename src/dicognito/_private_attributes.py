"""Remove or keep private attributes."""

from collections.abc import Iterator

import pydicom

from dicognito.element_anonymizer import ElementAnonymizer


class PrivateAttributeHandler(ElementAnonymizer):
    """Removes private attributes, including private creator elements, or keeps them verbatim."""

    def __init__(self, *, keep: bool = False) -> None:
        """
        Create a new PrivateAttributeHandler.

        Parameters
        ----------
        keep : bool
            If True, private attributes are kept exactly as they are, and are not offered to
            any later anonymizer. If False, they are removed.

        """
        self._keep = keep

    def __call__(self, dataset: pydicom.dataset.Dataset, data_element: pydicom.DataElement) -> bool:
        """
        Remove or keep a private data_element.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            The dataset to operate on.

        data_element : pydicom.dataset.DataElement
            The current element. Only private elements are handled.

        Returns
        -------
        True if the element is private, or False to leave it for another anonymizer.

        """
        if not data_element.tag.is_private:
            return False
        if not self._keep:
            del dataset[data_element.tag]
        return True

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        if self._keep:
            yield "Keep all private attributes unchanged"
        else:
            yield "Remove all private attributes"
