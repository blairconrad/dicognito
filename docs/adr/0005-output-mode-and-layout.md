# 5. Choose the output mode explicitly, and let the output layout follow the source

Status: Accepted

Date: 2026-12-07

## Context

dicognito has two output modes. `--in-place` overwrites each source file. `--output-directory` writes a flat directory and names each file after the object's new SOP Instance UID. Giving neither option logs a warning and then anonymizes in place; the 0.15.0 release notes say that a future release will require one of the two.

Three problems come from this.

- **Overwriting by accident.** A user who forgets both options changes the sources. The same user, after a run that failed part-way through a tree, can run `--in-place` again and anonymize the files that already succeeded a second time, with nothing to say which ones they were.
- **A flat directory loses the source's layout.** A DICOM media set has a DICOMDIR whose `ReferencedFileID` values give the path of each instance. Flat output does not match those values. Copying the source paths instead is not safe, because directory and file names can themselves carry patient data.
- **Two objects can get the same output name.** Two inputs with the same SOP Instance UID (a copied file, or the same instance exported twice) get the same new UID, so the second file overwrites the first. With dicognito 0.19.1, the same instance in two folders gave one output file, and nothing was logged.

Anonymizing a DICOMDIR also needs more than a new layout: its `ReferencedSOPClassUIDInFile` and `ReferencedTransferSyntaxUIDInFile` values are wrongly replaced today (#221), and whether its directory record offsets stay valid after UIDs change length has not been checked.

## Options considered

For the output mode:

1. **Keep the warning and the in-place default** (today). Nothing changes for existing scripts. A forgotten option still overwrites the sources.
2. **Require `--in-place` or `--output-directory`.** Giving neither is a usage error. Scripts that rely on the default break once, with a clear message that says what to add.
3. **Remove `--in-place`.** Only `--output-directory` remains. Safest, but `--in-place` is today the only mode that keeps the source's layout, and replacing it needs a new layout first.

For the layout of `--output-directory`:

1. **Flat only** (today). Simple and independent of the source. It breaks a media set.
2. **Always write a DICOMDIR media set**, using pydicom's `FileSet` to assign names. The names (`PT000000\ST000000\SE000000\IM000000`) carry no patient data, but they are positions among siblings, so only the whole path is unique. Every instance needs a Part 10 file meta, a SOP Instance UID and the Study Date, Study Time and Study ID attributes, so headerless or incomplete objects could not be written, and extensionless names break workflows that glob `*.dcm`. `FileSet` does not remove collisions either: it keys instances by SOP Instance UID and returns the existing instance for a duplicate.
3. **Follow the source.** When the inputs include a DICOMDIR, write each instance at the path its `ReferencedFileID` gives and write an anonymized DICOMDIR. Otherwise write flat.

For a collision in the flat layout:

1. **Overwrite silently** (today). A patient's object can be lost without anyone knowing.
2. **Treat the second object as a failed file.** Do not write it, report it, and exit non-zero, like any other per-file failure.
3. **Write it under a modified name.** Nothing is lost, but the duplicate is hidden and dicognito invents a file name.

## Decision

- **Output mode**: option 2. Giving neither `--in-place`/`-i` nor `--output-directory`/`-o` is a usage error, and the message names both options. `--in-place` stays. This is in before 1.0, because it changes the command-line contract.
- **Layout (after 1.0)**: option 3, with two flags. `--dicomdir` writes a media set even when the source had none; `--no-dicomdir` writes flat even when the source had one. With neither, the end state is that the output follows the source (see Staging); until then it stays flat.
  - **Mirrored path**: each component of the `ReferencedFileID` is checked against the PS3.10 File ID pattern (short components of upper-case letters, digits and underscore). An instance whose path fails the check is written flat.
  - **`--dicomdir` without a source DICOMDIR**: needs the complete set of attributes that a DICOMDIR requires, so an object without them fails.
  - **Flag form**: a pair of flags (argparse's `BooleanOptionalAction`), not `--dicomdir[=VALUE]`, because an optional value would take a following source path as its value.
  - **`--in-place`**: unchanged. It keeps the source's layout, so a DICOMDIR is rewritten in place.
- **Staging**: following the source changes today's flat output for inputs that include a DICOMDIR, so it is a macro change (ADR-0002). It ships after 1.0 as the opt-in `--dicomdir`, with flat output still the default, and becomes the default at a later macro release. Nothing about the layout gates 1.0.
- **Collisions**: option 2, in the flat layout. A mirrored layout cannot collide, because the media set's paths are already unique. A file already in the output directory before the run is not covered by this decision.

## Consequences

- Scripts that rely on the in-place default stop working and must add `--in-place`. The release notes say so under "Changed", since no attribute's output changes, and the README examples always name a mode.
- The usage error becomes part of the command-line contract that 1.0 declares stable. The layout, `--dicomdir` and `--no-dicomdir` come after 1.0 and are additive, so they are not part of that contract. The default layout stays flat until the macro release that changes it.
- Collision handling adds failure handling and changes no output for valid input, so it can land in any release, with its test written when it does.
- Writing a DICOMDIR is not just a new layout. Before the mirrored layout is built, someone has to check the directory record offsets after UIDs change length, and whether `FileSet` rewrites them. The registry UID fix (#221) is a prerequisite for a correct DICOMDIR.
- `--dicomdir` as a way to create a media set from inputs that had none is a convenience, not a requirement. It can be dropped without affecting the rest.
