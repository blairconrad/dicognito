# 10. Pixel data is out of scope for 1.0; the burned-in annotation guard looks at the header

Status: Accepted

Date: 2026-12-13

## Context

Ultrasound frames, photographs, screen captures, and scanned documents often have names and dates burned into the pixels.
dicognito changes the header only, so such an object is not anonymized.

The only protection is `BurnedInAnnotationGuard`.
By default (`--assume-burned-in-annotation if-yes`, `--on-burned-in-annotation warn`) it warns only when `BurnedInAnnotation` is `YES`.
The attribute is Type 3 (optional) in the General Image module, which the ultrasound, secondary capture, CT, MR, and visible-light image IODs include, and it is routinely absent on exactly the objects that have burned-in text, so the default guard rarely fires.
`unless-no` warns about every object that does not say `NO`, which includes any CT or MR image that omits the attribute, so it is too noisy to be the default.

Redacting pixels is a separate product: decoding compressed transfer syntaxes needs numpy and image codec plugins (a large step up from `pydicom` alone), re-encoding lossy data changes images, rules for where text appears are per manufacturer and model, and OCR adds heavy dependencies and missed text.
A half-working feature invites false confidence.
dicognito's value is in the header.

## Options considered

1. **Redact pixels in 1.0.**
   Adds dependencies and delays 1.0 for a feature that is hard to validate.
   dicognito has been header-only until now.
2. **Do nothing; keep the header-only guard.**
   The guard keeps missing the objects it exists for.
3. **Stay header-only; make the guard find likely burned-in text from header signals, still as a warning, and state the boundary.**

## Decision

Option 3.
dicognito 1.0 does not read, change, or redact pixel data, and says so in the first screen of the README.
Redaction is not planned or promised for any release; proposing it later is a new decision.

**The guard.**
An object is flagged when:

- `BurnedInAnnotation` is `YES`; or
- `BurnedInAnnotation` is absent and a header signal says text is likely.

An explicit `NO` is believed, because the producer made a statement.
`--assume-burned-in-annotation` has three values: `if-likely` flags the two cases above, `unless-no` flags everything not marked `NO` as today, and `never` flags nothing.
`if-likely` is the default and replaces `if-yes`, whose name no longer describes what it does.

`if-yes` is still accepted as an alias for `if-likely` and logs a deprecation warning.
ADR-0009 rejects deprecated aliases for the renamed Python modules, but `if-yes` is different: released versions document it as the default spelling, so scripts are likely to pass it.
The 1.0 release notes announce the deprecation, and the alias is removed in the first macro release after 1.0, as ADR-0002 and ADR-0009 describe for any public name.

**Signals** (initial list):

| Signal | Why it is included |
|---|---|
| Modality `US`, `XC`, or `OT` | Ultrasound images commonly carry burned-in patient name, ID, and date. External-camera photographs and "other" images are often labelled. |
| A Secondary Capture SOP class (single and multi-frame) | The standard defines these as images converted from a non-DICOM format, such as workstation screen dumps, and scanned or photographed documents arrive this way too. A Radiation Dose Structured Report is not one of them and has no pixels. |

**Not included, on purpose.**
`ImageType` value `SECONDARY` alone marks any image created after the initial examination, which covers derived CT and MR images such as reformats, and almost none of them carry text.
The list is deliberately narrow.
Its aim is to name the object types whose text is the rule and not the exception.

**Action.**
The default stays `warn`.
`--on-burned-in-annotation fail` stays available and stops the run at the first flagged object.
The end-of-run summary gains a count of flagged objects (today it lists only accession number, patient ID, and patient name), so a warning is not lost in a long log.

**Changing the list later.**
The signals are code and documentation, not a promise of exact behaviour.
A change to them never alters a written file, because the guard only warns or stops the run.
Widening the list adds warnings, and for a user who chose `fail`, new failures, so under ADR-0002 it is a meso change, noted in the release notes.
Narrowing it removes warnings and is announced the same way, because a user may rely on one.
Neither affects a user on the default beyond log lines.

**`PatientIdentityRemoved`.**
`PatientIdentityRemovedUpdater` sets `PatientIdentityRemoved` to `YES` when `BurnedInAnnotation` is `NO`.
ADR-0007 says the default does not set `PatientIdentityRemoved`, because it deviates from PS3.15 Basic and the flag would over-claim.
The updater contradicts that, so it is removed, with the other change to the default (a macro change under ADR-0002), and no code changes in this ADR's PR.

## Consequences

- A user who anonymizes ultrasound or secondary capture data sees a warning per object from the default run, and a count at the end, where today they see nothing unless the producer set `YES`.
- A user with `--on-burned-in-annotation fail` in a script may see new failures when the signals are first added.
  The release notes name them.
- A script that passes `--assume-burned-in-annotation if-yes` keeps working, with a deprecation warning, until the alias is removed.
- Objects can still have burned-in text that no signal sees, and flagged objects can be clean.
  The documentation says the guard is a heuristic, and that dicognito does not inspect pixels.
- Users who need redaction must do it outside dicognito, before or after.
  The README says to.
- The default no longer sets `PatientIdentityRemoved`.
  A file with `BurnedInAnnotation` `NO` no longer has `PatientIdentityRemoved` set to `YES`.
