import logging

import pydicom
import pytest

from dicognito.anonymizer import Anonymizer

from .data_for_tests import load_test_instance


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
