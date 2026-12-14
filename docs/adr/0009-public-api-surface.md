# 9. The public API is Anonymizer and its handler extension points

Status: Accepted

Date: 2026-12-13

## Context

ADR-0002 names the Python API as one of three contracts with users, and promises that changes to it are announced.
Nothing says which names the API contains.
Every module under `dicognito` is importable, `__all__` lists only `__version__`, and the README shows `dicognito.anonymizer.Anonymizer` and, in the release notes, `dicognito.value_keeper.ValueKeeper`.
Anything else that someone imported works by accident, and changing it would be a breaking change by SemVer's reading and an unannounced one by EffVer's.

The roadmap plans work that renames and removes internals before 1.0 (the profile engine in 1.x replaces the handlers, the pipeline and the filters belong to the command line), and a release candidate that exposes the right names is the cheapest time to make that cut.

## Options considered

1. **Everything importable stays supported.**
   No work.
   Every future refactor is a breaking change.
2. **`Anonymizer` only.**
   The smallest surface.
   Custom handlers, which the release notes advertise (`add_element_handler`, 0.17.0), stop being supported.
3. **`Anonymizer` and the handler extension points.**
   What the documentation already shows users doing, and nothing more.
4. **Also the randomizer and the built-in anonymizers**, so that users can subclass `PNAnonymizer` and the rest.
   The largest promise, on classes the profile engine is meant to replace.

## Decision

Option 3.
The public Python API is:

| Module | Public names | Why |
|---|---|---|
| `dicognito.anonymizer` | `Anonymizer`: its constructor arguments, `anonymize`, `describe_actions`, `add_element_handler` | The entry point |
| `dicognito.element_anonymizer` | `ElementAnonymizer`: `__call__`, `describe_actions`, and the chain-of-responsibility contract in its docstring | What a custom handler implements |
| `dicognito.value_keeper` | `ValueKeeper` | A ready-made handler that users add |
| `dicognito.exceptions` | `TagError` | Raised by `ValueKeeper`, so callers catch it |
| `dicognito` | `__version__` | |

The command line (`dicognito` and `python -m dicognito`) is public too: its options, their defaults and its exit codes.

**Everything else is internal.**
Each other module is renamed with a leading underscore (`_randomizer`, `_pnanonymizer`, `_pipeline`, `_filters` and so on), the convention `_config` and `_version` already follow.
Names inside the public modules that are not listed above are also internal, and a leading underscore marks them as such where practical.

- **No deprecated aliases.**
  Users move from 0.19.x straight to the next release (ADR-0002, the roadmap), which changes output for everyone, so they read the release notes anyway.
  The notes list the renamed modules under "Changed".
  Aliases would add `DeprecationWarning` machinery for a release that has no predecessor to warn from.
- **The handler contract is public.**
  `ElementAnonymizer.__call__` returns `True` when the handler took responsibility for the element, whether it removed, replaced or kept it, and `False` otherwise (#231).
  `Anonymizer.add_element_handler` puts a handler at the front of the chain, ahead of every built-in handler.
  Both are covered by the stability promise.
- **Internal handlers, `Randomizer` and the pipeline may change in any release.**
  A user who subclasses them is outside the contract.
  The documentation says so.
- **Profile types** (ADR-0007, roadmap) are not in 1.0.
  They are added to this list, in a meso release, when the engine ships.
- **Documentation.**
  A short "Python API" section in the README lists the table above and links this ADR.
- **Check.**
  A test imports each public name from its module path, and fails if a public module gains an unlisted public name without an entry in a checked-in list, so a new name is a decision.

## Consequences

- The rename is a breaking change for anyone who imported internals.
  It happens once, in the macro release, and is listed in the release notes.
- Later changes to internals are micro or meso releases (ADR-0002) and need no announcement beyond the notes.
- Changing a public name after 1.0 follows ADR-0002: announced one release ahead, deprecated, then removed in a macro release.
- The extension guide planned for 1.0 documents only the surface above.
- Users who want finer control than a custom handler gives (replacing how names are generated, for example) have no supported way to get it until the profile engine arrives.
