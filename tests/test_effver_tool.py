import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("effver", Path(__file__).parent.parent / "tools" / "effver.py")
assert _spec is not None
assert _spec.loader is not None
effver = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(effver)


@pytest.mark.parametrize(
    ("version", "effort", "expected"),
    [
        ("0.19.1", "micro", "0.19.2"),
        ("0.19.1", "meso", "0.20.0"),
        ("0.19.1", "macro", "0.20.0"),
        ("0.20.0", "macro", "0.21.0"),
        ("1.2.3", "micro", "1.2.4"),
        ("1.2.3", "meso", "1.3.0"),
        ("1.2.3", "macro", "2.0.0"),
        ("1.2.3.dev0", "micro", "1.2.4"),
    ],
)
def test_bump(version, effort, expected):
    assert effver.bump(version, effort) == expected


def notes(heading: str) -> str:
    return f"## {heading}\n\n### Fixed\n\n- Something\n\n## 0.19.1\n\n### Fixed\n\n- Something else\n"


def test_heading_that_reaches_the_required_version_is_accepted():
    assert effver.find_problems("0.19.1", ["effver:macro"], notes("0.20.0.dev0")) == []


def test_heading_above_the_required_version_is_accepted():
    assert effver.find_problems("0.19.1", ["effver:micro"], notes("1.0.0.dev0")) == []


def test_unrelated_labels_are_ignored():
    assert effver.find_problems("0.19.1", ["ready", "effver:micro", "bug"], notes("0.19.2.dev0")) == []


def test_dev_heading_below_the_required_version_is_rejected_with_a_request_to_change_it():
    problems = effver.find_problems("0.19.1", ["effver:macro"], notes("0.19.2.dev0"))

    assert len(problems) == 1
    assert "Change it to '## 0.20.0.dev0'" in problems[0]


def test_heading_for_the_released_version_is_rejected_with_a_request_to_add_a_heading_above_it():
    problems = effver.find_problems("0.19.1", ["effver:micro"], "## 0.19.1\n\n### Fixed\n")

    assert len(problems) == 1
    assert "Add '## 0.19.2.dev0' above '## 0.19.1'" in problems[0]


@pytest.mark.parametrize("heading", ["0.20.0", "1.0.0", "0.20.0rc1"])
def test_heading_that_reaches_the_required_version_but_is_not_a_dev_version_is_rejected(heading):
    problems = effver.find_problems("0.19.1", ["effver:macro"], notes(heading))

    assert len(problems) == 1
    assert "development version" in problems[0]


@pytest.mark.parametrize("labels", [[], ["ready"], ["effver:micro", "effver:macro"], ["effver:giant"]])
def test_anything_other_than_exactly_one_effort_label_is_rejected(labels):
    problems = effver.find_problems("0.19.1", labels, notes("0.20.0.dev0"))

    assert len(problems) == 1
    assert "effver:micro" in problems[0]


def test_release_notes_without_a_heading_are_rejected():
    assert effver.find_problems("0.19.1", ["effver:micro"], "### Fixed\n\n- Something\n") != []


@pytest.mark.parametrize(
    ("labels", "heading", "expected_exit_code"),
    [
        ("effver:macro,ready", "0.20.0.dev0", 0),
        ("", "0.20.0.dev0", 1),
        ("effver:macro", "0.19.2.dev0", 1),
    ],
)
def test_command_line_exit_code(tmp_path, capsys, labels, heading, expected_exit_code):
    release_notes = tmp_path / "release_notes.md"
    release_notes.write_text(notes(heading), encoding="utf-8")

    exit_code = effver.main(["check", "--tag", "0.19.1", "--labels", labels, "--release-notes", str(release_notes)])

    assert exit_code == expected_exit_code
    assert capsys.readouterr().out.startswith("OK" if expected_exit_code == 0 else "")
