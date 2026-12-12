"""An anonymizer returns True when it took responsibility for an element, even if it left the value as it was."""

import pydicom
import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset

from dicognito.element_anonymizer import ElementAnonymizer
from dicognito.idanonymizer import IDAnonymizer
from dicognito.randomizer import Randomizer
from dicognito.uianonymizer import UIAnonymizer


def _handle(anonymizer: ElementAnonymizer, keyword: str, value: object) -> tuple[bool, object]:
    tag = pydicom.datadict.tag_for_keyword(keyword)
    assert tag is not None
    element = DataElement(tag, pydicom.datadict.dictionary_VR(tag), value)
    dataset = Dataset()
    dataset.add(element)
    handled = anonymizer(dataset, element)
    return handled, element.value


@pytest.mark.parametrize(
    ("keyword", "value"),
    [
        ("SOPClassUID", "1.2.840.10008.5.1.4.1.1.2"),
        ("TransferSyntaxUID", "1.2.840.10008.1.2"),
        ("StudyInstanceUID", ""),
    ],
)
def test_ui_anonymizer_handles_elements_it_leaves_alone(keyword: str, value: str) -> None:
    handled, new_value = _handle(UIAnonymizer(Randomizer("seed")), keyword, value)

    assert handled
    assert new_value == value


def test_ui_anonymizer_does_not_handle_other_vrs() -> None:
    handled, _ = _handle(UIAnonymizer(Randomizer("seed")), "PatientName", "Doe^Jane")

    assert not handled


def test_id_anonymizer_handles_empty_issuer_of_patient_id() -> None:
    handled, new_value = _handle(IDAnonymizer(Randomizer("seed"), "", "", "PatientID"), "IssuerOfPatientID", "")

    assert handled
    assert new_value == ""


def test_id_anonymizer_does_not_handle_other_elements() -> None:
    handled, _ = _handle(IDAnonymizer(Randomizer("seed"), "", "", "PatientID"), "PatientName", "Doe^Jane")

    assert not handled
