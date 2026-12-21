# 7. Start from PS3.15 Basic by default, with named accommodations

Status: Accepted

Date: 2026-12-10

Amended 2026-12-20 by [ADR-0012](0012-default-options-and-sequences.md): the default is named as Basic with two options and listed exceptions, and compound codes, sequences and unlisted attributes are decided.

## Context

When dicognito runs with no options, what it does to each attribute is not written down anywhere. It follows from the VR-based handlers and a few name-based ones, and so differs from PS3.15 Basic in ways nobody chose. Of the attributes in Table E.1-1 that Basic changes, removes or empties, dicognito leaves about 270 alone, and it replaces some that Basic removes. Users cannot tell which differences are deliberate.

Most users build test data. They need the output to keep its structure (objects still link, intervals still hold, routing still sees distinct devices) and to stay readable and realistic (names look like names, institutions and studies look like institutions and studies). Strict Basic gives up both, because it removes or blanks much of what makes data look real. The other extreme, keeping whatever dicognito happens to keep, leaks.

The default's shape has to be settled before 1.0, because changing what an attribute group does is an output change and, under ADR-0002, a macro one. It is implemented with the existing handlers and pinned by `tests/test_seeded_output.py` and `tests/test_ps315_output.py`.

## Options considered

1. **Document today's behaviour as the default.** Least work. The default keeps the differences nobody chose, and 1.0 would promise them.
2. **Strict PS3.15 Basic.** The easiest to explain, and the safest. It removes the descriptors, blanks or removes the identifiers and addresses that make data realistic, and breaks the routing and hanging-protocol uses of test data.
3. **Basic, plus a short named list of accommodations for structure and for readability and realism.** Every difference from Basic is chosen and listed, and each is justified by one of those two goals.

## Decision

Option 3.

**Anything not listed below follows Basic**: the attribute is removed, emptied or replaced as Table E.1-1 says for the Basic Profile. Private attributes are removed (ADR-0004).

**Accommodations for structure**, so that relationships survive:

| What                                     | Basic           | Dicognito Default                                                                                                                                                                                                                                                                                                                    |
| ---------------------------------------- | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| UIDs                                     | Replace         | Replace consistently per seed, keeping DICOM-assigned UIDs (ADR-0006)                                                                                                                                                                                                                                                                |
| Patient, study and accession identifiers | Z or D, or X    | Consistent pseudonyms, so records still link                                                                                                                                                                                                                                                                                         |
| Dates and times                          | Remove or empty | Dates shifted by a whole number of days, times of day unchanged, `LongitudinalTemporalInformationModified` set (ADR-0001). This is Retain Longitudinal Temporal Information with Modified Dates                                                                                                                                      |
| Device identity                          | Remove or dummy | Station names and AE titles pseudonymized consistently, so routing tests still see distinct, stable devices and AEs. Other device identifiers (serial numbers, detector, gantry, generator and plate IDs, unique device identifiers) follow Basic. Manufacturer, model and software versions are not in Table E.1-1 and are retained |

**Accommodations for readability and realism**, so that the output looks like a real study:

| What                                                                                                            | Basic           | Default                                                       |
| --------------------------------------------------------------------------------------------------------------- | --------------- | ------------------------------------------------------------- |
| Person names                                                                                                    | Dummy           | Realistic pseudonyms from the gender-neutral lists (ADR-0003) |
| Institution names and addresses, patient and physician addresses, and other identifiers where Basic says remove | Remove          | Realistic pseudonyms                                          |
| Patient characteristics (age, sex, size, weight and the rest of Retain Patient Characteristics)                 | Remove or empty | Retained                                                      |
| The ten procedure and protocol descriptions: `StudyDescription`, `SeriesDescription`, `ProtocolName`, `PerformedProcedureStepDescription`, `ScheduledProcedureStepDescription`, `RequestedProcedureDescription`, `RequestedSeriesDescription`, `AcquisitionProtocolDescription`, `DerivationDescription`, `AcquisitionDeviceProcessingDescription` | Remove | Retained, cleaned by the echo scan below |

Every other descriptor and free-text attribute that Basic removes is removed, including comments, histories, reasons, diagnoses and clinical text such as `ImageComments`, `ReasonForStudy` and `MedicalAlerts`. Those are the likeliest to hold typed names and clinical details that a minimal scan would miss, and they matter less for realism.

**Descriptors and the echo scan.** After the other replacements, dicognito scans the ten retained descriptors for the original values it replaced in the same object, with nothing carried between objects or sessions, and replaces each hit with the matching pseudonym. This is a minimal scan, and the first version of the Clean Descriptors option.

- It looks for whole-word, case-insensitive matches of the original person names (each name component separately), identifiers and dates that dicognito replaced in that object. Short tokens are ignored, so that a two-letter family name does not match inside every sentence. The minimum length and the date forms it recognizes are fixed in the implementation and documented.
- A hit is replaced by the corresponding pseudonym, so the text stays readable.
- It logs the attribute and the number of hits, never the original value.
- It is a heuristic and the documentation says so. It does not find nicknames, misspellings, a name dicognito did not replace in that object, or any form of a value it does not look for.
- Better matching (nicknames, misspellings, fuzzy matching, more attributes) is not committed for any release. Each such change is classified under ADR-0002 when it is made.

**What the default does not claim.** It does not set `PatientIdentityRemoved` and does not write PS3.15 codes into `DeidentificationMethodCodeSequence`, because it deviates from Basic. The deviations from Basic are documented.

**Also in the default** and following Basic: overlay comments, curve data and overlay bitmaps are removed. `--keep` overrides the removal for an overlay or curve element (for example `--keep 6000,3000` keeps the bitmap of the first overlay), which is how a viewer test keeps bitmaps. `RetrieveURL` and `RetrieveURI` are handled.

## Consequences

- The default changes output for the attributes it now follows Basic on, the retained descriptors that contain an echo, and the AE titles. Under ADR-0002 this is a macro change, and the release notes list it under "Output changes".
- Descriptors can still leak what the scan does not find. The documentation says so.
- Changing any entry in the tables above after 1.0 is an output change and is classified under ADR-0002.
