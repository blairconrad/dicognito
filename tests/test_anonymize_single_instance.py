from __future__ import annotations

import pydicom
import pytest

from dicognito.anonymizer import Anonymizer
from dicognito.value_keeper import ValueKeeper

from .data_for_tests import load_dcm, load_minimal_instance, load_test_instance


def test_minimal_instance_anonymizes_safely():
    with load_minimal_instance() as dataset:
        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)


@pytest.mark.parametrize(
    "element_path",
    [
        "file_meta.MediaStorageSOPClassUID",
        "file_meta.TransferSyntaxUID",
        "file_meta.ImplementationClassUID",
        "SOPClassUID",
        "SourceImageSequence[0].ReferencedSOPClassUID",
    ],
)
def test_nonidentifying_uis_are_left_alone(element_path):
    with load_test_instance() as dataset:
        expected = eval("dataset." + element_path)

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = eval("dataset." + element_path)

        assert actual == expected


@pytest.mark.parametrize(
    "element_path",
    [
        "file_meta.MediaStorageSOPInstanceUID",
        "SOPInstanceUID",
        "SourceImageSequence[0].ReferencedSOPInstanceUID",
        "StudyInstanceUID",
        "SeriesInstanceUID",
        "FrameOfReferenceUID",
    ],
)
def test_identifying_uis_are_updated(element_path):
    with load_test_instance() as dataset:
        expected = eval("dataset." + element_path)

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = eval("dataset." + element_path)

        assert actual != expected


def test_identifying_uis_are_the_same_with_the_same_seed():
    with load_test_instance() as dataset1, load_test_instance() as dataset2:
        Anonymizer(seed="some seed").anonymize(dataset1)
        Anonymizer(seed="some seed").anonymize(dataset2)

        assert dataset1.SOPInstanceUID == dataset2.SOPInstanceUID
        assert dataset1.StudyInstanceUID == dataset2.StudyInstanceUID


@pytest.mark.parametrize(
    "element_path",
    [
        "AccessionNumber",
        "AdmissionID",
        "FillerOrderNumberImagingServiceRequest",
        "FillerOrderNumberImagingServiceRequestRetired",
        "FillerOrderNumberProcedure",
        "IssuerOfPatientID",
        "OtherPatientIDs",
        "OtherPatientIDsSequence[0].PatientID",
        "OtherPatientIDsSequence[0].IssuerOfPatientID",
        "OtherPatientIDsSequence[1].PatientID",
        "OtherPatientIDsSequence[1].IssuerOfPatientID",
        "PatientID",
        "PerformedProcedureStepID",
        "PlacerOrderNumberImagingServiceRequest",
        "PlacerOrderNumberImagingServiceRequestRetired",
        "PlacerOrderNumberProcedure",
        "RequestAttributesSequence[0].RequestedProcedureID",
        "RequestAttributesSequence[0].ScheduledProcedureStepID",
        "ScheduledProcedureStepID",
        "ServiceEpisodeID",
        "StudyID",
    ],
)
def test_ids_are_anonymized(element_path):
    with load_test_instance() as dataset:
        original = eval("dataset." + element_path)
        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = eval("dataset." + element_path)

        assert actual != original


def test_single_other_patient_ids_anonymized_to_single_id():
    with load_test_instance() as dataset:
        dataset.OtherPatientIDs = ["ID1"]

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual: str = dataset.OtherPatientIDs

        assert actual != "ID1"
        assert isinstance(actual, str)


@pytest.mark.parametrize("number_of_ids", [2, 3])
def test_other_patient_ids_anonymized_to_same_number_of_ids(number_of_ids):
    with load_test_instance() as dataset:
        original = ["ID" + str(i) for i in range(1, number_of_ids + 1)]
        dataset.OtherPatientIDs = original

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.OtherPatientIDs

        assert len(actual) == number_of_ids
        for actual_id, original_id in zip(actual, original, strict=False):
            assert isinstance(actual_id, str)
            assert actual_id != original_id


def test_issuer_of_patient_id_changed_if_not_empty():
    with load_test_instance() as dataset:
        dataset.IssuerOfPatientID = "NOTEMPTY"

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.IssuerOfPatientID

        assert actual == "DICOGNITO"


def test_issuer_of_patient_id_not_added_if_empty():
    with load_test_instance() as dataset:
        dataset.IssuerOfPatientID = ""

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.IssuerOfPatientID

        assert actual == ""


def test_single_other_patient_names_anonymized_to_single_name():
    with load_test_instance() as dataset:
        original = ["NAME1"]
        dataset.OtherPatientNames = original

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.OtherPatientNames

        assert actual != original
        assert type(actual) is pydicom.valuerep.PersonName


@pytest.mark.parametrize("number_of_names", [2, 3])
def test_other_patient_names_anonymized_to_same_number_of_names(number_of_names):
    with load_test_instance() as dataset:
        original = ["NAME" + str(i) for i in range(1, number_of_names + 1)]
        dataset.OtherPatientNames = original

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.OtherPatientNames

        assert actual != original
        assert len(set(actual)) == number_of_names


@pytest.mark.parametrize(
    "element_path",
    [
        "NameOfPhysiciansReadingStudy",
        "OperatorsName",
        "PatientBirthName",
        "PatientMotherBirthName",
        "PerformingPhysicianName",
        "ReferringPhysicianName",
        "RequestingPhysician",
        "ResponsiblePerson",
    ],
)
def test_non_patient_names_get_anonymized(element_path):
    with load_test_instance() as dataset:
        original_name = eval("dataset." + element_path)
        assert original_name

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_name = eval("dataset." + element_path)
        assert new_name != original_name


def test_patient_address_gets_anonymized():
    with load_test_instance() as dataset:
        original_address = dataset.PatientAddress
        original_region = dataset.RegionOfResidence
        original_country = dataset.CountryOfResidence

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_address = dataset.PatientAddress
        new_region = dataset.RegionOfResidence
        new_country = dataset.CountryOfResidence

        assert new_address != original_address
        assert new_region != original_region
        assert new_country != original_country


def test_referring_physician_address_gets_anonymized():
    with load_test_instance() as dataset:
        original_address = dataset.ReferringPhysicianAddress

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_address = dataset.ReferringPhysicianAddress
        assert new_address != original_address
        # one free-text address with street, region and country, like InstitutionAddress
        assert len(new_address.split(", ")) == len(dataset.InstitutionAddress.split(", "))


def test_referring_physician_telephone_numbers_are_removed():
    with load_test_instance() as dataset:
        assert "ReferringPhysicianTelephoneNumbers" in dataset

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        assert "ReferringPhysicianTelephoneNumbers" not in dataset


@pytest.mark.parametrize(
    "element_name",
    [
        "Occupation",
        "PatientInsurancePlanCodeSequence",
        "MilitaryRank",
        "BranchOfService",
        "PatientTelephoneNumbers",
        "PatientTelecomInformation",
        "PatientReligiousPreference",
        "MedicalRecordLocator",
        "ReferencedPatientPhotoSequence",
        "ResponsibleOrganization",
    ],
)
def test_extra_patient_elements_are_removed(element_name):
    with load_test_instance() as dataset:
        assert element_name in dataset

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        assert element_name not in dataset


def test_equipment_gets_anonymized():
    with load_test_instance() as dataset:
        original_institution_name = dataset.InstitutionName
        original_institution_address = dataset.InstitutionAddress
        original_institutional_department_name = dataset.InstitutionalDepartmentName
        original_station_name = dataset.StationName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_institution_name = dataset.InstitutionName
        new_institution_address = dataset.InstitutionAddress
        new_institutional_department_name = dataset.InstitutionalDepartmentName
        new_station_name = dataset.StationName

        assert new_institution_name != original_institution_name
        assert new_institution_address != original_institution_address
        assert new_institutional_department_name != original_institutional_department_name
        assert new_station_name != original_station_name


def test_institution_address_gets_anonymized_without_institution_name():
    with load_test_instance() as dataset:
        del dataset.InstitutionName
        original_institution_address = dataset.InstitutionAddress

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        assert "InstitutionName" not in dataset
        assert dataset.InstitutionAddress != original_institution_address


def test_station_gets_anonymized_when_no_modality():
    with load_test_instance() as dataset:
        original_station_name = dataset.StationName
        del dataset.Modality

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_station_name = dataset.StationName

        assert new_station_name != original_station_name


def test_requesting_service_gets_anonymized():
    with load_test_instance() as dataset:
        original = dataset.RequestingService

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.RequestingService

        assert actual != original


def test_current_patient_location_gets_anonymized():
    with load_test_instance() as dataset:
        original = dataset.CurrentPatientLocation

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.CurrentPatientLocation

        assert actual != original


def test_no_sex_still_changes_patient_name():
    with load_test_instance() as dataset:
        del dataset.PatientSex

        original_patient_name = dataset.PatientName

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        new_patient_name = dataset.PatientName

    assert new_patient_name != original_patient_name


def test_pixel_data_with_embedded_sequence_delimiter():
    with load_dcm(
        "orig_data",
        "test_pixel_data_with_embedded_sequence_delimiter",
        "JPEG2000-embedded-sequence-delimiter.dcm",
    ) as dataset:
        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)


def test_keeping_date_keeps_date():
    with load_test_instance() as dataset:
        anonymizer = Anonymizer()
        anonymizer.add_element_handler(ValueKeeper("StudyDate"))
        anonymizer.anonymize(dataset)

        assert dataset.StudyDate == "20040826"
        assert dataset.StudyTime == "185059"
