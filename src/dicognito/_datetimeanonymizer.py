"""Replace date-based values with something that obscures the patient's identity."""

import datetime as dt
import re
from collections.abc import Iterator, MutableSequence
from itertools import zip_longest

import pydicom

from dicognito.element_anonymizer import ElementAnonymizer

_UTC_OFFSET_RE = re.compile(r"[+-]\d{4}$")


class DateTimeAnonymizer(ElementAnonymizer):
    """Date/time anonymizers."""

    def __init__(self, offset_hours: int) -> None:
        """
        Create a new DateTimeAnonymizer.

        Parameters
        ----------
        offset_hours : int
            The number of hours to shift dates and times by. May be
            negative or zero.

        """
        self.offset = dt.timedelta(hours=offset_hours)

    def __call__(self, dataset: pydicom.dataset.Dataset, data_element: pydicom.DataElement) -> bool:
        """
        Replace DT or DA (and TM) values with something that obscures patient identity.

        Parameters
        ----------
        dataset : pydicom.dataset.Dataset
            The dataset to operate on.

        data_element : pydicom.dataset.DataElement
            The current element. Will be anonymized if it has VR DA
            or DT. If it has value DA, the corresponding TM will also
            be anonymized.

        Returns
        -------
        True if this anonymizer handled the element (and possibly a related one),
        or False to leave it for another anonymizer.

        """
        if data_element.VR not in ("DA", "DT"):
            return False
        if not data_element.value:
            return True

        if data_element.VR == "DA":
            self._anonymize_date_and_time(dataset, data_element)
        else:
            self._anonymize_datetime(data_element)
        return True

    def describe_actions(self) -> Iterator[str]:
        """Describe the actions this anonymizer performs."""
        yield "Replace all DA elements with anonymized values that precede the originals"
        yield "Replace all DT elements with anonymized values that precede the originals"
        yield "Replace all TM elements with anonymized values that precede the originals (only if replacing matching DA element)"

    def _anonymize_date_and_time(self, dataset: pydicom.dataset.Dataset, data_element: pydicom.DataElement) -> None:
        dates = self._get_value_as_sequence(data_element)

        times: MutableSequence[str] = []
        time_name = data_element.keyword.replace("Date", "Time")

        if time_name in dataset:
            time_element = dataset.data_element(time_name)
            if time_element and time_element.value:
                times = self._get_value_as_sequence(time_element)

        new_dates: list[str] = []
        new_times: list[str] = []

        for date, time in zip_longest(dates, times, fillvalue=""):
            if not date:
                new_dates.append(date)
                new_times.append(time)
                continue

            # The ACR-NEMA Standard 300 (predecessor to DICOM) supported formats
            # YYYY.MM.DD and HH:MM:SS.frac. Accept them.
            clean_date = date.replace(".", "")
            clean_time = time.replace(":", "")
            new_datetime = self._shift_datetime(clean_date + clean_time)

            new_dates.append(new_datetime[:8])
            new_times.append(new_datetime[8:])

        data_element.value = new_dates[: len(dates)]
        if times:
            time_element.value = new_times  # type: ignore[union-attr]

    def _anonymize_datetime(self, data_element: pydicom.DataElement) -> None:
        datetimes = self._get_value_as_sequence(data_element)
        data_element.value = [self._shift_zoned_datetime(datetime_value) for datetime_value in datetimes]

    def _shift_zoned_datetime(self, datetime_value: str) -> str:
        if not datetime_value:
            return datetime_value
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
