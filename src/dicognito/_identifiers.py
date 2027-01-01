"""Make new identifiers."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from dicognito._rules import Context

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
_LENGTH = 12


def identifier_replacer(prefix: str, suffix: str) -> Callable[[str, Context], str]:
    """Return a function that makes new identifiers with a prefix and a suffix, either of which may be empty."""
    ranges = [len(_ALPHABET)] * (_LENGTH - len(prefix) - len(suffix))

    def new_identifier(value: str, context: Context) -> str:
        indices = context.randomizer.get_ints_from_ranges(value, *ranges)
        return prefix + "".join(_ALPHABET[i] for i in indices) + suffix

    return new_identifier
