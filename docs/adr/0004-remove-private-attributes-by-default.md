# 4. Remove private attributes by default, with a keep list by private creator

Status: Accepted

Date: 2026-12-05

> Amended 2026-12-28 by [ADR-0013](0013-rules-and-walker.md):
>
> - A kept private sequence is kept whole.
>   The standard attributes in its items are not anonymized, and private attributes in its items are kept whichever creator they belong to.
>   The rule below that the keep list applies inside every sequence item still holds for every other sequence.
> - `Anonymizer` no longer has an argument that matches `--keep-private`.
>   In Python, `Rule(Keep(), PRIVATE)` keeps every private attribute, and `Rule(Keep(), "xxxx,{NAME}xx")` keeps one creator's.

## Context

dicognito keeps private attributes. A private attribute can carry anything its vendor chose to put there, including patient names, identifiers, dates, accession numbers and free text, and dicognito knows nothing about the meaning of any of them. A file that has been through dicognito can therefore still identify its patient, while its `DeidentificationMethod` says it has been anonymized.

Some users keep private attributes on purpose. Test data for a viewer or a post-processing pipeline often needs vendor tags such as `SIEMENS CSA HEADER` to behave like real data.

A private attribute is identified by a private creator. An element such as `(0029,0010)` whose value is `SIEMENS CSA HEADER` reserves the block `(0029,10xx)`, and the elements in that block belong to that creator. The block a creator gets can differ from file to file, so a tag alone does not identify what an element means.

## Options considered

1. **Keep private attributes** (today). Nothing changes for users who depend on vendor tags. Every file carries whatever identifying data its vendor wrote, and the README has to warn about it.
2. **Remove private attributes by default, with one switch to keep all of them.** Safe by default. A user who needs one vendor's tags has to keep every other vendor's too.
3. **Remove private attributes by default, with a switch to keep all of them and a keep list by private creator.** Safe by default, and a user who needs `SIEMENS CSA HEADER` can keep exactly that. The cost is a second option and the rules for it below.

## Decision

Option 3.

- **Default**: private attributes are removed, including the private creator elements, at every level of nesting.
- **`--keep-private`** (and the matching API argument) keeps every private attribute and every private creator element, unchanged.
- **`--keep-private-creator NAME`**, which may be repeated, keeps the private attributes reserved by the creator `NAME`, together with that creator's own element. Everything else private is still removed.

Rules for the keep list:

- **Matching**: a creator matches if its value equals `NAME` after removing leading and trailing spaces, which are not significant in a private creator's value representation (`LO`). The comparison is case-sensitive, because creator strings are identifiers, and `NAME` is an exact string, not a glob or a regular expression.
- **Groups**: a creator is matched in every private group in which it appears, so `--keep-private-creator "SIEMENS CSA HEADER"` keeps its block in each group that reserves one.
- **Creator element**: an allowed creator's element is always kept with its block, so that the kept elements remain interpretable.
- **Elements without a creator**: private elements with no creator element, or outside a reserved block, cannot be kept by creator. They are removed unless `--keep-private` is given.
- **Sequences**: the same rules apply inside every sequence item, and each item is judged by its own creator elements.
- **Both `--keep-private` and `--keep-private-creator` options given**: `--keep-private` wins, since it already keeps everything.
- **Unknown creator in `--keep-private-creator`**: a name that matches no creator in the input is not an error, because a keep list is usually written once and reused across inputs.

## Consequences

- The default output no longer contains private attributes. Users who relied on them must add `--keep-private` or `--keep-private-creator`. The release notes say so under "Output changes", with an example for each option.
- `--keep-private` and `--keep-private-creator` become part of the command-line and API contract that 1.0 declares stable.
- Kept private elements are not processed, in either transfer syntax: private PN, DA and UI values stay as they are, and a private UI that refers to another object keeps its original UID. Today dicognito changes private PN, DA and UI elements in explicit-VR files and leaves them in implicit-VR files, where they are read as `UN`. Processing only some kept elements, depending on how the file was encoded, would suggest a protection that is not there. Handling them consistently needs the VR of every private element, which is a separate decision.
- The user documentation states that `--keep-private` and `--keep-private-creator` hand the responsibility for those attributes back to the user, and the release notes say that explicit-VR files with kept private elements are no longer processed.
