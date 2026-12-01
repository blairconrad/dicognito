import pytest
from pydicom.dataset import Dataset, FileMetaDataset

from dicognito.anonymizer import Anonymizer


def make_dataset() -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    return dataset


@pytest.mark.parametrize("group", [0x6000, 0x6002])
def test_overlay_comments_are_kept(group):
    dataset = make_dataset()
    dataset.add_new((group, 0x4000), "LT", "DOE^JOHN overlay note")

    Anonymizer(seed="overlays and curves").anonymize(dataset)

    assert dataset[group, 0x4000].value == "DOE^JOHN overlay note"


@pytest.mark.parametrize("group", [0x5000, 0x5002])
def test_curve_data_is_kept(group):
    dataset = make_dataset()
    dataset.add_new((group, 0x3000), "OB", b"\x01\x02\x03\x04")

    Anonymizer(seed="overlays and curves").anonymize(dataset)

    assert dataset[group, 0x3000].value == b"\x01\x02\x03\x04"
