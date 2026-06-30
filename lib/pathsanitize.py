"""Filesystem path component sanitization."""

from __future__ import annotations

# Characters that are illegal or problematic in filesystem path components,
# together with their safe replacements.
PATH_SUBSTITUTIONS: list[tuple[str, str]] = [
    ("*", "_star"),
    ("?", "_qm"),
    ("<", "_lt"),
    (">", "_gt"),
    ('"', "_dq"),
    ("|", "_pipe"),
    ("[", "_lsb"),
    ("]", "_rsb"),
    (":", "_col"),
]


def sanitize_path_component(value: str) -> str:
    """Replace characters that are unsafe in filesystem path components.

    The logical key (e.g. ``A.*``) is preserved in the PSV; only the
    on-disk path segment receives sanitized characters (e.g. ``A._star``).
    """
    for char, replacement in PATH_SUBSTITUTIONS:
        value = value.replace(char, replacement)
    return value
