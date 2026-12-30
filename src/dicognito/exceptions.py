"""Defines Dicognito custom exceptions."""

__all__ = ["TagError"]


class TagError(ValueError):
    """Error raised when a tag name does not properly define a DICOM tag."""

    def __init__(self, tag: str):
        """
        Create a new TagError.

        Parameters
        ----------
        tag : str
            The malformed DICOM tag name.

        """
        message = f"Bad tag name '{tag}'. Must be a well-known DICOM element name or a tag in the form 'gggg,eeee', where each character is a hexadecimal digit or 'x' to match any digit (for example, '0010,0020' or '60xx,3000')."
        super().__init__(message)
