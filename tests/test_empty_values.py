import re

import pydicom
import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence

from dicognito.anonymizer import Anonymizer


def keywords_with_vr(*value_representations: str) -> list[str]:
    return sorted(
        keyword
        for keyword in pydicom.datadict.keyword_dict
        if pydicom.datadict.dictionary_VR(keyword) in value_representations
    )


REMOVED_KEYWORDS = [
    "BranchOfService",
    "MedicalRecordLocator",
    "MilitaryRank",
    "Occupation",
    "PatientReligiousPreference",
    "PatientTelecomInformation",
    "PatientTelephoneNumbers",
    "ReferringPhysicianTelephoneNumbers",
    "ResponsibleOrganization",
]
REMOVED_SEQUENCE_KEYWORDS = ["PatientInsurancePlanCodeSequence", "ReferencedPatientPhotoSequence"]

TESTED_VALUE_REPRESENTATIONS = {"DA", "DT", "PN", "TM", "UI"}
ID_KEYWORDS = [
    "AccessionNumber",
    "AdmissionID",
    "OtherPatientIDs",
    "FillerOrderNumberImagingServiceRequest",
    "FillerOrderNumberImagingServiceRequestRetired",
    "FillerOrderNumberProcedure",
    "PatientID",
    "PerformedProcedureStepID",
    "PlacerOrderNumberImagingServiceRequest",
    "PlacerOrderNumberImagingServiceRequestRetired",
    "PlacerOrderNumberProcedure",
    "RequestedProcedureID",
    "ScheduledProcedureStepID",
    "ServiceEpisodeID",
    "StationName",
    "StudyID",
]
ISSUER_KEYWORDS = ["IssuerOfPatientID"]
ADDRESS_KEYWORDS = [
    "PatientAddress",
    "RegionOfResidence",
    "CountryOfResidence",
    "ReferringPhysicianAddress",
    "InstitutionAddress",
]
INSTITUTION_KEYWORDS = ["InstitutionName", "InstitutionalDepartmentName"]
FIXED_VALUE_KEYWORDS = ["RequestingService", "CurrentPatientLocation"]

SCALAR_KEYWORDS = list(
    dict.fromkeys(
        [
            *keywords_with_vr(*TESTED_VALUE_REPRESENTATIONS),
            *ID_KEYWORDS,
            *ISSUER_KEYWORDS,
            *ADDRESS_KEYWORDS,
            *INSTITUTION_KEYWORDS,
            *FIXED_VALUE_KEYWORDS,
        ]
    )
)

EMPTY_VALUES = {"empty string": "", "None": None, "empty bytes": b""}

# keyword -> a non-empty component to put after an empty one
COMPONENT_KEYWORDS = {
    "IrradiationEventUID": "1.2.3",
    "OtherPatientNames": "DOE^JANE",
    "PerformingPhysicianName": "DOE^JOHN",
    "OtherPatientIDs": "A1",
    "DateOfLastCalibration": "20200102",
    "DateTimeOfLastCalibration": "20200102101010",
}


@pytest.mark.parametrize("keyword", REMOVED_KEYWORDS)
@pytest.mark.parametrize("empty_name", EMPTY_VALUES)
def test_unwanted_element_with_empty_value_is_removed(keyword, empty_name):
    dataset = anonymize_one_element(keyword, EMPTY_VALUES[empty_name])

    assert keyword not in dataset


@pytest.mark.parametrize("keyword", SCALAR_KEYWORDS)
@pytest.mark.parametrize("empty_name", EMPTY_VALUES)
def test_empty_value_stays_empty(keyword, empty_name):
    dataset = anonymize_one_element(keyword, EMPTY_VALUES[empty_name])

    assert keyword in dataset
    assert not dataset[keyword].value


@pytest.mark.parametrize("keyword", COMPONENT_KEYWORDS)
def test_empty_component_of_multi_valued_element_stays_empty(keyword):
    original_value = COMPONENT_KEYWORDS[keyword]

    anonymized_alone = anonymize_one_element(keyword, original_value)[keyword].value

    dataset = anonymize_one_element(keyword, ["", original_value])

    assert anonymized_alone != original_value
    assert list(dataset[keyword].value) == ["", anonymized_alone]


def test_time_without_date_component_is_unchanged():
    new_date, new_time = anonymize_study_date_and_time("20200102", "111111")
    assert new_date != "20200102"

    assert anonymize_study_date_and_time(["", "20200102"], ["101010", "111111"]) == (
        ["", new_date],
        ["101010", new_time],
    )
    assert anonymize_study_date_and_time(["20200102", ""], ["111111", "101010"]) == (
        [new_date, ""],
        [new_time, "101010"],
    )
    assert anonymize_study_date_and_time("20200102", ["111111", "101010"]) == (new_date, [new_time, "101010"])


@pytest.mark.parametrize("keyword", REMOVED_SEQUENCE_KEYWORDS)
def test_empty_sequence_of_unwanted_element_is_removed(keyword):
    dataset = anonymize_one_element(keyword, Sequence([]))

    assert keyword not in dataset


def test_empty_sequence_is_kept():
    dataset = anonymize_one_element("ReferencedStudySequence", Sequence([]))

    assert "ReferencedStudySequence" in dataset
    assert len(dataset.ReferencedStudySequence) == 0


def test_empty_accession_numbers_in_different_objects_stay_empty():
    anonymizer = Anonymizer(seed="empty values")
    anonymized_accession_numbers = []

    for study_instance_uid in ("1.2.3.1", "1.2.3.2"):
        dataset = Dataset()
        dataset.file_meta = FileMetaDataset()
        dataset.StudyInstanceUID = study_instance_uid
        dataset.AccessionNumber = ""
        anonymizer.anonymize(dataset)
        anonymized_accession_numbers.append(dataset.AccessionNumber)

    assert anonymized_accession_numbers == ["", ""]


def test_every_keyword_the_anonymizer_acts_on_is_tested_for_empty_values():
    description = Anonymizer().describe_actions()
    described_value_representations = set(re.findall(r"^\* Replace all (\w+) elements", description, re.MULTILINE))
    described_keywords = {
        match.group(1)
        for match in re.finditer(r"^\* (?:Remove|Replace) (\w+)", description, re.MULTILINE)
        if pydicom.datadict.tag_for_keyword(match.group(1)) is not None
    }
    tested_keywords = {
        *REMOVED_KEYWORDS,
        *REMOVED_SEQUENCE_KEYWORDS,
        *ID_KEYWORDS,
        *ISSUER_KEYWORDS,
        *ADDRESS_KEYWORDS,
        *INSTITUTION_KEYWORDS,
        *FIXED_VALUE_KEYWORDS,
    }

    assert described_value_representations == TESTED_VALUE_REPRESENTATIONS
    assert tested_keywords == described_keywords


def anonymize_one_element(keyword: str, value: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    setattr(dataset, keyword, value)
    Anonymizer(seed="empty values").anonymize(dataset)
    return dataset


def anonymize_study_date_and_time(date: object, time: object) -> tuple[object, object]:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    dataset.StudyDate = date
    dataset.StudyTime = time
    Anonymizer(seed="empty values").anonymize(dataset)
    return dataset.StudyDate, dataset.StudyTime
