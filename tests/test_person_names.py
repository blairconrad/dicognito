import pydicom

from dicognito._pnanonymizer import PNAnonymizer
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
        assert new_patient_name.family_name in PNAnonymizer._last_names
        assert new_patient_name.given_name in PNAnonymizer._female_first_names
        assert new_patient_name.middle_name in PNAnonymizer._all_first_names


def test_male_patient_name_gets_anonymized():
    with load_test_instance() as dataset:
        dataset.PatientSex = "M"
        dataset.PatientName = pydicom.valuerep.PersonName("LAST^FIRST^MIDDLE")

        original_patient_name = dataset.PatientName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_patient_name = dataset.PatientName

        assert new_patient_name != original_patient_name
        assert new_patient_name.family_name in PNAnonymizer._last_names
        assert new_patient_name.given_name in PNAnonymizer._male_first_names
        assert new_patient_name.middle_name in PNAnonymizer._all_first_names


def test_other_sex_patient_name_gets_anonymized():
    with load_test_instance() as dataset:
        dataset.PatientSex = "O"
        dataset.PatientName = pydicom.valuerep.PersonName("LAST^FIRST^MIDDLE")

        original_patient_name = dataset.PatientName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_patient_name = dataset.PatientName

        assert new_patient_name != original_patient_name
        assert new_patient_name.family_name in PNAnonymizer._last_names
        assert new_patient_name.given_name in PNAnonymizer._all_first_names
        assert new_patient_name.middle_name in PNAnonymizer._all_first_names
