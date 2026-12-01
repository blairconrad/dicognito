import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence

from dicognito.anonymizer import Anonymizer


def content_item(value_type: str, **value: object) -> Dataset:
    item = Dataset()
    item.ValueType = value_type
    for keyword, content in value.items():
        setattr(item, keyword, content)
    return item


@pytest.fixture(scope="module")
def anonymized_items() -> dict[str, Dataset]:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    dataset.Modality = "SR"
    items = {
        "PNAME": content_item("PNAME", PersonName="DOE^JOHN"),
        "UIDREF": content_item("UIDREF", UID="1.2.3.4.5"),
        "DATE": content_item("DATE", Date="20200102"),
        "DATETIME": content_item("DATETIME", DateTime="20200102101010"),
        "TEXT": content_item("TEXT", TextValue="Finding noted"),
        "TIME": content_item("TIME", Time="101010"),
    }
    dataset.ContentSequence = Sequence(items.values())

    Anonymizer(seed="structured report").anonymize(dataset)

    return {item.ValueType: item for item in dataset.ContentSequence}


@pytest.mark.parametrize(
    ("value_type", "keyword", "original"),
    [
        ("PNAME", "PersonName", "DOE^JOHN"),
        ("UIDREF", "UID", "1.2.3.4.5"),
        ("DATE", "Date", "20200102"),
        ("DATETIME", "DateTime", "20200102101010"),
    ],
)
def test_content_item_value_is_changed(anonymized_items, value_type, keyword, original):
    assert str(getattr(anonymized_items[value_type], keyword)) != original


@pytest.mark.parametrize(
    ("value_type", "keyword", "original"),
    [("TEXT", "TextValue", "Finding noted"), ("TIME", "Time", "101010")],
)
def test_content_item_value_is_kept(anonymized_items, value_type, keyword, original):
    assert str(getattr(anonymized_items[value_type], keyword)) == original
