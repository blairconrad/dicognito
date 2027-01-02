"""The public Python API is exactly what docs/adr/0013-rules-and-walker.md lists."""

import importlib
import inspect
import pkgutil

import pytest
from pydicom.dataset import Dataset

import dicognito
from dicognito.anonymizer import Anonymizer
from dicognito.rules import Context, Replace, Rule

from .data_for_tests import load_test_instance

PUBLIC_NAMES = {
    "dicognito": ["__version__"],
    "dicognito.anonymizer": ["Anonymizer"],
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
}


def new_patient_id(value: str, context: Context) -> str:
    ints = context.randomizer.get_ints_from_ranges(value, 1000, 1000)
    return f"{context.randomizer.to_int(value) % 10**12}-{ints[0]}-{ints[1]}"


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


def test_anonymizer_has_only_the_documented_members() -> None:
    assert [name for name in dir(Anonymizer()) if not name.startswith("_")] == ["anonymize", "describe_actions"]
    assert list(inspect.signature(Anonymizer).parameters) == ["id_prefix", "id_suffix", "seed", "rules"]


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


def test_custom_replacer_generates_the_same_values_for_the_same_seed():
    def anonymized_patient_id(seed: str) -> str:
        anonymizer = Anonymizer(seed=seed, rules=[Rule(Replace(new_patient_id, "a new ID"), "PatientID")])
        with load_test_instance() as dataset:
            anonymizer.anonymize(dataset)
            return str(dataset.PatientID)

    assert anonymized_patient_id("seed") == anonymized_patient_id("seed")
    assert anonymized_patient_id("seed") != anonymized_patient_id("other seed")
