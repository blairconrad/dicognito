import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "release_version", Path(__file__).parent.parent / "tools" / "release-version.py"
)
assert _spec is not None
assert _spec.loader is not None
release_version = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release_version)

UNRELEASED_SECTION = "### Fixed\n\n- Something\n\n## 0.19.1\n\n### Fixed\n\n- Something else\n"


def test_dev_heading_is_renamed_to_the_release_version():
    notes = f"## 0.20.0.dev0\n\n{UNRELEASED_SECTION}"

    assert release_version.with_release_heading(notes, "0.20.0") == f"## 0.20.0\n\n{UNRELEASED_SECTION}"


def test_release_heading_is_added_when_there_is_no_dev_heading():
    assert release_version.with_release_heading(UNRELEASED_SECTION, "0.19.2") == f"## 0.19.2\n\n{UNRELEASED_SECTION}"


def test_default_version_is_the_dev_heading_without_its_suffix():
    assert release_version.default_version(f"## 0.20.0.dev3\n\n{UNRELEASED_SECTION}") == "0.20.0"


def test_default_version_requires_a_dev_heading():
    with pytest.raises(Exception, match="dev"):
        release_version.default_version(UNRELEASED_SECTION)
