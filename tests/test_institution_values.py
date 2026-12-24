import re

from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.valuerep import MAX_VALUE_LEN

from dicognito._equipmentanonymizer import EquipmentAnonymizer
from dicognito.anonymizer import Anonymizer

INSTITUTION_NAME_PATTERN = re.compile(r"^[A-Z]+ [A-Z]+ [A-Z ]+$")


def anonymized(seed: str = "institution values", **elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    Anonymizer(seed=seed).anonymize(dataset)
    return dataset


def test_institution_name_does_not_depend_on_institution_address():
    first = anonymized(InstitutionName="GENERAL HOSPITAL", InstitutionAddress="1 MAIN STREET")
    second = anonymized(InstitutionName="GENERAL HOSPITAL", InstitutionAddress="2 ELM STREET")

    assert first.InstitutionName == second.InstitutionName
    assert first.InstitutionAddress != second.InstitutionAddress


def test_institution_address_does_not_depend_on_institution_name():
    first = anonymized(InstitutionName="GENERAL HOSPITAL", InstitutionAddress="1 MAIN STREET")
    second = anonymized(InstitutionName="MERCY CLINIC", InstitutionAddress="1 MAIN STREET")

    assert first.InstitutionAddress == second.InstitutionAddress
    assert first.InstitutionName != second.InstitutionName


def test_institution_name_is_adjective_feature_and_type_without_a_place():
    dataset = anonymized(InstitutionName="GENERAL HOSPITAL")

    assert INSTITUTION_NAME_PATTERN.match(dataset.InstitutionName)
    assert dataset.InstitutionName != "GENERAL HOSPITAL"


def test_institution_address_alone_is_replaced_with_full_address():
    dataset = anonymized(InstitutionAddress="1 MAIN STREET, TORONTO, CANADA")

    assert dataset.InstitutionAddress != "1 MAIN STREET, TORONTO, CANADA"
    assert dataset.InstitutionAddress.count(",") == 2  # noqa: PLR2004
    assert "InstitutionName" not in dataset


def test_empty_institution_values_stay_empty():
    dataset = anonymized(InstitutionName="", InstitutionAddress="", InstitutionalDepartmentName="")

    assert dataset.InstitutionName == ""
    assert dataset.InstitutionAddress == ""
    assert dataset.InstitutionalDepartmentName == ""


def test_institution_name_max_length():
    max_length = (
        max(map(len, EquipmentAnonymizer._adjectives))
        + max(map(len, EquipmentAnonymizer._features))
        + max(map(len, EquipmentAnonymizer._types))
        + 2
    )

    assert max_length <= MAX_VALUE_LEN["LO"]
