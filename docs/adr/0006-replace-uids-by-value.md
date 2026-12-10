# 6. Replace UIDs by what they hold, not by attribute

Status: Accepted

Date: 2026-12-10

## Context

dicognito replaces every attribute with VR UI except those whose keyword ends in `ClassUID` or is `TransferSyntaxUID`. The rule goes by the attribute, and it is wrong in both directions (#221).

- **DICOM-assigned UIDs are replaced.** About two dozen attributes hold DICOM-assigned UIDs (coding schemes, transfer syntaxes in lists and DICOMDIR records, SOP class lists, well-known frames of reference). The output no longer says what they said. In a DICOMDIR, every `ReferencedSOPClassUIDInFile` and `ReferencedTransferSyntaxUIDInFile` is replaced, so no record matches the class of its instance.
- **A UID that is not DICOM-assigned is kept because of its keyword.** `ManufacturerDeviceClassUID` ends in `ClassUID` and so is kept, although its value is manufacturer-assigned and PS3.15 says to replace it. `ImplementationClassUID` and vendor-defined SOP classes and transfer syntaxes are also kept because of their keywords. They say nothing about the patient, and replacing them would make the object uninterpretable.

Two other sources of "which UIDs change" exist, and neither is sufficient.

- **PS3.15 Table E.1-1** (committed under `tests/` as `ps315_table_2024b.json`). Of the 108 attributes with VR UI in pydicom 3.0.2, 56 are in the table and 52 are not. Of the 52, 22 are SOP class, transfer syntax and `ImplementationClassUID` attributes that should be kept. The other 30 are mostly identifiers that should be replaced when their value is not DICOM-assigned. Examples: `MultiFrameSourceSOPInstanceUID` (the instance from which a frame-extraction object's frames were taken), `SOPInstanceUIDOfConcatenationSource` (required when `ConcatenationUID`, which is in the table, is present), `RadiopharmaceuticalAdministrationEventUID`, `VolumeFrameOfReferenceUID` and `AssertionUID`. None of them is in the 2020 version of the table, the 2024b version, or the 2026e text of PS3.15 Chapter E, so this is not a lag in one edition.
- **The attribute's meaning**, by keyword. The substring rule that identifies the 22 (`SOPClass`, `TransferSyntax`, or `ImplementationClassUID` in the keyword) matches exactly those 22 in pydicom 3.0.2, but nothing keeps it matching when the dictionary grows.

A UID's value tells more than its attribute does. DICOM reserves the root `1.2.840.10008.` for UIDs it assigns. A value under that root is a constant that says nothing about a patient. pydicom's `UID.is_private` (a name this ADR does not use for UIDs, to keep it apart from private attributes) is exactly the test `uid[:14] != "1.2.840.10008."`, and it also recognises DICOM-assigned UIDs that are newer than pydicom's dictionary.

## Options considered

1. **Keep the keyword rule** (today). Nothing changes for users. DICOM-assigned UIDs keep being replaced, `ManufacturerDeviceClassUID` keeps being kept, and a DICOMDIR cannot be anonymized correctly.
2. **Follow Table E.1-1.** Replace the attributes it lists, keep the rest. The 30 identifiers above would be kept with their original values, so their values, which are not DICOM-assigned, stay in the output unchanged. They would also point at instances whose own UIDs have been replaced, so a reference such as `MultiFrameSourceSOPInstanceUID` would no longer resolve. The table must be shipped, refreshed with every DICOM edition, and says nothing about private elements.
3. **Table first, then a value test for the rest.** Replace what the table lists; for everything else, replace if the value is not under the DICOM root. It still needs a list for `ImplementationClassUID` and for vendor-defined SOP classes and transfer syntaxes, because they are not in the table. A table-listed attribute that holds a DICOM-assigned UID would be replaced although its value is a public constant, for example a well-known frame of reference (`1.2.840.10008.1.4.1.1`, the Talairach Brain Atlas, or `1.2.840.10008.1.4.3.3`, the IEC 61217 table top) in `FrameOfReferenceUID`.
4. **Replace by value, with a fixed keep-list of attributes.** Keep a value if it is DICOM-assigned, or if its attribute is on the keep-list; replace everything else.

## Decision

Option 4. For every value of every standard attribute with VR UI:

1. **Keep** it if the attribute is on the keep-list of SOP class, transfer syntax and `ImplementationClassUID` attributes.
2. **Keep** it if the value is under the DICOM root, that is, it starts with `1.2.840.10008.` (`not UID(value).is_private` in pydicom).
3. **Replace** it otherwise, as today, with a `2.25.…` UID derived from the value and the seed.

The rule applies to each value of a multi-valued attribute, so `SOPClassesInStudy` is judged item by item.

- **The keep-list** is a plain list of tags in the source, each with its keyword beside it for readers. The tags are written out and are not looked up from the keywords at import, so the rule behaves the same with whichever pydicom a user installs. It has 22 entries in pydicom 3.0.2: the attributes whose keyword contains `SOPClass` or `TransferSyntax`, and `ImplementationClassUID`. It matters only for values that are not DICOM-assigned (vendor-defined SOP classes, vendor-defined transfer syntaxes, `ImplementationClassUID`), since DICOM-assigned values are kept by rule 2. It is not derived from substrings at run time.
- **`ManufacturerDeviceClassUID`** is not on the keep-list and its values are manufacturer-assigned, so it is replaced, as Table E.1-1 requires. Replacement is deterministic per seed, so files from the same device class still share one value.
- **Private attributes** are out of scope at this time. ADR-0004 removes them by default, and kept private elements are not processed, whatever their VR.
- **Drift test.** A test checks that the keep-list equals the substring rule applied to the installed pydicom dictionary, that every keyword on it exists in the dictionary, that no attribute on it is listed in Table E.1-1, and that a checked-in golden file, in the style of `ps315_output.expected.json`, classifies every UI attribute as "keep any value" or "replace if it's not under the DICOM root". A pydicom upgrade that adds an attribute then fails the test and forces a decision. The test only sees the pydicom version it runs against, so it runs against both the lowest version dicognito allows and the latest one.
- **The table** stays a test oracle. A UID attribute it lists must come out changed, unless its value is DICOM-assigned.
- **Fixture.** The DICOMDIR test uses pydicom's `dicomdirtests` set, a DICOMDIR and the 31 files it references, so no fixture needs to be added. After anonymizing it in place, every record must still point to its instance's new `SOPInstanceUID`, and every `ReferencedSOPClassUIDInFile` and `ReferencedTransferSyntaxUIDInFile` must be unchanged. Other problems with anonymizing a DICOMDIR (file IDs, directory record offsets) are out of scope here.

## Consequences

- Output changes for every input that has a UI attribute holding a DICOM-assigned UID outside the old keep rule, and for `ManufacturerDeviceClassUID`. Under ADR-0002 this is a macro change. The release notes list it under "Output changes".
- A DICOM-assigned UID that appears in an unexpected attribute is kept. A DICOM-assigned UID says nothing about a patient, so this leaks nothing.
- A value under `1.2.840.10008.` that someone put in a patient-linked attribute by mistake is also kept. That is accepted: the DICOM root is reserved for DICOM.
- Users can install a newer pydicom than the one dicognito was tested with (dicognito requires `pydicom>=3.0.1` with no upper bound). Nothing in the rule depends on the installed dictionary: the keep-list is fixed, and the DICOM-root test is a prefix test. An attribute the dictionary gained since is replaced if its value is not DICOM-assigned, whatever its name.
- A future standard attribute with VR UI is replaced by default if its value is not DICOM-assigned, which is the safe direction. If the new attribute holds a vendor-defined SOP class or transfer syntax, the drift test names it and someone adds it to the keep-list.
- The gap in Table E.1-1 is a property of the standard and not of dicognito. Whether to report it to the DICOM committee is a separate decision.
- #221 is a prerequisite for a correct DICOMDIR (ADR-0005).
