"""
wikiops/refs.py - Reference Extraction and Restoration Module

Extracts <ref> tags from WikiText and replaces them with short, self-closing
named tags (e.g. <ref name="auto1" />) so the user can edit the text without
the long citations getting in the way. After editing, the short tags are
swapped back for the original ref content.

Design Decisions:
    - Placeholder format: <ref name="NAME" /> (a short self-closing tag).
    - A ref that already has a name keeps that name in its placeholder.
    - A ref without a name receives a default name ("auto1", "auto2", ...),
      chosen so it never collides with a name already used in the text.
    - Refs that are already self-closing (<ref name="x" />) are left untouched.
    - The original ref text is stored as an exact substring, so restoring
      brings back the original formatting (an unnamed ref comes back unnamed).
    - During restoration, only the FIRST occurrence of each name is expanded
      to the full ref; later occurrences stay short, which is how MediaWiki
      reuses a named ref.

Thread Safety:
    This module is stateless and thread-safe. All functions are pure.

Example:
    >>> text = 'A<ref>First</ref>B<ref name="x">Second</ref>C<ref name="x" />'
    >>> editable, refs = extract_refs_from_text(text)
    >>> editable
    'A<ref name="auto1" />B<ref name="x" />C<ref name="x" />'
    >>> restore_refs_in_text(editable, refs) == text
    True
"""

from __future__ import annotations

import re
from typing import Dict, Final, List, Optional, Set, Tuple

import wikitextparser as wtp


# Prefix of the default names given to refs that have no name.
DEFAULT_NAME_PREFIX: Final[str] = "auto"

# Matches a short self-closing ref tag that carries a name attribute (ends with '/>').
# The name is captured in one of three groups: double-quoted, single-quoted
# or unquoted.
SHORT_REF_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"""<ref\s+name\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'/>]+))\s*/>""",
    re.IGNORECASE,
)

# Type alias: name -> original full ref text
RefsMap = Dict[str, str]


def _get_ref_name(tag: "wtp.Tag") -> Optional[str]:
    """Return the stripped name attribute of a ref tag, or None if missing."""
    value = tag.attrs.get("name")
    if value is None:
        return None
    value = value.strip()
    return value or None


def _is_self_closing(raw: str) -> bool:
    """Return True if the raw tag text is a self-closing tag (ends with '/>')."""
    return raw.rstrip().endswith("/>")


def extract_refs_from_text(text: str) -> Tuple[str, RefsMap]:
    """
    Replace every <ref>...</ref> in WikiText with a short self-closing tag.

    - Named ref with content  -> <ref name="its-name" />
    - Unnamed ref with content -> <ref name="autoN" /> (N is a free number)
    - Already self-closing refs are not touched.

    Args:
        text: The raw WikiText content.

    Returns:
        A tuple of:
            - modified_text: the text with the short tags in place of the refs.
            - refs_map: maps each name used in a short tag to the exact
              original ref text it replaced.

    Example:
        >>> text = 'A<ref>First</ref>B<ref name="x">Second</ref>'
        >>> modified, refs = extract_refs_from_text(text)
        >>> modified
        'A<ref name="auto1" />B<ref name="x" />'
        >>> refs
        {'auto1': '<ref>First</ref>', 'x': '<ref name="x">Second</ref>'}
    """
    parsed = wtp.parse(text)

    # Keep only <ref> tags, in document order.
    tags = [t for t in parsed.get_tags() if (t.name or "").lower() == "ref"]
    tags.sort(key=lambda t: t.span[0])

    # Names already present in the text: default names must avoid these.
    used_names: Set[str] = set()
    for tag in tags:
        name = _get_ref_name(tag)
        if name:
            used_names.add(name)

    counter = 0

    def next_default_name() -> str:
        """Return the next free default name such as 'auto1'."""
        nonlocal counter
        while True:
            counter += 1
            candidate = f"{DEFAULT_NAME_PREFIX}{counter}"
            if candidate not in used_names:
                used_names.add(candidate)
                return candidate

    refs_map: RefsMap = {}
    replacements: List[Tuple[int, int, str]] = []
    # Names that already own a full ref (so a duplicate definition gets a new name).
    defined: Set[str] = set()

    for tag in tags:
        start, end = tag.span
        raw = text[start:end]

        # Already short: nothing to extract.
        if _is_self_closing(raw):
            continue

        name = _get_ref_name(tag)
        # A quote inside the name would break the generated attribute,
        # and a duplicated definition would collide in the map.
        if name is None or '"' in name or name in defined:
            name = next_default_name()
        defined.add(name)

        refs_map[name] = raw
        replacements.append((start, end, f'<ref name="{name}" />'))

    # Apply from the end so earlier indices stay valid.
    modified = text
    for start, end, placeholder in reversed(replacements):
        modified = modified[:start] + placeholder + modified[end:]

    return modified, refs_map


def restore_refs_in_text(text: str, refs_map: RefsMap) -> str:
    """
    Replace the short ref tags with the original ref content.

    The first occurrence of each known name is expanded to the stored original
    ref. Later occurrences of the same name, and names that are not in the
    map, are left as they are.

    Args:
        text: The edited text containing short <ref name="..." /> tags.
        refs_map: The map returned by extract_refs_from_text.

    Returns:
        The text with the original refs restored.

    Example:
        >>> refs = {'auto1': '<ref>First</ref>'}
        >>> restore_refs_in_text('A<ref name="auto1" />', refs)
        'A<ref>First</ref>'
        >>> restore_refs_in_text('<ref name="zzz" />', refs)
        '<ref name="zzz" />'
    """
    restored: Set[str] = set()

    def _repl(match: re.Match[str]) -> str:
        # Pick whichever capture group matched the name.
        name = next(g for g in match.groups() if g is not None).strip()

        if name not in refs_map or name in restored:
            return match.group(0)

        restored.add(name)
        return refs_map[name]

    return SHORT_REF_PATTERN.sub(_repl, text)
