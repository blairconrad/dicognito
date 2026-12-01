# 3. Generate person names from gender-neutral lists, independent of PatientSex

Status: Accepted

Date: 2026-12-01

## Context

`PNAnonymizer` builds every person name from three lists: surnames, and given names drawn from a female list, a male list, or the two combined. It reads `PatientSex` from the dataset that contains the element and uses the female list for `F`, the male list for `M` and the combined list otherwise. The lists are mostly US census names.

That makes a pseudonym depend on its surroundings. One referring physician, or one operator, who appears in objects for female patients, male patients and patients with no `PatientSex` becomes several different people. The same holds for one name inside a sequence item and at the top level of the same object. Fixing this needs a rule for which names are gendered, and the first draft of that rule (gender only the patient's own names) still gives a patient two pseudonyms when their objects disagree on, or omit, `PatientSex`.

The lists also fix what the output looks like. A viewer or worklist shows a mostly Anglophone set of names, and the female list contains entries such as `MICHAEL` and `JOHN`.

## Options considered

1. **Gender only the patient's own names** (`PatientName`, `OtherPatientNames`, `PatientBirthName`) by the top-level `PatientSex`, and use the combined list for every other name. A female patient never gets a male given name. A patient whose objects disagree on `PatientSex`, or omit it in some, gets two pseudonyms, and the female and male lists keep their small, mostly Anglophone vocabulary.
2. **One list of gender-neutral names for everything.** A name carries no information about sex, so `PatientSex` has no effect and a person has one pseudonym in every context. The cost is that the list must be built, and that a viewer shows no sex-typical name for a patient who is recorded as female or male.
3. **Keep gendering and derive the sex from other data**, such as `PatientSex` from another object of the same patient. Needs state across objects and still produces two pseudonyms when the data disagree.

## Decision

Option 2. `PNAnonymizer` no longer reads `PatientSex`. Every component of a generated name comes from lists that contain no gendered names:

- **Given names**, one list of about 1000, used for both the given and the middle name. A name qualifies when its minority-sex share in a large government statistic is at least 25%, or when it is documented as used for any gender in its culture of origin. Names that depend on a single source with no independent confirmation are reviewed by hand before they are accepted.
- **Surnames**, one list of about 1000 drawn from many cultures, with no region contributing more than about 15%. A surname qualifies only if one string is used for every gender in its culture. Where a surname has a gendered counterpart (Slavic `-ov`/`-ova`, Icelandic `-son`/`-dottir`, Greek genitive endings, Irish `O`/`NI`, and similar), both forms are left out.
- **Form**: upper case ASCII. Diacritics are folded to ASCII, and a hyphen or an apostrophe is allowed. Components are picked independently, so a name can combine cultures freely.
- **Order**: each list is stored in lexicographic order by code point (the C locale, which for these characters is plain ASCII order: apostrophe, hyphen, then `A` to `Z`), so a rebuild cannot reorder it.

The lists are generated from public statistics and from reviewed curated sources by a script that records, for every name, where it came from. The lists are then committed. Every name is a fact about the world and not creative content, and each source is named in the repository.

## Consequences

- One person has one pseudonym in every context: the same name gives the same pseudonym for female, male and unspecified patients, and at the top level or inside a sequence item. The patient's own names are no exception, so a test asserts that `PatientName` does not depend on `PatientSex`.
- A patient recorded as female or male can receive any given name from the list. This is intended, and is stated in the user documentation.
- The lists are part of the output contract ([ADR-0002](0002-intended-effort-versioning.md)). A name is chosen by its position in the list, found with the hash modulo the list's length. Adding, removing or reordering any name therefore changes the output for inputs unrelated to that name, even if the list keeps its length. Once this ships in 0.20.0, the lists, including their order, change only in a macro release.
- Every pseudonymized name differs from 0.19.x output for the same seed. This ships with the other output changes in 0.20.0 and is listed under "Output changes" in the release notes.
- `PatientSex` itself is handled as before: this decision only stops it from influencing the names.
- The lists move out of `pnanonymizer.py` into a data resource, which makes the module readable. The build script is committed in the repository's `tools/` directory, next to the release scripts, and is not part of the installed package. It writes a provenance table (name, list, source, evidence) that is committed with the lists.
- Tests check the format of every name, that there are no duplicates within or across lists, the exact list sizes, that no surname ends in a pattern that signals gender, and that each list is in code point order. The expected-output files `tests/seeded_output.expected.json` and `tests/ps315_output.expected.json` are regenerated once, by hand, when the lists land.
