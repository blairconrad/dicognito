"""Replace UIs with a new value."""

import uuid

from pydicom.uid import UID

# Fixed namespace for dicognito's name-based UUIDs. Never change it, or the same
# seed will stop producing the same UIs.
DICOGNITO_NAMESPACE = uuid.UUID("220d81d1-0385-470f-9194-f7c213aa7490")


class UIAnonymizer:
    """
    UI anonymizer.

    Replaces any UID except a valid one assigned by DICOM (one that starts with "1.2.840.10008.").
    """

    def __init__(self, seed: str) -> None:
        """Create a new UIAnonymizer."""
        self._seed_namespace = uuid.uuid5(DICOGNITO_NAMESPACE, seed)

    def replace_ui(self, ui: UID) -> str:
        """Generate a new UID based on an original value, or return the original if DICOM assigned it."""
        # For a UID, is_private only means that it's not under the DICOM root, "1.2.840.10008.".
        # A malformed value wasn't issued by DICOM, even if it starts with the root, so it's replaced.
        if ui.is_valid and not ui.is_private:
            return ui
        return self._new_ui(ui)

    def _new_ui(self, ui: str) -> str:
        # A UID made from a UUID, as described in DICOM PS3.5 section B.2.
        return f"2.25.{uuid.uuid5(self._seed_namespace, ui).int}"
