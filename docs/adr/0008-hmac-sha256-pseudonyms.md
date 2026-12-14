# 8. Derive pseudonyms with HMAC-SHA-256

Status: Accepted

Date: 2026-12-13

## Context

Every non-UID pseudonym (person names, IDs, addresses, institution names), as well as the date offset, comes from `Randomizer.to_int`, which computes `MD5(seed + value)` as a 128-bit integer.
Handlers reduce it with `%` to pick list entries and digits.
UIDs do not use it: `UIAnonymizer` derives them with `uuid5`, from a namespace made from the seed.

The current construction has three shortcomings.
None is known to create an exploitable vulnerability in dicognito's current use, but together they make the implementation unnecessarily fragile.

- **The input is ambiguous.**
  Plain concatenation maps the seed `"ab"` with the value `"c"`, and the seed `"a"` with the value `"bc"`, to the same bytes, so two runs with different seeds can produce the same pseudonym for different values.
- **MD5 can be unavailable in FIPS environments.** 
  Some FIPS-constrained Python builds block hashlib.md5 when used for security purposes.
  Passing usedforsecurity=False may permit it, depending on the build and configuration, but relying on that exception is undesirable for software deployed in healthcare environments.
- **It reads as a weak design.**
  The seed controls the deterministic mapping between original values and pseudonyms.
  When users rely on an undisclosed seed to make that mapping difficult to reproduce, a standard keyed construction is preferable to an ad hoc hash.
  A reviewer who sees `md5` and a concatenated seed asks whether a pseudonym can be reversed.

The roadmap batches every output change into one release before 1.0 (ADR-0002, ADR-0007).
A change to the hash changes every pseudonym, and the same release already does that, so the batch is the cheapest time to make it.

## Options considered

1. **Keep `MD5(seed + value)`.** No work and no output change.
   The ambiguity and the potential FIPS incompatibility stay.
2. **Keep MD5 and pass `usedforsecurity=False`.**
   May restore compatibility with some FIPS-constrained builds, with no output change.
   The ambiguity remains.
3. **HMAC-SHA-256 with the seed as the key and the value as the message.**
   Removes the concatenation ambiguity and the dependency on MD5.
   Every pseudonym changes.
4. **HMAC-SHA-256 with a purpose label per handler** (for example `pn`, `id`, `address`) mixed into the key or the message, so that the same text in two kinds of attribute gives unrelated indices.

## Decision

Option 3.
`Randomizer.to_int` returns `int.from_bytes(hmac.new(seed.encode("utf8"), value.encode("utf8"), "sha256").digest(), "big")`, a 256-bit integer.
The seed, when none is given, is still generated at random.

**One namespace, on purpose.** The same original text gives the same integer in every handler, as it does today.
A purpose label (option 4) separates the namespaces, so one wrongly chosen label breaks a link that must hold: an identifier that appears as a `PatientID` in one object and as an `OtherPatientIDs` item or in a free-text reference in another has to come out the same.
The cost of one namespace is that identical input text produces the same underlying integer across handlers.
Different output mappings generally obscure this relationship, although handlers using identical or related mappings may produce correlated outputs.
This is accepted in favour of preserving cross-attribute consistency.

- **UIDs are out of scope.** They keep `uuid5` (SHA-1) from a namespace derived from the seed.
  It is deterministic and sufficiently collision-resistant for this use.
  Its compatibility with FIPS-constrained environments is outside the scope of this decision.
- **Integer width.** Handlers take a remainder of a large integer, so 256 bits against 128 changes which entry is picked and nothing else.
  No handler depends on the width.
- **The date offset** also comes from `to_int("date_offset")`, using a fixed value independent of the dates being shifted.
  That is harmless and is accepted.
- **Seeds are not portable across the change.** The same seed gives different output than in 0.19.x.
  The release notes say so under "Output changes", as they already do for UIDs (#191).
- **Test.** The seeded golden file (`tests/seeded_output.expected.json`) is regenerated in the same PR.
  A new test checks that two seed and value pairs whose concatenations are equal give different integers.

## Consequences

- Output changes for every pseudonym but UIDs.
  Under ADR-0002 this is a macro change, and it ships in the batch with the other consistency changes.
- This removes dicognito's dependency on MD5 for non-UID pseudonym generation, improving compatibility with FIPS-constrained environments. Other cryptographic operations have not been audited.
- The name lists of ADR-0003 are indexed by this integer, so they should be built and their golden output regenerated after this change, not before.
- A later per-handler namespace remains possible, as a macro change, if one namespace ever causes a problem.
- Documentation does not claim the seed is a cryptographic secret.
  It says that the same seed reproduces the same output, and that someone who knows the seed and a candidate original value can confirm it.
