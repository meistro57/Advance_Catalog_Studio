# utils/staging.py
"""Manages the uploads/ and exports/ folders — pairing mdf+ldf files,
suggesting a clean database name from the filename, and resolving an attach
selection against the canonical staged inventory before any copy or SQL work."""

import os
import re

from config import UPLOAD_DIR, EXPORT_DIR
from utils import staging_cleanup


class StagedPairError(ValueError):
    """Raised when an attach selection is not a trusted staged MDF/LDF pair."""


def list_staged_pairs():
    """Return [{base, mdf, ldf}] for every .mdf in uploads/, paired with a
    same-basename .ldf if one exists."""
    files = os.listdir(UPLOAD_DIR)
    mdfs = [f for f in files if f.lower().endswith(".mdf")]
    pairs = []
    for mdf in sorted(mdfs):
        base = mdf[:-4]
        ldf_candidate = base + "_log.ldf"
        ldf = ldf_candidate if ldf_candidate in files else None
        if ldf is None:
            alt = base + ".ldf"
            ldf = alt if alt in files else None
        pairs.append({"base": base, "mdf": mdf, "ldf": ldf})
    return pairs


def suggest_db_name(base: str) -> str:
    name = re.sub(r"[^A-Za-z0-9]+", "", base)
    return name or "Catalog"


def list_exports():
    return sorted(os.listdir(EXPORT_DIR))


def resolve_staged_pair(upload_dir: str, base: str, mdf: str, ldf: str) -> dict:
    """Resolve a browser-submitted attach selection against server-side staging.

    The submitted names only select a row from the canonical top-level staging
    inventory. Both files must be regular, non-symlink catalog files contained
    in `upload_dir` and form one matching pair with the submitted base name.
    Returns the validated pair with resolved source paths for the copy step.
    """
    if not all(isinstance(value, str) for value in (base, mdf, ldf)):
        raise StagedPairError("Invalid staged file selection.")
    if not staging_cleanup.validate_name(mdf) or not mdf.lower().endswith(".mdf"):
        raise StagedPairError(f"Invalid staged MDF filename: {mdf!r}")
    if not staging_cleanup.validate_name(ldf) or not ldf.lower().endswith(".ldf"):
        raise StagedPairError(f"Invalid staged LDF filename: {ldf!r}")
    if not base or base != mdf[:-4]:
        raise StagedPairError("Submitted pair identity does not match the staged MDF file.")
    if ldf not in (base + "_log.ldf", base + ".ldf"):
        raise StagedPairError("Submitted LDF does not match the staged MDF base name.")

    try:
        mdf_path = staging_cleanup.safe_file_path(upload_dir, mdf)
        ldf_path = staging_cleanup.safe_file_path(upload_dir, ldf)
    except staging_cleanup.StagingCleanupError as exc:
        raise StagedPairError(str(exc)) from exc

    for label, path in (("MDF", mdf_path), ("LDF", ldf_path)):
        if not os.path.isfile(path):
            raise StagedPairError(
                f"Staged {label} file is missing or is not a regular file: "
                f"{os.path.basename(path)!r}"
            )

    inventory = staging_cleanup.scan_upload_dir(upload_dir)
    pair = next(
        (item for item in inventory["pairs"]
         if item["base"] == base and item["mdf"] == mdf and item["ldf"] == ldf),
        None,
    )
    if pair is None:
        raise StagedPairError(
            f"'{mdf}' and '{ldf}' are not a complete matching pair in the staging area."
        )
    return {
        "base": base,
        "mdf": mdf,
        "ldf": ldf,
        "mdf_path": mdf_path,
        "ldf_path": ldf_path,
    }
