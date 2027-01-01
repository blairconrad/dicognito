"""Rules, their actions, and the walk that applies them (docs/adr/0013-rules-and-walker.md)."""

from collections.abc import Iterator, Sequence

import pytest
from pydicom.dataelem import DataElement
from pydicom.dataset import Dataset

from dicognito._rule_list import RuleList
from dicognito._selectors import PRIVATE, VR, Selector
from dicognito._walker import Walker
from dicognito.element_anonymizer import ElementAnonymizer
from dicognito.randomizer import Randomizer
from dicognito.rules import Action, AnonymizeItems, Context, Empty, Keep, Remove, Replace, Rule

NEW = Replace(lambda value, _context: f"new {value}", "a new value")
OTHER = Replace(lambda value, _context: f"other {value}", "another value")


def make_dataset(**elements: object) -> Dataset:
    dataset = Dataset()
    for keyword, value in elements.items():
        setattr(dataset, keyword, value)
    return dataset


def apply_rules(
    dataset: Dataset,
    *default_rules: Rule,
    user_rules: Sequence[Rule] = (),
    handlers: Sequence[ElementAnonymizer] = (),
) -> None:
    Walker(Randomizer("rules"), handlers, RuleList(user_rules), RuleList(default_rules)).walk(dataset)


# ---- actions


@pytest.mark.parametrize("value", ["A", "", None, ["A", "B"], ["", "B"]])
def test_keep_leaves_the_value(value: object) -> None:
    dataset = make_dataset(OtherPatientIDs=value)
    expected = make_dataset(OtherPatientIDs=value)

    apply_rules(dataset, Rule(Keep(), "OtherPatientIDs"), Rule(Remove(), VR("LO")))

    assert dataset == expected


@pytest.mark.parametrize("value", ["A", "", None, ["A", "B"]])
def test_remove_removes_the_element(value: object) -> None:
    dataset = make_dataset(OtherPatientIDs=value)

    apply_rules(dataset, Rule(Remove(), "OtherPatientIDs"))

    assert "OtherPatientIDs" not in dataset


def test_remove_removes_a_sequence_without_visiting_its_items() -> None:
    item = make_dataset(PatientID="A")
    dataset = make_dataset(ReferencedStudySequence=[item])

    apply_rules(dataset, Rule(Remove(), "ReferencedStudySequence"), Rule(NEW, "PatientID"))

    assert "ReferencedStudySequence" not in dataset
    assert item.PatientID == "A"


@pytest.mark.parametrize("value", ["A", "", None, ["A", "B"]])
def test_empty_leaves_no_value(value: object) -> None:
    dataset = make_dataset(OtherPatientIDs=value)

    apply_rules(dataset, Rule(Empty(), "OtherPatientIDs"))

    assert dataset["OtherPatientIDs"].is_empty


def test_empty_leaves_a_sequence_with_no_items() -> None:
    dataset = make_dataset(ReferencedStudySequence=[make_dataset(PatientID="A")])

    apply_rules(dataset, Rule(Empty(), "ReferencedStudySequence"))

    assert "ReferencedStudySequence" in dataset
    assert len(dataset.ReferencedStudySequence) == 0


def test_empty_leaves_no_value_in_a_numeric_element() -> None:
    dataset = make_dataset(Rows=512)

    apply_rules(dataset, Rule(Empty(), "Rows"))

    assert dataset["Rows"].is_empty


@pytest.mark.parametrize(
    ("value", "expected"),
    [("A", "new A"), ("", ""), (["A", "B"], ["new A", "new B"]), (["", "B"], ["", "new B"])],
)
def test_replace_replaces_each_value_that_is_not_empty(value: object, expected: object) -> None:
    dataset = make_dataset(OtherPatientIDs=value)

    apply_rules(dataset, Rule(NEW, "OtherPatientIDs"))

    assert dataset.OtherPatientIDs == expected


@pytest.mark.parametrize("value", ["", None, b"", []])
def test_replacer_is_not_called_for_an_empty_element(value: object) -> None:
    def fail(_value: object, _context: Context) -> object:
        pytest.fail("called for an empty element")

    dataset = make_dataset(PatientID=value)

    apply_rules(dataset, Rule(Replace(fail, "nothing"), "PatientID"))

    assert dataset["PatientID"].is_empty


@pytest.mark.parametrize(("value", "expected"), [(0, 7), ([0, 5], [7, 7])])
def test_replace_does_not_mistake_zero_for_an_empty_value(value: object, expected: object) -> None:
    dataset = Dataset()
    dataset.add_new(0x00280010, "US", value)

    apply_rules(dataset, Rule(Replace(lambda _value, _context: 7, "7"), "0028,0010"))

    assert dataset[0x00280010].value == expected


def test_replacer_can_use_the_randomizer() -> None:
    dataset = make_dataset(PatientID="A")

    def new_id(value: str, context: Context) -> str:
        return str(context.randomizer.to_int(value) % 10**12)

    apply_rules(dataset, Rule(Replace(new_id, "an ID"), "PatientID"))

    assert dataset.PatientID == str(Randomizer("rules").to_int("A") % 10**12)


@pytest.mark.parametrize("items", [[], [make_dataset(PatientID="A")]], ids=["empty", "one item"])
def test_replace_refuses_a_sequence(items: list[Dataset]) -> None:
    dataset = make_dataset(ReferencedStudySequence=items)

    with pytest.raises(TypeError, match="Replace cannot be applied to a sequence"):
        apply_rules(dataset, Rule(NEW, "ReferencedStudySequence"))


def test_anonymize_items_with_no_rules_keeps_a_sequence_and_applies_the_usual_rules_inside() -> None:
    dataset = make_dataset(ReferencedStudySequence=[make_dataset(PatientID="A")])

    apply_rules(
        dataset,
        Rule(AnonymizeItems(), "ReferencedStudySequence"),
        Rule(Remove(), "ReferencedStudySequence"),
        Rule(NEW, "PatientID"),
    )

    assert dataset.ReferencedStudySequence[0].PatientID == "new A"


@pytest.mark.parametrize("value", ["A", ["A", "B"], "", None])
def test_anonymize_items_refuses_an_element_that_is_not_a_sequence(value: object) -> None:
    dataset = make_dataset(OtherPatientIDs=value)

    with pytest.raises(TypeError, match="AnonymizeItems can be applied only to a sequence"):
        apply_rules(dataset, Rule(AnonymizeItems(), "OtherPatientIDs"))


# ---- which rule applies


@pytest.mark.parametrize("first", ["PatientName", "0010,0010", "0010,xxxx", VR("PN")])
@pytest.mark.parametrize("second", ["PatientName", "0010,0010", "0010,xxxx", VR("PN")])
def test_first_matching_rule_wins(first: str | Selector, second: str | Selector) -> None:
    dataset = make_dataset(PatientName="A")

    apply_rules(dataset, Rule(NEW, first), Rule(OTHER, second))

    assert dataset.PatientName == "new A"


@pytest.mark.parametrize("other", ["0031,1001", "0031,xxxx", VR("LO")])
def test_first_matching_rule_wins_for_a_private_element(other: str | Selector) -> None:
    for rules, expected in [
        ([Rule(NEW, PRIVATE), Rule(OTHER, other)], "new A"),
        ([Rule(OTHER, other), Rule(NEW, PRIVATE)], "other A"),
    ]:
        dataset = Dataset()
        dataset.add_new(0x00311001, "LO", "A")

        apply_rules(dataset, *rules)

        assert dataset[0x00311001].value == expected


def test_rule_applies_to_everything_that_any_of_its_selectors_matches() -> None:
    dataset = make_dataset(PatientID="A", PatientName="B", StudyID="C")

    apply_rules(dataset, Rule(NEW, "PatientID", VR("PN")))

    assert (dataset.PatientID, dataset.PatientName, dataset.StudyID) == ("new A", "new B", "C")


def test_element_that_no_rule_matches_is_kept_and_its_items_are_anonymized() -> None:
    inner = make_dataset(PatientID="A", StudyID="B")
    dataset = make_dataset(ReferencedStudySequence=[make_dataset(ReferencedSeriesSequence=[inner])])

    apply_rules(dataset, Rule(NEW, "PatientID"))

    assert (inner.PatientID, inner.StudyID) == ("new A", "B")


def test_items_of_a_kept_sequence_are_still_anonymized() -> None:
    item = make_dataset(PatientID="A")
    dataset = make_dataset(ReferencedStudySequence=[item])

    apply_rules(dataset, Rule(Keep(), "ReferencedStudySequence"), Rule(NEW, "PatientID"))

    assert item.PatientID == "new A"


def test_user_rule_wins_over_rules_for_items_which_win_over_default_rules() -> None:
    item = make_dataset(CodeValue="A", CodeMeaning="B", CodingSchemeDesignator="C")
    dataset = make_dataset(PersonIdentificationCodeSequence=[item])
    default = Replace(lambda value, _context: f"default {value}", "a default value")

    apply_rules(
        dataset,
        Rule(AnonymizeItems(Rule(NEW, "CodeValue", "CodeMeaning")), "PersonIdentificationCodeSequence"),
        Rule(default, "CodeValue", "CodeMeaning", "CodingSchemeDesignator"),
        user_rules=[Rule(Keep(), "CodeMeaning")],
    )

    assert (item.CodeValue, item.CodeMeaning, item.CodingSchemeDesignator) == ("new A", "B", "default C")


def test_rules_for_items_apply_in_that_sequence_at_any_depth_and_nowhere_else() -> None:
    nested = make_dataset(CodeValue="A")
    item = make_dataset(CodeValue="B", EquivalentCodeSequence=[nested])
    # This sequence comes after PersonIdentificationCodeSequence in the dataset, and the other before it.
    later, earlier = make_dataset(CodeValue="C"), make_dataset(CodeValue="D")
    dataset = make_dataset(
        CodeValue="E",
        AnatomicRegionSequence=[earlier],
        PersonIdentificationCodeSequence=[item],
        ConceptNameCodeSequence=[later],
    )

    apply_rules(dataset, Rule(AnonymizeItems(Rule(NEW, "CodeValue")), "PersonIdentificationCodeSequence"))

    assert (item.CodeValue, nested.CodeValue) == ("new B", "new A")
    assert (dataset.CodeValue, earlier.CodeValue, later.CodeValue) == ("E", "D", "C")


def test_innermost_rules_for_items_come_first() -> None:
    inner = make_dataset(CodeValue="A", CodeMeaning="B")
    outer = make_dataset(CodeValue="C", CodeMeaning="D", EquivalentCodeSequence=[inner])
    dataset = make_dataset(PersonIdentificationCodeSequence=[outer])

    apply_rules(
        dataset,
        Rule(AnonymizeItems(Rule(OTHER, "CodeValue", "CodeMeaning")), "PersonIdentificationCodeSequence"),
        Rule(AnonymizeItems(Rule(NEW, "CodeValue")), "EquivalentCodeSequence"),
    )

    assert (inner.CodeValue, inner.CodeMeaning) == ("new A", "other B")
    assert (outer.CodeValue, outer.CodeMeaning) == ("other C", "other D")


class Handler(ElementAnonymizer):
    def __init__(self, keyword: str, *, handles: bool) -> None:  # noqa: D107
        self.keyword = keyword
        self.handles = handles
        self.offered: list[str] = []

    def __call__(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        self.offered.append(data_element.keyword)
        return self.handles and data_element.keyword == self.keyword

    def describe_actions(self) -> Iterator[str]:
        yield "Handle"


def test_element_that_a_handler_takes_is_not_offered_to_later_handlers_or_rules() -> None:
    dataset = make_dataset(PatientID="A", StudyID="B")
    first, second = Handler("PatientID", handles=True), Handler("PatientID", handles=True)

    apply_rules(dataset, handlers=[first, second], user_rules=[Rule(NEW, "PatientID", "StudyID")])

    assert (dataset.PatientID, dataset.StudyID) == ("A", "new B")
    assert (first.offered, second.offered) == (["PatientID", "StudyID"], ["StudyID"])


def test_element_that_no_handler_takes_gets_the_rules() -> None:
    dataset = make_dataset(PatientID="A")

    apply_rules(dataset, Rule(NEW, "PatientID"), handlers=[Handler("PatientID", handles=False)])

    assert dataset.PatientID == "new A"


def test_error_says_which_element_failed() -> None:
    def fail(_value: object, _context: Context) -> object:
        message = "no"
        raise ValueError(message)

    dataset = make_dataset(ReferencedStudySequence=[make_dataset(PatientID="A")])

    with pytest.raises(ValueError, match=r"\(0008,1110\)[\s\S]*\(0010,0020\)"):
        apply_rules(dataset, Rule(Replace(fail, "nothing"), "PatientID"))


def test_context_does_not_show_the_dataset() -> None:
    context = Context(Randomizer("rules"), make_dataset(PatientName="SMITH^JOHN"))

    assert "SMITH" not in repr(context)


# ---- descriptions


@pytest.mark.parametrize(
    ("action", "description"),
    [
        (Keep(), "Keep PatientID unchanged"),
        (Remove(), "Remove PatientID"),
        (Empty(), "Empty PatientID"),
        (NEW, "Replace PatientID with a new value"),
        (AnonymizeItems(), "Keep PatientID, and anonymize its items"),
        (
            AnonymizeItems(Rule(NEW, "CodeValue"), Rule(Remove(), VR("PN"))),
            "Keep PatientID, and anonymize its items: Replace CodeValue with a new value; Remove all PN elements",
        ),
    ],
)
def test_action_describes_itself(action: Action, description: str) -> None:
    assert list(RuleList([Rule(action, "PatientID")]).describe()) == [description]


def test_rule_is_described_once_for_each_selector() -> None:
    rules = RuleList([Rule(Remove(), "PatientID", "60xx,3000", VR("PN"), PRIVATE)])

    assert list(rules.describe()) == [
        "Remove PatientID",
        "Remove 60xx,3000",
        "Remove all PN elements",
        "Remove all private attributes",
    ]


def test_rule_with_a_heading_is_described_in_one_line() -> None:
    rules = RuleList(
        [Rule(Keep(), "PatientID"), Rule(Remove(), "PatientID", "StudyID", "0031,1001", heading="Remove these")]
    )

    assert list(rules.describe()) == ["Keep PatientID unchanged", "Remove these: StudyID, 0031,1001"]


@pytest.mark.parametrize("selector", ["PatientName", "0010,xxxx", VR("PN")])
def test_attribute_that_an_earlier_rule_covers_is_not_described(selector: str | Selector) -> None:
    rules = RuleList([Rule(Keep(), selector), Rule(NEW, "PatientName"), Rule(OTHER, "PatientName", heading="Others")])

    assert len(list(rules.describe())) == 1


def test_private_tag_that_an_earlier_rule_covers_is_not_described() -> None:
    rules = RuleList([Rule(Keep(), PRIVATE), Rule(Remove(), "0031,1001"), Rule(Remove(), PRIVATE)])

    assert list(rules.describe()) == ["Keep all private attributes unchanged"]


def test_attributes_that_an_earlier_rule_only_partly_covers_are_described() -> None:
    rules = RuleList([Rule(Keep(), "PatientName"), Rule(Remove(), "0010,xxxx"), Rule(NEW, VR("PN"))])

    assert list(rules.describe()) == [
        "Keep PatientName unchanged",
        "Remove 0010,xxxx",
        "Replace all PN elements with a new value",
    ]


class Everything:
    def matches(self, dataset: Dataset, data_element: DataElement) -> bool:  # noqa: ARG002
        return True

    def __str__(self) -> str:  # noqa: D105
        return "everything"


def test_attribute_that_an_earlier_custom_selector_matches_is_described() -> None:
    # A custom selector can depend on values, so nothing says which attributes it covers in every object.
    selector = Everything()
    rules = RuleList([Rule(Keep(), selector), Rule(Remove(), "PatientID"), Rule(Empty(), selector)])

    assert list(rules.describe()) == ["Keep everything unchanged", "Remove PatientID"]
