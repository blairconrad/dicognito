# 12. The default is Basic with two options and listed exceptions

Status: Accepted

Date: 2026-12-20

Amends [ADR-0007](0007-start-from-basic-with-named-accommodations.md).

> Amended 2026-12-28 by [ADR-0013](0013-rules-and-walker.md):
>
> - `--remove` is not added in the same release.
>   A user who does not want the retained patient characteristics can remove them with a rule in Python, such as `Rule(Remove(), "PatientAge", "PatientWeight")`, and the README's warning says so.

## Context

ADR-0007 defines the default as PS3.15 Basic plus a list of accommodations, and says that anything it does not list follows Basic.
Two of those accommodations are PS3.15 options in all but name: dates shifted as in Retain Longitudinal Temporal Information with Modified Dates, and patient characteristics retained as in Retain Patient Characteristics.
Listing them as deviations hides the fact that the standard already has a name for them, and makes the list of real departures look longer than it is.

"Follows Basic" also does not settle three cases.

- **Compound codes.** 49 rows of Table E.1-1 (in the 2024b edition, `tests/ps315_table_2024b.json`) have a compound code such as `X/Z` or `X/Z/D`.
  The standard chooses by the attribute's type in the IOD: "X unless Z is required to maintain IOD conformance (Type 3 versus Type 2)".
  dicognito does not know the IOD of the object it is anonymizing.
- **Sequences.** 46 sequences are `X`, five are `D` and five are `Z`.
  Removing every `X` sequence removes `RequestAttributesSequence` and `OtherPatientIDsSequence`, whose identifiers ADR-0007 pseudonymizes so that records still link.
  `ContentSequence` and `GraphicAnnotationSequence` are `D`, but the standard does not say what a dummy sequence is, and the text in their items (`TextValue`, `UnformattedTextValue`) is not in the table.
- **Attributes not in the table.** The standard leaves them to the implementation, and says that the de-identifier is responsible for removing identifying information in them (PS3.15 E.1.1, Note 1).

dicognito's first audience is people building test data for imaging software, but it is also meant for clinical trials and other research use.
Both need patient characteristics (PET SUV is computed from weight) and linked records.

## Options considered

1. **Keep ADR-0007's wording**, and decide the three cases as further accommodations.
2. **Name every PS3.15 option the default comes close to**: also Retain Device Identity, Retain Institution Identity, Clean Descriptors, Clean Structured Content and Clean Graphics.
   Retain Device Identity keeps device serial numbers and station names verbatim, which ADR-0007 decided against, and Retain Institution Identity keeps institution names and addresses, which dicognito pseudonymizes.
   Each would be an option with most of its rows overridden.
   The three Clean options require that information corresponding to every attribute the profile removed is removed from the text, and the echo scan of ADR-0007 finds only values that dicognito replaced in the same object.
3. **Name only the options the default follows on (nearly) every row**, and list everything else as an exception.

## Decision

Option 3.

**The default is the Basic Application Level Confidentiality Profile with the Retain Longitudinal Temporal Information with Modified Dates Option and the Retain Patient Characteristics Option, with the exceptions below.**
dicognito does not claim conformance to the profile or to either option, because of the exceptions.
It does not set `PatientIdentityRemoved` and does not write `DeidentificationMethodCodeSequence` (ADR-0007, ADR-0010).

### Exceptions to the options

| Option | Exception |
|---|---|
| Retain Longitudinal Temporal Information with Modified Dates | Dates shift by a whole number of days, and times of day are not changed (ADR-0001). The option says that any dates and times shall be modified. `LongitudinalTemporalInformationModified` is set to `MODIFIED`, as the option requires |
| Retain Patient Characteristics | `Allergies`, `PatientState`, `PreMedication` and `SpecialNeeds`, which the option cleans, are removed. They are free text, can hold rare and identifying details that no scan would recognize, and no software that consumes test data depends on them |

### Exceptions to Basic

These are ADR-0007's accommodations, unchanged:

- Names, identifiers, addresses and institutions get consistent, realistic pseudonyms, including where Basic says remove (`X`). Where Basic says `D` or `Z`, a pseudonym is a dummy value and not an exception.
- Station names and AE titles get consistent pseudonyms.
- The ten procedure and protocol descriptions of ADR-0007 are retained, cleaned by the echo scan. Every other descriptor follows Basic. This follows one approach that the Clean Descriptors Option describes (PS3.15 E.3.5, Note 4), but the echo scan finds less than that option requires, so the option is not claimed.

### Compound codes

A compound code resolves to the least destructive of its actions that does not keep the original value: `X/Z` empties the value, and `Z/D`, `X/D` and `X/Z/D` replace it with a dummy or a pseudonym.
dicognito acts as if the IOD required the attribute, so a Type 1 or Type 2 attribute is never removed from an object that needs it.
The cost is that an attribute the IOD does not require stays present, empty or with a dummy value; no original value survives.
This is an exception to Basic, which removes such an attribute.
pydicom has no IOD or module tables, and PS3.3 states its conditions for modules and for Type 1C and 2C attributes in prose, so choosing by IOD would need a generated table and would still fall back to this rule for conditional attributes and unknown SOP classes.

### Sequences

- **`X`**: the sequence is removed with all its items, except for the sequences in the table below, which carry the identifiers that ADR-0007 keeps linked.
  Each of them is kept, and each attribute in its items follows its own row.

  | Sequence | Why it is kept |
  |---|---|
  | `RequestAttributesSequence` | Requested procedure ID, scheduled procedure step ID and accession number, which link an image to its order |
  | `OtherPatientIDsSequence` | The patient's other identifiers and their issuers, which link records across systems |
  | `IssuerOfAdmissionIDSequence`, `IssuerOfServiceEpisodeIDSequence` | Issuers of identifiers that are pseudonymized, so that IDs from different issuers stay distinct |

- **`Z`**: the sequence is emptied (zero items), except `SpecimenPreparationSequence`, which is kept and walked like `ContentSequence`.
- **`D`, and compound codes that include `D` or `U*`**: the sequence is kept, and each attribute in its items follows its own row.
  Within `ContentSequence` and `GraphicAnnotationSequence`, text values that are not in the table (`TextValue`, `UnformattedTextValue`) are cleaned by the echo scan.
  Within `PersonIdentificationCodeSequence`, `CodeValue` is replaced with an identifier pseudonym, and `CodeMeaning` with a person-name pseudonym derived as for a PN value (PS3.3 Table 10-1 allows it to be encoded as a PN), so that a coded person matches the same person named elsewhere.
- **`X/Z` on a sequence** resolves to `Z`, as for any other attribute.

### Attributes not in the table

PN, UI, DA and DT values are handled by their VR wherever they appear, as today, and other attributes are kept.
Removing every unlisted attribute would remove most of what makes an object usable, such as `Modality` and the pixel data.
The documentation states that unlisted attributes are kept, and that identifying information in them is not found.

## Consequences

- The README describes the default in the standard's terms: one profile, two options and a short list of exceptions, each with its reason.
- The README warns that the retained patient characteristics (age, sex, size, weight and the rest) are quasi-identifiers: a patient at the extremes of the distribution may be recognizable, especially to someone who knows the source population.
  A user who does not want them can remove them with `--remove`, which is added in the same release.
- The four removed free-text attributes and the compound-code rule change output, so they are part of the same macro change as ADR-0007.
- The echo scan applies to `TextValue` and `UnformattedTextValue` as well as to the ten descriptors.
- Changing any of these exceptions after 1.0 is an output change, classified under ADR-0002.
- Because the default is stated as a PS3.15 profile, options and exceptions, any later way to choose a different profile or option can use the same terms.
