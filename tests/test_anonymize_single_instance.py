from __future__ import annotations

import logging
import uuid

import pydicom
import pytest

from dicognito._pnanonymizer import PNAnonymizer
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


@pytest.mark.parametrize(
    ("one_element_path", "another_element_path"),
    [("file_meta.MediaStorageSOPInstanceUID", "SOPInstanceUID")],
)
def test_repeated_identifying_uis_get_same_values(one_element_path, another_element_path):
    with load_test_instance() as dataset:
        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        one_uid = eval("dataset." + one_element_path)
        another_uid = eval("dataset." + another_element_path)

        assert one_uid == another_uid


@pytest.mark.parametrize(
    "element_path",
    [
        "file_meta.MediaStorageSOPInstanceUID",
        "SOPInstanceUID",
        "StudyInstanceUID",
        "SeriesInstanceUID",
        "FrameOfReferenceUID",
    ],
)
def test_identifying_uis_are_conformant_uuid_derived_uids(element_path):
    with load_test_instance() as dataset:
        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = eval("dataset." + element_path)

        assert_is_uuid5_derived_uid(actual)


def test_multivalued_identifying_ui_gets_conformant_values():
    with load_test_instance() as dataset:
        original = ["1.2.3.1.1", "1.2.3.1.2"]
        dataset.SourceImageSequence[0].ReferencedSOPInstanceUID = original

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        actual = dataset.SourceImageSequence[0].ReferencedSOPInstanceUID

        assert len(set(actual)) == len(original)
        for value in actual:
            assert_is_uuid5_derived_uid(value)


def test_identifying_uis_are_the_same_with_the_same_seed():
    with load_test_instance() as dataset1, load_test_instance() as dataset2:
        Anonymizer(seed="some seed").anonymize(dataset1)
        Anonymizer(seed="some seed").anonymize(dataset2)

        assert dataset1.SOPInstanceUID == dataset2.SOPInstanceUID
        assert dataset1.StudyInstanceUID == dataset2.StudyInstanceUID


def test_identifying_uis_differ_with_a_different_seed():
    with load_test_instance() as dataset1, load_test_instance() as dataset2:
        Anonymizer(seed="some seed").anonymize(dataset1)
        Anonymizer(seed="another seed").anonymize(dataset2)

        assert dataset1.SOPInstanceUID != dataset2.SOPInstanceUID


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


def test_sex_other_patient_name_gets_anonymized():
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


@pytest.mark.parametrize(
    ("initial", "expected"),
    [
        (None, "DICOGNITO"),
        ("DICOGNITO", "DICOGNITO"),
        ("SOMETHINGELSE", ["SOMETHINGELSE", "DICOGNITO"]),
        (r"SOMETHING\SOMETHINGELSE", ["SOMETHING", "SOMETHINGELSE", "DICOGNITO"]),
        (r"DICOGNITO\SOMETHINGELSE", ["DICOGNITO", "SOMETHINGELSE"]),
    ],
)
def test_deidentification_method_set_properly(initial, expected):
    with load_test_instance() as dataset:
        ensure_element_is(dataset, "DeidentificationMethod", initial)

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        assert_element_is(dataset, "DeidentificationMethod", expected)


@pytest.mark.parametrize(
    ("initial", "expect_warning"),
    [
        (None, False),
        ("SOMETHINGELSE", False),
        ("DICOGNITO", True),
        (r"SOMETHINGELSE\DICOGNITO", True),
    ],
)
def test_reanonymizing_warns_only_when_dicognito_marked_the_dataset(caplog, initial, expect_warning):
    caplog.set_level(logging.WARNING)
    with load_test_instance() as dataset:
        ensure_element_is(dataset, "DeidentificationMethod", initial)

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

    warnings = [log.getMessage() for log in caplog.records if log.levelname == "WARNING"]
    if expect_warning:
        assert len(warnings) == 1
        assert "already anonymized by dicognito" in warnings[0]
    else:
        assert not warnings


@pytest.mark.parametrize(
    ("initial_patient_identity_removed", "burned_in_annotation", "expected_patient_identity_removed"),
    [
        (None, None, None),
        (None, "YES", None),
        (None, "NO", "YES"),
        ("NO", None, "NO"),
        ("NO", "YES", "NO"),
        ("NO", "NO", "YES"),
        ("YES", None, "YES"),
        ("YES", "YES", "YES"),
        ("YES", "NO", "YES"),
    ],
)
def test_patient_identity_removed(
    initial_patient_identity_removed,
    burned_in_annotation,
    expected_patient_identity_removed,
):
    with load_test_instance() as dataset:
        ensure_element_is(dataset, "PatientIdentityRemoved", initial_patient_identity_removed)
        ensure_element_is(dataset, "BurnedInAnnotation", burned_in_annotation)

        anonymizer = Anonymizer()
        anonymizer.anonymize(dataset)

        assert_element_is(dataset, "PatientIdentityRemoved", expected_patient_identity_removed)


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


def test_keeping_institutionname_does_not_keep_institutionaddress():
    with load_test_instance() as dataset:
        anonymizer = Anonymizer()
        anonymizer.add_element_handler(ValueKeeper("InstitutionName"))
        anonymizer.anonymize(dataset)

        assert dataset.InstitutionName == "INSTITUTIONNAME"
        assert dataset.InstitutionAddress != "INSTITUTIONADDRESS"


def ensure_element_is(dataset: pydicom.dataset.Dataset, element_name: str, value: str | None) -> None:
    if value is None:
        assert element_name not in dataset
    else:
        setattr(dataset, element_name, value)


def assert_element_is(dataset: pydicom.dataset.Dataset, element_name: str, expected: str | None) -> None:
    if expected is None:
        assert element_name not in dataset
    else:
        assert expected == getattr(dataset, element_name)


def assert_is_uuid5_derived_uid(uid: str) -> None:
    assert uid.startswith("2.25.")
    remainder = uid.removeprefix("2.25.")
    assert remainder.isdigit()
    assert remainder == "0" or not remainder.startswith("0")
    derived_uuid = uuid.UUID(int=int(remainder))
    assert derived_uuid.version == 5  # noqa: PLR2004
    assert derived_uuid.variant == uuid.RFC_4122
