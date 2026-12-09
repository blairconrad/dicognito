# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Check that a pull request's effort label and the release notes heading agree.

Usage: effver.py check --tag TAG --labels LABEL[,LABEL...] --release-notes PATH
"""

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

EFFORTS = ("micro", "meso", "macro")
LABEL_PREFIX = "effver:"

_VERSION_PREFIX = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_DEV_SUFFIX = re.compile(r"\.dev\d+$")


def parse_version(text: str) -> tuple[int, int, int]:
    """Return the major, minor and micro numbers at the start of text, ignoring any suffix such as .dev0."""
    match = _VERSION_PREFIX.match(text)
    if not match:
        message = f"Not a version: {text!r}"
        raise ValueError(message)
    major, minor, micro = (int(part) for part in match.groups())
    return major, minor, micro


def bump(version: str, effort: str) -> str:
    """Return the lowest version that a change of the given effort allows after version."""
    major, minor, micro = parse_version(version)
    if effort == "macro" and major > 0:
        return f"{major + 1}.0.0"
    if effort in ("macro", "meso"):
        return f"{major}.{minor + 1}.0"
    if effort == "micro":
        return f"{major}.{minor}.{micro + 1}"
    message = f"Unknown effort: {effort!r}"
    raise ValueError(message)


def top_heading(release_notes: str) -> str | None:
    """Return the text of the first "## " heading, which is where dicognito takes its version from."""
    for line in release_notes.splitlines():
        if line.startswith("## "):
            return line[3:].strip()
    return None


def find_problems(tag: str, labels: Sequence[str], release_notes: str) -> list[str]:
    """Return a description of each way the labels and release notes heading fail to cover a change after tag."""
    efforts = [label[len(LABEL_PREFIX) :] for label in labels if label.startswith(LABEL_PREFIX)]
    if len(efforts) != 1 or efforts[0] not in EFFORTS:
        choices = ", ".join(LABEL_PREFIX + effort for effort in EFFORTS)
        return [f"A maintainer must apply exactly one of: {choices}. Found: {', '.join(efforts) or 'none'}."]

    heading = top_heading(release_notes)
    if heading is None:
        return ["release_notes.md has no '## ' heading."]

    required = bump(tag, efforts[0])
    new_heading = f"## {required}.dev0"
    if parse_version(heading) < parse_version(required):
        if parse_version(heading) <= parse_version(tag):
            message = (
                f"A {efforts[0]} change after {tag} needs a new release. "
                f"Add '{new_heading}' above '## {heading}' in release_notes.md, with this change's notes under it."
            )
        else:
            message = (
                f"A {efforts[0]} change after {tag} needs at least {required}, "
                f"but the top heading of release_notes.md is '## {heading}'. Change it to '{new_heading}'."
            )
        return [message]

    if not _DEV_SUFFIX.search(heading):
        message = (
            f"The top heading of release_notes.md is '## {heading}', which looks like a release. "
            f"Until a release is tagged it must be a development version such as '{new_heading}'."
        )
        return [message]
    return []


def main(args: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    check = subcommands.add_parser(
        "check", help="Check a pull request's effort label against the release notes heading."
    )
    check.add_argument("--tag", required=True, help="The latest release tag reachable from the pull request.")
    check.add_argument("--labels", required=True, help="The pull request's labels, comma-separated; may be empty.")
    check.add_argument("--release-notes", required=True, type=Path)
    parsed = parser.parse_args(args)

    labels = [label for label in parsed.labels.split(",") if label]
    release_notes = parsed.release_notes.read_text(encoding="utf-8")
    problems = find_problems(parsed.tag, labels, release_notes)

    for problem in problems:
        print(problem)
    if not problems:
        print(
            f"OK: '## {top_heading(release_notes)}' covers the change labelled {', '.join(labels)} after {parsed.tag}."
        )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
