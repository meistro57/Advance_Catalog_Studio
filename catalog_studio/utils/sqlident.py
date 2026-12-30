# utils/sqlident.py
"""Shared SQL Server identifier validation and bracket quoting.

Two identifier policies are deliberately distinct:

* **Database names** keep the strict legacy policy (ASCII letters, digits and
  underscores only). They are used in ``CREATE/ALTER/DETACH DATABASE``
  statements and in connection settings.
* **Catalog table/column identifiers** may contain spaces and a small set of
  punctuation used by real Advance Steel exports (for example ``Number of
  Points`` and ``Diameter1 (mm)``), but never statement separators, quote
  characters, brackets, control characters or overlong names. Callers also
  validate existence/scope against the attached database's catalog metadata
  where appropriate; quoting is a second line of defence.

Values must stay parameterized; these helpers are only for identifiers.
"""

import re

MAX_IDENTIFIER_LENGTH = 128
_DATABASE_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")
_EXTRA_IDENTIFIER_CHARS = frozenset(" _-()")


def valid_database_name(name) -> bool:
    return (
        isinstance(name, str)
        and 0 < len(name) <= MAX_IDENTIFIER_LENGTH
        and bool(_DATABASE_NAME_RE.fullmatch(name))
    )


def validate_database_name(name) -> str:
    if not valid_database_name(name):
        raise ValueError(
            f"Invalid database name: {name!r}. Use letters, numbers and "
            "underscores only (maximum 128 characters)."
        )
    return name


def valid_identifier(name) -> bool:
    """True when ``name`` is a safe single SQL Server table/column identifier."""
    if not isinstance(name, str) or not name or len(name) > MAX_IDENTIFIER_LENGTH:
        return False
    if name != name.strip():
        return False
    for char in name:
        if char.isalnum() or char in _EXTRA_IDENTIFIER_CHARS:
            continue
        return False
    return True


def validate_identifier(name) -> str:
    if not valid_identifier(name):
        raise ValueError(
            f"Invalid SQL identifier: {name!r}. Table/column names may use "
            "letters, digits, spaces and _ - ( ) only."
        )
    return name


def quote_identifier(name) -> str:
    """Validate and return ``name`` as a safely bracketed SQL Server identifier."""
    value = validate_identifier(name)
    return "[" + value.replace("]", "]]") + "]"


def quote_database_name(name) -> str:
    """Validate a strict database name and bracket-quote it."""
    return "[" + validate_database_name(name) + "]"


def quote_qualified_identifier(*parts) -> str:
    """Quote a server/database/schema/object chain, e.g. ``[dbo].[My Table]``."""
    if not parts or len(parts) > 4:
        raise ValueError("Expected one to four identifier parts.")
    return ".".join(quote_identifier(part) for part in parts)
