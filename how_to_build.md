# How to build

## Prerequisites

Ensure that the following are installed:

* [uv](https://docs.astral.sh/uv/#uv)

## Building

From a command prompt in the root of the repo, run

```powershell
uv run duty ci
```

This runs the formatting, style, type, and test checks, as is done on the continuous integration server.
It's the best way to ensure that any changes you make will work on the server.
The tests will be run on the lowest supported python version.
If you wish to run with a particular Python version, use uv's `--python` flag to select it:

```powershell
uv run --python 3.15 duty ci
```

Other duties run individual steps or fix problems.
List them with

```powershell
uv run duty --list
```

For example, `uv run duty fix` applies ruff fixes and formats the code, and `uv run duty check` runs every check except the tests.

## Updating the expected anonymization output

Two tests compare anonymization output with committed expected files.
`tests/test_seeded_output.py` anonymizes a rich dataset with a fixed seed and compares the result with `tests/seeded_output.expected.json`, which lists every element of the input and output with what anonymization did to it (changed, emptied, removed, added or kept) and its resulting value.
`tests/test_ps315_output.py` anonymizes a minimal dataset for each attribute of DICOM PS3.15 Table E.1-1 (listed in `tests/ps315_table_2024b.json`, a pinned copy of the DICOM 2024b table that the test never downloads), once with a populated value and once with an empty one, and compares the actions and values with `tests/ps315_output.expected.json`, which has one line per attribute.

When the output differs, the test writes it to a matching `.actual.json` file (for example `tests/seeded_output.actual.json`, ignored by git) and fails.
Compare the two files, for example with `code --diff tests/seeded_output.expected.json tests/seeded_output.actual.json`, and copy the intended changes into the `.expected.json` file, or run `uv run duty accept-output` to copy every `.actual.json` over its `.expected.json` if every change is intended.
The `.actual.json` file is deleted the next time the test passes.

Commit the updated expected files with the change that caused them, and describe the output change in the release notes.

## Labelling a pull request and the release notes heading

Every pull request needs exactly one of the labels `effver:micro`, `effver:meso` or `effver:macro`.
A maintainer applies it, because outside contributors cannot label their own pull requests; the pull request template asks for a best guess.
The labels follow the policy in the README's "Versioning and output stability" section: micro changes no output (except for input that previously failed to anonymize), meso changes output but not values that link objects, and macro may change anything.

The first `## ` heading of `src/dicognito/release_notes.md` is the package's version.
Between releases it is a development version such as `## 0.20.0.dev0`, so a build from source is never mistaken for a release.
The "Effort label" check on each pull request fails unless the heading is a development version at least as high as the label implies after the latest tag.
Below 1.0 a macro or meso change raises the middle number and a micro change raises the last one.
If the top heading is the released version, add a new `## X.Y.Z.dev0` heading above it, with this change's release notes under it.
If it is a development heading that is too low, change it.
To aim for a particular version, such as 1.0.0, set the heading to `## 1.0.0.dev0` by hand; the check accepts any higher heading.

To run the check locally:

```powershell
uv run tools/effver.py check --tag $(git describe --tags --abbrev=0) --labels effver:micro --release-notes src/dicognito/release_notes.md
```

## Releasing

`uv run tools/release-version.py` takes the version from the development heading, renames the heading to that version, and after confirmation commits, tags and pushes.
Pass a version (and optionally a base branch, for example `support/0.19`) to release something else.
