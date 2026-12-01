import pytest
from pydicom.dataset import Dataset, FileMetaDataset

from dicognito.anonymizer import Anonymizer

COMMAS_IN_FULL_ADDRESS = 2


def make_dataset(**elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    return dataset


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="InstitutionName adds an InstitutionAddress")
def test_institution_name_alone_does_not_add_institution_address():
    dataset = make_dataset(InstitutionName="GENERAL HOSPITAL")

    Anonymizer(seed="address values").anonymize(dataset)

    assert dataset.InstitutionName != "GENERAL HOSPITAL"
    assert "InstitutionAddress" not in dataset


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="PatientAddress gets only a street address")
def test_patient_address_gets_full_address_like_referring_physician_address():
    dataset = make_dataset(PatientAddress="1 MAIN STREET, TORONTO, CANADA", ReferringPhysicianAddress="2 ELM STREET")

    Anonymizer(seed="address values").anonymize(dataset)

    assert dataset.PatientAddress.count(",") == dataset.ReferringPhysicianAddress.count(",") == COMMAS_IN_FULL_ADDRESS
