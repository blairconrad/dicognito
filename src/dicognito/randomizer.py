"""Utilities for transforming values into hard-to-predict integers."""

from __future__ import annotations

import hmac
import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

__all__ = ["Randomizer"]


class Randomizer:
    """Source of hard-to-predict numbers."""

    # 64 bits fewer than to_int provides, so the remainders are very nearly uniform.
    _MAX_COMBINATIONS = 2**192

    def __init__(self, seed: str) -> None:
        """
        Create a new Randomizer.

        Parameters
        ----------
        seed
            Used to convert input values into large integers.
            The results are completely determined by the
            given seed and the input value.

        """
        self._seed = seed

    def to_int(self, original_value: str) -> int:
        """
        Convert an original data element value into a large integer.

        Parameters
        ----------
        original_value
            The original value that will ultimately be replaced.

        """
        digest = hmac.new(self._seed.encode("utf8"), original_value.encode("utf8"), "sha256").digest()
        return int.from_bytes(digest, "big")

    def get_ints_from_ranges(self, original_value: str, *suprema: int) -> Sequence[int]:
        """
        Convert an original value into a series of integers.

        Each value will be between 0 (inclusive) and one of the suprema
        (exclusive) passed in.

        Parameters
        ----------
        original_value
            The original value that will ultimately be replaced.

        suprema : sequence of int
            The upper bounds for each of the desired integer ranges.
            Each must be at least 1, and their product at most 2**192.

        Raises
        ------
        ValueError
            If a supremum is less than 1, or the product of the suprema is
            greater than 2**192.

        """
        if any(s < 1 for s in suprema):
            message = f"Every supremum must be at least 1, but got {suprema}."
            raise ValueError(message)
        if math.prod(suprema) > self._MAX_COMBINATIONS:
            message = f"The product of the suprema must be at most 2**192, but got {suprema}."
            raise ValueError(message)

        big_int = self.to_int(original_value)
        result = []
        for s in suprema:
            result.append(big_int % s)
            big_int //= s
        return result
