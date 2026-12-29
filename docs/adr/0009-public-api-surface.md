# 9. The public API is Anonymizer and its handler extension points

Status: Accepted

Date: 2026-12-13

> Amended 2026-12-28 by [ADR-0013](0013-rules-and-walker.md):
>
> - Rules replace element handlers as the way to extend dicognito, and the table of public names in ADR-0013 replaces the one below.
> - `ElementAnonymizer`, `ValueKeeper`, `Anonymizer.add_element_handler`, and `Anonymizer.randomizer` are removed, with no deprecated aliases, so the handler contract below no longer applies.
> - A custom replacer gets the shared randomizer from the context that it is called with.
> - `TagError` is raised when a rule is created with a selector that is not valid.
> - The pipeline and its filters are replaced by a loop, which is internal too.

## Context

ADR-0002 names the Python API as one of three contracts with users, and promises that changes to it are announced.
Nothing says which names the API contains.
Every module under `dicognito` is importable, `__all__` lists only `__version__`, and the README shows `dicognito.anonymizer.Anonymizer` and, in the release notes, `dicognito.value_keeper.ValueKeeper`.
Other importable names have no documented stability guarantee, yet changing them would be a breaking change by SemVer's reading and an unannounced one by EffVer's.

Planned work renames and removes internals before 1.0.
The built-in handlers are likely to change as the default output is reworked, and the pipeline and the filters belong to the command line.
A release candidate that exposes the right names is the cheapest time to make that cut.

## Options considered

1. **Everything importable stays supported.**
   No work.
   Every future refactor is a breaking change.
2. **`Anonymizer` only.**
   The smallest surface.
   Custom handlers, which the release notes advertise (`add_element_handler`, 0.17.0), stop being supported.
3. **`Anonymizer`, the handler extension points, and the shared randomizer.**
   What the documentation shows users doing, plus the one capability a custom handler needs to derive pseudonyms consistently with the built-in handlers.
4. **Also the built-in anonymizers**, so that users can subclass `PNAnonymizer` and the rest.
   The largest promise, on classes that are likely to change.

## Decision

Option 3.
The public Python API is:

| Module | Public names | Why |
|---|---|---|
| `dicognito.anonymizer` | `Anonymizer`: its constructor, `anonymize`, `describe_actions`, `add_element_handler`, and the read-only property `randomizer` | The entry point |
| `dicognito.element_anonymizer` | `ElementAnonymizer`: `__call__`, `describe_actions`, and the chain-of-responsibility contract in its docstring | What a custom handler implements |
| `dicognito.randomizer` | `Randomizer`: `to_int` and `get_ints_from_ranges`, but not its constructor or `seed` | What a custom handler derives pseudonyms with |
| `dicognito.value_keeper` | `ValueKeeper` | A ready-made handler that users add |
| `dicognito.exceptions` | `TagError` | Raised by `ValueKeeper`, so callers catch it |
| `dicognito` | `__version__` | |

Public names include their documented signatures (parameter names and defaults), return values, exceptions, and behavioural guarantees, not merely their existence.

`TagError` is the only dicognito-specific exception that a documented Python operation raises.
Other errors, such as a filter that cannot process a dataset, arise only while the command line runs, and are reported through its exit codes.

A custom handler needs only this surface and pydicom.
`ElementAnonymizer` has no constructor and no hooks beyond `__call__` and `describe_actions`, so a subclass never touches the chain or any internal module.
A handler that needs to generate a replacement value derives it from `Anonymizer.randomizer`, which is the instance the built-in handlers use, shared rather than copied.
That keeps its output deterministic for a given seed and consistent with theirs, including when the caller supplied no seed and `Anonymizer` generated one.
The built-in `FixedValueAnonymizer`, which replaces one element's value, is built that way.

The command line (`dicognito` and `python -m dicognito`) is public too: its options, their defaults, its exit codes, and the files it writes.
The exit code is 0 on success, 1 when anonymizing fails, and 2 for invalid usage, which includes giving neither `--in-place` nor `--output-directory` (ADR-0005).
`--in-place` overwrites each source file, and `--output-directory` writes each object to a file named by its new SOP Instance UID, in the flat layout that stays the default until a macro release changes it (ADR-0005).
Error and log messages, and the text of reports (`--describe`, `--version`, and the summary table), are not covered, so scripts should rely on the exit code and not on message text.
They stay readable, and a change to one is noted in the release notes only if it is significant.
The text that `Anonymizer.describe_actions` returns is likewise not covered: it is a `str` whose content may change.

**Everything else is internal.**
Each other module is renamed with a leading underscore (`_pnanonymizer`, `_pipeline`, `_filters`, and so on), the convention `_config` and `_version` already follow.
Names inside the public modules that are not listed above are also internal, and a leading underscore marks them as such where practical.

- **No deprecated aliases.**
  Users move from 0.19.x straight to the next release (ADR-0002), which changes output for everyone, so they read the release notes anyway.
  The notes list the renamed modules under "Changed".
  Deprecated aliases would add machinery without providing a useful warning period, because there is no intermediate release between 0.19.x and the breaking change.
- **The handler contract is public.**
  `ElementAnonymizer.__call__` returns `True` when the handler took responsibility for the element, whether it removed, replaced, or kept it, and `False` otherwise (#231).
  `Anonymizer.add_element_handler` puts a handler at the front of the chain, ahead of every built-in handler.
  Both are covered by the stability promise.
- **The randomizer's contract is its two methods.**
  For a given seed and original value, each returns the same result every time, and results are hard to predict without the seed.
  The values themselves may change in a macro release (ADR-0008).
  Separate calls with the same original value start from the same integer, so a handler that needs independent choices takes them from one `get_ints_from_ranges` call.
  Constructing a `Randomizer` is possible but unsupported, and `seed` is internal, until a use case needs either.
- **Dataset updaters are internal.**
  `DatasetUpdater` and the list of updaters complement element handling (the `DeidentificationMethod` and `PatientIdentityRemoved` updates), and users cannot register their own today, so nothing is removed from the supported surface.
- **Internal handlers and the pipeline may change in any release.**
  A user who subclasses them is outside the contract.
  The documentation says so.
  A change confined to internals that preserves public behaviour needs no macro release.
  A change that affects documented behaviour or anonymized output follows ADR-0002 (and ADR-0008) regardless of which module implements it.
- **Anything added later**, such as a way to select or define profiles, joins this list in a meso release when it ships.
- **Documentation.**
  A short "Python API" section in the README lists the table above and links this ADR.
- **Check.**
  Each public module declares its exported names in `__all__`.
  A test imports every documented public name from its module path and verifies that each module's `__all__` matches the documented surface, so adding an export means updating the list.
  Methods are checked separately, by calling them.
  `__all__` declares intent; this ADR is the stability contract.

## Consequences

- The rename is a breaking change for anyone who imported internals.
  It happens once, in the macro release, and is listed in the release notes.
- Later changes confined to internals that preserve public behaviour need no announcement beyond the notes; changes to documented behaviour or output are classified by ADR-0002 whichever module they touch.
- Changing a public name after 1.0 follows ADR-0002: announced one release ahead, deprecated, then removed in a macro release.
- The extension guide planned for 1.0 documents only the surface above.
- Users who want finer control than a custom handler gives (replacing how names are generated, for example) have no supported way to get it. A later release may add one.
