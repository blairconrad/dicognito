"""Make earlier dates, all by the same number of days."""

from __future__ import annotations

import datetime as dt
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dicognito._rules import Context

_MINIMUM_OFFSET_DAYS = 62
_MAXIMUM_OFFSET_DAYS = 730
_UTC_OFFSET_RE = re.compile(r"[+-]\d{4}$")


def earlier_date(value: str, context: Context) -> str:
    """Return an earlier DA value."""
    # The ACR-NEMA Standard 300 (predecessor to DICOM) supported format
    # YYYY.MM.DD. Accept it.
    return _shift(value.replace(".", ""), context)[:8]


def earlier_datetime(value: str, context: Context) -> str:
    """Return an earlier DT value, with the same time of day and any UTC offset."""
    if match := _UTC_OFFSET_RE.search(value):
        return _shift(value[: match.start()], context) + match.group(0)
    return _shift(value, context)


def _shift(value: str, context: Context) -> str:
    days = context.randomizer.to_int("date_offset") % (_MAXIMUM_OFFSET_DAYS - _MINIMUM_OFFSET_DAYS)
    offset = dt.timedelta(days=days + _MINIMUM_OFFSET_DAYS)

    datetime_format = "%Y%m%d%H"[: len(value) - 2]
    original = dt.datetime.strptime(value[:10], datetime_format)  # noqa: DTZ007
    shifted = (original - offset).strftime(datetime_format)
    return shifted + value[len(shifted) :]
