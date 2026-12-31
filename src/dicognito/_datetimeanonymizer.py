"""Replace date-based values with something that obscures the patient's identity."""

import datetime as dt
import re
from collections.abc import Iterator, MutableSequence

import pydicom

from dicognito.element_anonymizer import ElementAnonymizer

_UTC_OFFSET_RE = re.compile(r"[+-]\d{4}$")


class DateTimeAnonymizer(ElementAnonymizer):
    """Date/time anonymizers."""

    def __init__(self, offset_days: int) -> None:
        """
        Create a new DateTimeAnonymizer.

        Parameters
        ----------
        offset_days : int
            The number of days to shift dates by. May be
            negative or zero.

        """
        self.offset = dt.timedelta(days=offset_days)

    def __call__(self, dataset: pydicom.dataset.Dataset, data_element: pydicom.DataElement) -> bool:  # noqa: ARG002
        """
        Replace DA or DT values with something that obscures patient identity.

        Times of day, whether in TM values or in DT values, are not changed.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            The dataset to operate on.

        data_element : pydicom.dataset.DataElement
            The current element. Will be anonymized if it has VR DA
            or DT.

        Returns
        -------
        True if this anonymizer handled the element, or False to leave it for
        another anonymizer.

        """
        if data_element.VR not in ("DA", "DT"):
            return False
        if not data_element.value:
            return True

        shift = self.shift_date if data_element.VR == "DA" else self.shift_zoned_datetime
        data_element.value = [shift(value) if value else value for value in self._get_value_as_sequence(data_element)]
        return True

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        yield "Replace all DA elements with anonymized values that precede the originals"
        yield "Replace all DT elements with anonymized values that precede the originals"

    def shift_date(self, date: str) -> str:
        """Shift a DA value."""
        # The ACR-NEMA Standard 300 (predecessor to DICOM) supported format
        # YYYY.MM.DD. Accept it.
        return self._shift_datetime(date.replace(".", ""))[:8]

    def shift_zoned_datetime(self, datetime_value: str) -> str:
        """Shift a DT value, keeping its time of day and any UTC offset."""
        if match := _UTC_OFFSET_RE.search(datetime_value):
            return self._shift_datetime(datetime_value[: match.start()]) + match.group(0)
        return self._shift_datetime(datetime_value)

    def _shift_datetime(self, datetime_value: str) -> str:
        datetime_format = "%Y%m%d%H"[: len(datetime_value) - 2]

        old_datetime = dt.datetime.strptime(datetime_value[:10], datetime_format)  # noqa: DTZ007
        new_datetime = old_datetime + self.offset

        new_datetime_value = new_datetime.strftime(datetime_format)
        new_datetime_value += datetime_value[len(new_datetime_value) :]

        return new_datetime_value

    def _get_value_as_sequence(self, data_element: pydicom.DataElement) -> MutableSequence[str]:
        if isinstance(data_element.value, pydicom.multival.MultiValue):
            return data_element.value
        return [data_element.value]
