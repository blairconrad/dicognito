import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence

from dicognito.anonymizer import Anonymizer


def make_dataset(**elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    return dataset


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="a person's pseudonym depends on PatientSex")
def test_same_referring_physician_gets_one_pseudonym_regardless_of_patient_sex():
    anonymizer = Anonymizer(seed="pseudonym consistency")
    pseudonyms = set()
    for patient_sex in ["F", "M", None]:
        dataset = make_dataset(ReferringPhysicianName="WELBY^MARCUS")
        if patient_sex is not None:
            dataset.PatientSex = patient_sex

        anonymizer.anonymize(dataset)

        pseudonyms.add(str(dataset.ReferringPhysicianName))

    assert len(pseudonyms) == 1


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="a name in a sequence item does not see the top-level PatientSex",
)
def test_same_performing_physician_gets_one_pseudonym_at_top_level_and_in_sequence_item():
    dataset = make_dataset(PatientSex="F", PerformingPhysicianName="HOUSE^GREGORY")
    item = Dataset()
    item.PerformingPhysicianName = "HOUSE^GREGORY"
    dataset.PerformedSeriesSequence = Sequence([item])

    Anonymizer(seed="pseudonym consistency").anonymize(dataset)

    assert dataset.PerformingPhysicianName == dataset.PerformedSeriesSequence[0].PerformingPhysicianName


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="every IssuerOfPatientID becomes DICOGNITO")
def test_same_patient_id_from_different_issuers_gives_different_patients():
    anonymizer = Anonymizer(seed="pseudonym consistency")
    issuers = ["HOSP_A", "HOSP_B"]
    patients = set()
    for issuer in issuers:
        dataset = make_dataset(PatientID="123", IssuerOfPatientID=issuer)

        anonymizer.anonymize(dataset)

        patients.add((dataset.PatientID, dataset.IssuerOfPatientID))

    assert len(patients) == len(issuers)


def test_same_patient_id_and_issuer_gives_same_patient():
    anonymizer = Anonymizer(seed="pseudonym consistency")
    patients = set()
    for _ in range(2):
        dataset = make_dataset(PatientID="123", IssuerOfPatientID="HOSP_A")

        anonymizer.anonymize(dataset)

        patients.add((dataset.PatientID, dataset.IssuerOfPatientID))

    assert len(patients) == 1
    new_patient_id, new_issuer = patients.pop()
    assert new_patient_id != "123"
    assert new_issuer != "HOSP_A"


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="a patient's given name depends on PatientSex (ADR-0003)",
)
def test_same_patient_name_gets_one_pseudonym_regardless_of_patient_sex():
    anonymizer = Anonymizer(seed="pseudonym consistency")
    pseudonyms = set()
    for patient_sex in ["F", "M", None]:
        dataset = make_dataset(PatientName="DOE^JANE")
        if patient_sex is not None:
            dataset.PatientSex = patient_sex

        anonymizer.anonymize(dataset)

        pseudonyms.add(str(dataset.PatientName))

    assert len(pseudonyms) == 1


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="only a trailing caret is normalized, not case or spaces")
def test_name_variants_get_one_pseudonym():
    anonymizer = Anonymizer(seed="pseudonym consistency")
    pseudonyms = set()
    for variant in ["DOE^JOHN", "doe^john", "DOE^JOHN "]:
        dataset = make_dataset(PatientName=variant)

        anonymizer.anonymize(dataset)

        pseudonyms.add(str(dataset.PatientName))

    assert len(pseudonyms) == 1
