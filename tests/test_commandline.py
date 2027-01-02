import inspect
import logging
import os.path
import shutil
import sys

import pydicom
import pytest

import dicognito.__main__

from .data_for_tests import load_dcm

data_dir = ""
USAGE_ERROR_EXIT_CODE = 2


def setup_module():
    base_dir = os.path.dirname(__file__)
    orig_dir = os.path.join(base_dir, "orig_data")

    global data_dir  # noqa: PLW0603

    # disambiguate output data dir by python version so we can run tests in parallel
    data_dir = os.path.join(base_dir, "..", "build", "data", f"{sys.version_info.major}.{sys.version_info.minor}")
    if os.path.isdir(data_dir):
        shutil.rmtree(data_dir)
    shutil.copytree(orig_dir, data_dir)


def test_main_argument_defaults_to_none():
    """Console-script entry points invoke main() with no arguments."""
    parameter = inspect.signature(dicognito.__main__.main).parameters["main_args"]
    assert parameter.default is None


def test_implicit_in_place_warns_but_anonymizes(caplog):
    test_name = get_test_name()
    orig_dataset = read_original_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName == "CompressedSamples^MR1"

    run_dicognito(path_to(""))

    log_record = next(log for log in caplog.records if log.levelname == "WARNING")
    assert (
        "Neither --output-directory/-o nor --in-place/-i were specified. This will be an error in the future."
        in log_record.getMessage()
    )

    run_dicognito(path_to("p*"))

    anon_dataset = read_file(test_name, "p01_s01_s01_i01.dcm")
    assert anon_dataset.PatientName != orig_dataset.PatientName


def test_in_place_overwrites_files():
    test_name = get_test_name()
    orig_dataset = read_original_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName == "CompressedSamples^MR1"

    run_dicognito(path_to("p*"), "--in-place")

    anon_dataset = read_file(test_name, "p01_s01_s01_i01.dcm")
    assert anon_dataset.PatientName != orig_dataset.PatientName


def test_in_place_short_form_overwrites_files():
    test_name = get_test_name()
    orig_dataset = read_original_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName == "CompressedSamples^MR1"

    run_dicognito(path_to("p*"), "-i")

    anon_dataset = read_file(test_name, "p01_s01_s01_i01.dcm")
    assert anon_dataset.PatientName != orig_dataset.PatientName


def test_ignores_file_that_do_not_match_glob():
    test_name = get_test_name()
    orig_dataset = read_original_file(test_name, "np01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName == "CompressedSamples^MR1"

    run_dicognito(path_to("p*"))

    anon_dataset = read_file(test_name, "np01_s01_s01_i01.dcm")
    assert anon_dataset.PatientName == orig_dataset.PatientName


def test_summary_mixed_files_reports_on_each_study(capsys):
    expected_output = """\
| Accession Number |  Patient ID  |      Patient Name      |
| ---------------- | ------------ | ---------------------- |
| 21T6OARKTK6W     | WP2D3OCA7L2B | VANG^DIANE^JULIA       |
| XY847CMRNCF9     | P7VQX38147KU | LOPEZ^NATALIE^JEANETTE |
| ZP190EISBRY6     | P7VQX38147KU | LOPEZ^NATALIE^JEANETTE |
"""
    run_dicognito(path_to("p*"))
    (actual_output, _actual_error) = capsys.readouterr()

    assert expected_output == actual_output


def test_summary_with_quiet_no_report(capsys):
    expected_output = ""

    run_dicognito(path_to("p*"), "--quiet")
    (actual_output, _actual_error) = capsys.readouterr()

    assert expected_output == actual_output


def test_summary_no_accession_number(capsys):
    expected_output = """\
| Accession Number |  Patient ID  |   Patient Name   |
| ---------------- | ------------ | ---------------- |
|                  | WP2D3OCA7L2B | VANG^DIANE^JULIA |
"""
    run_dicognito(path_to("p*"))
    (actual_output, _actual_error) = capsys.readouterr()

    assert expected_output == actual_output


def test_directory_is_recursed():
    test_name = get_test_name()
    orig_dataset1 = read_original_file(test_name, "p01_s01_s01_i01.dcm")
    orig_dataset2 = read_original_file(test_name, "a", "b", "p01_s02_s01_i01.dcm")
    assert orig_dataset1.PatientName == "CompressedSamples^MR1"
    assert orig_dataset2.PatientName == "CompressedSamples^MR1"

    run_dicognito(path_to(""))

    anon_dataset1 = read_file(test_name, "p01_s01_s01_i01.dcm")
    anon_dataset2 = read_file(test_name, "a", "b", "p01_s02_s01_i01.dcm")
    assert orig_dataset1.PatientName != anon_dataset1.PatientName
    assert orig_dataset2.PatientName != anon_dataset2.PatientName


def test_non_dicom_files_ignored(capsys):
    expected_error = ""

    test_name = get_test_name()
    orig_dataset = read_original_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName == "CompressedSamples^MR1"

    run_dicognito(path_to(""))
    (_actual_output, actual_error) = capsys.readouterr()

    anon_dataset = read_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName != anon_dataset.PatientName
    assert expected_error == actual_error


def test_non_dicom_files_logged_at_info(caplog):
    expected_error = "not_a_dicom_file.txt appears not to be DICOM. Skipping."

    test_name = get_test_name()
    orig_dataset = read_original_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName == "CompressedSamples^MR1"

    set_log_level(caplog, logging.INFO)
    run_dicognito("--in-place", path_to(""))
    anon_dataset = read_file(test_name, "p01_s01_s01_i01.dcm")
    assert orig_dataset.PatientName != anon_dataset.PatientName

    log_record = caplog.records[0]
    assert log_record.levelname == "INFO"
    assert log_record.getMessage().endswith(expected_error)


@pytest.mark.parametrize(("implicit_vr", "little_endian"), [(True, True), (False, True), (False, False)])
def test_in_place_anonymizes_dicom_file_without_preamble(implicit_vr, little_endian):
    input_file_name = path_to(f"implicit_{implicit_vr}_little_{little_endian}.dcm")
    write_dicom_without_preamble(input_file_name, implicit_vr=implicit_vr, little_endian=little_endian)

    run_dicognito("--in-place", input_file_name)

    anon_dataset = pydicom.dcmread(input_file_name, force=True)
    assert anon_dataset.PatientName != "JONES^BOB"
    assert anon_dataset.PatientID != "MRN-1234"


@pytest.mark.parametrize(("implicit_vr", "little_endian"), [(True, True), (False, True), (False, False)])
def test_output_directory_gets_anonymized_dicom_file_without_preamble(implicit_vr, little_endian):
    input_file_name = path_to(f"implicit_{implicit_vr}_little_{little_endian}.dcm")
    output_directory = path_to(f"implicit_{implicit_vr}_little_{little_endian}")
    write_dicom_without_preamble(input_file_name, implicit_vr=implicit_vr, little_endian=little_endian)

    run_dicognito(input_file_name, "--output-dir", output_directory)

    all_output_files = os.listdir(output_directory)
    assert len(all_output_files) == 1
    anon_dataset = pydicom.dcmread(os.path.join(output_directory, all_output_files[0]), force=True)
    assert anon_dataset.PatientName != "JONES^BOB"
    assert anon_dataset.PatientID != "MRN-1234"


@pytest.mark.parametrize(("implicit_vr", "little_endian"), [(True, True), (False, True), (False, False)])
def test_in_place_anonymizes_dicom_file_with_file_meta_but_no_preamble(implicit_vr, little_endian):
    input_file_name = path_to(f"implicit_{implicit_vr}_little_{little_endian}.dcm")
    write_dicom_without_preamble(input_file_name, implicit_vr=implicit_vr, little_endian=little_endian, file_meta=True)

    run_dicognito("--in-place", input_file_name)

    anon_dataset = pydicom.dcmread(input_file_name)
    assert anon_dataset.PatientName != "JONES^BOB"
    assert anon_dataset.file_meta.MediaStorageSOPInstanceUID == anon_dataset.SOPInstanceUID != "1.2.3.4"


@pytest.mark.parametrize(("implicit_vr", "little_endian"), [(True, True), (False, True), (False, False)])
def test_output_directory_gets_anonymized_dicom_file_with_file_meta_but_no_preamble(implicit_vr, little_endian):
    input_file_name = path_to(f"implicit_{implicit_vr}_little_{little_endian}.dcm")
    output_directory = path_to(f"implicit_{implicit_vr}_little_{little_endian}")
    write_dicom_without_preamble(input_file_name, implicit_vr=implicit_vr, little_endian=little_endian, file_meta=True)

    run_dicognito(input_file_name, "--output-dir", output_directory)

    all_output_files = os.listdir(output_directory)
    assert len(all_output_files) == 1
    anon_dataset = pydicom.dcmread(os.path.join(output_directory, all_output_files[0]))
    assert anon_dataset.PatientName != "JONES^BOB"
    assert anon_dataset.file_meta.MediaStorageSOPInstanceUID == anon_dataset.SOPInstanceUID != "1.2.3.4"


def test_in_place_keeps_preamble():
    preamble = b"TIFF" + bytes(range(1, 125))
    input_file_name = path_to("with_preamble.dcm")
    write_dicom_with_preamble(input_file_name, preamble)

    run_dicognito("--in-place", input_file_name)

    assert pydicom.dcmread(input_file_name).PatientName != "JONES^BOB"
    with open(input_file_name, "rb") as f:
        assert f.read(132) == preamble + b"DICM"


def test_output_directory_keeps_preamble():
    preamble = b"TIFF" + bytes(range(1, 125))
    input_file_name = path_to("with_preamble.dcm")
    output_directory = path_to("output")
    write_dicom_with_preamble(input_file_name, preamble)

    run_dicognito(input_file_name, "--output-dir", output_directory)

    all_output_files = os.listdir(output_directory)
    assert len(all_output_files) == 1
    output_file_name = os.path.join(output_directory, all_output_files[0])
    assert pydicom.dcmread(output_file_name).PatientName != "JONES^BOB"
    with open(output_file_name, "rb") as f:
        assert f.read(132) == preamble + b"DICM"


def test_file_of_zero_bytes_is_not_dicom(caplog):
    # read with force=True, zero bytes look like the (0000,0000) Command Group Length element
    input_file_name = path_to("zeros.bin")
    os.makedirs(path_to())
    with open(input_file_name, "wb") as f:
        f.write(bytes(16))

    set_log_level(caplog, logging.INFO)
    run_dicognito("--in-place", input_file_name)

    messages = [log.getMessage() for log in caplog.records]
    assert f"File {input_file_name} appears not to be DICOM. Skipping." in messages
    with open(input_file_name, "rb") as f:
        assert f.read() == bytes(16)


def test_burned_in_annotation_default(caplog):
    expected_warnings = {"Burned In Annotation is YES in " + path_to("burned_in_yes.dcm")}

    set_log_level(caplog, logging.WARNING)
    run_dicognito("--in-place", path_to(""))

    messages = {log.getMessage() for log in caplog.records if log.levelname == "WARNING"}
    assert messages == expected_warnings


def test_burned_in_annotation_unless_no(caplog):
    expected_warnings = {
        "Burned In Annotation is not specified in " + path_to("burned_in_missing.dcm"),
        "Burned In Annotation is OTHER in " + path_to("burned_in_other.dcm"),
        "Burned In Annotation is YES in " + path_to("burned_in_yes.dcm"),
    }

    set_log_level(caplog, logging.WARNING)
    run_dicognito("--in-place", path_to(""), "--assume-burned-in-annotation", "unless-no")

    messages = {log.getMessage() for log in caplog.records if log.levelname == "WARNING"}
    assert messages == expected_warnings


def test_burned_in_annotation_if_yes(caplog):
    expected_warnings = {"Burned In Annotation is YES in " + path_to("burned_in_yes.dcm")}

    set_log_level(caplog, logging.WARNING)
    run_dicognito("--in-place", path_to(""), "--assume-burned-in-annotation", "if-yes")

    messages = {log.getMessage() for log in caplog.records if log.levelname == "WARNING"}
    assert messages == expected_warnings


def test_burned_in_annotation_never(caplog):
    set_log_level(caplog, logging.WARNING)
    run_dicognito("--in-place", path_to(""), "--assume-burned-in-annotation", "never")

    messages = {log.getMessage() for log in caplog.records if log.levelname == "WARNING"}
    assert not messages


def test_burned_in_annotation_warn(caplog):
    expected_warnings = {"Burned In Annotation is YES in " + path_to("burned_in_yes.dcm")}

    set_log_level(caplog, logging.WARNING)
    run_dicognito("--in-place", path_to(""), "--on-burned-in-annotation", "warn")

    messages = {log.getMessage() for log in caplog.records if log.levelname == "WARNING"}
    assert messages == expected_warnings


def test_burned_in_annotation_fail(caplog):
    input_file_name = path_to("burned_in_yes.dcm")
    expected_message = "Burned In Annotation is YES in " + input_file_name

    with pytest.raises(SystemExit):
        run_dicognito("--in-place", path_to(""), "--on-burned-in-annotation", "fail")

    log_record = next(log for log in caplog.records if log.levelname == "ERROR")
    assert f"Error occurred while converting {input_file_name}. Aborting." in log_record.getMessage()
    assert expected_message in str(log_record.exc_info[1])


def test_in_place_and_output_directory_are_exclusive(capsys):
    with pytest.raises(SystemExit):
        run_dicognito(path_to(""), "--output-dir", "some_output_dir", "--in-place")

    (_, actual_error) = capsys.readouterr()
    assert "argument --in-place/-i: not allowed with argument --output-directory/-o" in actual_error


def test_creates_output_directory_when_missing():
    run_dicognito(path_to(""), "--output-dir", path_to("new_dir"))

    assert os.path.isdir(path_to("new_dir"))


def test_preserves_existing_source_files_when_writing_to_output_directory():
    run_dicognito(path_to("p01_s01_s01_i01.dcm"), "--output-dir", path_to())

    orig_dataset = read_original_file(get_test_name(), "p01_s01_s01_i01.dcm")
    assert orig_dataset.SOPInstanceUID == "1.3.6.1.4.1.5962.20040827145012.5458.1.1.1.1"


def test_writes_file_as_sop_instance_uid_in_output_directory():
    run_dicognito(path_to("p01_s01_s01_i01.dcm"), "--output-dir", path_to("new_dir"))

    all_output_files = os.listdir(path_to("new_dir"))
    assert len(all_output_files) == 1

    dataset = read_file(get_test_name(), "new_dir", all_output_files[0])
    assert all_output_files[0] == dataset.SOPInstanceUID + ".dcm"


def test_writing_output_under_original_directory_does_not_create_bonus_files():
    run_dicognito(path_to(""), "--output-dir", path_to("new_dir"))

    all_output_files = os.listdir(path_to("new_dir"))
    assert len(all_output_files) == 1

    dataset = read_file(get_test_name(), "new_dir", all_output_files[0])
    assert all_output_files[0] == dataset.SOPInstanceUID + ".dcm"


def test_retains_existing_files_in_output_directory():
    run_dicognito(path_to("p01_s01_s01_i01.dcm"), "--output-dir", path_to())

    all_output_files = os.listdir(path_to())
    assert len(all_output_files) == 2  # noqa: PLR2004
    assert "p01_s01_s01_i01.dcm" in all_output_files


def test_second_object_with_same_sop_instance_uid_fails_instead_of_overwriting(caplog):
    first_file_name = path_to("a", "first.dcm")
    second_file_name = path_to("b", "second.dcm")
    write_dicom_with_modality(first_file_name, "CT")
    write_dicom_with_modality(second_file_name, "MR")

    with pytest.raises(SystemExit) as exit_info:
        run_dicognito(first_file_name, second_file_name, "--output-dir", path_to("new_dir"))

    assert exit_info.value.code != 0
    output_dataset = read_only_output_file(get_test_name())
    assert output_dataset.Modality == "CT"
    output_file_name = os.path.join(path_to("new_dir"), output_dataset.SOPInstanceUID + ".dcm")
    log_record = next(log for log in caplog.records if log.levelname == "ERROR")
    assert log_record.getMessage() == (
        f"Cannot save {second_file_name} to {output_file_name}: {first_file_name} was already saved there "
        "because the two files have the same SOP Instance UID. Aborting."
    )
    assert log_record.exc_info is None


def test_writes_deflated_file_correctly():
    run_dicognito(path_to("CT_small_deflated.dcm"), "--output-dir", path_to("new_dir"))

    output_file_name = os.listdir(path_to("new_dir"))[0]

    read_file(get_test_name(), "new_dir", output_file_name)


def test_conversion_error_logs_filename_and_error_type(caplog):
    input_file_name = path_to("bad.dcm")
    with pytest.raises(SystemExit) as exit_info:
        run_dicognito(input_file_name, "--output-dir", path_to("new_dir"))

    assert exit_info.value.code != 0
    log_record = next(log for log in caplog.records if log.levelname == "ERROR")
    assert f"Error occurred while converting {input_file_name}. Aborting." in log_record.getMessage()
    assert log_record.exc_info is not None


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="one file that fails to anonymize aborts the whole run",
)
def test_conversion_error_does_not_stop_other_files_from_being_written():
    with pytest.raises(SystemExit):
        # sources are processed in the order given, so the bad file is between the good ones
        run_dicognito(
            path_to("p01_s01_s01_i01.dcm"),
            path_to("bad.dcm"),
            path_to("p01_s01_s01_i02.dcm"),
            "--output-dir",
            path_to("new_dir"),
        )

    assert len(os.listdir(path_to("new_dir"))) == 2  # noqa: PLR2004


def test_reanonymizing_dicognito_output_warns(caplog):
    set_log_level(caplog, logging.WARNING)
    file_name = path_to("p01_s01_s01_i01.dcm")

    run_dicognito("--in-place", file_name)
    assert not [log for log in caplog.records if log.levelname == "WARNING"]

    run_dicognito("--in-place", file_name)

    messages = [log.getMessage() for log in caplog.records if log.levelname == "WARNING"]
    assert any(file_name in message for message in messages)


def test_keeps_single_named_element():
    run_dicognito(path_to("p01_s01_s01_i01.dcm"), "--keep", "StudyDate", "--output-dir", path_to("new_dir"))

    output_file_name = os.listdir(path_to("new_dir"))[0]
    dataset = read_file(get_test_name(), "new_dir", output_file_name)

    assert dataset.StudyDate == "20040101"


def test_keeps_multiple_named_elements():
    run_dicognito(
        path_to("p01_s01_s01_i01.dcm"),
        "--keep",
        "StudyDate",
        "--keep",
        "PatientName",
        "--output-dir",
        path_to("new_dir"),
    )

    output_file_name = os.listdir(path_to("new_dir"))[0]
    dataset = read_file(get_test_name(), "new_dir", output_file_name)

    assert dataset.PatientName == "CompressedSamples^MR1"
    assert dataset.StudyDate == "20040101"


def test_keeps_elements_specified_by_tag():
    run_dicognito(path_to("p01_s01_s01_i01.dcm"), "--keep", "0008,0018", "--output-dir", path_to("new_dir"))

    output_file_name = os.listdir(path_to("new_dir"))[0]
    dataset = read_file(get_test_name(), "new_dir", output_file_name)

    assert dataset.SOPInstanceUID == "1.3.6.1.4.1.5962.20040827145012.5458.1.1.1.1"


def test_removes_private_attributes_by_default():
    write_dicom_with_private_attributes(path_to("input", "with_private.dcm"))

    run_dicognito(path_to("input"), "--output-dir", path_to("new_dir"))

    dataset = read_only_output_file(get_test_name())
    assert [element.tag for element in dataset if element.tag.is_private] == []


def test_keep_private_keeps_private_attributes():
    write_dicom_with_private_attributes(path_to("input", "with_private.dcm"))

    run_dicognito(path_to("input"), "--keep-private", "--output-dir", path_to("new_dir"))

    dataset = read_only_output_file(get_test_name())
    assert dataset[0x0031, 0x0010].value == "ACME PRIVATE"
    assert dataset[0x0031, 0x1001].value == "PRIVATE^PERSON"


def test_keep_and_keep_private_can_be_combined():
    write_dicom_with_private_attributes(path_to("input", "with_private.dcm"))

    run_dicognito(path_to("input"), "--keep", "PatientID", "--keep-private", "--output-dir", path_to("new_dir"))

    dataset = read_only_output_file(get_test_name())
    assert dataset.PatientID == "MRN-1234"
    assert dataset[0x0031, 0x1001].value == "PRIVATE^PERSON"
    assert dataset.PatientName != "JONES^BOB"


def test_keeps_elements_that_match_a_pattern():
    write_dicom_with_private_attributes(path_to("input", "with_private.dcm"))

    run_dicognito(path_to("input"), "--keep", "0031,10xx", "--output-dir", path_to("new_dir"))

    dataset = read_only_output_file(get_test_name())
    assert [element.tag for element in dataset if element.tag.is_private] == [0x00311001]
    assert dataset[0x0031, 0x1001].value == "PRIVATE^PERSON"


def test_keeps_elements_that_match_any_of_several_overlapping_patterns():
    write_dicom_with_private_attributes(path_to("input", "with_private.dcm"))

    run_dicognito(path_to("input"), "--keep", "0010,00xx", "--keep", "xxxx,0010", "--output-dir", path_to("new_dir"))

    dataset = read_only_output_file(get_test_name())
    assert dataset.PatientName == "JONES^BOB"
    assert dataset.PatientID == "MRN-1234"
    assert [element.tag for element in dataset if element.tag.is_private] == [0x00310010]


def test_bad_keep_element_tag_name_outputs_good_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        run_dicognito(path_to("anything"), "--keep", "BADTAG", "--output-dir", path_to("new_dir"))
    (_, actual_error) = capsys.readouterr()

    assert exit_info.value.code == 1
    assert (
        actual_error == "Error when attempting to keep element value: Bad tag name 'BADTAG'. "
        "Must be a well-known DICOM element name or a tag in the form "
        "'gggg,eeee', where each character is a hexadecimal digit or 'x' to match any digit "
        "(for example, '0010,0020' or '60xx,3000').\n"
    )


@pytest.mark.parametrize("args", [[], ["--in-place"], ["--no-such-option"]])
def test_no_source_is_a_usage_error(args, capsys):
    with pytest.raises(SystemExit) as exit_info:
        dicognito.__main__.main(args)

    assert exit_info.value.code == USAGE_ERROR_EXIT_CODE
    assert "the following arguments are required: source" in capsys.readouterr().err


def test_what_if_leaves_sources_and_output_directory_alone():
    input_file_name = path_to("input.dcm")
    write_dicom_with_modality(input_file_name, "CT")
    with open(input_file_name, "rb") as f:
        original_bytes = f.read()

    for output_args in ([], ["--in-place"], ["--output-dir", path_to("new_dir")]):
        with pytest.raises(SystemExit) as exit_info:
            run_dicognito("--what-if", input_file_name, *output_args)
        assert exit_info.value.code == 0

    assert os.listdir(path_to()) == ["input.dcm"]
    with open(input_file_name, "rb") as f:
        assert f.read() == original_bytes


def test_what_if_does_not_warn_about_missing_output_mode(caplog):
    with pytest.raises(SystemExit):
        dicognito.__main__.main(["--what-if"])

    assert [log.getMessage() for log in caplog.records] == []


def test_what_if_lists_kept_elements(capsys):
    with pytest.raises(SystemExit) as exit_info:
        dicognito.__main__.main(["--what-if", "--keep", "PatientName"])

    assert exit_info.value.code == 0
    assert "Keep PatientName unchanged" in capsys.readouterr().out


def test_what_if_lists_elements_kept_by_an_option_before_it(capsys):
    with pytest.raises(SystemExit) as exit_info:
        dicognito.__main__.main(["--keep", "PatientName", "--what-if"])

    assert exit_info.value.code == 0
    assert "Keep PatientName unchanged" in capsys.readouterr().out


def test_what_if_describes_keeping_private_attributes(capsys):
    with pytest.raises(SystemExit) as exit_info:
        dicognito.__main__.main(["--what-if", "--keep-private"])

    assert exit_info.value.code == 0
    actual_output = capsys.readouterr().out
    assert "Keep all private attributes unchanged" in actual_output
    assert "Remove all private attributes" not in actual_output


@pytest.mark.parametrize(
    ("mistake", "exit_code", "message"),
    [
        (["--no-such-option"], USAGE_ERROR_EXIT_CODE, "unrecognized arguments: --no-such-option"),
        (["--on-burned-in-annotation", "BADCHOICE"], USAGE_ERROR_EXIT_CODE, "invalid choice: 'BADCHOICE'"),
        (["--in-place", "--output-dir", "some_output_dir"], USAGE_ERROR_EXIT_CODE, "not allowed with argument"),
        (["--keep", "BADTAG"], 1, "Bad tag name 'BADTAG'"),
    ],
)
@pytest.mark.parametrize("what_if_first", [True, False])
def test_what_if_reports_mistakes_in_other_options(mistake, exit_code, message, what_if_first, capsys):
    args = ["--what-if", *mistake] if what_if_first else [*mistake, "--what-if"]

    with pytest.raises(SystemExit) as exit_info:
        dicognito.__main__.main(args)

    assert exit_info.value.code == exit_code
    (actual_output, actual_error) = capsys.readouterr()
    assert actual_output == ""
    assert message in actual_error


@pytest.mark.parametrize("args", [["--what-if", "--log-level", "BADLEVEL"], ["--log-level", "BADLEVEL", "--what-if"]])
def test_what_if_rejects_bad_log_level(args):
    with pytest.raises(ValueError, match="Invalid log level: BADLEVEL"):
        dicognito.__main__.main(args)


@pytest.mark.xfail(
    strict=True, raises=pytest.fail.Exception, reason="affixes that leave under 6 random characters are accepted"
)
def test_id_affixes_leaving_fewer_than_six_random_characters_are_a_usage_error():
    with pytest.raises(SystemExit) as exit_info:
        dicognito.__main__.main(["--id-prefix", "ABCDEFG", "--in-place", path_to("p*")])

    assert exit_info.value.code == USAGE_ERROR_EXIT_CODE


def get_test_name() -> str:
    depth = 1
    while True:
        frame = sys._getframe(depth)
        if frame.f_code.co_name.startswith("test"):
            return frame.f_code.co_name
        depth += 1


def path_to(*end_of_path: str) -> str:
    return os.path.join(data_dir, get_test_name(), *end_of_path)


def run_dicognito(*extra_args: str) -> None:
    dicognito.__main__.main(("--seed", "", *extra_args))


def read_file(*directory_parts: str) -> pydicom.dataset.Dataset:
    return load_dcm(data_dir, *directory_parts)


def read_original_file(*directory_parts: str) -> pydicom.dataset.Dataset:
    return load_dcm("orig_data", *directory_parts)


def set_log_level(caplog: pytest.LogCaptureFixture, log_level: int) -> None:
    # py.test configures the logs itself, so setting the log level in the command
    # doesn't work. Instead, use caplog to set the level.
    caplog.set_level(log_level)


def new_dataset() -> pydicom.dataset.Dataset:
    dataset = pydicom.dataset.Dataset()
    dataset.PatientName = "JONES^BOB"
    dataset.PatientID = "MRN-1234"
    dataset.SOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    dataset.SOPInstanceUID = "1.2.3.4"
    return dataset


def write_dicom_with_private_attributes(file_name: str) -> None:
    dataset = new_dataset()
    dataset.file_meta = pydicom.dataset.FileMetaDataset()
    dataset.file_meta.TransferSyntaxUID = pydicom.uid.ExplicitVRLittleEndian
    dataset.private_block(0x0031, "ACME PRIVATE", create=True).add_new(0x01, "PN", "PRIVATE^PERSON")
    os.makedirs(os.path.dirname(file_name), exist_ok=True)
    dataset.save_as(file_name, implicit_vr=False, little_endian=True, enforce_file_format=True)


def write_dicom_with_modality(file_name: str, modality: str) -> None:
    dataset = new_dataset()
    dataset.Modality = modality
    dataset.file_meta = pydicom.dataset.FileMetaDataset()
    dataset.file_meta.TransferSyntaxUID = pydicom.uid.ExplicitVRLittleEndian
    os.makedirs(os.path.dirname(file_name), exist_ok=True)
    dataset.save_as(file_name, implicit_vr=False, little_endian=True, enforce_file_format=True)


def read_only_output_file(test_name: str) -> pydicom.dataset.Dataset:
    (output_file_name,) = os.listdir(os.path.join(data_dir, test_name, "new_dir"))
    return read_file(test_name, "new_dir", output_file_name)


def write_dicom_without_preamble(
    file_name: str, *, implicit_vr: bool, little_endian: bool, file_meta: bool = False
) -> None:
    dataset = new_dataset()
    if file_meta:
        dataset.file_meta = pydicom.dataset.FileMetaDataset()
        dataset.file_meta.TransferSyntaxUID = {
            (True, True): pydicom.uid.ImplicitVRLittleEndian,
            (False, True): pydicom.uid.ExplicitVRLittleEndian,
            (False, False): pydicom.uid.ExplicitVRBigEndian,
        }[(implicit_vr, little_endian)]
        dataset.file_meta.MediaStorageSOPClassUID = dataset.SOPClassUID
        dataset.file_meta.MediaStorageSOPInstanceUID = dataset.SOPInstanceUID
    os.makedirs(os.path.dirname(file_name), exist_ok=True)
    # without enforce_file_format, pydicom writes no preamble and "DICM" prefix, only the file meta (if any) and dataset
    dataset.save_as(file_name, implicit_vr=implicit_vr, little_endian=little_endian)


def write_dicom_with_preamble(file_name: str, preamble: bytes) -> None:
    dataset = new_dataset()
    dataset.preamble = preamble
    dataset.file_meta = pydicom.dataset.FileMetaDataset()
    dataset.file_meta.TransferSyntaxUID = pydicom.uid.ExplicitVRLittleEndian
    os.makedirs(os.path.dirname(file_name), exist_ok=True)
    dataset.save_as(file_name, implicit_vr=False, little_endian=True, enforce_file_format=True)
