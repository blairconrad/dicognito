import shutil
import uuid
import warnings
from pathlib import Path

import pydicom.data
import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence

from dicognito.__main__ import main
from dicognito.anonymizer import Anonymizer

from .data_for_tests import load_test_instance


def make_dataset(**elements: object) -> Dataset:
    dataset = Dataset()
    dataset.file_meta = FileMetaDataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    return dataset


def test_registry_coding_scheme_uid_is_kept():
    item = Dataset()
    item.CodingSchemeUID = "1.2.840.10008.2.16.4"
    dataset = make_dataset(ConceptNameCodeSequence=Sequence([item]))

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.ConceptNameCodeSequence[0].CodingSchemeUID == "1.2.840.10008.2.16.4"


def test_registry_referenced_transfer_syntax_uid_in_file_is_kept():
    dataset = make_dataset(ReferencedTransferSyntaxUIDInFile="1.2.840.10008.1.2.1")

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.ReferencedTransferSyntaxUIDInFile == "1.2.840.10008.1.2.1"


def test_registry_referenced_sop_class_uid_in_file_is_kept():
    dataset = make_dataset(ReferencedSOPClassUIDInFile="1.2.840.10008.5.1.4.1.1.2")

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.ReferencedSOPClassUIDInFile == "1.2.840.10008.5.1.4.1.1.2"


def test_manufacturer_device_class_uid_is_replaced_consistently():
    item = Dataset()
    item.ManufacturerDeviceClassUID = "1.2.3.4.5"
    dataset = make_dataset(UDISequence=Sequence([item]))
    other_item = Dataset()
    other_item.ManufacturerDeviceClassUID = "1.2.3.4.5"
    other_dataset = make_dataset(UDISequence=Sequence([other_item]))

    anonymizer = Anonymizer(seed="uid rules")
    anonymizer.anonymize(dataset)
    anonymizer.anonymize(other_dataset)

    new_uid = dataset.UDISequence[0].ManufacturerDeviceClassUID
    assert new_uid != "1.2.3.4.5"
    assert other_dataset.UDISequence[0].ManufacturerDeviceClassUID == new_uid


@pytest.mark.parametrize(
    ("keyword", "uid"),
    [
        ("SOPClassUID", "1.3.12.2.1107.5.9.1"),
        ("ReferencedSOPClassUIDInFile", "1.3.12.2.1107.5.9.1"),
        ("AvailableTransferSyntaxUID", "1.2.840.113619.5.2"),
    ],
)
def test_vendor_defined_sop_class_or_transfer_syntax_uid_is_kept(keyword: str, uid: str) -> None:
    dataset = make_dataset(**{keyword: uid})

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset[keyword].value == uid


def test_vendor_defined_uid_in_sop_class_list_is_kept():
    uids = ["1.2.840.10008.5.1.4.1.1.2", "1.3.12.2.1107.5.9.1"]
    dataset = make_dataset(SOPClassesInStudy=uids)

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.SOPClassesInStudy == uids


def test_well_known_frame_of_reference_uid_is_kept():
    dataset = make_dataset(FrameOfReferenceUID="1.2.840.10008.1.4.1.1")

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.FrameOfReferenceUID == "1.2.840.10008.1.4.1.1"


def test_each_value_of_multi_valued_uid_is_judged_on_its_own():
    dataset = make_dataset(
        SOPInstanceUID="1.2.3.4",
        FailedSOPInstanceUIDList=["1.2.840.10008.5.1.4.1.1.2", "1.2.3.4"],
    )

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.SOPInstanceUID != "1.2.3.4"
    assert dataset.FailedSOPInstanceUIDList == ["1.2.840.10008.5.1.4.1.1.2", dataset.SOPInstanceUID]


@pytest.mark.parametrize(
    ("keyword", "uid"),
    [
        ("ImplementationClassUID", "1.3.12.2.1107.5.2"),
        ("TransferSyntaxUID", "1.2.840.113619.5.2"),
    ],
)
def test_vendor_defined_uid_in_file_meta_is_kept(keyword: str, uid: str) -> None:
    dataset = make_dataset()
    setattr(dataset.file_meta, keyword, uid)

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.file_meta[keyword].value == uid


def test_malformed_uid_under_dicom_root_is_replaced_without_warning():
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Invalid value for VR UI")
        dataset = make_dataset(FrameOfReferenceUID="1.2.840.10008.x y")

    Anonymizer(seed="uid rules").anonymize(dataset)

    assert dataset.FrameOfReferenceUID != "1.2.840.10008.x y"


def test_dicomdir_records_still_match_their_instances(tmp_path: Path) -> None:
    source = Path(pydicom.data.__file__).parent / "test_files" / "dicomdirtests"
    shutil.copy(source / "DICOMDIR", tmp_path)
    for directory in ("77654033", "98892001", "98892003"):
        shutil.copytree(source / directory, tmp_path / directory)
    original_records = read_image_records(tmp_path)

    main(["--in-place", "--quiet", "--seed", "uid rules", str(tmp_path)])

    records = read_image_records(tmp_path)
    assert records
    for original, record in zip(original_records, records, strict=True):
        instance = pydicom.dcmread(tmp_path.joinpath(*record.ReferencedFileID))
        assert record.ReferencedSOPInstanceUIDInFile != original.ReferencedSOPInstanceUIDInFile
        assert record.ReferencedSOPInstanceUIDInFile == instance.SOPInstanceUID
        assert record.ReferencedSOPClassUIDInFile == original.ReferencedSOPClassUIDInFile == instance.SOPClassUID
        assert record.ReferencedTransferSyntaxUIDInFile == original.ReferencedTransferSyntaxUIDInFile


def read_image_records(directory: Path) -> list[Dataset]:
    dicomdir = pydicom.dcmread(directory / "DICOMDIR")
    return [record for record in dicomdir.DirectoryRecordSequence if "ReferencedFileID" in record]


def make_image() -> Dataset:
    return make_dataset(
        SOPClassUID="1.2.840.10008.5.1.4.1.1.2",
        SOPInstanceUID="1.2.3.4.5.6.7",
    )


def make_presentation_state() -> Dataset:
    image_item = Dataset()
    image_item.ReferencedSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    image_item.ReferencedSOPInstanceUID = "1.2.3.4.5.6.7"
    series_item = Dataset()
    series_item.SeriesInstanceUID = "1.2.3.4.5.6"
    series_item.ReferencedImageSequence = Sequence([image_item])
    return make_dataset(
        SOPClassUID="1.2.840.10008.5.1.4.1.1.11.1",
        SOPInstanceUID="1.2.3.4.5.6.8",
        ReferencedSeriesSequence=Sequence([series_item]),
    )


@pytest.mark.parametrize("order", ["image_first", "referencing_object_first"])
def test_reference_to_image_matches_new_image_sop_instance_uid(order: str) -> None:
    anonymizer = Anonymizer(seed="uid rules")
    image = make_image()
    presentation_state = make_presentation_state()

    for dataset in [image, presentation_state] if order == "image_first" else [presentation_state, image]:
        anonymizer.anonymize(dataset)

    referenced_image = presentation_state.ReferencedSeriesSequence[0].ReferencedImageSequence[0]
    assert image.SOPInstanceUID != "1.2.3.4.5.6.7"
    assert referenced_image.ReferencedSOPInstanceUID == image.SOPInstanceUID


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


def test_identifying_uis_differ_with_a_different_seed():
    with load_test_instance() as dataset1, load_test_instance() as dataset2:
        Anonymizer(seed="some seed").anonymize(dataset1)
        Anonymizer(seed="another seed").anonymize(dataset2)

        assert dataset1.SOPInstanceUID != dataset2.SOPInstanceUID


def assert_is_uuid5_derived_uid(uid: str) -> None:
    assert uid.startswith("2.25.")
    remainder = uid.removeprefix("2.25.")
    assert remainder.isdigit()
    assert remainder == "0" or not remainder.startswith("0")
    derived_uuid = uuid.UUID(int=int(remainder))
    assert derived_uuid.version == 5  # noqa: PLR2004
    assert derived_uuid.variant == uuid.RFC_4122
