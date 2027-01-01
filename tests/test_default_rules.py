import pytest
from pydicom.datadict import dictionary_VR, keyword_dict
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset, FileMetaDataset

from dicognito._default_rules import ReplaceActions, default_rules
from dicognito._rule_list import RuleList
from dicognito._rules import Context, Rule
from dicognito._selectors import TagPattern
from dicognito.anonymizer import Anonymizer
from dicognito.randomizer import Randomizer

RULES = RuleList(default_rules(ReplaceActions("default rules", "", "")))
NAMED_ATTRIBUTES = [
    pytest.param(rule, selector.value, id=str(selector))
    for rule in RULES.rules
    for selector in rule.selectors
    if isinstance(selector, TagPattern) and selector.is_one_tag
]


@pytest.mark.parametrize(("rule", "tag"), NAMED_ATTRIBUTES)
def test_no_earlier_rule_hides_a_named_attribute(rule: Rule, tag: int) -> None:
    assert RULES.find(Dataset(), DataElement(tag, dictionary_VR(tag), None)) is rule


@pytest.mark.parametrize(("rule", "tag"), NAMED_ATTRIBUTES)
def test_action_can_be_applied_to_a_named_attribute(rule: Rule, tag: int) -> None:
    dataset = Dataset()
    dataset.add_new(tag, dictionary_VR(tag), None)

    # Raises an error if the action is for sequences and the attribute isn't one, or the other way round.
    rule.action.apply(dataset, dataset[tag], Context(Randomizer("default rules"), dataset))


def test_no_attribute_is_named_twice() -> None:
    selectors = [selector for rule in RULES.rules for selector in rule.selectors]

    assert len(set(selectors)) == len(selectors)


def anonymize_one_element(keyword: str, value: object) -> object:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    setattr(dataset, keyword, value)
    Anonymizer(seed="default rules").anonymize(dataset)
    return dataset[keyword].value


@pytest.mark.parametrize(
    "keyword",
    [
        "CountryOfResidence",
        "InstitutionName",
        "InstitutionalDepartmentName",
        "IssuerOfPatientID",
        "PatientAddress",
        "PatientID",
        "RegionOfResidence",
    ],
)
def test_each_value_of_a_multi_valued_element_is_replaced_as_it_would_be_alone(keyword: str) -> None:
    alone = [anonymize_one_element(keyword, value) for value in ("FIRST", "SECOND")]

    assert anonymize_one_element(keyword, ["FIRST", "SECOND"]) == alone
    assert not {"FIRST", "SECOND"} & set(alone)


def test_kept_uid_attributes_are_described_by_name() -> None:
    (line,) = [line for line in Anonymizer().describe_actions().splitlines() if line.startswith("* Keep ")]

    heading, _, names = line.partition(": ")
    kept = set(names.split(", "))
    assert heading == "* Keep SOP class, transfer syntax, and implementation class UIDs unchanged"
    assert {"SOPClassUID", "TransferSyntaxUID", "ImplementationClassUID", "SOPClassesInStudy"} <= kept
    assert "SOPInstanceUID" not in kept
    assert "* Replace all UI elements with anonymized values, except values assigned by DICOM" in (
        Anonymizer().describe_actions().splitlines()
    )


def test_named_attribute_is_replaced_by_name_whatever_its_vr() -> None:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    dataset.add(DataElement(keyword_dict["PatientID"], "PN", "ID1"))

    Anonymizer(seed="default rules").anonymize(dataset)

    assert dataset.PatientID == anonymize_one_element("PatientID", "ID1")
