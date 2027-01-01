"""Rules that a user gives to Anonymizer, written with only the public API."""

import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset, FileMetaDataset

from dicognito.anonymizer import Anonymizer
from dicognito.rules import VR, AnonymizeItems, Context, Empty, Keep, Remove, Replace, Rule

from .data_for_tests import load_test_instance


def make_dataset(**elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    return dataset


def test_user_rule_wins_over_the_default() -> None:
    dataset = make_dataset(PatientName="SMITH^JOHN", ReferringPhysicianName="WELBY^MARCUS", Occupation="VIGILANTE")

    Anonymizer(rules=[Rule(Keep(), "PatientName"), Rule(Empty(), "Occupation")]).anonymize(dataset)

    assert dataset.PatientName == "SMITH^JOHN"
    assert dataset.ReferringPhysicianName != "WELBY^MARCUS"
    assert dataset["Occupation"].is_empty


def test_first_user_rule_that_matches_wins() -> None:
    keep, empty = Rule(Keep(), "PatientName"), Rule(Empty(), VR("PN"))

    for rules, expected in [([keep, empty], "SMITH^JOHN"), ([empty, keep], "")]:
        dataset = make_dataset(PatientName="SMITH^JOHN")

        Anonymizer(rules=rules).anonymize(dataset)

        assert dataset.PatientName == expected


def test_attribute_that_the_default_keeps_can_be_removed_at_every_level() -> None:
    item = Dataset()
    item.PatientAge = "040Y"
    dataset = make_dataset(PatientAge="040Y", PatientSize="1.8", ReferencedStudySequence=[item])

    Anonymizer(rules=[Rule(Remove(), "PatientAge")]).anonymize(dataset)

    assert "PatientAge" not in dataset
    assert "PatientAge" not in dataset.ReferencedStudySequence[0]
    assert dataset.PatientSize == 1.8  # noqa: PLR2004


def test_keeping_institutionname_does_not_keep_institutionaddress() -> None:
    with load_test_instance() as dataset:
        Anonymizer(rules=[Rule(Keep(), "InstitutionName")]).anonymize(dataset)

        assert dataset.InstitutionName == "INSTITUTIONNAME"
        assert dataset.InstitutionAddress != "INSTITUTIONADDRESS"


def test_rules_for_items_apply_only_in_their_sequence() -> None:
    item = Dataset()
    item.CodeMeaning = "SMITH^JOHN"
    other_item = Dataset()
    other_item.CodeMeaning = "Head"
    dataset = make_dataset(PersonIdentificationCodeSequence=[item], ConceptNameCodeSequence=[other_item])
    rule = Rule(AnonymizeItems(Rule(Empty(), "CodeMeaning")), "PersonIdentificationCodeSequence")

    Anonymizer(rules=[rule]).anonymize(dataset)

    assert item["CodeMeaning"].is_empty
    assert other_item.CodeMeaning == "Head"


def test_custom_replacer_is_called_once_for_each_value_that_is_not_empty() -> None:
    calls = []

    def number(value: str, _context: Context) -> str:
        calls.append(value)
        return str(len(calls))

    dataset = make_dataset(PatientID="A", OtherPatientIDs=["B", "", "C"], AccessionNumber="", StudyID=None)
    rule = Rule(Replace(number, "a number"), "PatientID", "OtherPatientIDs", "AccessionNumber", "StudyID")

    Anonymizer(rules=[rule]).anonymize(dataset)

    assert calls == ["A", "B", "C"]
    assert dataset.PatientID == "1"
    assert dataset.OtherPatientIDs == ["2", "", "3"]
    assert dataset["AccessionNumber"].is_empty
    assert dataset["StudyID"].is_empty


class Shorten:
    def apply(self, dataset: Dataset, data_element: DataElement, context: Context) -> None:  # noqa: ARG002
        data_element.value = data_element.value[:3]

    def describe(self, what: str) -> str:
        return f"Shorten {what}"


class InModality:
    """Matches only in an object with a given Modality, so matches needs a whole dataset."""

    def __init__(self, modality: str, keyword: str) -> None:  # noqa: D107
        self.modality = modality
        self.keyword = keyword

    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:
        return data_element.keyword == self.keyword and bool(dataset.Modality == self.modality)

    def __str__(self) -> str:  # noqa: D105
        return f"{self.keyword} in {self.modality} objects"


def test_custom_action_and_selector_work() -> None:
    anonymizer = Anonymizer(rules=[Rule(Shorten(), InModality("CT", "StudyDescription"))])
    ct = make_dataset(Modality="CT", StudyDescription="Head and neck")
    mr = make_dataset(Modality="MR", StudyDescription="Head and neck")

    anonymizer.anonymize(ct)
    anonymizer.anonymize(mr)

    assert ct.StudyDescription == "Hea"
    assert mr.StudyDescription == "Head and neck"


def test_custom_action_and_selector_are_described() -> None:
    default = set(Anonymizer().describe_actions().splitlines())

    actions = Anonymizer(rules=[Rule(Shorten(), InModality("CT", "PatientID"))]).describe_actions().splitlines()

    # The selector may match only some of them, so the default's rule for PatientID still applies.
    assert set(actions) == default | {"* Shorten PatientID in CT objects"}


@pytest.mark.parametrize("keyword", ["PatientName", "PatientID"])
def test_kept_attribute_is_described_as_kept_and_not_as_replaced(keyword: str) -> None:
    actions = Anonymizer(rules=[Rule(Keep(), keyword)]).describe_actions().splitlines()

    assert [action for action in actions if f" {keyword} " in action] == [f"* Keep {keyword} unchanged"]
