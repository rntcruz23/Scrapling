"""
Field extractor for the Scrapling wrapper.

Takes a parsed Scrapling Selector (or Response, which extends Selector)
and a config object, and returns plain Python dicts — no Scrapling types
leak out of this module.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Union

from wrapper.config import FieldConfig, ItemsConfig, TopLevelConfig

if TYPE_CHECKING:
    from scrapling.parser import Selector


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_css(selector: str, attr: str | None) -> str:
    """Append the appropriate CSS pseudo-element for text or attribute extraction."""
    if attr:
        return f"{selector}::attr({attr})"
    return f"{selector}::text"


def _apply_regex(text: str, pattern: str) -> str | None:
    """
    Apply a regex to text and return the first captured group, or the whole
    match if there are no groups, or None if the pattern doesn't match.
    """
    match = re.search(pattern, text)
    if not match:
        return None
    return match.group(1) if match.lastindex else match.group(0)


# ---------------------------------------------------------------------------
# Core extraction
# ---------------------------------------------------------------------------

def _parse_number(value) -> float | None:
    """
    Parse a number written with any common thousands/decimal convention.

    - Both "." and "," present: the last one is the decimal separator
      ("1.234,56" → 1234.56, "1,234.56" → 1234.56).
    - One separator repeated: thousands grouping ("1.400.000" → 1400000).
    - One separator once: thousands if exactly 3 digits follow and 1–3 non-zero
      digits precede it ("120.000" → 120000, "120,000" → 120000); decimal
      otherwise ("12,5" → 12.5, "0.125" → 0.125, "1234.567" → 1234.567).
      Ambiguous case: "12.500" is read as 12500, which is right for prices.
    - A minus sign counts only in front of the number ("-5" → -5); a dash
      between digits ("2 - 80") makes the value unparseable.

    Currency symbols, spaces and other text are ignored. Returns None when no
    number can be read.
    """
    s = re.sub(r"[^\d.,-]", "", str(value))
    negative = s.startswith("-")
    if "-" in s[1:]:
        return None
    s = s.lstrip("-").rstrip(".,")
    if not s or not any(c.isdigit() for c in s):
        return None
    if s[0] in ".,":
        s = "0" + s

    if "." in s and "," in s:
        decimal = "." if s.rfind(".") > s.rfind(",") else ","
        thousands = "," if decimal == "." else "."
        s = s.replace(thousands, "")
        if s.count(decimal) > 1:
            return None
        s = s.replace(decimal, ".")
    elif "." in s or "," in s:
        sep = "." if "." in s else ","
        parts = s.split(sep)
        if len(parts) > 2:
            s = "".join(parts)
        else:
            head, tail = parts
            if len(tail) == 3 and 1 <= len(head) <= 3 and head != "0":
                s = head + tail
            else:
                s = head + "." + tail

    try:
        number = float(s)
    except ValueError:
        return None
    return -number if negative else number


def _coerce(value, type_name: str | None):
    """Apply optional type coercion to a single extracted string value."""
    if type_name is None or value is None:
        return value
    if type_name in ("int", "float"):
        number = _parse_number(value)
        if number is None:
            return None
        return int(number) if type_name == "int" else number
    return str(value)


def extract_field(
    element: "Selector",
    field_cfg: FieldConfig,
) -> Union[str, list, None]:
    """
    Extract a single named field from a Selector element.

    Returns:
        - A plain str (or int/float if type is set) when all=False, or None if nothing matched.
        - A list when all=True (may be empty).
    """
    css = _build_css(field_cfg.selector, field_cfg.attr)
    results = element.css(css)

    if field_cfg.all:
        raw_values = [str(v) for v in results.getall()]
        if field_cfg.regex:
            applied = [_apply_regex(v, field_cfg.regex) for v in raw_values]
            raw_values = [v for v in applied if v is not None]
        return [_coerce(v, field_cfg.type) for v in raw_values]

    # single-value path
    raw = results.get()
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    if field_cfg.regex:
        text = _apply_regex(text, field_cfg.regex)
    return _coerce(text, field_cfg.type)


def extract_items(page: "Selector", cfg: ItemsConfig) -> list[dict]:
    """
    Find every element matching cfg.container and extract cfg.fields from each.

    Returns a list of dicts, one per container element.  Fields that yield
    no content are stored as None (or [] when all=True).
    """
    records: list[dict] = []
    containers = page.css(cfg.container)

    for element in containers:
        record: dict = {}
        for field_name, field_cfg in cfg.fields.items():
            record[field_name] = extract_field(element, field_cfg)
        records.append(record)

    return records


def extract_top_level(page: "Selector", cfg: TopLevelConfig) -> dict:
    """
    Extract cfg.fields from the page root (non-repeating, single-record pages).

    Returns a single dict.
    """
    record: dict = {}
    for field_name, field_cfg in cfg.fields.items():
        record[field_name] = extract_field(page, field_cfg)
    return record
