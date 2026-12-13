# 11. Tag patterns and creator-based private tag matching in --keep

Status: Proposed

Date: 2026-12-13

## Context

`--keep` (and `ValueKeeper`) names one attribute, by keyword or as `gggg,eeee`. Two things users ask for do not fit.

- **A range of tags.** The standard has repeating groups, written with `x` for any hex digit: `(60xx,3000)`, `(50xx,xxxx)` (PS3.5 section 7.6). Keeping all overlays or a block of tags takes one entry per tag today.
- **A private attribute whose tag changes.** A private element sits in a block that its creator reserved, and the block number can differ from file to file and from sequence item to item (PS3.5 section 7.8.1). `--keep 0029,1008` keeps whatever happens to be there, which may belong to another creator in the next file. ADR-0004 gives `--keep-private-creator` for a whole creator, and `--keep` stays exact for private tags, so the user must also keep the creator element or the kept element is orphaned.

A notation that serves both, and that other software already uses, saves users from inventing their own.

Conventions found:

| Convention | Where | Used here |
|---|---|---|
| `x` for any hex digit: `(60xx,3000)` | DICOM PS3.5 section 7.6 and PS3.6 | Yes |
| Parentheses around a tag: `(gggg,eeee)` | DICOM, DicomEdit, DCMTK | Accepted, optional |
| `(gggg,{creator}ee)` and `XX` for the whole block: `retainPrivateTags["(0029,{SIEMENS MEDCOM HEADER2}XX)"]` | XNAT DicomEdit 6 | Yes |
| Item numbers in `[n]`: `(0008,1111)[0]` | DicomEdit, `dcmodify` | Why braces are used, not brackets |

## Options considered

1. **Keep exact tags only.** No work. Ranges and private blocks stay clumsy and fragile.
2. **Wildcards only.** Fixes ranges. A private block is still addressed by a tag that varies between files.
3. **Wildcards and a creator form, in one notation.** One syntax, resolved per file and per sequence item.
4. **A separate option for the creator form** (for example `--keep-private-element`). Two ways to name an attribute, to document and keep consistent.

## Decision

Option 3. A `--keep` value is a keyword, or a tag pattern. Parentheses around a pattern are accepted and ignored.

| Form | Example | Matches |
|---|---|---|
| Exact tag | `0010,0010` | That tag, as today |
| Wildcard tag | `0005,10xx`, `60xx,3000`, `0029,xxxx` | Any tag in which each `x` stands for one hex digit |
| Private, by creator | `0029,{SIEMENS CSA HEADER}08` | The element at offset `08` in the block that creator reserved in group `0029` |
| Whole creator block | `0029,{SIEMENS CSA HEADER}xx` | Every element in that block |
| Creator in any group | `xxxx,{SIEMENS CSA HEADER}xx` | The same, in every group that has it |

- **Digits and wildcards** are case-insensitive. Messages and `--what-if` write hex digits in upper case and the wildcard as a lower-case `x`, as the standard does.
- **A wildcard** stands for exactly one hex digit, may appear anywhere in the group or the element, including the offset of the creator form (`1x`), and is not accepted in a keyword. There are no ranges: aligned ranges are what `x` expresses, and any other range is repeated `--keep`.
- **Plain wildcards match by tag only.** `0029,10xx` keeps whatever is in that block in each file, whoever owns it. The documentation says so and points to the creator form.
- **The creator form** resolves per file and per sequence item. The handler is called with the dataset that holds the element, which for a nested element is the sequence item. For a private element `(gggg,bbee)` it reads the creator at `(gggg,00bb)` in that same dataset. The creator matches by the rules of ADR-0004: leading and trailing spaces are not significant, the comparison is case-sensitive, and the name is an exact string.
- **Braces, not brackets.** `[n]` is the item number in DicomEdit and `dcmodify`. The offset is always the last two characters, so the pattern is parsed from the end, and a creator name may itself contain `{`, `}` or commas. A creator name with spaces needs quoting on any command line, so braces add no new burden.
- **The creator form keeps its creator element.** The form names the creator, so the element `(gggg,00bb)` that holds it is kept. This is also needed for correctness: private attributes are removed by default (ADR-0004) and a creator element removed during the walk would orphan the elements kept after it. This does not change ADR-0004 for plain tags: `--keep 0029,0008` stays exact, and the user must also keep `0029,0010`.
- **`--keep-private-creator NAME`** (ADR-0004) stays as the convenient flag and means `--keep "xxxx,{NAME}xx"`, so the two cannot drift apart.
- **A pattern that matches nothing** is not an error, as in ADR-0004.
- **The parser returns a structured pattern** (a group pattern, an optional creator, an element pattern), not just a predicate, so later features can reuse it.
- **`ValueKeeper`** (ADR-0009) accepts the same strings, so the API and the command line agree.

**Phasing.** The notation ships in two steps, so that 1.0 takes on only the part that is settled.

- **1.0:** exact tags and the `x` wildcard (#240), and `--keep-private-creator NAME` as its own option (#239). The default is planned to remove overlays and curves with `--keep` as the way to keep them, and `--keep 60xx,3000` is what keeps every overlay bitmap.
- **1.x:** the creator form `{...}`, the automatic keeping of its creator element, and the definition of `--keep-private-creator NAME` as `--keep "xxxx,{NAME}xx"`. Until then the flag has its own implementation, with the same rules.

**Not decided here.** Declaring the VR of a private attribute in an implicit-VR file, as a way to process it under `--allow-private`, is not part of this ADR. The notation could carry it, for example as a suffix `=PN`, because the pattern is parsed from the end. It is left to a later decision for these reasons:

- Knowing a VR is not safety. The riskiest private content is free text or opaque data (`LO`, `LT`, `OB`), which a VR does not protect. The Siemens CSA header is an example.
- A wrong declaration corrupts values (a `DA` rule on something that is not a date), and a creator and an offset do not identify a software version.
- Private sequences whose content is read as `UN` are not walked, and handling them needs more than scalar conversion.
- If it comes, it belongs in the 1.x configuration file as a per-pattern action, with a failing file when a declared VR cannot decode.

## Consequences

- Input that raised `TagError` (a pattern) is accepted. Under ADR-0002 this is additive, so a meso change, and release-noted under "New".
- `--keep` can keep a range or a creator's attributes with one entry, and the kept private elements stay interpretable.
- Plain wildcards on private tags are fragile across files, and the documentation says to prefer the creator form.
- The creator form needs a creator lookup per private element visited, only while a creator pattern is configured.
- `--what-if` and the README list the patterns as given, normalised as above.
- The notation is public API (ADR-0009), through the command line and `ValueKeeper`.
- Tests cover exact, wildcard and creator matches, a creator whose block differs between two files, a creator inside a sequence item, the creator element kept automatically, and a pattern that matches nothing.
