![Dicognito logo](https://github.com/blairconrad/dicognito/raw/main/assets/dicognito_128.png "Dicognito logo")

Dicognito is a [Python](https://www.python.org/) module and command-line utility that anonymizes
[DICOM](https://www.dicomstandard.org/) files.

Use it to anonymize one or more DICOM files belonging to one or any number of patients. Objects will remain grouped
in their original patients, studies, and series.

Anonymization causes significant elements, such as identifiers, names, and
addresses, to be replaced by new values.

Dates are shifted into the past by a whole number of days, so their order and the intervals between them remain consistent within and across the files.
Times of day are not changed ([ADR 1](https://github.com/blairconrad/dicognito/blob/main/docs/adr/0001-whole-day-date-shift.md) explains why).

The package is [available on pypi](https://pypi.org/project/dicognito/) and can be installed from the command line by typing

```
pip install dicognito
```

## Anonymizing from the command line

Once installed, a `dicognito` command will be added to your Python scripts directory.
You can run it on entire filesystem trees or a collection of files specified by glob like so:

```bash
# Recurse down the filesystem, anonymizing all found DICOM files.
# Anonymized files will be placed in out-dir, named by new SOP
# instance UID.
dicognito --output-directory out-dir .

# Anonymize all files in the current directory with the dcm extension
# (-o is an alias for --output-directory).
dicognito -o out-dir *.dcm

# Anonymize all files in the current directory with the dcm extension
# but overwrite the original files.
# Note: repeatedly anonymizing the same files will cause date elements
# to  move farther into the past.
dicognito --in-place *.dcm
```
Get more help via `dicognito --help`.

### Keeping original values

Use `--keep` to keep the original value of an attribute, named by its keyword or its tag.
In a tag, each `x` matches any hexadecimal digit, so one option can keep a range of tags.
Give the option more than once to keep everything that any of them matches.

```bash
# Keep the study date and the patient ID.
dicognito --keep StudyDate --keep 0010,0020 -o out-dir .

# Keep Overlay Data in every overlay group (6000,3000, 6002,3000, and so on).
dicognito --keep 60xx,3000 -o out-dir .
```

Kept values are not anonymized, so you are responsible for what they contain.
A short pattern can match a lot: `0010,xxxx` matches every patient attribute, and `xxxx,xxxx` keeps everything except the attributes that dicognito sets to record the anonymization, such as DeidentificationMethod.

Only the tag is matched, at every level of a file, including inside sequences.
A private tag or pattern, such as `0029,10xx`, therefore keeps whatever has a matching tag in each file, whichever private creator it belongs to.
It does not keep the private creator element, which needs its own `--keep`, such as `--keep 0029,0010`.

From Python, the rule `Rule(Keep(), ...)` accepts the same names, tags, and patterns, and `Rule(Keep(), PRIVATE)` does what `--keep-private` does.
[Changing what happens to an attribute](#changing-what-happens-to-an-attribute) explains rules.

## Anonymizing from within Python

To anonymize a bunch of DICOM objects from within a Python program, import the objects using
[pydicom](https://pydicom.github.io/) and use the `Anonymizer` class:

```python
import pydicom
import dicognito.anonymizer

anonymizer = dicognito.anonymizer.Anonymizer()

for original_filename in ("original1.dcm", "original2.dcm"):
    with pydicom.dcmread(original_filename) as dataset:
        anonymizer.anonymize(dataset)
        dataset.save_as("clean-" + original_filename)
```

Use a single `Anonymizer` on datasets that might be part of the same series, or the identifiers will not be
consistent across objects.

### Changing what happens to an attribute

To override the default treatment of an attribute, pass rules to the `Anonymizer`.
A rule has an action, and names the attributes that it applies to:

```python
from dicognito.anonymizer import Anonymizer
from dicognito.rules import Keep, Remove, Replace, Rule


def test_id(value, context):
    return f"TEST-{context.randomizer.to_int(value) % 10**6}"


anonymizer = Anonymizer(
    rules=[
        Rule(Keep(), "InstitutionName", "StationName"),
        Rule(Remove(), "60xx,xxxx"),
        Rule(Replace(test_id, "a test ID"), "PatientID"),
    ],
)
```

The rules are tried in the order given, before the default's, and only the first one that matches an attribute applies.
They apply at every level of a file, including inside sequences.

An attribute is named by its keyword, its tag, or a pattern, as for `--keep`.
`VR("PN")` selects every attribute with that value representation, and `PRIVATE` selects every private attribute.

| Action | What it does |
|---|---|
| `Keep()` | Keeps the original value |
| `Remove()` | Removes the attribute, with any items |
| `Empty()` | Leaves the attribute with no value, or with zero items |
| `Replace(function, description)` | Replaces each value that is not empty with the function's result |
| `AnonymizeItems(rule, ...)` | Keeps a sequence and anonymizes its items, with the given rules ahead of the default's |

`Replace` calls its function with one original value and a context.
Derive new values from `context.randomizer`, as the built-in replacers do, so that an `Anonymizer` always gives the same result for the same original value.
A replacer that needs settings can be made by a function that takes them and returns a function of `(value, context)`.

For anything else, write your own action, which is a class with the methods `apply` and `describe`, or your own selector, with `matches` and `__str__`.
`Action` and `Selector` in `dicognito.rules` describe these methods.

`print(anonymizer.describe_actions())` shows what an `Anonymizer` does, including your rules.

### Python API

These names are the supported Python API:

| Module | Public names | Why |
|---|---|---|
| `dicognito.anonymizer` | `Anonymizer`: its constructor, `anonymize`, and `describe_actions` | The entry point |
| `dicognito.rules` | `Rule`; the actions `AnonymizeItems`, `Empty`, `Keep`, `Remove`, and `Replace`; the selectors `PRIVATE` and `VR`; and the types `Action`, `Selector`, and `Context` | What users write rules with, and the types that a custom action, selector, or replacer needs |
| `dicognito.randomizer` | `Randomizer`: `to_int` and `get_ints_from_ranges`, but not its constructor or `seed` | What a custom replacer derives pseudonyms with |
| `dicognito.exceptions` | `TagError` | Raised for a selector that is not a keyword, a tag, or a valid pattern |
| `dicognito` | `__version__` | |

Everything else is internal and may change in any release.
[ADR 13](https://github.com/blairconrad/dicognito/blob/main/docs/adr/0013-rules-and-walker.md) lists the names, and [ADR 9](https://github.com/blairconrad/dicognito/blob/main/docs/adr/0009-public-api-surface.md) explains what the promise covers.

## Patient characteristics that can point to a patient

By default, dicognito keeps characteristics such as the patient's age, sex, size, and weight, because imaging software needs them.
For example, standardized uptake values in PET are computed from the weight.

**These characteristics can point to a patient**, especially one who is unusually old, tall, or heavy, and especially to someone who knows where the files came from.
If you don't need them, remove them with rules from Python:

```python
from dicognito.anonymizer import Anonymizer
from dicognito.rules import Empty, Remove, Rule

anonymizer = Anonymizer(
    rules=[
        Rule(
            Remove(),
            "EthnicGroup",
            "PatientAge",
            "PatientSize",
            "PatientWeight",
            "PregnancyStatus",
            "SmokingStatus",
        ),
        Rule(Empty(), "PatientSex", "PatientSexNeutered"),
    ],
)
```

The command line has no option for this.
[ADR 12](https://github.com/blairconrad/dicognito/blob/main/docs/adr/0012-default-options-and-sequences.md) explains why they are kept.

## Versioning and output stability

Dicognito uses [Intended Effort Versioning](https://jacobtomlinson.dev/effver/) (Macro.Meso.Micro), so a release's number reflects the effort an existing user can expect to spend adopting it.
1.0.0 is the first release numbered this way; earlier releases were not.
The reasoning is recorded in [ADR 2](https://github.com/blairconrad/dicognito/blob/main/docs/adr/0002-intended-effort-versioning.md).

For a given input, seed and set of options, and a pydicom version within the supported range:

* **Micro** releases do not change output, except for input that previously failed to anonymize. They may add support for newer Python or pydicom versions. They may add options or public names that change nothing unless used.
* **Meso** releases may modify attributes that were previously passed through, change the values generated for attributes that are not used to link objects, and drop support for old Python or pydicom versions. They do not change identifiers, UIDs, patient names or dates, and they do not remove or keep a whole category of attributes by default. They may deprecate public names, options or option values.
* **Macro** releases may change any output, including the values that link objects across runs, and may remove or keep a whole category of attributes by default (for example private attributes). They may remove or rename public names, options or option values, change command-line defaults, and reject options or combinations of options that used to be accepted.

Each release's notes list every output change by attribute, under an "Output changes" heading. Output that changes only because pydicom changes is outside this policy.

### Effort by kind of change

Each pull request is labelled with the effort it implies, and a release takes the highest effort among its pull requests.
The rows run from macro to micro: read from the top, and the first row that describes any part of a change gives its effort.
A pull request that needs a kind of change not listed here adds a row.

| Change                                                                                                        | Effort |
|---------------------------------------------------------------------------------------------------------------|--------|
| Different identifiers, UIDs, patient names or dates                                                           | macro  |
| A changed default that removes or keeps a whole category of attributes                                        | macro  |
| A public name, option or option value removed or renamed                                                      | macro  |
| A command-line default changed, or a value or combination of options that used to be accepted is now rejected | macro  |
| A status attribute that dicognito writes (such as `PatientIdentityRemoved`) is changed or no longer written   | macro  |
| An attribute that used to pass through is now modified                                                        | meso   |
| Different generated values for attributes that do not link objects                                            | meso   |
| A public name, option or option value deprecated                                                              | meso   |
| Support dropped for an old Python or pydicom                                                                  | meso   |
| New warnings, or new failures for a user who asked dicognito to stop on a condition                           | meso   |
| Different output only for input that previously failed to anonymize                                           | micro  |
| A new option or public name that changes nothing unless it is used                                            | micro  |
| Support added for a newer Python or pydicom                                                                   | micro  |
| Anything else that changes no output, no public name and no option                                            | micro  |

### Choosing what to accept

Which releases to accept depends on the output you need.
Any constraint that excludes the next macro release also keeps your scripts and code working: options and public names are removed or renamed only in macro releases.

| You need                                                           | Pin to (example)                                                                                                                                              |
|--------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Identical output across runs (incremental test data, golden files) | `dicognito~=1.0.0`: micro releases only. Read "Output changes" before moving to a new meso release                                                            |
| Linked output across runs, but newer privacy coverage is welcome   | For example `dicognito>=1.4,<2`: meso and micro releases. Linking values change only in macro releases                                                        |
| The best privacy coverage, output reproducibility not needed       | No version constraint, and `pip install --upgrade dicognito`. Read the release notes before adopting a macro release, which may also remove or rename options |

Dependabot and Renovate read the middle number as a SemVer minor release. If you need identical output, configure them to propose meso updates separately rather than merging them automatically.

## Exactly what does dicognito do?
Using the default settings, dicognito will
* Add "DICOGNITO" to DeidentificationMethod
* Empty CurrentPatientLocation
* Empty RequestingService
* Keep SOP class, transfer syntax, and implementation class UIDs unchanged: AffectedSOPClassUID, RequestedSOPClassUID, MediaStorageSOPClassUID, TransferSyntaxUID, ImplementationClassUID, RTVCommunicationSOPClassUID, ReferencedSOPClassUIDInFile, ReferencedTransferSyntaxUIDInFile, ReferencedRelatedGeneralSOPClassUIDInFile, SOPClassUID, RelatedGeneralSOPClassUID, OriginalSpecializedSOPClassUID, SOPClassesInStudy, StoredInstanceTransferSyntaxUID, ReferencedSOPClassUID, SOPClassesSupported, AvailableTransferSyntaxUID, FlowTransferSyntaxUID, MACCalculationTransferSyntaxUID, EncryptedContentTransferSyntaxUID, PertinentSOPClassesInStudy, PertinentSOPClassesInSeries
* Remove BranchOfService
* Remove MedicalRecordLocator
* Remove MilitaryRank
* Remove Occupation
* Remove PatientInsurancePlanCodeSequence
* Remove PatientReligiousPreference
* Remove PatientTelecomInformation
* Remove PatientTelephoneNumbers
* Remove ReferencedPatientPhotoSequence
* Remove ReferringPhysicianTelephoneNumbers
* Remove ResponsibleOrganization
* Remove all private attributes
* Replace AccessionNumber with anonymized values
* Replace AdmissionID with anonymized values
* Replace CountryOfResidence with anonymized values
* Replace FillerOrderNumberImagingServiceRequest with anonymized values
* Replace FillerOrderNumberImagingServiceRequestRetired with anonymized values
* Replace FillerOrderNumberProcedure with anonymized values
* Replace InstitutionAddress with anonymized values
* Replace InstitutionName with anonymized values
* Replace InstitutionalDepartmentName with "RADIOLOGY"
* Replace IssuerOfPatientID with "DICOGNITO"
* Replace OtherPatientIDs with anonymized values
* Replace PatientAddress with anonymized values
* Replace PatientID with anonymized values
* Replace PerformedProcedureStepID with anonymized values
* Replace PlacerOrderNumberImagingServiceRequest with anonymized values
* Replace PlacerOrderNumberImagingServiceRequestRetired with anonymized values
* Replace PlacerOrderNumberProcedure with anonymized values
* Replace ReferringPhysicianAddress with anonymized values
* Replace RegionOfResidence with anonymized values
* Replace RequestedProcedureID with anonymized values
* Replace ScheduledProcedureStepID with anonymized values
* Replace ServiceEpisodeID with anonymized values
* Replace StationName with anonymized values
* Replace StudyID with anonymized values
* Replace all DA elements with anonymized values that precede the originals
* Replace all DT elements with anonymized values that precede the originals
* Replace all PN elements with anonymized values
* Replace all UI elements with anonymized values, except values assigned by DICOM
* Set LongitudinalTemporalInformationModified to "MODIFIED"
* Set PatientIdentityRemoved to "YES" if BurnedInAnnotation is "NO"
----
Logo: Remixed from [Radiology](https://thenounproject.com/search/?q=x-ray&i=1777366)
by [priyanka](https://thenounproject.com/creativepriyanka/) and [Incognito](https://thenounproject.com/search/?q=incognito&i=7572) by [d͡ʒɛrmi Good](https://thenounproject.com/geremygood/) from [the Noun Project](https://thenounproject.com/).
