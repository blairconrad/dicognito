import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset

from dicognito._selectors import PRIVATE, VR, Selector, parse_selector


@pytest.mark.parametrize(("vr", "matches"), [("PN", True), ("LO", False)])
def test_vr_matches_the_vr_of_the_element_and_not_of_the_dictionary(vr: str, matches: bool) -> None:  # noqa: FBT001
    patient_name = DataElement(0x00100010, vr, None)

    assert VR("PN").matches(Dataset(), patient_name) == matches


@pytest.mark.parametrize(
    ("tag", "matches"),
    [
        pytest.param(0x00310010, True, id="private creator"),
        pytest.param(0x00311001, True, id="private element"),
        pytest.param(0x00310040, True, id="private element without a creator"),
        pytest.param(0x00100010, False, id="standard element"),
    ],
)
def test_private_matches_every_element_in_an_odd_group(tag: int, matches: bool) -> None:  # noqa: FBT001
    assert PRIVATE.matches(Dataset(), DataElement(tag, "LO", "value")) == matches


@pytest.mark.parametrize(
    ("selector", "description"),
    [
        pytest.param(parse_selector("PatientName"), "PatientName", id="keyword"),
        pytest.param(parse_selector("0010,0010"), "PatientName", id="tag with a keyword"),
        pytest.param(parse_selector("BA10,01AB"), "BA10,01AB", id="tag without a keyword"),
        pytest.param(parse_selector("60XX,3000"), "60xx,3000", id="tag pattern"),
        pytest.param(VR("PN"), "all PN elements", id="VR"),
        pytest.param(PRIVATE, "all private attributes", id="private"),
    ],
)
def test_selector_describes_what_it_matches(selector: Selector, description: str) -> None:
    assert str(selector) == description
