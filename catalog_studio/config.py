# config.py
"""Configuration for Catalog Studio — ingest/edit/export Advance Steel
component-catalog mdf exports (anchors, bolts, etc.) against a disposable
SQL Server container. Never touches your live Advance Steel install."""

import ipaddress
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(BASE_DIR)
VERSION_FILE = os.path.join(REPO_DIR, "VERSION")
try:
    with open(VERSION_FILE, encoding="utf-8") as _vf:
        APP_VERSION = _vf.read().strip() or "0.4.0"
except OSError:
    APP_VERSION = "0.4.0"


def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _flag_from(environ, name: str, default: bool = False) -> bool:
    raw = environ.get(name)
    if raw is None:
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


LOOPBACK_BIND_HOST = "127.0.0.1"
DEFAULT_PORT = 5050


def is_loopback_host(host: str) -> bool:
    """True for localhost names and loopback IP literals (127.0.0.0/8, ::1)."""
    value = (host or "").strip().lower()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    if value == "localhost":
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def server_settings(environ=None) -> dict:
    """Resolve the manual `python catalog_studio/app.py` bind settings.

    Safe defaults: loopback host and the Flask debugger off. `CATALOG_STUDIO_HOST`
    opts into another interface and `CATALOG_STUDIO_DEBUG` opts into the
    interactive debugger, which is refused whenever the host is not loopback.
    """
    env = os.environ if environ is None else environ
    host = (env.get("CATALOG_STUDIO_HOST") or LOOPBACK_BIND_HOST).strip() or LOOPBACK_BIND_HOST
    try:
        port = int(env.get("PORT", DEFAULT_PORT))
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    debug_requested = _flag_from(env, "CATALOG_STUDIO_DEBUG", False)
    debug_allowed = debug_requested and is_loopback_host(host)
    return {
        "host": host,
        "port": port,
        "debug": debug_allowed,
        "debug_suppressed": debug_requested and not debug_allowed,
    }


def _env_path(name: str, fallback: str) -> str:
    return os.environ.get(name) or fallback


UPLOAD_DIR = _env_path("CATALOG_STUDIO_UPLOAD_DIR", os.path.join(BASE_DIR, "uploads"))
EXPORT_DIR = _env_path("CATALOG_STUDIO_EXPORT_DIR", os.path.join(BASE_DIR, "exports"))

# Runtime backend. Default ("docker"): shell out to the docker CLI to reach the
# separate scratch container. "local" (CATALOG_STUDIO_LOCAL_SQL=1): operate on
# the shared attach directory directly, for the self-contained compose stack
# where SQL Server is a sibling service and no Docker socket is available.
LOCAL_SQL = _env_flag("CATALOG_STUDIO_LOCAL_SQL", False)

# The scratch SQL Server container (same one from tonight's manual session).
CONTAINER_NAME = os.environ.get("CATALOG_STUDIO_CONTAINER_NAME", "hilti-scratch-sql")
CONTAINER_ATTACH_PATH = _env_path("CATALOG_STUDIO_ATTACH_DIR", "/var/opt/mssql/attach")

# Owner used by the SQL Server 2019 image for the mssql service account: uid
# 10001, gid 0 (no mssql group exists in that image). Local mode chowns shared
# attach files to match.
MSSQL_UID = int(os.environ.get("CATALOG_STUDIO_MSSQL_UID", "10001"))
MSSQL_GID = int(os.environ.get("CATALOG_STUDIO_MSSQL_GID", "0"))

DB_CONFIG = {
    "server": os.environ.get("CATALOG_STUDIO_DB_SERVER", "127.0.0.1"),
    "port": int(os.environ.get("CATALOG_STUDIO_DB_PORT", "1433")),
    "user": os.environ.get("CATALOG_STUDIO_DB_USER", "sa"),
    "password": os.environ.get("CATALOG_STUDIO_DB_PASSWORD", "Scratch2026!Pw"),
}

# Seconds to wait for a login handshake with the scratch container. pymssql
# defaults to 60s, which makes every page look frozen while the container is
# stopped; failing fast lets the UI report the problem instead.
DB_LOGIN_TIMEOUT = 5

SECRET_KEY = "catalog-studio-dev-key"  # only used for flash messages, local tool

# Max upload size (mdf/ldf pairs can run a few hundred MB for larger catalogs)
MAX_CONTENT_LENGTH = 500 * 1024 * 1024

# Advance Steel version this tool is validated against. Schema shapes have
# already been observed to differ across versions (see integrity_check.py in
# FastenSuite expecting BoltDefinition/AutoLength, which these mdf exports
# don't have) -- so every database we touch gets tagged with the version it
# targets. Only 2026 is supported/tested right now; add more as they're
# verified rather than assuming compatibility.
ADVANCE_STEEL_VERSION = 2026
SUPPORTED_AS_VERSIONS = {2026}

# SQL Server on-disk file version Advance Steel 2026 writes and can read.
# Every AS 2026 export seen so far is 904 (SQL Server 2019). Attaching a file to
# a newer server upgrades it in place (2022 = 957) and there is no downgrade:
# Advance Steel then refuses the import with "Source database is older than
# Release 5.1!". Run the scratch container on SQL Server 2019 so attach,
# edit and detach keep the file at 904. See README "Start the scratch SQL Server".
AS_SQL_FILE_VERSION = 904
AS_SQL_SERVER_LABEL = "SQL Server 2019"
SCRATCH_SQL_IMAGE = "mcr.microsoft.com/mssql/server:2019-latest"
SQL_FILE_VERSIONS = {
    852: "SQL Server 2016", 869: "SQL Server 2017", 904: "SQL Server 2019",
    957: "SQL Server 2022", 998: "SQL Server 2025",
}

METADATA_FILE = _env_path("CATALOG_STUDIO_METADATA_FILE", os.path.join(BASE_DIR, "catalog_metadata.json"))

# Where bug reports and feature requests go; linked from the navigation bar.
ISSUES_URL = "https://github.com/meistro57/Advance_Catalog_Studio/issues"

# Pre-change .bak snapshots of scratch databases. Runtime only; git-ignored.
SNAPSHOT_DIR = _env_path("CATALOG_STUDIO_SNAPSHOT_DIR", os.path.join(BASE_DIR, "snapshots"))
