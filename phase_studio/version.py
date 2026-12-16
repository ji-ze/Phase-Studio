"""Single runtime version source for every Phase Studio entry point."""

VERSION = "2.0.8-development"


def display_version(version: str = VERSION) -> str:
    """User-facing version label derived from the central runtime version.

    Strips the development/build provenance suffix (e.g.
    "2.0.8-development" -> "2.0.8") for window titles, the header version
    badge and other user-facing surfaces. The full provenance string stays
    available through VERSION itself -- About, diagnostics and build
    metadata keep reporting it; nothing here marks a development build as
    a published release or changes updater/signing behaviour.
    """
    return version.split("-", 1)[0].strip() or version

