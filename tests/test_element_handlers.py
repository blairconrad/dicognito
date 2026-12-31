import pytest

from dicognito.anonymizer import Anonymizer
from dicognito.exceptions import TagError
from dicognito.value_keeper import ValueKeeper

from .data_for_tests import load_test_instance


def test_value_keeper_raises_good_exception_on_bad_tag():
    with pytest.raises(TagError) as e:
        ValueKeeper("BADTAG")

    assert (
        str(e.value) == "Bad tag name 'BADTAG'. Must be a well-known DICOM element name or a tag in the form "
        "'gggg,eeee', where each character is a hexadecimal digit or 'x' to match any digit "
        "(for example, '0010,0020' or '60xx,3000')."
    )


@pytest.mark.parametrize(
    ("tag_name", "expected_tag_name"),
    [
        ("PatientName", "PatientName"),
        ("0010,0010", "PatientName"),
        ("BA10,01AB", "BA10,01AB"),
    ],
)
def test_value_keeper_describes_action(tag_name: str, expected_tag_name: str) -> None:
    description = "".join(ValueKeeper(tag_name).describe_actions())
    assert description == f"Keep {expected_tag_name} values"


def test_keeping_institutionname_does_not_keep_institutionaddress():
    with load_test_instance() as dataset:
        anonymizer = Anonymizer()
        anonymizer.add_element_handler(ValueKeeper("InstitutionName"))
        anonymizer.anonymize(dataset)

        assert dataset.InstitutionName == "INSTITUTIONNAME"
        assert dataset.InstitutionAddress != "INSTITUTIONADDRESS"
