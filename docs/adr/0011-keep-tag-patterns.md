# 11. Tag patterns and creator-based private tag matching in --keep

Status: Accepted

Date: 2026-12-13

> Amended 2026-12-28 by [ADR-0013](0013-rules-and-walker.md):
>
> - `ValueKeeper` is replaced by `Rule(Keep(), ...)`.
>   Every rule accepts the notation, whatever its action.
> - In a rule that removes, the creator form does not apply to the creator's own element.
>   In a rule with any other action, that element is kept unchanged.
> - A sequence that a `--keep` pattern matches is kept whole.

## Context

`--keep` (and `ValueKeeper`) names one attribute, by keyword or as `gggg,eeee`.
Two things users ask for do not fit.

- **A range of tags.**
  The standard has a repeating group, written with `xx` in the group number: `(60xx,3000)` (PS3.5 section 7.6).
  PS3.15 Table E.1-1 also writes the retired curve attributes as `(50xx,xxxx)`.
  Keeping all overlay bitmaps or a block of tags takes one entry per tag today.
- **A private attribute whose tag changes.**
  A private element sits in a block that its creator reserved, and the block number can differ from file to file and from sequence item to item (PS3.5 section 7.8.1).
  `--keep 0029,1008` keeps whatever happens to be there, which may belong to another creator in the next file.
  ADR-0004 gives `--keep-private-creator` for a whole creator, and `--keep` stays exact for private tags, so the user must also keep the creator element or the kept element is orphaned.

A notation that serves both, and that other software already uses, saves users from inventing their own.

Conventions found:

| Convention | Where | Used here |
|---|---|---|
| `xx` in a group number for a repeating group: `(60xx,3000)`, `(50xx,xxxx)` | DICOM PS3.5 section 7.6, PS3.15 Table E.1-1 | Yes |
| `x` or `X` for any hex digit, in the group or the element: `(0060,10XX)`, `(50xx,xxxx)` | XNAT DicomEdit 6 | Yes |
| `#` for any odd digit and `@` for any even digit: `(50x@,xxxx)` | XNAT DicomEdit 6 | No. The creator form is limited to odd groups instead |
| Parentheses around a tag: `(gggg,eeee)` | DICOM, DicomEdit, DCMTK `dcmodify` | Accepted, optional |
| `(ggg#,{creator}ee)` and `XX` for the whole block: `(0019,{SIEMENS MR HEADER}0C)`, `(0029,{SIEMENS MEDCOM HEADER}XX)` | XNAT DicomEdit 6 | Yes |

## Options considered

1. **Keep exact tags only.**
   No work.
   Ranges and private blocks stay clumsy and fragile.
2. **Wildcards only.**
   Fixes ranges.
   A private block is still addressed by a tag that varies between files.
3. **Wildcards and a creator form, in one notation.**
   One syntax, resolved per file and per sequence item.
4. **A separate option for the creator form** (for example `--keep-private-element`).
   Two ways to name an attribute, to document and keep consistent.

## Decision

Option 3.
A `--keep` value is a keyword, or a tag pattern.
Parentheses around a pattern are accepted and ignored.

| Form | Example | Matches |
|---|---|---|
| Exact tag | `0010,0010` | That tag, as today |
| Wildcard tag | `0005,10xx`, `60xx,3000`, `0029,xxxx` | Any tag in which each `x` stands for one hex digit |
| Private, by creator | `0029,{SIEMENS CSA HEADER}08` | The element at offset `08` in the block that creator reserved in group `0029` |
| Whole creator block | `0029,{SIEMENS CSA HEADER}xx` | Every element in that block |
| Creator in any group | `xxxx,{SIEMENS CSA HEADER}xx` | The same, in every group that has it |

- **Digits and wildcards** are case-insensitive.
  Lower-case hex digits, which `--keep` rejects today, are accepted.
  Descriptions, such as the one `--what-if` prints, write hex digits in upper case and the wildcard as a lower-case `x`, as the standard does.
  Error messages echo the pattern as given.
- **A wildcard** stands for exactly one hex digit, may appear anywhere in the group or the element, including the offset of the creator form (`1x`), and is not accepted in a keyword.
  There are no ranges: aligned ranges are what `x` expresses, and a range that `x` cannot express is written as several `--keep` options.
- **Plain wildcards match by tag only.**
  `0029,10xx` keeps whatever is in that block in each file, whoever owns it.
  The documentation says so and points to the creator form.
- **The creator form** resolves per file and per sequence item.
  The handler is called with the dataset that holds the element, which for a nested element is the sequence item.
  For a private element `(gggg,bbee)` it reads the creator at `(gggg,00bb)` in that same dataset.
  The creator matches by the rules of ADR-0004: the comparison is case-sensitive, the name is an exact string, and leading and trailing spaces are not significant in the value read from the file.
  The name in braces is not trimmed or case-folded, so a name with leading or trailing spaces matches nothing.
- **The creator form applies to private groups only.**
  A group pattern in a creator form matches odd groups only, so `xxxx,{SIEMENS CSA HEADER}xx` means every private group that has the creator.
  A group pattern that cannot match an odd group, because its last digit is a fixed even digit (`0028`, `00x8`), is an error.
- **Braces, not brackets.**
  Braces are DicomEdit's creator syntax.
  DicomEdit and `dcmodify` write sequence item numbers in brackets (`(0008,1111)[0]`), so brackets are left for that use, should dicognito ever address items.
  The offset is always the last two characters, so the pattern is parsed from the end, and a creator name may itself contain `{`, `}`, or commas.
  A creator name with spaces needs quoting on any command line, so braces add no new burden.
  A creator in brackets or parentheses (`0029[SIEMENS CSA HEADER]08`, `0029,(SIEMENS CSA HEADER)08`) is rejected with the same message as any other bad pattern.
- **The creator form keeps its creator element.**
  The form names the creator, so the element `(gggg,00bb)` that holds it is kept, even when no other element in the block matches.
  This is also needed for correctness: private attributes are removed by default (ADR-0004) and a creator element removed during the walk would orphan the elements kept after it.
  This does not change ADR-0004 for plain tags: `--keep 0029,0008` stays exact, and the user must also keep `0029,0010`.
- **`--keep-private-creator NAME`** (ADR-0004) stays as the convenient flag and means `--keep "xxxx,{NAME}xx"`.
- **A pattern that matches nothing** is not an error, as in ADR-0004.
- **The parser returns a structured pattern** (a group pattern, an optional creator, and an element pattern), not just a predicate, so later features can reuse it.
- **`ValueKeeper`** (ADR-0009) accepts the same strings, so the API and the command line agree.

**Scope.**
The whole notation ships in 1.0, so that the pre-1.0 changes to the default can rely on it.
ADR-0007 removes overlays and curves by default, with `--keep` as the way to keep them, and `--keep 60xx,3000` keeps every overlay bitmap.
Matching is built once, as a matcher that decides whether a pattern covers an element in its dataset.
Both `--keep` and `--keep-private-creator NAME` (ADR-0004) use it, so the flag cannot drift from the pattern it stands for.

**Not decided here.**
This ADR does not change how kept private elements are processed: as in ADR-0004, they are kept verbatim.

## Consequences

- Patterns and lower-case hex digits are new in 1.0 for users coming from 0.19, release-noted under "New".
  Input that raised `TagError` before is accepted, and no output that worked before changes.
- `--keep` can keep a range or a creator's attributes with one entry, and the kept private elements stay interpretable.
- Plain wildcards on private tags are fragile across files, and the documentation says to prefer the creator form.
- The creator form needs a creator lookup per private element visited, only while a creator pattern is configured.
- Anything dicognito prints about a pattern, such as the `--what-if` description of a `--keep`, uses the normalized form above.
  An error message echoes the pattern as given.
- A wildcard makes over-keeping easy: `0010,xxxx` keeps every patient attribute and `xxxx,xxxx` keeps everything.
  The documentation says that what a pattern keeps is the user's responsibility, as with `--keep-private`.
- The `TagError` message, the `ValueKeeper` documentation, and the `--keep` help text describe the notation.
- The notation is public API (ADR-0009), through the command line and `ValueKeeper`.
- Tests cover exact, wildcard, and creator matches, a creator whose block differs between two files, a creator inside a sequence item, the creator element kept automatically, and a pattern that matches nothing.
