# utils/metadata.py
"""Tracks catalog type (anchor/bolt) and Advance Steel version per attached
database. Stored as a local JSON sidecar -- NOT written into the mdf itself,
since we don't want extra tables Advance Steel's importer wouldn't expect.

The sidecar is runtime state: it is git-ignored, written atomically through a
same-directory temporary file, and guarded by a process-local lock. It also
carries the delivered-library origin flag, so read/write access fails closed:
missing, unreadable, malformed or incomplete metadata never permits writes.
"""

import json
import os
import tempfile
import threading

import config

_lock = threading.Lock()

# Compatibility: older callers/tests may patch either this module attribute or
# config.METADATA_FILE. Resolve the active path without caching a stale value.
_INITIAL_METADATA_FILE = config.METADATA_FILE
METADATA_FILE = _INITIAL_METADATA_FILE

# Advance Steel ships these libraries; they are delivered templates, so the
# tool must treat anything attached from them as read-only (see AGENTS.md,
# "Database roles").
LIBRARY_FILES = {
    "astordetails": "delivered templates/styles library",
    "astordetailsbase": "delivered drawing-style lookup library",
    "astoraddin": "user overrides library",
    "astorbase": "delivered fasteners library",
    "astorsettings": "delivered global defaults library",
}


class MetadataError(RuntimeError):
    """Raised when the runtime metadata sidecar cannot be trusted."""


def metadata_file() -> str:
    if METADATA_FILE != _INITIAL_METADATA_FILE:
        return METADATA_FILE
    return config.METADATA_FILE


def library_kind(mdf_filename: str):
    """Library name when the attachment came from a delivered Astor*.mdf file."""
    base = os.path.splitext(os.path.basename(str(mdf_filename or "")))[0]
    return base.strip().lower() if base.strip().lower() in LIBRARY_FILES else None


def library_label(kind: str):
    return LIBRARY_FILES.get(str(kind or "").lower())


def _clean(data) -> dict:
    """Validate the JSON shape and drop empty/migrated library flags."""
    if not isinstance(data, dict):
        raise MetadataError("Catalog metadata sidecar must contain a JSON object.")
    cleaned = {}
    for name, entry in data.items():
        if not isinstance(name, str) or not isinstance(entry, dict):
            raise MetadataError(f"Catalog metadata entry for {name!r} is malformed.")
        entry = dict(entry)
        if "library" in entry:
            kind = entry["library"]
            if kind is None or kind == "":
                entry.pop("library", None)
            elif not isinstance(kind, str) or not kind.strip():
                raise MetadataError(
                    f"Catalog metadata library flag for {name!r} is malformed."
                )
            else:
                entry["library"] = kind.strip().lower()
        cleaned[name] = entry
    return cleaned


def _load_strict() -> dict:
    path = metadata_file()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise MetadataError(f"Catalog metadata sidecar is missing: {path}") from exc
    except (OSError, ValueError) as exc:
        raise MetadataError(
            f"Catalog metadata sidecar is unreadable or corrupt: {exc}"
        ) from exc
    return _clean(data)


def _save(data: dict):
    """Atomically write the sidecar beside the target and clean up on failure."""
    path = metadata_file()
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd = None
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(
            prefix=f".{os.path.basename(path)}.",
            suffix=".tmp",
            dir=directory,
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd = None
            json.dump(_clean(data), handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
        try:
            dir_fd = os.open(directory, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
    except Exception:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


def _load_for_write() -> dict:
    """Load existing metadata for mutation; a missing file starts empty."""
    path = metadata_file()
    if not os.path.exists(path):
        return {}
    return _load_strict()


def state_problem():
    """Readable description when the sidecar cannot be trusted, else None."""
    try:
        _load_strict()
    except MetadataError as exc:
        return str(exc)
    return None


def all_meta() -> dict:
    try:
        return _load_strict()
    except MetadataError:
        return {}


def get(database: str) -> dict:
    entry = all_meta().get(database)
    return entry if isinstance(entry, dict) else {}


def block_reason(database: str):
    """Why writes to `database` must be blocked, or None when safe.

    Fails closed when the sidecar is missing/corrupt/unreadable or when the
    database has no recorded metadata entry, because catalog provenance cannot
    then be verified (a delivered-library attachment may exist under any name).
    """
    try:
        data = _load_strict()
    except MetadataError as exc:
        return (
            f"Catalog metadata is unavailable ({exc}), so Catalog Studio cannot "
            "verify this database's library origin. Writes are blocked; restore "
            "the metadata sidecar or reattach the catalog."
        )
    entry = data.get(database)
    if not isinstance(entry, dict):
        return (
            f"No catalog metadata is recorded for '{database}', so Catalog Studio "
            "cannot verify its library origin. Writes are blocked; reattach the "
            "catalog under this name or restore the metadata sidecar."
        )
    library = entry.get("library")
    if not library:
        return None
    label = library_label(library) or f"{library}.mdf"
    return (
        f"'{database}' was attached from a delivered Advance Steel library ({label}). "
        f"Catalog Studio keeps that copy read-only; attach a copy under a new name "
        f"to edit it."
    )


def check_writable():
    """Prove the sidecar can be read and atomically rewritten before side effects.

    Does not remove any entry; a missing sidecar is initialized empty and a
    corrupt/unwritable one raises MetadataError.
    """
    with _lock:
        data = _load_for_write()
        _save(data)


def prepare_database(database: str):
    """Clear any previous entry for a name that is about to be (re)created.

    Called before the side effectful attach/create operations: this both
    prevents a stale library flag carrying over to a reused name and verifies
    that metadata can be persisted before SQL Server or the container changes.
    """
    with _lock:
        data = _load_for_write()
        data.pop(database, None)
        _save(data)


def set_meta(database: str, catalog_type: str = None, as_version: int = None,
             library: str = None):
    """Record/update one database's runtime metadata atomically.

    `library` is the full library provenance for this operation: a truthy kind
    sets it, while None/"" clears any stale flag. Ordinary catalogs therefore
    omit the key entirely.
    """
    with _lock:
        data = _load_for_write()
        entry = data.get(database)
        if not isinstance(entry, dict):
            entry = {}
        else:
            entry = dict(entry)
        if catalog_type is not None:
            entry["catalog_type"] = catalog_type
        if as_version is not None:
            entry["as_version"] = as_version
        kind = str(library).strip().lower() if library else ""
        if kind:
            entry["library"] = kind
        else:
            entry.pop("library", None)
        data[database] = entry
        _save(data)


def remove(database: str):
    with _lock:
        data = _load_for_write()
        if database not in data:
            return
        data.pop(database, None)
        _save(data)
