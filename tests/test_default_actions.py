import re

from pydicom.dataset import Dataset, FileMetaDataset

from dicognito.anonymizer import Anonymizer

GENERATED_ID_PATTERN = re.compile(r"[A-Z0-9]{12}")


def test_identifiers_are_replaced_with_generated_identifiers():
    dataset = anonymized(PatientID="ID0", OtherPatientIDs=["ID1", "ID2", "ID3"])

    new_ids = [dataset.PatientID, *dataset.OtherPatientIDs]

    assert len(set(new_ids)) == 4  # noqa: PLR2004
    assert all(GENERATED_ID_PATTERN.fullmatch(new_id) for new_id in new_ids)


def test_name_of_person_other_than_patient_is_replaced():
    dataset = anonymized(ReferringPhysicianName="REFERRING^FIRST^MIDDLE")

    assert dataset.ReferringPhysicianName
    assert dataset.ReferringPhysicianName != "REFERRING^FIRST^MIDDLE"


def test_unwanted_element_with_value_is_removed():
    dataset = anonymized(Occupation="VIGILANTE")

    assert "Occupation" not in dataset


def test_location_and_requesting_service_are_emptied():
    dataset = anonymized(CurrentPatientLocation="WARD 1", RequestingService="CARDIOLOGY")

    assert dataset.CurrentPatientLocation == ""
    assert dataset.RequestingService == ""


def anonymized(**elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    Anonymizer(seed="default actions").anonymize(dataset)
    return dataset
