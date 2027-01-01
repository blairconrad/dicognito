import datetime as dt
import warnings

import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence

from dicognito.anonymizer import Anonymizer
from dicognito.value_keeper import ValueKeeper


def make_dataset(**elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    return dataset


def to_datetime(value: str) -> dt.datetime:
    return dt.datetime.strptime(value, "%Y%m%d%H%M%S")  # noqa: DTZ007


@pytest.mark.filterwarnings("ignore:Invalid value for VR")
@pytest.mark.parametrize(
    ("vr", "original", "expected"),
    [
        ("DA", "20200102", "20190924"),
        ("DA", "2020.01.02", "20190924"),
        ("DA", ["20200102", "20200411"], ["20190924", "20200102"]),
        ("DT", "2020", "2019"),
        ("DT", "202001", "201909"),
        ("DT", "20200102", "20190924"),
        ("DT", "2020010210", "2019092410"),
        ("DT", "202001021010", "201909241010"),
        ("DT", "20200102101010", "20190924101010"),
        ("DT", "20200102101010.1", "20190924101010.1"),
        ("DT", "20200102101010.123456", "20190924101010.123456"),
        ("DT", "2020+0500", "2019+0500"),
        ("DT", "202001-0430", "201909-0430"),
        ("DT", "20200102+0000", "20190924+0000"),
        ("DT", "2020010210+0500", "2019092410+0500"),
        ("DT", "20200102101010.123456-0500", "20190924101010.123456-0500"),
        ("DT", ["20200102101010", "20200411235959"], ["20190924101010", "20200102235959"]),
        ("TM", "10", "10"),
        ("TM", "101010.123456", "101010.123456"),
        ("TM", "12:15:58", "12:15:58"),
        ("TM", ["101010", "235959"], ["101010", "235959"]),
    ],
)
def test_only_the_date_part_is_shifted(vr, original, expected):
    dataset = make_dataset()
    dataset.add(DataElement(0x00080020, vr, original))

    # This seed makes dates 100 days earlier.
    Anonymizer(seed="374").anonymize(dataset)

    assert dataset[0x00080020].value == expected


def test_same_date_with_and_without_time_shifts_to_same_date():
    dataset = make_dataset(StudyDate="20200102", StudyTime="230000", SeriesDate="20200102")

    Anonymizer(seed="date shift").anonymize(dataset)

    assert dataset.StudyDate == dataset.SeriesDate


def test_date_shift_is_62_to_729_whole_days():
    unexpected_shifts = {}
    for seed in range(20):
        dataset = make_dataset(StudyDate="20200102", StudyTime="101010", AcquisitionDateTime="20200102101010")

        Anonymizer(seed=str(seed)).anonymize(dataset)

        original = to_datetime("20200102101010")
        for keyword, new_value in [
            ("StudyDate", dataset.StudyDate + dataset.StudyTime),
            ("AcquisitionDateTime", dataset.AcquisitionDateTime),
        ]:
            shift = original - to_datetime(new_value)
            if shift.seconds != 0 or shift.days not in range(62, 730):
                unexpected_shifts[(seed, keyword)] = shift

    assert unexpected_shifts == {}


def test_time_without_date_is_unchanged():
    dataset = make_dataset(SeriesTime="100200")

    Anonymizer(seed="date shift").anonymize(dataset)

    assert dataset.SeriesTime == "100200"


def test_keeping_time_keeps_time():
    dataset = make_dataset(StudyDate="20200102", StudyTime="100000")

    anonymizer = Anonymizer(seed="date shift")
    anonymizer.add_element_handler(ValueKeeper("StudyTime"))
    anonymizer.anonymize(dataset)

    assert dataset.StudyTime == "100000"


def test_date_without_a_partner_time_keyword_does_not_warn():
    # There is no "ExpiryTime" in the DICOM dictionary.
    dataset = make_dataset(ExpiryDate="20200102")

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        Anonymizer(seed="date shift").anonymize(dataset)

    assert dataset.ExpiryDate != "20200102"


@pytest.mark.parametrize("initial", [None, "UNMODIFIED"])
def test_longitudinal_temporal_information_modified_is_set(initial):
    dataset = make_dataset(StudyDate="20200102")
    if initial is not None:
        dataset.LongitudinalTemporalInformationModified = initial

    Anonymizer(seed="date shift").anonymize(dataset)

    assert dataset.get("LongitudinalTemporalInformationModified") == "MODIFIED"


def test_longitudinal_temporal_information_modified_is_set_only_at_top_level():
    item = Dataset()
    item.StudyDate = "20200102"
    dataset = make_dataset(ReferencedStudySequence=Sequence([item]))

    Anonymizer(seed="date shift").anonymize(dataset)

    assert dataset.get("LongitudinalTemporalInformationModified") == "MODIFIED"
    assert "LongitudinalTemporalInformationModified" not in dataset.ReferencedStudySequence[0]
