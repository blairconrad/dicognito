"""Make new UIDs."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydicom.uid import UID

    from dicognito._rules import Context

# Fixed namespace for dicognito's name-based UUIDs. Never change it, or the same
# seed will stop producing the same UIs.
DICOGNITO_NAMESPACE = uuid.UUID("220d81d1-0385-470f-9194-f7c213aa7490")


def uid_replacer(seed: str) -> Callable[[UID, Context], str]:
    """Return a function that makes new UIDs from a seed, and returns a valid UID assigned by DICOM unchanged."""
    seed_namespace = uuid.uuid5(DICOGNITO_NAMESPACE, seed)

    def new_uid(value: UID, _context: Context) -> str:
        # For a UID, is_private only means that it's not under the DICOM root, "1.2.840.10008.".
        # A malformed value wasn't issued by DICOM, even if it starts with the root, so it's replaced.
        if value.is_valid and not value.is_private:
            return value
        # A UID made from a UUID, as described in DICOM PS3.5 section B.2.
        return f"2.25.{uuid.uuid5(seed_namespace, value).int}"

    return new_uid
