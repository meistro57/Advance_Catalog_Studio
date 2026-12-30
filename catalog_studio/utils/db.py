# utils/db.py
"""SQL Server operations against the scratch container: attach/detach
databases, browse tables generically, and edit/duplicate/delete rows
regardless of which catalog schema (anchors, bolts, whatever) is loaded."""

import re
from contextlib import contextmanager

import pymssql

from config import (DB_CONFIG, DB_LOGIN_TIMEOUT, CONTAINER_ATTACH_PATH,
                    AS_SQL_FILE_VERSION, AS_SQL_SERVER_LABEL, SCRATCH_SQL_IMAGE,
                    SQL_FILE_VERSIONS)
from utils import sqlident

VALID_IDENTIFIER = re.compile(r"^[A-Za-z0-9_]+$")

# Backwards-compatible strict database-name check plus central helpers.
valid_identifier = sqlident.valid_database_name
validate_database_name = sqlident.validate_database_name
validate_identifier = sqlident.validate_identifier
quote_identifier = sqlident.quote_identifier
quote_database_name = sqlident.quote_database_name
quote_qualified_identifier = sqlident.quote_qualified_identifier


def _require_identifier(name):
    sqlident.validate_identifier(name)
    return sqlident.quote_identifier(name)


def _require_database(database):
    sqlident.validate_database_name(database)
    return database


def _open_connection(database=None, autocommit=True):
    """Every pymssql connection goes through here so a stopped container
    fails in DB_LOGIN_TIMEOUT seconds instead of pymssql's 60s default."""
    if database is not None:
        _require_database(database)
    return pymssql.connect(
        server=DB_CONFIG["server"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        database=database,
        autocommit=autocommit,
        login_timeout=DB_LOGIN_TIMEOUT,
    )


def connect(database=None):
    conn = _open_connection(database=database, autocommit=True)
    cur = conn.cursor(as_dict=True)
    return conn, cur


def list_databases():
    conn, cur = connect()
    cur.execute("SELECT name FROM sys.databases WHERE database_id > 4 ORDER BY name")
    names = [r["name"] for r in cur.fetchall()]
    conn.close()
    return names


# --------------------------------------------------------------------------
# SQL Server file-version guard
# --------------------------------------------------------------------------

def decode_file_version(value):
    """Turn the version SQL Server reports into an int.

    ``DATABASEPROPERTYEX(..., 'Version')`` and ``DBCC CHECKPRIMARYFILE`` return
    a sql_variant that pymssql hands back as an int, as 4 little-endian bytes,
    or (for the DBCC call) as the UTF-8 of a single character whose code point
    is the version (``b'\xce\x88'`` = U+0388 = 904).
    """
    if value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
        if len(raw) == 4:
            return int.from_bytes(raw, "little")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            return int.from_bytes(raw, "little")
        return ord(text) if len(text) == 1 else int(text)
    text = str(value).strip()
    return ord(text) if len(text) == 1 and not text.isdigit() else int(text)


def version_label(version):
    return SQL_FILE_VERSIONS.get(version, f"file version {version}")


def server_file_version():
    """The file version this SQL Server writes (what an attach upgrades to)."""
    conn, cur = connect()
    try:
        cur.execute("SELECT DATABASEPROPERTYEX('master', 'Version') AS v")
        return decode_file_version(cur.fetchone()["v"])
    finally:
        conn.close()


def primary_file_version(mdf_path: str):
    """File version of an unattached .mdf, read without attaching it."""
    if not mdf_path or "'" in mdf_path:
        raise ValueError("Unsafe file path.")
    conn, cur = connect()
    try:
        cur.execute("DBCC CHECKPRIMARYFILE (%s, 2)", (mdf_path,))
        props = {r["property"]: r["value"] for r in cur.fetchall()}
        return decode_file_version(props.get("Database version"))
    finally:
        conn.close()


def compatibility_problem(server_version, file_version=None):
    """Why attaching/creating here would produce a file Advance Steel can't
    import, or None. Pure, so the rule is tested without a server."""
    target = AS_SQL_FILE_VERSION
    if server_version is not None and server_version > target:
        if file_version is not None and file_version > target:
            return (f"This file is already {version_label(file_version)} format "
                    f"(version {file_version}). Advance Steel 2026 needs {AS_SQL_SERVER_LABEL} "
                    f"(version {target}) files and will refuse to import it. Start again from the "
                    f"original Advance Steel export.")
        return (f"The scratch SQL Server is {version_label(server_version)} (version {server_version}). "
                f"Attaching or creating a database there upgrades the file permanently, and Advance "
                f"Steel 2026 ({AS_SQL_SERVER_LABEL}, version {target}) then refuses the import with "
                f"'Source database is older than Release 5.1!'. Run the container on "
                f"{SCRATCH_SQL_IMAGE} (see README).")
    if file_version is not None and file_version > target:
        return (f"This file is {version_label(file_version)} format (version {file_version}); "
                f"Advance Steel 2026 can only import version {target}. Start again from the "
                f"original Advance Steel export.")
    return None


def require_as_compatible(mdf_path: str = None):
    """Raise ValueError instead of letting SQL Server upgrade a file."""
    server = server_file_version()
    file_version = primary_file_version(mdf_path) if mdf_path else None
    problem = compatibility_problem(server, file_version)
    if problem:
        raise ValueError(problem)
    return {"server": server, "file": file_version}


# --------------------------------------------------------------------------
# Windows-form file paths
# --------------------------------------------------------------------------
# An mdf records where its own data and log files live. Advance Steel's exports
# carry Windows paths (S:\...\style.mdf). Attached here as /var/opt/mssql/...,
# the file comes back carrying a Linux path, and Advance Steel refuses the
# import ("Source database is older than Release 5.1!"), even with no edits.
# SQL Server on Linux maps C:\ onto its own root, so attaching as
# C:\var\opt\mssql\attach\x.mdf opens the same file and stores a Windows path.
# Verified: verification log A6.10 (a Linux-path round trip refused, the
# Windows-path round trip of the same file imported).

_WINDOWS_PATH = re.compile(r"^[A-Za-z]:\\")


def container_windows_path(path: str) -> str:
    """/var/opt/mssql/attach/x.mdf -> C:\\var\\opt\\mssql\\attach\\x.mdf"""
    if _WINDOWS_PATH.match(path or ""):
        return path
    if not str(path).startswith("/"):
        raise ValueError(f"Expected an absolute container path, got {path!r}.")
    return "C:" + str(path).replace("/", "\\")


def container_linux_path(path: str) -> str:
    """C:\\var\\opt\\x.mdf -> /var/opt/x.mdf (what docker cp needs). Linux
    paths pass through unchanged."""
    text = str(path or "")
    if text[:3].upper() == "C:\\":
        return "/" + text[3:].replace("\\", "/")
    return text


def ensure_windows_file_paths(db_name: str) -> list:
    """Re-home a database attached with Linux paths (before this fix) so its
    files record Windows-form paths. Same files, same place; only the path
    the mdf stores changes. Takes effect after an offline/online cycle, done
    here. Returns the logical file names that were changed."""
    if not valid_identifier(db_name):
        raise ValueError("Invalid database name.")
    conn, cur = connect()
    try:
        cur.execute("""
            SELECT mf.name, mf.physical_name
            FROM sys.master_files mf
            JOIN sys.databases d ON mf.database_id = d.database_id
            WHERE d.name = %s
        """, (db_name,))
        rows = cur.fetchall()
        changed = []
        for r in rows:
            if _WINDOWS_PATH.match(r["physical_name"]):
                continue
            target = container_windows_path(r["physical_name"])
            if "'" in target or "'" in r["name"]:
                raise ValueError("Unsafe file name.")
            cur.execute(f"ALTER DATABASE {quote_database_name(db_name)} MODIFY FILE "
                        f"(NAME = N'{r['name']}', FILENAME = N'{target}')")
            changed.append(r["name"])
    finally:
        conn.close()
    if changed:
        with offline_database(db_name):
            pass
    return changed


def attach_database(db_name: str, mdf_filename: str, ldf_filename: str):
    sqlident.validate_database_name(db_name)
    if mdf_filename != f"{db_name}.mdf" or ldf_filename != f"{db_name}_log.ldf":
        raise ValueError("Container catalog filenames must match the database name.")
    mdf_path = f"{CONTAINER_ATTACH_PATH}/{mdf_filename}"
    ldf_path = f"{CONTAINER_ATTACH_PATH}/{ldf_filename}"
    require_as_compatible(mdf_path)
    conn, cur = connect()
    cur.execute(f"""
        CREATE DATABASE {quote_database_name(db_name)} ON
        (FILENAME = N'{container_windows_path(mdf_path)}'),
        (FILENAME = N'{container_windows_path(ldf_path)}')
        FOR ATTACH;
    """)
    conn.close()


def detach_database(db_name: str):
    sqlident.validate_database_name(db_name)
    conn, cur = connect()
    try:
        cur.execute(f"ALTER DATABASE {quote_database_name(db_name)} SET SINGLE_USER WITH ROLLBACK IMMEDIATE;")
        cur.execute(f"EXEC sp_detach_db N'{db_name}';")
    except Exception:
        # A failed detach must not leave the database single-user.
        try:
            cur.execute(f"ALTER DATABASE {quote_database_name(db_name)} SET MULTI_USER;")
        except Exception:
            pass
        raise
    finally:
        conn.close()


@contextmanager
def offline_database(db_name: str):
    """Take a database offline for a moment, then bring it back.

    Used for "export a copy": taking the database offline flushes and closes its
    files exactly like a detach would, so the copied mdf/ldf pair is clean and
    consistent, but the database stays attached and usable afterwards. The
    normal path brings it back online; if the body raises (a failed copy) the
    database is still brought back online rather than left unavailable.
    """
    sqlident.validate_database_name(db_name)
    conn, cur = connect()
    try:
        cur.execute(f"ALTER DATABASE {quote_database_name(db_name)} SET OFFLINE WITH ROLLBACK IMMEDIATE;")
        try:
            yield
        finally:
            cur.execute(f"ALTER DATABASE {quote_database_name(db_name)} SET ONLINE;")
    finally:
        conn.close()


def list_tables(database: str):
    _require_database(database)
    conn, cur = connect(database)
    cur.execute("""
        SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
    """)
    names = [r["TABLE_NAME"] for r in cur.fetchall()]
    conn.close()
    return names


def get_columns(database: str, table: str):
    _require_database(database)
    _require_identifier(table)
    conn, cur = connect(database)
    cur.execute("""
        SELECT COLUMN_NAME, DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = %s
        ORDER BY ORDINAL_POSITION
    """, (table,))
    cols = cur.fetchall()
    conn.close()
    return cols


def get_row_count(database: str, table: str) -> int:
    _require_database(database)
    quoted_table = _require_identifier(table)
    conn, cur = connect(database)
    cur.execute(f"SELECT COUNT(*) AS cnt FROM {quoted_table}")
    count = cur.fetchone()["cnt"]
    conn.close()
    return count


def get_rows(database: str, table: str, limit: int = 1000):
    _require_database(database)
    quoted_table = _require_identifier(table)
    conn, cur = connect(database)
    cur.execute(f"SELECT TOP {int(limit)} * FROM {quoted_table}")
    rows = cur.fetchall()
    conn.close()
    return rows


def get_rows_filtered(database: str, table: str, filter_col: str, filter_op: str, filter_val: str, limit: int = 1000):
    """Filter a table by one of its own columns."""
    _require_database(database)
    quoted_table = _require_identifier(table)
    quoted_col = _require_identifier(filter_col)
    if filter_op not in ("=", "contains"):
        raise ValueError(f"Unsupported filter operator: {filter_op!r}")
    conn, cur = connect(database)
    if filter_op == "contains":
        cur.execute(
            f"SELECT TOP {int(limit)} * FROM {quoted_table} WHERE {quoted_col} LIKE %s",
            (_like_pattern(filter_val),),
        )
    else:
        cur.execute(
            f"SELECT TOP {int(limit)} * FROM {quoted_table} WHERE {quoted_col} = %s",
            (filter_val,),
        )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_rows_joined_filter(database: str, table: str, join_table: str, local_col: str,
                           foreign_col: str, join_column: str, join_value: str, limit: int = 1000):
    """Filter a table by a column on a RELATED table (e.g. AnchorsDefinition
    filtered by AnchorsName.Diameter, joined via AnchorID -> ID)."""
    _require_database(database)
    quoted_table = _require_identifier(table)
    quoted_join = _require_identifier(join_table)
    quoted_local = _require_identifier(local_col)
    quoted_foreign = _require_identifier(foreign_col)
    quoted_join_col = _require_identifier(join_column)
    conn, cur = connect(database)
    cur.execute(f"""
        SELECT TOP {int(limit)} t.*
        FROM {quoted_table} t
        JOIN {quoted_join} j ON t.{quoted_local} = j.{quoted_foreign}
        WHERE j.{quoted_join_col} = %s
    """, (join_value,))
    rows = cur.fetchall()
    conn.close()
    return rows


def get_column_values(database: str, table: str, column: str, limit: int = 200):
    """Distinct non-null values for a column, for populating a filter dropdown."""
    _require_database(database)
    quoted_table = _require_identifier(table)
    quoted_col = _require_identifier(column)
    conn, cur = connect(database)
    cur.execute(
        f"SELECT DISTINCT TOP {int(limit)} {quoted_col} AS v FROM {quoted_table} "
        f"WHERE {quoted_col} IS NOT NULL ORDER BY {quoted_col}"
    )
    values = [r["v"] for r in cur.fetchall()]
    conn.close()
    return values


# Per-table "virtual" filters that reach into a related table. Add more here
# as other schemas need it (e.g. a bolt table filtering by hardware set).
VIRTUAL_FILTERS = {
    "AnchorsDefinition": {
        "label": "Diameter (via linked anchor)",
        "join_table": "AnchorsName",
        "local_col": "AnchorID",
        "foreign_col": "ID",
        "join_column": "Diameter",
    },
}


# --------------------------------------------------------------------------
# Primary keys (single AND composite)
#
# Many Advance Steel tables have COMPOSITE primary keys -- e.g. SetBolts,
# ScrewNew, SetNutsBolts, BoltsDistances in bolt catalogs, and
# DetObjReprMapItems (Key, Order) / DetViewDimStrategyItems / DetailMasterTable
# in drawing-style exports. Addressing a row by only the first PK column
# silently edits/deletes EVERY row that shares it (54 representation rules
# share Key=22001 in a typical style export). Every row operation below takes
# a full pk dict and refuses to touch anything other than exactly one row.
# --------------------------------------------------------------------------

COMPOSITE_TOKEN_PREFIX = "pk~"


def get_primary_key_columns(database: str, table: str) -> list:
    """Ordered list of the table's primary-key columns. Falls back to ['ID']
    when there is no declared PK but an ID column exists; [] otherwise."""
    _require_database(database)
    _require_identifier(table)
    conn, cur = connect(database)
    cur.execute("""
        SELECT c.name
        FROM sys.indexes i
        JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
        JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        JOIN sys.tables t ON t.object_id = i.object_id
        WHERE t.name = %s AND i.is_primary_key = 1
        ORDER BY ic.key_ordinal
    """, (table,))
    cols = [r["name"] for r in cur.fetchall()]
    conn.close()
    if cols:
        return cols
    names = [c["COLUMN_NAME"] for c in get_columns(database, table)]
    return ["ID"] if "ID" in names else []


def guess_primary_key(database: str, table: str):
    """Single-column PK name, or None when the PK is composite/missing.
    Kept for callers that can only address rows by one column; anything that
    edits rows should use get_primary_key_columns + a pk dict instead."""
    cols = get_primary_key_columns(database, table)
    return cols[0] if len(cols) == 1 else None


def is_identity_column(database: str, table: str, column: str) -> bool:
    if not column:
        return False
    _require_database(database)
    _require_identifier(table)
    _require_identifier(column)
    conn, cur = connect(database)
    cur.execute("""
        SELECT COUNT(*) AS cnt
        FROM sys.identity_columns ic
        JOIN sys.tables t ON ic.object_id = t.object_id
        WHERE t.name = %s AND ic.name = %s
    """, (table, column))
    result = cur.fetchone()["cnt"] > 0
    conn.close()
    return result


def get_identity_columns(database: str, table: str) -> list:
    """Names of the identity columns on a table (empty when it has none)."""
    _require_database(database)
    _require_identifier(table)
    conn, cur = connect(database)
    try:
        cur.execute("""
            SELECT ic.name AS COLUMN_NAME
            FROM sys.identity_columns ic
            JOIN sys.tables t ON ic.object_id = t.object_id
            WHERE t.name = %s
        """, (table,))
        return [r["COLUMN_NAME"] for r in cur.fetchall()]
    finally:
        conn.close()


def coerce_value(value, data_type: str):
    if value is None or value == "":
        return None
    if data_type in ("float", "real", "decimal", "numeric"):
        return float(value)
    if data_type in ("int", "bigint", "smallint", "tinyint"):
        return int(value)
    if data_type == "bit":
        return 1 if str(value).lower() in ("1", "true", "on", "yes") else 0
    return value


def _jsonable(v):
    if isinstance(v, (int, str)) or v is None:
        return v
    if isinstance(v, float):
        return v
    return str(v)  # Decimal, datetime, etc. -- SQL Server converts back implicitly


def make_row_token(row: dict, pk_cols: list) -> str:
    """URL path segment identifying one row. Single PK -> the raw value (keeps
    old URLs working); composite -> 'pk~' + urlsafe-base64 JSON of all values."""
    import base64
    import json
    if len(pk_cols) == 1:
        return str(row[pk_cols[0]])
    payload = json.dumps([_jsonable(row[c]) for c in pk_cols], separators=(",", ":"))
    return COMPOSITE_TOKEN_PREFIX + base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")


def parse_row_token(token: str, pk_cols: list) -> dict:
    import base64
    import json
    if not pk_cols:
        raise ValueError("Table has no primary key.")
    if len(pk_cols) == 1:
        return {pk_cols[0]: token}
    if not token.startswith(COMPOSITE_TOKEN_PREFIX):
        raise ValueError(
            f"This table has a composite key ({', '.join(pk_cols)}); a single value "
            "can't identify one row."
        )
    raw = token[len(COMPOSITE_TOKEN_PREFIX):]
    raw += "=" * (-len(raw) % 4)
    values = json.loads(base64.urlsafe_b64decode(raw.encode()).decode())
    if not isinstance(values, list) or len(values) != len(pk_cols):
        raise ValueError("Row token does not match this table's key.")
    return dict(zip(pk_cols, values))


def _pk_where(pk: dict):
    if not pk:
        raise ValueError("Empty primary key.")
    clause = " AND ".join(f"{_require_identifier(c)} = %s" for c in pk)
    return clause, list(pk.values())


def get_row(database: str, table: str, pk: dict):
    _require_database(database)
    quoted_table = _require_identifier(table)
    clause, params = _pk_where(pk)
    conn, cur = connect(database)
    cur.execute(f"SELECT * FROM {quoted_table} WHERE {clause}", params)
    rows = cur.fetchall()
    conn.close()
    return rows[0] if len(rows) == 1 else None


def _exactly_one(database: str, table: str, sql: str, params: list, action: str) -> int:
    """Run a single-row UPDATE/DELETE inside a transaction and roll back if it
    touches anything other than exactly one row."""
    _require_database(database)
    _require_identifier(table)
    conn, cur = connect(database)
    try:
        conn.autocommit(False)
        cur.execute(sql, params)
        n = cur.rowcount
        if n != 1:
            conn.rollback()
            raise ValueError(f"{action} would affect {n} rows in {table}; rolled back.")
        conn.commit()
        return n
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def update_row(database: str, table: str, pk: dict, updates: dict):
    _require_database(database)
    quoted_table = _require_identifier(table)
    if not updates:
        return 0
    clause, pk_params = _pk_where(pk)
    set_clause = ", ".join(f"{_require_identifier(c)} = %s" for c in updates)
    return _exactly_one(
        database, table,
        f"UPDATE {quoted_table} SET {set_clause} WHERE {clause}",
        list(updates.values()) + pk_params, "Update",
    )


def insert_row(database: str, table: str, values: dict):
    _require_database(database)
    quoted_table = _require_identifier(table)
    cols = list(values.keys())
    col_list = ", ".join(_require_identifier(c) for c in cols)
    placeholders = ", ".join(["%s"] * len(cols))
    conn, cur = connect(database)
    try:
        cur.execute(
            f"INSERT INTO {quoted_table} ({col_list}) VALUES ({placeholders})",
            list(values.values()),
        )
    finally:
        conn.close()


def duplicate_row(database: str, table: str, pk_cols: list, pk: dict):
    """Clone one row and return the new row's pk dict (None for IDENTITY PKs,
    where SQL Server picks the value).

    Single int PK -> MAX+1. Composite PK -> the LAST integer key column gets
    MAX+1 scoped to the other key columns (e.g. DetObjReprMapItems keeps Key and
    gets the next Order), so the copy lands in the same parent group."""
    _require_database(database)
    quoted_table = _require_identifier(table)
    for column in pk_cols:
        _require_identifier(column)
    row = get_row(database, table, pk)
    if not row:
        return None
    columns = {c["COLUMN_NAME"]: c["DATA_TYPE"] for c in get_columns(database, table)}
    int_types = ("int", "bigint", "smallint", "tinyint")

    if len(pk_cols) == 1 and is_identity_column(database, table, pk_cols[0]):
        cols = [c for c in row.keys() if c != pk_cols[0]]
        insert_row(database, table, {c: row[c] for c in cols})
        return None

    bump = None
    for c in reversed(pk_cols):
        if columns.get(c) in int_types:
            bump = c
            break
    if bump is None:
        raise ValueError(
            f"Can't auto-number a copy: no integer column in key ({', '.join(pk_cols)})."
        )
    scope = {c: row[c] for c in pk_cols if c != bump}
    quoted_bump = _require_identifier(bump)
    conn, cur = connect(database)
    if scope:
        clause, params = _pk_where(scope)
        cur.execute(f"SELECT MAX({quoted_bump}) AS m FROM {quoted_table} WHERE {clause}", params)
    else:
        cur.execute(f"SELECT MAX({quoted_bump}) AS m FROM {quoted_table}")
    new_val = (cur.fetchone()["m"] or 0) + 1
    conn.close()

    values = dict(row)
    values[bump] = new_val
    insert_row(database, table, values)
    new_pk = {c: values[c] for c in pk_cols}
    return new_pk


def delete_row(database: str, table: str, pk: dict):
    _require_database(database)
    quoted_table = _require_identifier(table)
    clause, params = _pk_where(pk)
    return _exactly_one(database, table, f"DELETE FROM {quoted_table} WHERE {clause}", params, "Delete")


# --------------------------------------------------------------------------
# Fresh catalog creation
# --------------------------------------------------------------------------

def create_empty_database(db_name: str):
    sqlident.validate_database_name(db_name)
    mdf_path = f"{CONTAINER_ATTACH_PATH}/{db_name}.mdf"
    ldf_path = f"{CONTAINER_ATTACH_PATH}/{db_name}_log.ldf"
    require_as_compatible()  # a new database is born in the server's format
    conn, cur = connect()
    cur.execute(f"""
        CREATE DATABASE {quote_database_name(db_name)} ON
        (NAME = N'{db_name}', FILENAME = N'{container_windows_path(mdf_path)}')
        LOG ON
        (NAME = N'{db_name}_log', FILENAME = N'{container_windows_path(ldf_path)}');
    """)
    conn.close()


def get_physical_files(database: str) -> dict:
    """Ask SQL Server directly for a database's real mdf/ldf paths inside the
    container. Never assume the physical filename matches the database name --
    they can diverge (e.g. attached under a different name than the source file)."""
    _require_database(database)
    conn, cur = connect()
    cur.execute("""
        SELECT mf.type_desc, mf.physical_name
        FROM sys.master_files mf
        JOIN sys.databases d ON mf.database_id = d.database_id
        WHERE d.name = %s
    """, (database,))
    rows = cur.fetchall()
    conn.close()
    result = {}
    for r in rows:
        # docker cp needs the Linux form; the database may record C:\\...
        if r["type_desc"] == "ROWS":
            result["mdf"] = container_linux_path(r["physical_name"])
        elif r["type_desc"] == "LOG":
            result["ldf"] = container_linux_path(r["physical_name"])
    return result


def backup_database(database: str, container_path: str, label: str = "catalog-studio snapshot"):
    """Write a consistent COPY_ONLY .bak inside the container.

    Used before batch mutations; the caller copies it out with docker cp.
    Paths are server-generated, the database name is validated.
    """
    sqlident.validate_database_name(database)
    if not container_path or "'" in container_path:
        raise ValueError("Unsafe backup path.")
    conn, cur = connect()
    try:
        cur.execute(
            f"BACKUP DATABASE {quote_database_name(database)} TO DISK = %s "
            f"WITH COPY_ONLY, INIT, NAME = %s, DESCRIPTION = %s",
            (container_path, label[:128], "Catalog Studio pre-change snapshot"),
        )
    finally:
        conn.close()


def run_script(database: str, statements: list):
    """Run a list of DDL/DML statements against a database, one at a time."""
    _require_database(database)
    conn, cur = connect(database)
    for stmt in statements:
        cur.execute(stmt)
    conn.close()


def guess_catalog_type(database: str) -> str:
    tables = set(list_tables(database))
    # Shear-stud catalogs (issue #4) reuse SetBolts for the stud records, so
    # the connector shape must be checked BEFORE the generic SetBolts check.
    if "ConnectorStandard" in tables or "ConnectorDiameters" in tables:
        return "shear stud"
    if "AnchorsDefinition" in tables:
        return "anchor"
    if "SetBolts" in tables:
        return "bolt"
    # Drawing-style exports from the Drawing Style Manager (AstorDetails shape).
    if "DetailStyle" in tables and "DetObjReprMapItems" in tables:
        return "drawing style"
    return "unknown"


# --------------------------------------------------------------------------
# Database-wide find & replace
# --------------------------------------------------------------------------

def _like_pattern(value: str) -> str:
    """Escape LIKE wildcards so a literal search string behaves literally."""
    escaped = value.replace("[", "[[]").replace("%", "[%]").replace("_", "[_]")
    return f"%{escaped}%"


def _text_column_details(cur):
    """[(table, column, data_type)] for every string-type column.

    Includes the legacy ``text`` / ``ntext`` types; callers must cast those
    because ``REPLACE()`` rejects them.
    """
    cur.execute("""
        SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE DATA_TYPE IN ('nvarchar', 'varchar', 'nchar', 'char', 'text', 'ntext')
        ORDER BY TABLE_NAME, COLUMN_NAME
    """)
    return [
        (r["TABLE_NAME"], r["COLUMN_NAME"], (r["DATA_TYPE"] or "").lower())
        for r in cur.fetchall()
    ]


def find_text_columns(database: str):
    """Return [(table, column)] for every string-type column in the database."""
    _require_database(database)
    conn, cur = connect(database)
    try:
        return [(table, column) for table, column, _ in _text_column_details(cur)]
    finally:
        conn.close()


def _text_expr(column: str, data_type: str) -> str:
    """Column reference usable by REPLACE()/LIKE, casting legacy text types."""
    quoted = _require_identifier(column)
    if data_type in ("text", "ntext"):
        return f"CAST({quoted} AS nvarchar(max))"
    return quoted


def preview_find_replace(database: str, find_text: str) -> dict:
    """Return {'table.column': match_count} for every text column containing find_text."""
    _require_database(database)
    results = {}
    pattern = _like_pattern(find_text)
    conn, cur = connect(database)
    try:
        for table, column, data_type in _text_column_details(cur):
            quoted_table = _require_identifier(table)
            cur.execute(
                f"SELECT COUNT(*) AS cnt FROM {quoted_table} "
                f"WHERE {_text_expr(column, data_type)} LIKE %s",
                (pattern,),
            )
            count = cur.fetchone()["cnt"]
            if count:
                results[f"{table}.{column}"] = count
    finally:
        conn.close()
    return results


def apply_find_replace(database: str, find_text: str, replace_text: str) -> dict:
    """Run REPLACE() across every text column of every table. Returns {'table.column': rows_updated}.

    Every update runs on one connection inside a single transaction, so a
    failure part-way through rolls the whole replacement back.
    """
    _require_database(database)
    results = {}
    pattern = _like_pattern(find_text)
    conn = _open_connection(database=database, autocommit=False)
    try:
        cur = conn.cursor(as_dict=True)
        for table, column, data_type in _text_column_details(cur):
            quoted_table = _require_identifier(table)
            quoted_column = _require_identifier(column)
            col_expr = _text_expr(column, data_type)
            cur.execute(
                f"UPDATE {quoted_table} SET {quoted_column} = REPLACE({col_expr}, %s, %s) "
                f"WHERE {col_expr} LIKE %s",
                (find_text, replace_text, pattern),
            )
            affected = cur.rowcount
            if affected:
                results[f"{table}.{column}"] = affected
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()
    return results


# --------------------------------------------------------------------------
# Diameter Management & Cascading Clone
# --------------------------------------------------------------------------

STANDARD_DIAMETERS = [
    {"fraction": '1/4"', "label": '1/4" (6.35 mm)', "mm": 6.35, "run_name": " 1/4 inch", "token": "1/4"},
    {"fraction": '5/16"', "label": '5/16" (7.938 mm)', "mm": 7.9375, "run_name": " 5/16 inch", "token": "5/16"},
    {"fraction": '3/8"', "label": '3/8" (9.525 mm)', "mm": 9.525, "run_name": " 3/8 inch", "token": "3/8"},
    {"fraction": '7/16"', "label": '7/16" (11.113 mm)', "mm": 11.1125, "run_name": " 7/16 inch", "token": "7/16"},
    {"fraction": '1/2"', "label": '1/2" (12.7 mm)', "mm": 12.7, "run_name": " 1/2 inch", "token": "1/2"},
    {"fraction": '9/16"', "label": '9/16" (14.288 mm)', "mm": 14.2875, "run_name": " 9/16 inch", "token": "9/16"},
    {"fraction": '5/8"', "label": '5/8" (15.875 mm)', "mm": 15.875, "run_name": " 5/8 inch", "token": "5/8"},
    {"fraction": '3/4"', "label": '3/4" (19.05 mm)', "mm": 19.05, "run_name": " 3/4 inch", "token": "3/4"},
    {"fraction": '7/8"', "label": '7/8" (22.225 mm)', "mm": 22.225, "run_name": " 7/8 inch", "token": "7/8"},
    {"fraction": '1"', "label": '1" (25.4 mm)', "mm": 25.4, "run_name": " 1 inch", "token": "1"},
    {"fraction": '1 1/8"', "label": '1 1/8" (28.575 mm)', "mm": 28.575, "run_name": " 1 1/8 inch", "token": "1 1/8"},
    {"fraction": '1 1/4"', "label": '1 1/4" (31.75 mm)', "mm": 31.75, "run_name": " 1 1/4 inch", "token": "1 1/4"},
    {"fraction": '1 3/8"', "label": '1 3/8" (34.925 mm)', "mm": 34.925, "run_name": " 1 3/8 inch", "token": "1 3/8"},
    {"fraction": '1 1/2"', "label": '1 1/2" (38.1 mm)', "mm": 38.1, "run_name": " 1 1/2 inch", "token": "1 1/2"},
    {"fraction": 'M6', "label": 'M6 (6.0 mm)', "mm": 6.0, "run_name": "  6.00 mm", "token": "M6"},
    {"fraction": 'M8', "label": 'M8 (8.0 mm)', "mm": 8.0, "run_name": "  8.00 mm", "token": "M8"},
    {"fraction": 'M10', "label": 'M10 (10.0 mm)', "mm": 10.0, "run_name": " 10.00 mm", "token": "M10"},
    {"fraction": 'M12', "label": 'M12 (12.0 mm)', "mm": 12.0, "run_name": " 12.00 mm", "token": "M12"},
    {"fraction": 'M14', "label": 'M14 (14.0 mm)', "mm": 14.0, "run_name": " 14.00 mm", "token": "M14"},
    {"fraction": 'M16', "label": 'M16 (16.0 mm)', "mm": 16.0, "run_name": " 16.00 mm", "token": "M16"},
    {"fraction": 'M18', "label": 'M18 (18.0 mm)', "mm": 18.0, "run_name": " 18.00 mm", "token": "M18"},
    {"fraction": 'M20', "label": 'M20 (20.0 mm)', "mm": 20.0, "run_name": " 20.00 mm", "token": "M20"},
    {"fraction": 'M22', "label": 'M22 (22.0 mm)', "mm": 22.0, "run_name": " 22.00 mm", "token": "M22"},
    {"fraction": 'M24', "label": 'M24 (24.0 mm)', "mm": 24.0, "run_name": " 24.00 mm", "token": "M24"},
    {"fraction": 'M27', "label": 'M27 (27.0 mm)', "mm": 27.0, "run_name": " 27.00 mm", "token": "M27"},
    {"fraction": 'M30', "label": 'M30 (30.0 mm)', "mm": 30.0, "run_name": " 30.00 mm", "token": "M30"},
    {"fraction": 'M36', "label": 'M36 (36.0 mm)', "mm": 36.0, "run_name": " 36.00 mm", "token": "M36"},
]


def guess_token(run_name: str, dia_mm: float) -> str:
    if not run_name:
        return str(dia_mm)
    s = run_name.strip()
    m = re.match(r'^(.*?)\s*(?:inch|in|\"|mm)$', s, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return s


def smart_replace_name(name: str, replace_from: str, replace_to: str) -> str:
    if not name or not replace_from or not replace_to:
        return name
    # Pattern 1: Bolt name e.g. 'A325TC 1/2 x 1' -> replace diameter token right before ' x '
    p1 = re.compile(r'(?<=\s)' + re.escape(replace_from) + r'(?=\s*x\b)', re.IGNORECASE)
    if p1.search(name):
        return p1.sub(replace_to, name)
    # Pattern 2: Component name e.g. 'A563 Nut 1/2' or 'Washer F436 - 1/2'
    p2 = re.compile(r'(?<=[-\s])' + re.escape(replace_from) + r'(?=$|\s)', re.IGNORECASE)
    if p2.search(name):
        return p2.sub(replace_to, name)
    return name.replace(replace_from, replace_to)


def replace_diameter_in_text(text: str, source_dia: float, target_dia: float) -> str:
    """Replace a diameter number in free text without touching longer numbers.

    `BoltsDistances.Description` is prose, so a plain substring replace of
    `20.0` would also rewrite `120.0`. Both the dotted and comma-decimal
    spellings used by Advance Steel are handled.
    """
    if not text:
        return text
    pairs = [
        (str(source_dia).replace(".", ","), str(target_dia).replace(".", ",")),
        (str(source_dia), str(target_dia)),
    ]
    for old, new in pairs:
        if not old:
            continue
        pattern = re.compile(r"(?<![\w.,])" + re.escape(old) + r"(?![\d.,])")
        text = pattern.sub(new, text)
    return text


def _get_connector_diameters(tables: set, cur, conn) -> list:
    """Diameters for a shear-stud (connector) catalog.

    Connector catalogs keep their diameters in `ConnectorDiameters` and link
    them through `ConnectorRelations` / `ConnectorDistances`; the reused
    `SetBolts` table holds the stud rows themselves (issue #4).
    """
    items = []
    by_key = {}

    def ensure(key, run_name=None):
        if key in by_key:
            return by_key[key]
        item = {
            "key": key,
            "run_name": run_name if run_name is not None else f"{key} mm",
            "description": "",
            "token": guess_token(run_name or "", key),
            "counts": {},
        }
        by_key[key] = item
        items.append(item)
        return item

    if "ConnectorDiameters" in tables:
        cur.execute("SELECT [Key], RunName, Description FROM ConnectorDiameters ORDER BY [Key]")
        for r in cur.fetchall():
            key = r["Key"]
            if key is None:
                continue
            item = ensure(key, r["RunName"])
            item["run_name"] = r["RunName"] or ""
            item["description"] = r["Description"] or ""
            item["token"] = guess_token(r["RunName"], key)

    for table, column in [
        ("ConnectorRelations", "ConnectorDiameter"),
        ("ConnectorDistances", "Key"),
        ("SetBolts", "Diameter"),
    ]:
        if table not in tables:
            continue
        quoted_column = _require_identifier(column)
        quoted_table = _require_identifier(table)
        cur.execute(
            f"SELECT {quoted_column} AS dia, COUNT(*) AS cnt FROM {quoted_table} GROUP BY {quoted_column}"
        )
        for r in cur.fetchall():
            key = r["dia"]
            if key is None:
                continue
            ensure(key)["counts"][table] = r["cnt"]

    conn.close()

    for item in items:
        item["total_related"] = sum(item["counts"].values())
        item["is_orphan"] = item["total_related"] == 0
    items.sort(key=lambda i: i["key"])
    return items


def get_catalog_diameters(database: str) -> list:
    """Return all diameters present in the database with row counts across related tables."""
    _require_database(database)
    conn, cur = connect(database)
    tables = set(list_tables(database))
    catalog_type = guess_catalog_type(database)

    # Shear-stud catalogs have no BoltsDiameters table; their diameter list is
    # ConnectorDiameters (issue #4).
    if catalog_type == "shear stud":
        return _get_connector_diameters(tables, cur, conn)

    diam_dict = {}

    if "BoltsDiameters" in tables:
        cur.execute("SELECT [Key], RunName, Description FROM BoltsDiameters ORDER BY [Key]")
        for r in cur.fetchall():
            k = r["Key"]
            diam_dict[k] = {
                "key": k,
                "run_name": r["RunName"] or "",
                "description": r["Description"] or "",
                "token": guess_token(r["RunName"], k),
                "counts": {},
            }

    check_tables = []
    if catalog_type == "bolt":
        check_tables = [t for t in ["BoltsDistances", "ScrewNew", "SetOfBolts", "SetNutsBolts", "SetBolts"] if t in tables]
    elif catalog_type == "anchor":
        check_tables = [t for t in ["BoltsDistances", "AnchorsName", "SetNutsBolts"] if t in tables]
    else:
        check_tables = [t for t in ["BoltsDistances", "ScrewNew", "SetOfBolts", "SetNutsBolts", "SetBolts", "AnchorsName"] if t in tables]

    for t in check_tables:
        quoted_t = _require_identifier(t)
        cur.execute(f"SELECT Diameter, COUNT(*) AS cnt FROM {quoted_t} GROUP BY Diameter")
        for r in cur.fetchall():
            d = r["Diameter"]
            if d not in diam_dict:
                diam_dict[d] = {
                    "key": d,
                    "run_name": f"{d} mm",
                    "description": "",
                    "token": str(d),
                    "counts": {},
                }
            diam_dict[d]["counts"][t] = r["cnt"]

    conn.close()

    result = []
    for k in sorted(diam_dict.keys()):
        item = diam_dict[k]
        total_related = sum(item["counts"].values())
        item["total_related"] = total_related
        item["is_orphan"] = (total_related == 0)
        result.append(item)

    return result


def preview_clone_diameter(
    database: str,
    source_dia: float,
    target_dia: float,
    target_name: str,
    replace_from: str = "",
    replace_to: str = "",
    scale_dimensions: bool = True,
    scale_along_across: bool = True,
    include_tables: list = None,
) -> dict:
    if abs(target_dia - source_dia) < 0.001:
        raise ValueError("Target diameter must differ from the source diameter.")
    _require_database(database)
    conn, cur = connect(database)
    tables = set(list_tables(database))
    catalog_type = guess_catalog_type(database)
    scale = (target_dia / source_dia) if source_dia else 1.0

    preview = {
        "database": database,
        "catalog_type": catalog_type,
        "source_dia": source_dia,
        "target_dia": target_dia,
        "target_name": target_name,
        "scale": round(scale, 4),
        "tables": {},
        "orphans_found": [],
    }

    # Check for potential orphans in BoltsDiameters (e.g. key != target_dia but RunName token matches replace_to)
    if "BoltsDiameters" in tables:
        cur.execute("SELECT [Key], RunName FROM BoltsDiameters")
        for r in cur.fetchall():
            k = r["Key"]
            token = guess_token(r["RunName"], k)
            if replace_to and token == replace_to and abs(k - target_dia) > 0.001:
                preview["orphans_found"].append({"key": k, "run_name": r["RunName"]})

    # 1. BoltsDiameters
    if "BoltsDiameters" in tables and (include_tables is None or "BoltsDiameters" in include_tables):
        preview["tables"]["BoltsDiameters"] = {
            "count": 1,
            "samples": [{"Key": target_dia, "RunName": target_name, "Description": None}],
        }

    # 2. BoltsDistances
    if "BoltsDistances" in tables and (include_tables is None or "BoltsDistances" in include_tables):
        cur.execute("SELECT * FROM BoltsDistances WHERE Diameter = %s", (source_dia,))
        src_rows = cur.fetchall()
        samples = []
        for r in src_rows:
            along_val = round(r["along"] * scale, 4) if scale_along_across and r.get("along") is not None else r.get("along")
            across_val = round(r["across"] * scale, 4) if scale_along_across and r.get("across") is not None else r.get("across")
            desc = r.get("Description") or ""
            desc = desc.replace(str(source_dia).replace(".", ","), str(target_dia).replace(".", ","))\
                       .replace(str(source_dia), str(target_dia))
            samples.append({
                "Diameter": target_dia,
                "HoleTolerance": r["HoleTolerance"],
                "along": along_val,
                "across": across_val,
                "Description": desc,
            })
        preview["tables"]["BoltsDistances"] = {
            "count": len(samples),
            "samples": samples[:3],
        }

    # Bolt catalog specific tables
    if catalog_type == "bolt":
        # 3. ScrewNew
        if "ScrewNew" in tables and (include_tables is None or "ScrewNew" in include_tables):
            cur.execute("SELECT * FROM ScrewNew WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            samples = []
            for r in src_rows:
                r_dict = dict(r)
                r_dict["Diameter"] = target_dia
                samples.append(r_dict)
            preview["tables"]["ScrewNew"] = {
                "count": len(samples),
                "samples": samples[:3],
            }

        # 4. SetOfBolts
        if "SetOfBolts" in tables and (include_tables is None or "SetOfBolts" in include_tables):
            cur.execute("SELECT * FROM SetOfBolts WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            samples = []
            for r in src_rows:
                r_dict = dict(r)
                r_dict["Diameter"] = target_dia
                for i in range(1, 7):
                    c_name = f"Diameter{i} (mm)"
                    if c_name in r_dict and r_dict[c_name] is not None and abs(r_dict[c_name] - source_dia) < 0.001:
                        r_dict[c_name] = target_dia
                samples.append(r_dict)
            preview["tables"]["SetOfBolts"] = {
                "count": len(samples),
                "samples": samples[:3],
            }

        # 5. SetNutsBolts
        if "SetNutsBolts" in tables and (include_tables is None or "SetNutsBolts" in include_tables):
            cur.execute("SELECT * FROM SetNutsBolts WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            samples = []
            for r in src_rows:
                r_dict = dict(r)
                r_dict["Diameter"] = target_dia
                if r_dict.get("Name"):
                    r_dict["Name"] = smart_replace_name(r_dict["Name"], replace_from, replace_to)
                if scale_dimensions:
                    if r_dict.get("OutsideDiameter"):
                        r_dict["OutsideDiameter"] = round(r_dict["OutsideDiameter"] * scale, 4)
                    if r_dict.get("Height"):
                        r_dict["Height"] = round(r_dict["Height"] * scale, 4)
                    if r_dict.get("Weight"):
                        r_dict["Weight"] = round(r_dict["Weight"] * (scale ** 2), 5)
                samples.append(r_dict)
            preview["tables"]["SetNutsBolts"] = {
                "count": len(samples),
                "samples": samples[:3],
            }

        # 6. SetBolts
        if "SetBolts" in tables and (include_tables is None or "SetBolts" in include_tables):
            cur.execute("SELECT * FROM SetBolts WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            samples = []
            for r in src_rows:
                r_dict = dict(r)
                r_dict["Diameter"] = target_dia
                if r_dict.get("Name"):
                    r_dict["Name"] = smart_replace_name(r_dict["Name"], replace_from, replace_to)
                if scale_dimensions:
                    if r_dict.get("ScrewHeadOuterDiameter"):
                        r_dict["ScrewHeadOuterDiameter"] = round(r_dict["ScrewHeadOuterDiameter"] * scale, 4)
                    if r_dict.get("HeadHeight"):
                        r_dict["HeadHeight"] = round(r_dict["HeadHeight"] * scale, 4)
                    if r_dict.get("Weight"):
                        r_dict["Weight"] = round(r_dict["Weight"] * (scale ** 2), 5)
                samples.append(r_dict)
            preview["tables"]["SetBolts"] = {
                "count": len(samples),
                "samples": samples[:3],
            }

    # Anchor catalog specific tables
    elif catalog_type == "anchor":
        if "SetNutsBolts" in tables and (include_tables is None or "SetNutsBolts" in include_tables):
            cur.execute("SELECT * FROM SetNutsBolts WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            samples = []
            for r in src_rows:
                r_dict = dict(r)
                r_dict["Diameter"] = target_dia
                if r_dict.get("Name"):
                    r_dict["Name"] = smart_replace_name(r_dict["Name"], replace_from, replace_to)
                if scale_dimensions:
                    if r_dict.get("OutsideDiameter"):
                        r_dict["OutsideDiameter"] = round(r_dict["OutsideDiameter"] * scale, 4)
                    if r_dict.get("Height"):
                        r_dict["Height"] = round(r_dict["Height"] * scale, 4)
                    if r_dict.get("Weight"):
                        r_dict["Weight"] = round(r_dict["Weight"] * (scale ** 2), 5)
                samples.append(r_dict)
            preview["tables"]["SetNutsBolts"] = {
                "count": len(samples),
                "samples": samples[:3],
            }

        if "AnchorsName" in tables and (include_tables is None or "AnchorsName" in include_tables):
            cur.execute("SELECT * FROM AnchorsName WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            samples = []
            for r in src_rows:
                r_dict = dict(r)
                r_dict["Diameter"] = target_dia
                for i in range(1, 7):
                    if f"Diameter{i}" in r_dict and r_dict[f"Diameter{i}"] is not None and abs(r_dict[f"Diameter{i}"] - source_dia) < 0.001:
                        r_dict[f"Diameter{i}"] = target_dia
                samples.append(r_dict)

            # Applying twice replaces the target diameter, so report what goes away.
            cur.execute("SELECT COUNT(*) as cnt FROM AnchorsName WHERE Diameter = %s", (target_dia,))
            replace_counts = {"AnchorsName": cur.fetchone()["cnt"]}
            if "AnchorsDefinition" in tables:
                cur.execute("""
                    SELECT COUNT(*) as cnt
                    FROM AnchorsDefinition ad
                    JOIN AnchorsName an ON ad.AnchorID = an.ID
                    WHERE an.Diameter = %s
                """, (target_dia,))
                replace_counts["AnchorsDefinition"] = cur.fetchone()["cnt"]
            if "AnchorsHoleDefinition" in tables:
                cur.execute("""
                    SELECT COUNT(*) as cnt
                    FROM AnchorsHoleDefinition ah
                    JOIN AnchorsName an ON ah.AnchorNameID = an.ID
                    WHERE an.Diameter = %s
                """, (target_dia,))
                replace_counts["AnchorsHoleDefinition"] = cur.fetchone()["cnt"]

            preview["tables"]["AnchorsName"] = {
                "count": len(samples),
                "samples": samples[:3],
                "replace_count": replace_counts["AnchorsName"],
            }

            if "AnchorsDefinition" in tables:
                cur.execute("""
                    SELECT COUNT(*) as cnt
                    FROM AnchorsDefinition ad
                    JOIN AnchorsName an ON ad.AnchorID = an.ID
                    WHERE an.Diameter = %s
                """, (source_dia,))
                def_cnt = cur.fetchone()["cnt"]
                preview["tables"]["AnchorsDefinition"] = {
                    "count": def_cnt,
                    "samples": [],
                    "replace_count": replace_counts["AnchorsDefinition"],
                }

            if "AnchorsHoleDefinition" in tables:
                cur.execute("""
                    SELECT COUNT(*) as cnt
                    FROM AnchorsHoleDefinition ah
                    JOIN AnchorsName an ON ah.AnchorNameID = an.ID
                    WHERE an.Diameter = %s
                """, (source_dia,))
                hole_cnt = cur.fetchone()["cnt"]
                preview["tables"]["AnchorsHoleDefinition"] = {
                    "count": hole_cnt,
                    "samples": [],
                    "replace_count": replace_counts["AnchorsHoleDefinition"],
                }

    conn.close()
    preview["total_rows"] = sum(t["count"] for t in preview["tables"].values())
    return preview


def apply_clone_diameter(
    database: str,
    source_dia: float,
    target_dia: float,
    target_name: str,
    replace_from: str = "",
    replace_to: str = "",
    scale_dimensions: bool = True,
    scale_along_across: bool = True,
    include_tables: list = None,
    cleanup_keys: list = None,
) -> dict:
    if abs(target_dia - source_dia) < 0.001:
        raise ValueError("Target diameter must differ from the source diameter.")
    _require_database(database)
    tables = set(list_tables(database))
    catalog_type = guess_catalog_type(database)
    scale = (target_dia / source_dia) if source_dia else 1.0
    inserted_counts = {}
    conn = _open_connection(database=database, autocommit=False)

    try:
        cur = conn.cursor(as_dict=True)
        # 0a. The bolt branch copies every column verbatim, which is only safe on
        # tables without identity columns. Fail closed on anything else.
        if catalog_type == "bolt":
            identity_tables = [
                t for t in ("ScrewNew", "SetOfBolts", "SetNutsBolts", "SetBolts")
                if t in tables and get_identity_columns(database, t)
            ]
            if identity_tables:
                raise RuntimeError(
                    "Clone aborted: identity column found on "
                    + ", ".join(identity_tables)
                    + ". Cloning into identity-keyed bolt tables is unverified; nothing was changed."
                )

        # 0b. Clean up any orphan keys if requested
        if cleanup_keys and "BoltsDiameters" in tables:
            for k in cleanup_keys:
                cur.execute("DELETE FROM BoltsDiameters WHERE [Key] = %s", (float(k),))

        # 1. BoltsDiameters
        if "BoltsDiameters" in tables and (include_tables is None or "BoltsDiameters" in include_tables):
            cur.execute("SELECT COUNT(*) AS cnt FROM BoltsDiameters WHERE [Key] = %s", (target_dia,))
            if cur.fetchone()["cnt"] > 0:
                cur.execute("UPDATE BoltsDiameters SET RunName = %s WHERE [Key] = %s", (target_name, target_dia))
            else:
                cur.execute("INSERT INTO BoltsDiameters ([Key], RunName) VALUES (%s, %s)", (target_dia, target_name))
            inserted_counts["BoltsDiameters"] = 1

        # 2. BoltsDistances
        if "BoltsDistances" in tables and (include_tables is None or "BoltsDistances" in include_tables):
            cur.execute("DELETE FROM BoltsDistances WHERE Diameter = %s", (target_dia,))
            cur.execute("SELECT * FROM BoltsDistances WHERE Diameter = %s", (source_dia,))
            src_rows = cur.fetchall()
            for r in src_rows:
                along_val = round(r["along"] * scale, 4) if scale_along_across and r.get("along") is not None else r.get("along")
                across_val = round(r["across"] * scale, 4) if scale_along_across and r.get("across") is not None else r.get("across")
                desc = replace_diameter_in_text(r.get("Description") or "", source_dia, target_dia)
                cur.execute("""
                    INSERT INTO BoltsDistances (Diameter, HoleTolerance, along, across, Description)
                    VALUES (%s, %s, %s, %s, %s)
                """, (target_dia, r["HoleTolerance"], along_val, across_val, desc))
            inserted_counts["BoltsDistances"] = len(src_rows)

        if catalog_type == "bolt":
            # 3. ScrewNew
            if "ScrewNew" in tables and (include_tables is None or "ScrewNew" in include_tables):
                cur.execute("DELETE FROM ScrewNew WHERE Diameter = %s", (target_dia,))
                cur.execute("SELECT * FROM ScrewNew WHERE Diameter = %s", (source_dia,))
                src_rows = cur.fetchall()
                if src_rows:
                    cols = list(src_rows[0].keys())
                    col_str = ", ".join(_require_identifier(c) for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    for r in src_rows:
                        r_dict = dict(r)
                        r_dict["Diameter"] = target_dia
                        cur.execute(f"INSERT INTO ScrewNew ({col_str}) VALUES ({placeholders})", [r_dict[c] for c in cols])
                inserted_counts["ScrewNew"] = len(src_rows)

            # 4. SetOfBolts
            if "SetOfBolts" in tables and (include_tables is None or "SetOfBolts" in include_tables):
                cur.execute("DELETE FROM SetOfBolts WHERE Diameter = %s", (target_dia,))
                cur.execute("SELECT * FROM SetOfBolts WHERE Diameter = %s", (source_dia,))
                src_rows = cur.fetchall()
                if src_rows:
                    cols = list(src_rows[0].keys())
                    col_str = ", ".join(_require_identifier(c) for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    for r in src_rows:
                        r_dict = dict(r)
                        r_dict["Diameter"] = target_dia
                        for i in range(1, 7):
                            c_name = f"Diameter{i} (mm)"
                            if c_name in r_dict and r_dict[c_name] is not None and abs(r_dict[c_name] - source_dia) < 0.001:
                                r_dict[c_name] = target_dia
                        cur.execute(f"INSERT INTO SetOfBolts ({col_str}) VALUES ({placeholders})", [r_dict[c] for c in cols])
                inserted_counts["SetOfBolts"] = len(src_rows)

            # 5. SetNutsBolts
            if "SetNutsBolts" in tables and (include_tables is None or "SetNutsBolts" in include_tables):
                cur.execute("DELETE FROM SetNutsBolts WHERE Diameter = %s", (target_dia,))
                cur.execute("SELECT * FROM SetNutsBolts WHERE Diameter = %s", (source_dia,))
                src_rows = cur.fetchall()
                if src_rows:
                    cols = list(src_rows[0].keys())
                    col_str = ", ".join(_require_identifier(c) for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    for r in src_rows:
                        r_dict = dict(r)
                        r_dict["Diameter"] = target_dia
                        if r_dict.get("Name"):
                            r_dict["Name"] = smart_replace_name(r_dict["Name"], replace_from, replace_to)
                        if scale_dimensions:
                            if r_dict.get("OutsideDiameter"):
                                r_dict["OutsideDiameter"] = round(r_dict["OutsideDiameter"] * scale, 4)
                            if r_dict.get("Height"):
                                r_dict["Height"] = round(r_dict["Height"] * scale, 4)
                            if r_dict.get("Weight"):
                                r_dict["Weight"] = round(r_dict["Weight"] * (scale ** 2), 5)
                        cur.execute(f"INSERT INTO SetNutsBolts ({col_str}) VALUES ({placeholders})", [r_dict[c] for c in cols])
                inserted_counts["SetNutsBolts"] = len(src_rows)

            # 6. SetBolts
            if "SetBolts" in tables and (include_tables is None or "SetBolts" in include_tables):
                cur.execute("DELETE FROM SetBolts WHERE Diameter = %s", (target_dia,))
                cur.execute("SELECT * FROM SetBolts WHERE Diameter = %s", (source_dia,))
                src_rows = cur.fetchall()
                if src_rows:
                    cols = list(src_rows[0].keys())
                    col_str = ", ".join(_require_identifier(c) for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    for r in src_rows:
                        r_dict = dict(r)
                        r_dict["Diameter"] = target_dia
                        if r_dict.get("Name"):
                            r_dict["Name"] = smart_replace_name(r_dict["Name"], replace_from, replace_to)
                        if scale_dimensions:
                            if r_dict.get("ScrewHeadOuterDiameter"):
                                r_dict["ScrewHeadOuterDiameter"] = round(r_dict["ScrewHeadOuterDiameter"] * scale, 4)
                            if r_dict.get("HeadHeight"):
                                r_dict["HeadHeight"] = round(r_dict["HeadHeight"] * scale, 4)
                            if r_dict.get("Weight"):
                                r_dict["Weight"] = round(r_dict["Weight"] * (scale ** 2), 5)
                        cur.execute(f"INSERT INTO SetBolts ({col_str}) VALUES ({placeholders})", [r_dict[c] for c in cols])
                inserted_counts["SetBolts"] = len(src_rows)

        elif catalog_type == "anchor":
            # SetNutsBolts
            if "SetNutsBolts" in tables and (include_tables is None or "SetNutsBolts" in include_tables):
                cur.execute("DELETE FROM SetNutsBolts WHERE Diameter = %s", (target_dia,))
                cur.execute("SELECT * FROM SetNutsBolts WHERE Diameter = %s", (source_dia,))
                src_rows = cur.fetchall()
                if src_rows:
                    cols = list(src_rows[0].keys())
                    col_str = ", ".join(_require_identifier(c) for c in cols)
                    placeholders = ", ".join(["%s"] * len(cols))
                    for r in src_rows:
                        r_dict = dict(r)
                        r_dict["Diameter"] = target_dia
                        if r_dict.get("Name"):
                            r_dict["Name"] = smart_replace_name(r_dict["Name"], replace_from, replace_to)
                        if scale_dimensions:
                            if r_dict.get("OutsideDiameter"):
                                r_dict["OutsideDiameter"] = round(r_dict["OutsideDiameter"] * scale, 4)
                            if r_dict.get("Height"):
                                r_dict["Height"] = round(r_dict["Height"] * scale, 4)
                            if r_dict.get("Weight"):
                                r_dict["Weight"] = round(r_dict["Weight"] * (scale ** 2), 5)
                        cur.execute(f"INSERT INTO SetNutsBolts ({col_str}) VALUES ({placeholders})", [r_dict[c] for c in cols])
                inserted_counts["SetNutsBolts"] = len(src_rows)

            # AnchorsName and children
            if "AnchorsName" in tables and (include_tables is None or "AnchorsName" in include_tables):
                cur.execute("SELECT * FROM AnchorsName WHERE Diameter = %s", (source_dia,))
                src_anchors = cur.fetchall()
                total_anchors = 0
                total_defs = 0
                total_holes = 0

                is_an_identity = is_identity_column(database, "AnchorsName", "ID")
                is_ad_identity = is_identity_column(database, "AnchorsDefinition", "ID") if "AnchorsDefinition" in tables else False
                is_ah_identity = is_identity_column(database, "AnchorsHoleDefinition", "ID") if "AnchorsHoleDefinition" in tables else False

                # Applying twice must not duplicate the target diameter: drop the
                # existing target anchors first, children before parents.
                if "AnchorsHoleDefinition" in tables:
                    cur.execute(
                        "DELETE FROM AnchorsHoleDefinition WHERE AnchorNameID IN "
                        "(SELECT ID FROM AnchorsName WHERE Diameter = %s)",
                        (target_dia,),
                    )
                if "AnchorsDefinition" in tables:
                    cur.execute(
                        "DELETE FROM AnchorsDefinition WHERE AnchorID IN "
                        "(SELECT ID FROM AnchorsName WHERE Diameter = %s)",
                        (target_dia,),
                    )
                cur.execute("DELETE FROM AnchorsName WHERE Diameter = %s", (target_dia,))

                for ar in src_anchors:
                    old_id = ar["ID"]
                    ar_dict = dict(ar)
                    ar_dict["Diameter"] = target_dia
                    for i in range(1, 7):
                        if f"Diameter{i}" in ar_dict and ar_dict[f"Diameter{i}"] is not None and abs(ar_dict[f"Diameter{i}"] - source_dia) < 0.001:
                            ar_dict[f"Diameter{i}"] = target_dia

                    if is_an_identity:
                        cols = [c for c in ar_dict.keys() if c != "ID"]
                        col_str = ", ".join(_require_identifier(c) for c in cols)
                        placeholders = ", ".join(["%s"] * len(cols))
                        cur.execute(f"INSERT INTO AnchorsName ({col_str}) VALUES ({placeholders}); SELECT SCOPE_IDENTITY() AS new_id;", [ar_dict[c] for c in cols])
                        new_id = cur.fetchone()["new_id"]
                    else:
                        cur.execute("SELECT MAX(ID) AS max_id FROM AnchorsName")
                        new_id = (cur.fetchone()["max_id"] or 0) + 1
                        ar_dict["ID"] = new_id
                        cols = list(ar_dict.keys())
                        col_str = ", ".join(_require_identifier(c) for c in cols)
                        placeholders = ", ".join(["%s"] * len(cols))
                        cur.execute(f"INSERT INTO AnchorsName ({col_str}) VALUES ({placeholders})", [ar_dict[c] for c in cols])
                    total_anchors += 1

                    # AnchorsDefinition
                    if "AnchorsDefinition" in tables:
                        cur.execute("SELECT * FROM AnchorsDefinition WHERE AnchorID = %s", (old_id,))
                        defs = cur.fetchall()
                        for dr in defs:
                            dr_dict = dict(dr)
                            dr_dict["AnchorID"] = new_id
                            if dr_dict.get("PartName"):
                                dr_dict["PartName"] = smart_replace_name(dr_dict["PartName"], replace_from, replace_to)
                            if scale_dimensions:
                                if dr_dict.get("HeadDiameter"):
                                    dr_dict["HeadDiameter"] = round(dr_dict["HeadDiameter"] * scale, 4)
                                if dr_dict.get("HeadHeight"):
                                    dr_dict["HeadHeight"] = round(dr_dict["HeadHeight"] * scale, 4)
                                if dr_dict.get("Weight"):
                                    dr_dict["Weight"] = round(dr_dict["Weight"] * (scale ** 2), 5)

                            if is_ad_identity:
                                d_cols = [c for c in dr_dict.keys() if c != "ID"]
                                d_col_str = ", ".join(_require_identifier(c) for c in d_cols)
                                d_placeholders = ", ".join(["%s"] * len(d_cols))
                                cur.execute(f"INSERT INTO AnchorsDefinition ({d_col_str}) VALUES ({d_placeholders})", [dr_dict[c] for c in d_cols])
                            else:
                                cur.execute("SELECT MAX(ID) AS max_id FROM AnchorsDefinition")
                                d_new_id = (cur.fetchone()["max_id"] or 0) + 1
                                dr_dict["ID"] = d_new_id
                                d_cols = list(dr_dict.keys())
                                d_col_str = ", ".join(_require_identifier(c) for c in d_cols)
                                d_placeholders = ", ".join(["%s"] * len(d_cols))
                                cur.execute(f"INSERT INTO AnchorsDefinition ({d_col_str}) VALUES ({d_placeholders})", [dr_dict[c] for c in d_cols])
                            total_defs += 1

                    # AnchorsHoleDefinition
                    if "AnchorsHoleDefinition" in tables:
                        cur.execute("SELECT * FROM AnchorsHoleDefinition WHERE AnchorNameID = %s", (old_id,))
                        holes = cur.fetchall()
                        for hr in holes:
                            hr_dict = dict(hr)
                            hr_dict["AnchorNameID"] = new_id
                            if scale_dimensions and hr_dict.get("HeadDiameter"):
                                hr_dict["HeadDiameter"] = round(hr_dict["HeadDiameter"] * scale, 4)

                            if is_ah_identity:
                                h_cols = [c for c in hr_dict.keys() if c != "ID"]
                                h_col_str = ", ".join(_require_identifier(c) for c in h_cols)
                                h_placeholders = ", ".join(["%s"] * len(h_cols))
                                cur.execute(f"INSERT INTO AnchorsHoleDefinition ({h_col_str}) VALUES ({h_placeholders})", [hr_dict[c] for c in h_cols])
                            else:
                                cur.execute("SELECT MAX(ID) AS max_id FROM AnchorsHoleDefinition")
                                h_new_id = (cur.fetchone()["max_id"] or 0) + 1
                                hr_dict["ID"] = h_new_id
                                h_cols = list(hr_dict.keys())
                                h_col_str = ", ".join(_require_identifier(c) for c in h_cols)
                                h_placeholders = ", ".join(["%s"] * len(h_cols))
                                cur.execute(f"INSERT INTO AnchorsHoleDefinition ({h_col_str}) VALUES ({h_placeholders})", [hr_dict[c] for c in h_cols])
                            total_holes += 1

                inserted_counts["AnchorsName"] = total_anchors
                if "AnchorsDefinition" in tables:
                    inserted_counts["AnchorsDefinition"] = total_defs
                if "AnchorsHoleDefinition" in tables:
                    inserted_counts["AnchorsHoleDefinition"] = total_holes

        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()

    return inserted_counts


def preview_remove_diameter(database: str, diameter: float) -> dict:
    """Preview all rows across related tables that would be deleted for ``diameter``."""
    _require_database(database)
    catalog_type = guess_catalog_type(database)
    if catalog_type not in ("bolt", "anchor"):
        raise ValueError(
            f"Remove diameter only supports bolt and anchor catalogs (got '{catalog_type}')."
        )
    conn, cur = connect(database)
    tables = set(list_tables(database))
    run_name = f"{diameter} mm"
    tables_out = {}
    warnings = []

    try:
        if "BoltsDiameters" in tables:
            cur.execute(
                "SELECT [Key], RunName FROM BoltsDiameters WHERE [Key] = %s",
                (diameter,),
            )
            row = cur.fetchone()
            if row and row.get("RunName"):
                run_name = row["RunName"]

        if catalog_type == "bolt":
            for table in ("SetBolts", "SetNutsBolts", "SetOfBolts", "ScrewNew", "BoltsDistances"):
                if table not in tables:
                    continue
                quoted_table = _require_identifier(table)
                cur.execute(
                    f"SELECT COUNT(*) AS cnt FROM {quoted_table} WHERE Diameter = %s",
                    (diameter,),
                )
                cnt = cur.fetchone()["cnt"]
                samples = []
                if cnt and table in ("SetBolts", "SetNutsBolts"):
                    cur.execute(
                        f"SELECT TOP 5 * FROM {quoted_table} WHERE Diameter = %s",
                        (diameter,),
                    )
                    samples = cur.fetchall()
                tables_out[table] = {"count": cnt, "samples": samples}

        elif catalog_type == "anchor":
            if "AnchorsHoleDefinition" in tables and "AnchorsName" in tables:
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM AnchorsHoleDefinition "
                    "WHERE AnchorNameID IN (SELECT ID FROM AnchorsName WHERE Diameter = %s)",
                    (diameter,),
                )
                tables_out["AnchorsHoleDefinition"] = {
                    "count": cur.fetchone()["cnt"],
                    "samples": [],
                }
            if "AnchorsDefinition" in tables and "AnchorsName" in tables:
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM AnchorsDefinition "
                    "WHERE AnchorID IN (SELECT ID FROM AnchorsName WHERE Diameter = %s)",
                    (diameter,),
                )
                cnt = cur.fetchone()["cnt"]
                samples = []
                if cnt:
                    cur.execute(
                        "SELECT TOP 5 ad.* FROM AnchorsDefinition ad "
                        "JOIN AnchorsName an ON ad.AnchorID = an.ID "
                        "WHERE an.Diameter = %s",
                        (diameter,),
                    )
                    samples = cur.fetchall()
                tables_out["AnchorsDefinition"] = {"count": cnt, "samples": samples}
            if "AnchorsName" in tables:
                cur.execute(
                    "SELECT COUNT(*) AS cnt FROM AnchorsName WHERE Diameter = %s",
                    (diameter,),
                )
                cnt = cur.fetchone()["cnt"]
                samples = []
                if cnt:
                    cur.execute(
                        "SELECT TOP 5 * FROM AnchorsName WHERE Diameter = %s",
                        (diameter,),
                    )
                    samples = cur.fetchall()
                tables_out["AnchorsName"] = {"count": cnt, "samples": samples}
            for table in ("SetNutsBolts", "BoltsDistances"):
                if table not in tables:
                    continue
                quoted_table = _require_identifier(table)
                cur.execute(
                    f"SELECT COUNT(*) AS cnt FROM {quoted_table} WHERE Diameter = %s",
                    (diameter,),
                )
                cnt = cur.fetchone()["cnt"]
                samples = []
                if cnt and table == "SetNutsBolts":
                    cur.execute(
                        "SELECT TOP 5 * FROM SetNutsBolts WHERE Diameter = %s",
                        (diameter,),
                    )
                    samples = cur.fetchall()
                tables_out[table] = {"count": cnt, "samples": samples}

        if "BoltsDiameters" in tables:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM BoltsDiameters WHERE [Key] = %s",
                (diameter,),
            )
            tables_out["BoltsDiameters"] = {
                "count": cur.fetchone()["cnt"],
                "samples": [],
            }
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM BoltsDiameters WHERE [Key] <> %s",
                (diameter,),
            )
            if cur.fetchone()["cnt"] == 0:
                warnings.append(
                    "This is the only diameter in BoltsDiameters; removing it will leave the catalog with no diameters."
                )
    finally:
        conn.close()

    total_rows = sum(t["count"] for t in tables_out.values())
    return {
        "database": database,
        "catalog_type": catalog_type,
        "diameter": diameter,
        "run_name": run_name,
        "tables": tables_out,
        "total_rows": total_rows,
        "warnings": warnings,
    }


def apply_remove_diameter(database: str, diameter: float) -> dict:
    """Delete ``diameter`` and all its related records across bolt or anchor tables in one transaction."""
    _require_database(database)
    catalog_type = guess_catalog_type(database)
    if catalog_type not in ("bolt", "anchor"):
        raise ValueError(
            f"Remove diameter only supports bolt and anchor catalogs (got '{catalog_type}')."
        )
    tables = set(list_tables(database))
    deleted_counts = {}
    conn = _open_connection(database=database, autocommit=False)

    try:
        cur = conn.cursor(as_dict=True)
        if catalog_type == "bolt":
            for table in ("SetBolts", "SetNutsBolts", "SetOfBolts", "ScrewNew", "BoltsDistances"):
                if table not in tables:
                    continue
                quoted_table = _require_identifier(table)
                cur.execute(f"DELETE FROM {quoted_table} WHERE Diameter = %s", (diameter,))
                if cur.rowcount:
                    deleted_counts[table] = cur.rowcount

        elif catalog_type == "anchor":
            # Delete children before parents (AnchorsHoleDefinition / AnchorsDefinition -> AnchorsName)
            if "AnchorsHoleDefinition" in tables and "AnchorsName" in tables:
                cur.execute(
                    "DELETE FROM AnchorsHoleDefinition WHERE AnchorNameID IN "
                    "(SELECT ID FROM AnchorsName WHERE Diameter = %s)",
                    (diameter,),
                )
                if cur.rowcount:
                    deleted_counts["AnchorsHoleDefinition"] = cur.rowcount
            if "AnchorsDefinition" in tables and "AnchorsName" in tables:
                cur.execute(
                    "DELETE FROM AnchorsDefinition WHERE AnchorID IN "
                    "(SELECT ID FROM AnchorsName WHERE Diameter = %s)",
                    (diameter,),
                )
                if cur.rowcount:
                    deleted_counts["AnchorsDefinition"] = cur.rowcount
            if "AnchorsName" in tables:
                cur.execute("DELETE FROM AnchorsName WHERE Diameter = %s", (diameter,))
                if cur.rowcount:
                    deleted_counts["AnchorsName"] = cur.rowcount
            for table in ("SetNutsBolts", "BoltsDistances"):
                if table not in tables:
                    continue
                quoted_table = _require_identifier(table)
                cur.execute(f"DELETE FROM {quoted_table} WHERE Diameter = %s", (diameter,))
                if cur.rowcount:
                    deleted_counts[table] = cur.rowcount

        if "BoltsDiameters" in tables:
            cur.execute("DELETE FROM BoltsDiameters WHERE [Key] = %s", (diameter,))
            if cur.rowcount:
                deleted_counts["BoltsDiameters"] = cur.rowcount

        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()

    return deleted_counts
