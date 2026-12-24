"""The public Python API is exactly what docs/adr/0009-public-api-surface.md lists."""

from collections.abc import Iterator

import pydicom
import pytest
from pydicom.dataset import Dataset

from dicognito.anonymizer import Anonymizer
from dicognito.element_anonymizer import ElementAnonymizer
from dicognito.randomizer import Randomizer

from .data_for_tests import load_test_instance


class PatientIDReplacer(ElementAnonymizer):
    def __init__(self, randomizer: Randomizer) -> None:  # noqa: D107
        self._randomizer = randomizer

    def __call__(self, dataset: Dataset, data_element: pydicom.DataElement) -> bool:  # noqa: ARG002
        if data_element.keyword != "PatientID":
            return False
        ints = self._randomizer.get_ints_from_ranges(data_element.value, 1000, 1000)
        data_element.value = f"{self._randomizer.to_int(data_element.value)}-{ints[0]}-{ints[1]}"
        return True

    def describe_actions(self) -> Iterator[str]:
        yield "Replace PatientID"


def test_randomizer_property_is_read_only():
    with pytest.raises(AttributeError):
        Anonymizer().randomizer = Randomizer("seed")  # type: ignore[misc]


def test_built_in_handlers_share_the_randomizer_property():
    anonymizer = Anonymizer()

    randomizers = [handler.randomizer for handler in anonymizer._element_handlers if hasattr(handler, "randomizer")]

    assert randomizers
    assert all(randomizer is anonymizer.randomizer for randomizer in randomizers)


def test_custom_handler_generates_the_same_values_for_the_same_seed():
    def anonymized_patient_id(seed: str) -> str:
        anonymizer = Anonymizer(seed=seed)
        anonymizer.add_element_handler(PatientIDReplacer(anonymizer.randomizer))
        with load_test_instance() as dataset:
            anonymizer.anonymize(dataset)
            return str(dataset.PatientID)

    assert anonymized_patient_id("seed") == anonymized_patient_id("seed")
    assert anonymized_patient_id("seed") != anonymized_patient_id("other seed")
