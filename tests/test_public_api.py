"""The public Python API is exactly what docs/adr/0009-public-api-surface.md lists."""

import importlib
import pkgutil
from collections.abc import Iterator

import pydicom
import pytest
from pydicom.dataset import Dataset

import dicognito
from dicognito.anonymizer import Anonymizer
from dicognito.element_anonymizer import ElementAnonymizer
from dicognito.randomizer import Randomizer
from dicognito.rules import Context, Replace, Rule

from .data_for_tests import load_test_instance

PUBLIC_NAMES = {
    "dicognito": ["__version__"],
    "dicognito.anonymizer": ["Anonymizer"],
    "dicognito.element_anonymizer": ["ElementAnonymizer"],
    "dicognito.exceptions": ["TagError"],
    "dicognito.randomizer": ["Randomizer"],
    "dicognito.rules": [
        "Action",
        "AnonymizeItems",
        "Context",
        "Empty",
        "Keep",
        "PRIVATE",
        "Remove",
        "Replace",
        "Rule",
        "Selector",
        "VR",
    ],
    "dicognito.value_keeper": ["ValueKeeper"],
}


class PatientIDReplacer(ElementAnonymizer):
    def __init__(self, randomizer: Randomizer) -> None:  # noqa: D107
        self._randomizer = randomizer

    def __call__(self, dataset: Dataset, data_element: pydicom.DataElement) -> bool:  # noqa: ARG002
        if data_element.keyword != "PatientID":
            return False
        ints = self._randomizer.get_ints_from_ranges(data_element.value, 1000, 1000)
        data_element.value = f"{self._randomizer.to_int(data_element.value) % 10**12}-{ints[0]}-{ints[1]}"
        return True

    def describe_actions(self) -> Iterator[str]:
        yield "Replace PatientID"


@pytest.mark.parametrize(("module_name", "names"), PUBLIC_NAMES.items())
def test_public_module_exports_exactly_the_documented_names(module_name: str, names: list[str]) -> None:
    module = importlib.import_module(module_name)

    assert sorted(module.__all__) == names
    for name in names:
        assert hasattr(module, name)


def test_every_other_module_is_internal():
    modules = {f"dicognito.{module.name}" for module in pkgutil.iter_modules(dicognito.__path__)}

    public_modules = {name for name in modules if not name.startswith("dicognito._")}

    assert public_modules == PUBLIC_NAMES.keys() - {"dicognito"}


def test_randomizer_property_is_read_only():
    with pytest.raises(AttributeError):
        Anonymizer().randomizer = Randomizer("seed")  # type: ignore[misc]


def test_built_in_replacers_derive_values_from_the_randomizer_property():
    anonymizer = Anonymizer()
    dataset = Dataset()
    dataset.ensure_file_meta()
    dataset.PatientAddress = "1 MAIN STREET"

    anonymizer.anonymize(dataset)

    street_number = anonymizer.randomizer.get_ints_from_ranges("1 MAIN STREET", 1000)[0] + 1
    assert dataset.PatientAddress.split()[0] == str(street_number)


@pytest.mark.parametrize("seed", ["seed", None])
def test_custom_replacer_makes_the_same_values_as_a_built_in_one_from_the_same_randomizer(seed: str | None) -> None:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

    def new_id(value: str, context: Context) -> str:
        return "".join(alphabet[i] for i in context.randomizer.get_ints_from_ranges(value, *[len(alphabet)] * 12))

    dataset = Dataset()
    dataset.ensure_file_meta()
    dataset.PatientID = "ID1"
    dataset.PatientComments = "ID1"

    Anonymizer(seed=seed, rules=[Rule(Replace(new_id, "an ID"), "PatientComments")]).anonymize(dataset)

    assert dataset.PatientComments != "ID1"
    assert dataset.PatientComments == dataset.PatientID


def test_context_has_only_the_documented_attributes() -> None:
    contexts = []

    def remember_context(_value: str, context: Context) -> str:
        contexts.append(context)
        return ""

    dataset = Dataset()
    dataset.ensure_file_meta()
    dataset.PatientID = "ID1"
    Anonymizer(rules=[Rule(Replace(remember_context, "nothing"), "PatientID")]).anonymize(dataset)

    (context,) = contexts
    assert [name for name in dir(context) if not name.startswith("_")] == ["randomizer"]


def test_custom_handler_generates_the_same_values_for_the_same_seed():
    def anonymized_patient_id(seed: str) -> str:
        anonymizer = Anonymizer(seed=seed)
        anonymizer.add_element_handler(PatientIDReplacer(anonymizer.randomizer))
        with load_test_instance() as dataset:
            anonymizer.anonymize(dataset)
            return str(dataset.PatientID)

    assert anonymized_patient_id("seed") == anonymized_patient_id("seed")
    assert anonymized_patient_id("seed") != anonymized_patient_id("other seed")
