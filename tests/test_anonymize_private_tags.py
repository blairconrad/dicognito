from pydicom import Dataset
from pydicom.sequence import Sequence

from dicognito.anonymizer import Anonymizer
from dicognito.rules import PRIVATE, Keep, Rule


def add_private_block(dataset: Dataset) -> None:
    block = dataset.private_block(0x0031, "ACME PRIVATE", create=True)
    block.add_new(0x01, "LO", "Some value")
    block.add_new(0x02, "PN", "SMITH^JOHN")


def dataset_with_private_item() -> tuple[Dataset, Dataset]:
    root = Dataset()
    root.ensure_file_meta()
    item = Dataset()
    add_private_block(item)
    root.add_new(0x00081115, "SQ", Sequence([item]))
    return root, item


def private_tags(dataset: Dataset) -> list[int]:
    return [int(element.tag) for element in dataset if element.tag.is_private]


def test_private_attributes_and_creator_are_removed_by_default():
    with Dataset() as dataset:
        dataset.ensure_file_meta()
        add_private_block(dataset)

        Anonymizer().anonymize(dataset)

        assert private_tags(dataset) == []


def test_private_attributes_and_creator_are_removed_by_default_inside_sequence_items():
    root, item = dataset_with_private_item()

    Anonymizer().anonymize(root)

    assert private_tags(item) == []


def test_private_elements_without_a_creator_are_removed_by_default():
    with Dataset() as dataset:
        dataset.ensure_file_meta()
        dataset.add_new(0x00310040, "LO", "Some value")

        Anonymizer().anonymize(dataset)

        assert private_tags(dataset) == []


def test_private_sequence_is_removed_by_default():
    with Dataset() as dataset:
        dataset.ensure_file_meta()
        block = dataset.private_block(0x0031, "ACME PRIVATE", create=True)
        item = Dataset()
        item.PatientName = "SMITH^JOHN"
        block.add_new(0x01, "SQ", Sequence([item]))

        Anonymizer().anonymize(dataset)

        assert private_tags(dataset) == []


def test_standard_elements_are_still_anonymized_when_private_attributes_are_removed():
    with Dataset() as dataset:
        dataset.ensure_file_meta()
        dataset.PatientName = "SMITH^JOHN"
        dataset.private_block(0x0031, "ACME PRIVATE", create=True).add_new(0x01, "LO", "Some value")

        Anonymizer().anonymize(dataset)

        assert dataset.PatientName != "SMITH^JOHN"


def test_keep_private_keeps_every_private_attribute_and_creator_unchanged():
    with Dataset() as dataset:
        dataset.ensure_file_meta()
        block = dataset.private_block(0x0031, "ACME PRIVATE", create=True)
        block.add_new(0x01, "LO", "Some value")
        block.add_new(0x02, "PN", "SMITH^JOHN")
        block.add_new(0x03, "DA", "20200101")
        block.add_new(0x04, "UI", "1.2.3.4")
        dataset.add_new(0x00330040, "LO", "No creator")
        expected = {tag: dataset[tag].value for tag in private_tags(dataset)}

        Anonymizer(rules=[Rule(Keep(), PRIVATE)]).anonymize(dataset)

        assert {tag: dataset[tag].value for tag in private_tags(dataset)} == expected


def test_keep_private_keeps_private_attributes_inside_sequence_items():
    root, item = dataset_with_private_item()
    expected = {tag: item[tag].value for tag in private_tags(item)}

    Anonymizer(rules=[Rule(Keep(), PRIVATE)]).anonymize(root)

    assert {tag: item[tag].value for tag in private_tags(item)} == expected


def test_keep_private_still_anonymizes_standard_elements_in_a_kept_private_sequence():
    with Dataset() as dataset:
        dataset.ensure_file_meta()
        block = dataset.private_block(0x0031, "ACME PRIVATE", create=True)
        item = Dataset()
        item.PatientName = "SMITH^JOHN"
        item.add_new(0x00310040, "LO", "Kept")
        block.add_new(0x01, "SQ", Sequence([item]))

        Anonymizer(rules=[Rule(Keep(), PRIVATE)]).anonymize(dataset)

        assert item.PatientName != "SMITH^JOHN"
        assert item[0x0031, 0x0040].value == "Kept"


def test_describe_actions_says_private_attributes_are_removed_by_default():
    actions = Anonymizer().describe_actions().splitlines()
    assert "* Keep all private attributes unchanged" not in actions
    assert "* Remove all private attributes" in actions


def test_describe_actions_says_private_attributes_are_kept_with_keep_private():
    actions = Anonymizer(rules=[Rule(Keep(), PRIVATE)]).describe_actions().splitlines()
    assert "* Keep all private attributes unchanged" in actions
    assert "* Remove all private attributes" not in actions
