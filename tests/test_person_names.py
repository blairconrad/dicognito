import pydicom

from dicognito import _person_names
from dicognito.anonymizer import Anonymizer

from .data_for_tests import load_test_instance


def test_female_patient_name_gets_anonymized():
    with load_test_instance() as dataset:
        dataset.PatientSex = "F"
        dataset.PatientName = pydicom.valuerep.PersonName("LAST^FIRST^MIDDLE")

        original_patient_name = dataset.PatientName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_patient_name = dataset.PatientName

        assert new_patient_name != original_patient_name
        assert new_patient_name.family_name in _person_names._LAST_NAMES
        assert new_patient_name.given_name in _person_names._FEMALE_FIRST_NAMES
        assert new_patient_name.middle_name in _person_names._ALL_FIRST_NAMES


def test_male_patient_name_gets_anonymized():
    with load_test_instance() as dataset:
        dataset.PatientSex = "M"
        dataset.PatientName = pydicom.valuerep.PersonName("LAST^FIRST^MIDDLE")

        original_patient_name = dataset.PatientName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_patient_name = dataset.PatientName

        assert new_patient_name != original_patient_name
        assert new_patient_name.family_name in _person_names._LAST_NAMES
        assert new_patient_name.given_name in _person_names._MALE_FIRST_NAMES
        assert new_patient_name.middle_name in _person_names._ALL_FIRST_NAMES


def test_other_sex_patient_name_gets_anonymized():
    with load_test_instance() as dataset:
        dataset.PatientSex = "O"
        dataset.PatientName = pydicom.valuerep.PersonName("LAST^FIRST^MIDDLE")

        original_patient_name = dataset.PatientName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_patient_name = dataset.PatientName

        assert new_patient_name != original_patient_name
        assert new_patient_name.family_name in _person_names._LAST_NAMES
        assert new_patient_name.given_name in _person_names._ALL_FIRST_NAMES
        assert new_patient_name.middle_name in _person_names._ALL_FIRST_NAMES
