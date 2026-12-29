# 13. Anonymize with an ordered list of rules, applied in one walk

Status: Accepted

Date: 2026-12-28

Amends [ADR-0004](0004-remove-private-attributes-by-default.md), [ADR-0009](0009-public-api-surface.md), [ADR-0011](0011-keep-tag-patterns.md), and [ADR-0012](0012-default-options-and-sequences.md).

## Context

dicognito anonymizes with a chain of element handlers.
Each element is offered to the handlers in turn until one takes responsibility for it, and a few dataset updaters then run on the whole object.
This suits a few handlers that each own a kind of value, such as person names or dates.

ADR-0007 and ADR-0012 add decisions about several hundred named attributes, and most of them, such as "remove `PatientComments`", are data and not behaviour.
The chain does not suit them, for these reasons:

- **The policy is scattered.**
  Each handler decides which attributes it owns and also computes their new values.
  Finding out what happens to one attribute means reading the handlers in order.
- **Descriptions can be wrong.**
  Each handler describes itself, separately from what it does and without knowing about the others.
  With `PatientName` kept, `describe_actions` lists both "Keep PatientName values" and "Replace all PN elements with anonymized values".
- **Nothing connects one element to the whole object.**
  A handler sees one element, and an updater sees the finished object, but neither can see what changed.
  The echo scan of ADR-0007 needs the original values that were replaced in the object.
- **A handler does not know which sequence an item belongs to.**
  ADR-0012 replaces `CodeValue` and `CodeMeaning` within `PersonIdentificationCodeSequence` only.

The command line has a similar problem.
Checking the input, saving the output, and printing the summary are filters in a pipeline with four hooks, two of which run in reverse order, so `main` does not show the order of events.

Changing the public API is cheapest before 1.0, which already changes it (ADR-0009).

## Options considered

1. **Keep the handlers as they are.**
   No work now.
   Every new attribute, and every special case within a sequence, adds to the problems above.
2. **Keep the handlers, and tidy them.**
   A base class checks for empty and multi-valued elements, and each object gets a context in which handlers record what they replace.
   This is a small change that can be made one handler at a time, and custom handlers need only a new parameter.
   The policy stays spread over the handlers, and rules within one sequence stay a special case.
3. **Write the policy as a list of rules, applied by one walker.**
   The policy can be read, searched, and described in one place.
   This is more work, and every custom handler has to be rewritten.

For option 3, the default's rules can be written in two ways:

- **By hand, grouped by topic.**
  A named attribute can be found by searching the rules.
- **Generated from PS3.15 Table E.1-1, with a list of exceptions.**
  This is shorter, but an attribute that only the table names cannot be found in the rules, and a new edition of the table could change the default without anyone deciding to.

## Decision

Option 3, with the default's rules written by hand.
A test compares them with Table E.1-1.

### The parts

| Part | What it does |
|---|---|
| **Rule** | Has one action, and one or more selectors for the attributes that it applies to |
| **Selector** | Matches attributes: by keyword, by tag or tag pattern (ADR-0011), by value representation (`VR("PN")`), or all private attributes (`PRIVATE`) |
| **Action** | Says what to do: `Keep`, `Remove`, `Empty`, `Replace`, or `AnonymizeItems` |
| **Replacer** | A function that turns one original value into a new one, called by `Replace` |
| **Walker** | Visits every element of an object, applies the first rule that matches it, and records what was done |
| **Dataset updater** | Runs once on the whole object after the walk, and can read what was done |

For example, part of the default looks like this, where each `replace.` name is a ready-made `Replace` action with a built-in replacer:

```python
[
    Rule(Remove(), PRIVATE),
    Rule(Remove(), "MilitaryRank", "Occupation"),
    Rule(replace.identifier, "AccessionNumber", "PatientID"),
    Rule(Empty(), "CurrentPatientLocation", "RequestingService"),
    Rule(replace.person_name, VR("PN")),
]
```

### Actions

- **`Keep()`** leaves the element exactly as it is, including everything in a sequence (see [Kept sequences](#kept-sequences)).
- **`Remove()`** removes the element, with any items.
- **`Empty()`** leaves the element with no value, or with zero items.
- **`Replace(function, description)`** replaces each value that is not empty with the function's result.
  It handles empty and multi-valued elements itself, so the function sees only one non-empty value at a time.
- **`AnonymizeItems(rule, ...)`** keeps a sequence and anonymizes its items, with the given rules ahead of the default's.
  With no rules, it only keeps a sequence that a later rule would remove or empty.

An attribute that no rule matches is kept, and if it is a sequence, its items are anonymized by the same rules.

### Precedence

The first rule that matches an element decides what happens to it.
Rules are tried in this order:

1. The user's rules, from the command line or Python, in the order given.
2. While the walker is inside a sequence that matched `AnonymizeItems`, that action's rules, at any depth.
   If such sequences are nested, the innermost one's rules come first.
3. The default's rules, with named attributes ahead of value representations.

So this rule replaces the codes and meanings of coded people, including those in a nested `EquivalentCodeSequence`, and no others, and a user can still keep `CodeMeaning`:

```python
Rule(
    AnonymizeItems(
        Rule(replace.identifier, "CodeValue"),
        Rule(replace.person_name, "CodeMeaning"),
    ),
    "PersonIdentificationCodeSequence",
)
```

### Private creators

ADR-0011's creator form, such as `0029,{SIEMENS CSA HEADER}08`, also keeps the creator's own element, so that the element it names stays interpretable.
Any action can now use the form, and every action except `Remove` keeps the creator's own element unchanged.

`Remove` with the creator form does not touch the creator's own element; the next rule that matches it decides.
That is normally the default's rule that removes everything private, so the creator is removed too.
It matters only when a user's rules remove one creator's attributes and then keep all other private attributes:

```python
[
    Rule(Remove(), "0029,{ACME}xx"),
    Rule(Keep(), PRIVATE),
]
```

The creator's element is visited first.
If it were removed, the rest of its block could no longer be recognized, and the second rule would keep it.
Instead, the block is removed and the creator's element stays, revealing only the creator's name.

### Kept sequences

**A sequence that matches `Keep` is kept whole: no other rule applies to anything inside it.**
This is the same for `--keep` with a sequence, and for a private sequence kept by `--keep-private` or `--keep-private-creator`.
Until now, the standard attributes in the items of a kept sequence were still anonymized, so "keep" did not mean what it says, and no single option kept a sequence unchanged.

A pattern keeps the sequences that it matches in the same way: `--keep 0010,xxxx` keeps everything in `OtherPatientIDsSequence`.
`AnonymizeItems` is the action for keeping a sequence while anonymizing its items.
Where ADR-0012 says that a sequence is kept and each attribute in its items follows its own row, it describes that behaviour, or that of a sequence that no rule matches, and not `Keep`.

### What the walker records

The walker makes a new list for each object, with an entry for each element that a rule changed or kept: the dataset that holds the element, its tag, its original and new values, and the rule.
Dataset updaters receive the list with the object.
Only the echo scan needs the list today, so it is added with the scan.
The updaters that set status attributes, such as `DeidentificationMethod`, ignore it.

- The echo scan learns from it which values were replaced, and which elements and sequences were kept and so must not be scanned.
- Nothing is shared between objects, so nothing has to be reset, and nothing is left over from an object that failed.
- The list holds original values, so it is never logged or written out.

### Descriptions

Each action describes itself, and `describe_actions` and `--what-if` describe the rules that are in effect.
An attribute named by a rule is not described if an earlier rule already covers it.
A rule can have a heading, so that a rule with many attributes is described in one paragraph.

### The public API

This table replaces the one in ADR-0009:

| Module | Public names | Why |
|---|---|---|
| `dicognito.anonymizer` | `Anonymizer`: its constructor, `anonymize`, and `describe_actions` | The entry point |
| `dicognito.rules` | `Rule`; the actions `AnonymizeItems`, `Empty`, `Keep`, `Remove`, and `Replace`; the selectors `PRIVATE` and `VR`; and the types `Action`, `Selector`, and `Context` | What users write rules with, and the types that a custom action, selector, or replacer needs |
| `dicognito.randomizer` | `Randomizer`: `to_int` and `get_ints_from_ranges`, but not its constructor or `seed` | What a custom replacer derives pseudonyms with |
| `dicognito.exceptions` | `TagError` | Raised for a selector that is not a keyword, a tag, or a valid pattern |
| `dicognito` | `__version__` | |

A user's rules are given when the `Anonymizer` is created:

```python
def test_id(value, context):
    return f"TEST-{context.randomizer.to_int(value) % 10**6}"


anonymizer = Anonymizer(
    rules=[
        Rule(Replace(test_id, "a test ID"), "PatientID"),
        Rule(Keep(), "StudyDescription"),
    ],
)
```

- A string is a keyword, a tag, or a pattern, in the same notation as `--keep`.
- `Context` has one attribute, `randomizer`, which is the instance that the built-in replacers use.
- A custom action or selector is a small class with two methods: one to do its work, and one to describe it.
- `ElementAnonymizer`, `ValueKeeper`, `Anonymizer.add_element_handler`, `Anonymizer.randomizer`, and the constructor's `keep_private` argument are removed.
  `Rule(Keep(), PRIVATE)` does what `keep_private=True` did.
- The walker, its record, the dataset updaters, the built-in replacers, and the default's list of rules are internal.

### The command line

One explicit loop replaces the pipeline and its filters.
For each file, it reads the object, checks it for burned-in annotation, anonymizes it, saves it, and adds it to the summary.
The options that keep attributes become the user's rules: `--keep X` is `Rule(Keep(), X)`, and `--keep-private` is `Rule(Keep(), PRIVATE)`.
The loop and its parts are internal.

### Not included

- **Profiles.**
  A profile would be another function that returns a list of rules, so nothing more is needed until there is a second one.
- **A file of rules.**
  It would use the same selectors and action names, so it can be added if users ask for it.
- **Priorities on rules.**
  Their order is enough.
- **`--remove`.**
  ADR-0012 planned this option for removing attributes that the default keeps.
  A rule in Python does that, such as `Rule(Remove(), "PatientAge", "PatientWeight")`, and the option can be added later if users ask for it.
- **Command-line plugins.**
  They need a public contract and a way to find and load other people's code.
  Nothing here prevents them: the loop is internal, so it can still change to suit them, and rules are plain values that a plugin could supply.

## Consequences

- What happens to a named attribute can be found by searching one list.
  An attribute matched by its value representation or by a pattern still needs the rules to be read in order.
- Most of the remaining changes to the default are lists of attributes in rules.
- Every custom element handler has to be rewritten, usually as a function and a rule.
  The release notes explain how, with an example for a custom handler and one for `ValueKeeper`.
  There are no deprecated aliases, for the reason given in ADR-0009.
  Removing public names is a macro change under ADR-0002, and it ships in 1.0.
- The restructuring changes no output, which the expected-output files check, and it comes before the remaining changes to the default, so that those are written only once.
- Keeping a sequence whole changes output for anyone who keeps a sequence, including with `--keep-private`.
  It is a separate macro change, made after the restructuring and before 1.0, and is listed under "Output changes".
- Names, identifiers, dates, and UIDs inside a kept sequence survive, and a UID there no longer matches the object that it refers to if that object's UID was replaced.
  The help text for `--keep`, `--keep-private`, and `--keep-private-creator` says so, and `--what-if` says that everything in a kept sequence is kept.
- Keeping an attribute does not keep a sequence that holds it: if the sequence is removed, the attribute goes with it.
- Changing the order of the default's rules can change output, so it is reviewed as an output change.
