## What this changes, and why

## Does this change anonymization output?

For the same input, seed and options, does the output differ from the previous release? Tick your best guess; a maintainer applies the `effver:` label and may correct it.

- [ ] No, or only for input that previously failed to anonymize (micro)
- [ ] Yes, but only for attributes that were passed through, or values that do not link objects (meso)
- [ ] Yes, including identifiers, UIDs, patient names, dates, or a whole category of attributes (macro)
- [ ] Not sure

See [Versioning and output stability](https://github.com/blairconrad/dicognito/blob/main/README.md#versioning-and-output-stability).

## Checklist

- [ ] `src/dicognito/release_notes.md` describes the change (output changes under "Output changes")
- [ ] `uv run duty ci` passes
