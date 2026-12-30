"""Central SQL identifier validation, quoting and metadata write-guard cases (#28)."""

import json

import pytest

from utils import db, drawing_styles as ds, metadata, sqlident


# --- helper policy ----------------------------------------------------------

@pytest.mark.parametrize("name", [
    "SomeDb", "A325TC_mark", "NewBolts", "db_123",
])
def test_valid_database_names(name):
    assert sqlident.valid_database_name(name)
    assert sqlident.quote_database_name(name) == f"[{name}]"


@pytest.mark.parametrize("name", [
    "", "bad name", "x; DROP DATABASE y", "a-b", "a.b", "a]b", "'x'",
    "x\ny", "x" * 129, None, 123,
])
def test_invalid_database_names_are_rejected(name):
    assert not sqlident.valid_database_name(name)
    with pytest.raises(ValueError):
        sqlident.quote_database_name(name)


@pytest.mark.parametrize("name,quoted", [
    ("SetBolts", "[SetBolts]"),
    ("Number of Points", "[Number of Points]"),
    ("Diameter1 (mm)", "[Diameter1 (mm)]"),
    ("Odd-Table", "[Odd-Table]"),
    ("Größe Column", "[Größe Column]"),
    ("SELECT", "[SELECT]"),
])
def test_catalog_identifiers_allow_advance_steel_names(name, quoted):
    assert sqlident.valid_identifier(name)
    assert sqlident.quote_identifier(name) == quoted


@pytest.mark.parametrize("name", [
    "", " leading", "trailing ", "bad]; DROP TABLE x; --", "a]b", "a[b",
    "a'b", 'a"b', "a;b", "a.b", "a\\b", "a\nb", "a\tb", "x" * 129, None, 7,
])
def test_invalid_catalog_identifiers_are_rejected(name):
    assert not sqlident.valid_identifier(name)
    with pytest.raises(ValueError):
        sqlident.quote_identifier(name)


def test_qualified_identifier_quotes_each_part():
    assert sqlident.quote_qualified_identifier("dbo", "Number of Points") == \
        "[dbo].[Number of Points]"
    assert sqlident.quote_qualified_identifier("master") == "[master]"
    with pytest.raises(ValueError):
        sqlident.quote_qualified_identifier()
    with pytest.raises(ValueError):
        sqlident.quote_qualified_identifier("a.b", "c")


# --- rejected identifiers never reach a connection/cursor -------------------

def _boom(*args, **kwargs):
    raise AssertionError("SQL connection must not be opened for rejected identifiers")


def test_open_connection_validates_database_before_pymssql(monkeypatch):
    monkeypatch.setattr(db.pymssql, "connect", _boom)
    with pytest.raises(ValueError):
        db._open_connection("bad name")


def test_invalid_database_and_identifier_inputs_never_connect(monkeypatch):
    monkeypatch.setattr(db, "connect", _boom)
    monkeypatch.setattr(db, "_open_connection", _boom)
    monkeypatch.setattr(db.pymssql, "connect", _boom)

    calls = [
        lambda: db.list_tables("bad name"),
        lambda: db.get_columns("bad name", "SetBolts"),
        lambda: db.get_columns("SomeDb", "SetBolts]; DROP TABLE x"),
        lambda: db.get_row_count("SomeDb", "SetBolts]; DROP TABLE x"),
        lambda: db.get_rows("SomeDb", "SetBolts]; DROP TABLE x"),
        lambda: db.get_rows_filtered("SomeDb", "SetBolts", "Name]; DROP", "=", "x"),
        lambda: db.get_rows_joined_filter("SomeDb", "SetBolts", "Join];", "a", "b", "c", "x"),
        lambda: db.get_column_values("SomeDb", "SetBolts", "Name]; DROP"),
        lambda: db.get_primary_key_columns("SomeDb", "Bad Table; DROP"),
        lambda: db.is_identity_column("SomeDb", "SetBolts", "Name; DROP"),
        lambda: db.get_identity_columns("SomeDb", "SetBolts; DROP"),
        lambda: db.get_row("SomeDb", "SetBolts; DROP", {"Key": 1}),
        lambda: db.get_row("SomeDb", "SetBolts", {"Bad;Key": 1}),
        lambda: db.update_row("SomeDb", "SetBolts; DROP", {"Key": 1}, {"Name": "x"}),
        lambda: db.update_row("SomeDb", "SetBolts", {"Key": 1}, {"Bad;Column": "x"}),
        lambda: db.insert_row("SomeDb", "SetBolts; DROP", {"Name": "x"}),
        lambda: db.insert_row("SomeDb", "SetBolts", {"Bad;Column": "x"}),
        lambda: db.duplicate_row("SomeDb", "SetBolts; DROP", ["Key"], {"Key": 1}),
        lambda: db.delete_row("SomeDb", "SetBolts; DROP", {"Key": 1}),
        lambda: db.get_physical_files("bad name"),
        lambda: db.backup_database("bad name", "/tmp/x.bak"),
        lambda: db.ensure_windows_file_paths("bad name"),
        lambda: db.attach_database("bad name", "x.mdf", "x_log.ldf"),
        lambda: db.attach_database("Good", "other.mdf", "other_log.ldf"),
        lambda: db.detach_database("bad name"),
        lambda: db.create_empty_database("bad name"),
        lambda: db.run_script("bad name", []),
        lambda: db.find_text_columns("bad name"),
        lambda: db.preview_find_replace("bad name", "x"),
        lambda: db.apply_find_replace("bad name", "x", "y"),
        lambda: db.get_catalog_diameters("bad name"),
        lambda: db.preview_clone_diameter("bad name", 10, 12, " 12.00 mm"),
        lambda: db.apply_clone_diameter("bad name", 10, 12, " 12.00 mm"),
        lambda: db.preview_remove_diameter("bad name", 10),
        lambda: db.apply_remove_diameter("bad name", 10),
    ]
    for call in calls:
        with pytest.raises(ValueError):
            call()


def test_unsafe_filter_operator_is_rejected_before_connect(monkeypatch):
    monkeypatch.setattr(db, "connect", _boom)
    with pytest.raises(ValueError):
        db.get_rows_filtered("SomeDb", "SetBolts", "Name", "OR 1=1", "x")


def test_offline_database_unsafe_name_never_connects(monkeypatch):
    monkeypatch.setattr(db, "connect", _boom)
    with pytest.raises(ValueError):
        with db.offline_database("bad name; DROP DATABASE x"):
            pass


# --- legitimate spaced names are quoted and values stay parameterized -------

class RecordingCursor:
    def __init__(self, rows=(), one=None):
        self.sql, self.params = [], []
        self._rows = list(rows)
        self._one = one
        self.rowcount = 0

    def execute(self, sql, params=None):
        self.sql.append(" ".join(str(sql).split()))
        self.params.append(tuple(params or ()))
        if self._one is None and self._rows:
            self._one = self._rows[0]

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._one


class RecordingConnection:
    def __init__(self, cur):
        self.cur = cur
        self.closed = False
        self.committed = False
        self.rolled_back = False

    def cursor(self, as_dict=True):
        return self.cur

    def autocommit(self, flag):
        pass

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_spaced_table_and_column_names_are_quoted(monkeypatch):
    cur = RecordingCursor()
    conn = RecordingConnection(cur)
    monkeypatch.setattr(db, "connect", lambda database=None: (conn, cur))

    db.get_rows("SomeDb", "Number of Points")
    assert cur.sql[-1] == "SELECT TOP 1000 * FROM [Number of Points]"

    db.get_rows_filtered("SomeDb", "Odd Table", "Number of Points", "contains", "x")
    assert cur.sql[-1] == (
        "SELECT TOP 1000 * FROM [Odd Table] WHERE [Number of Points] LIKE %s"
    )
    assert cur.params[-1] == ("%x%",)

    db.get_rows_joined_filter(
        "SomeDb", "Odd Table", "Join Table", "Local Col", "Foreign Col", "Join Col", "v",
    )
    sql = cur.sql[-1]
    assert "FROM [Odd Table] t" in sql and "JOIN [Join Table] j" in sql
    assert "t.[Local Col] = j.[Foreign Col]" in sql and "j.[Join Col] = %s" in sql
    assert cur.params[-1] == ("v",)

    db.get_column_values("SomeDb", "Odd Table", "Weird (mm)")
    assert cur.sql[-1] == (
        "SELECT DISTINCT TOP 200 [Weird (mm)] AS v FROM [Odd Table] "
        "WHERE [Weird (mm)] IS NOT NULL ORDER BY [Weird (mm)]"
    )


def test_row_crud_quotes_spaced_identifiers_and_keeps_params(monkeypatch):
    cur = RecordingCursor(one={"Key": 1, "Number of Points": 3})
    cur.rowcount = 1
    conn = RecordingConnection(cur)
    monkeypatch.setattr(db, "connect", lambda database=None: (conn, cur))

    db.get_row("SomeDb", "Odd Table", {"Number of Points": 3, "Diameter1 (mm)": 2})
    assert cur.sql[-1] == (
        "SELECT * FROM [Odd Table] WHERE [Number of Points] = %s "
        "AND [Diameter1 (mm)] = %s"
    )
    assert cur.params[-1] == (3, 2)

    cur.rowcount = 1
    db.update_row("SomeDb", "Odd Table", {"Number of Points": 3},
                  {"Diameter1 (mm)": 12.7, "Name": "x"})
    assert cur.sql[-1] == (
        "UPDATE [Odd Table] SET [Diameter1 (mm)] = %s, [Name] = %s "
        "WHERE [Number of Points] = %s"
    )
    assert cur.params[-1] == (12.7, "x", 3)

    db.insert_row("SomeDb", "Odd Table", {"Number of Points": 3, "Diameter1 (mm)": 12.7})
    assert cur.sql[-1] == (
        "INSERT INTO [Odd Table] ([Number of Points], [Diameter1 (mm)]) "
        "VALUES (%s, %s)"
    )
    assert cur.params[-1] == (3, 12.7)

    db.delete_row("SomeDb", "Odd Table", {"Number of Points": 3})
    assert cur.sql[-1] == "DELETE FROM [Odd Table] WHERE [Number of Points] = %s"
    assert cur.params[-1] == (3,)


# --- metadata-derived SQL in find & replace and drawing styles ---------------

class FindReplaceCursor:
    def __init__(self, conn, columns, one=None):
        self.conn = conn
        self.columns = columns
        self.one = one or {"cnt": 0}
        self.rowcount = 1

    def execute(self, sql, params=()):
        norm = " ".join(str(sql).split())
        self.conn.log.append((norm, tuple(params or ())))
        if "INFORMATION_SCHEMA.COLUMNS" in norm:
            self.conn.rows = self.columns
            return
        self.conn.rows = []
        if norm.startswith("SELECT COUNT(*)"):
            self.one = {"cnt": 2}

    def fetchall(self):
        return self.conn.rows

    def fetchone(self):
        return self.one


class FindReplaceConnection:
    def __init__(self, columns):
        self.log, self.rows = [], []
        self.cur = FindReplaceCursor(self, columns)
        self.rolled_back = self.committed = False

    def cursor(self, as_dict=True):
        return self.cur

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


def test_find_replace_quotes_legitimate_spaced_catalog_metadata(monkeypatch):
    conn = FindReplaceConnection([
        {"TABLE_NAME": "Odd Table", "COLUMN_NAME": "Number of Points",
         "DATA_TYPE": "nvarchar"},
    ])
    monkeypatch.setattr(db, "connect", lambda database: (conn, conn.cur))
    monkeypatch.setattr(db, "_open_connection",
                        lambda database=None, autocommit=True: conn)

    preview = db.preview_find_replace("SomeDb", "x")
    assert preview == {"Odd Table.Number of Points": 2}
    assert conn.log[-1][0] == (
        "SELECT COUNT(*) AS cnt FROM [Odd Table] WHERE [Number of Points] LIKE %s"
    )

    db.apply_find_replace("SomeDb", "x", "y")
    update = [sql for sql, _ in conn.log if sql.startswith("UPDATE")][-1]
    assert update == (
        "UPDATE [Odd Table] SET [Number of Points] = "
        "REPLACE([Number of Points], %s, %s) WHERE [Number of Points] LIKE %s"
    )


@pytest.mark.parametrize("bad_table,bad_column", [
    ("SetBolts]; DROP TABLE x; --", "Name"),
    ("SetBolts", "Name]; DROP TABLE x; --"),
    ("SetBolts", "Name' ; DROP TABLE x; --"),
])
def test_find_replace_rejects_unsafe_attached_metadata_before_sql(
    monkeypatch, bad_table, bad_column,
):
    conn = FindReplaceConnection([
        {"TABLE_NAME": bad_table, "COLUMN_NAME": bad_column, "DATA_TYPE": "nvarchar"},
    ])
    monkeypatch.setattr(db, "connect", lambda database: (conn, conn.cur))
    monkeypatch.setattr(db, "_open_connection",
                        lambda database=None, autocommit=True: conn)

    with pytest.raises(ValueError):
        db.preview_find_replace("SomeDb", "x")
    assert not any(sql.startswith("SELECT COUNT(*)") for sql, _ in conn.log)

    before = len(conn.log)
    with pytest.raises(ValueError):
        db.apply_find_replace("SomeDb", "x", "y")
    assert not any(sql.startswith("UPDATE") for sql, _ in conn.log[before:])
    assert conn.rolled_back


def test_drawing_style_relation_metadata_drops_unsafe_identifiers():
    present = ["DetViewRequest", "DetViewSystemAndBox", "DetObjAppearance", "DetHatchSettings"]
    rows = [
        {"TableName": "DetViewRequest", "ColumnName": "SystemAndBox",
         "TypeProperty": "Relations", "ReferToDB": "",
         "ReferToTable": "DetViewSystemAndBox", "ReferToBindedColumn": "Key",
         "ReferToDisplayedColumn": "RunName"},
        {"TableName": "DetViewRequest]; DROP TABLE x; --", "ColumnName": "Scale",
         "TypeProperty": "Relations", "ReferToDB": "",
         "ReferToTable": "DetViewSystemAndBox", "ReferToBindedColumn": "Key",
         "ReferToDisplayedColumn": "RunName"},
        {"TableName": "DetViewRequest", "ColumnName": "Scale",
         "TypeProperty": "Relations", "ReferToDB": "",
         "ReferToTable": "DetViewSystemAndBox]; DROP TABLE x; --",
         "ReferToBindedColumn": "Key", "ReferToDisplayedColumn": "RunName"},
        {"TableName": "DetObjAppearance", "ColumnName": "HatchVisible",
         "TypeProperty": "Relations", "ReferToDB": "", "ReferToTable": "Detail",
         "ReferToBindedColumn": "", "ReferToDisplayedColumn": ""},
    ]
    rels = ds.parse_relations(rows, present)
    assert ("DetViewRequest", "SystemAndBox") in rels
    assert ("DetViewRequest", "Scale") not in rels
    assert all("DROP" not in str(k) and "DROP" not in str(v) for k, v in rels.items())


def test_relation_options_rejects_unsafe_relation_before_query(monkeypatch):
    monkeypatch.setattr(db, "get_columns", _boom)
    with pytest.raises(ValueError):
        ds.relation_options("SomeDb", {
            "table": "Odd]; DROP TABLE x", "bind": "Key", "display": "RunName",
            "local": True,
        })
    with pytest.raises(ValueError):
        ds.relation_options("SomeDb", {
            "table": "DetViewRequest", "bind": "Key]; DROP", "display": "RunName",
            "local": True,
        })


def test_relation_options_quotes_spaced_table_and_columns(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        db, "get_columns",
        lambda database, table: [{"COLUMN_NAME": "Key"}, {"COLUMN_NAME": "Number of Points"}],
    )
    monkeypatch.setattr(
        ds, "_rows",
        lambda database, sql, params=(): seen.setdefault("sql", sql) and [] or [],
    )
    result = ds.relation_options("SomeDb", {
        "table": "Odd Table", "bind": "Key", "display": "Number of Points",
        "local": True,
    })
    assert result == []
    assert seen["sql"] == (
        "SELECT DISTINCT [Key] AS v, [Number of Points] AS l "
        "FROM [Odd Table] ORDER BY [Number of Points]"
    )


def test_deep_copy_preview_quotes_spaced_table_and_columns(monkeypatch):
    seen = []
    monkeypatch.setattr(db, "list_tables", lambda database: ["Odd Table"])
    monkeypatch.setattr(
        db, "get_columns",
        lambda database, table: [{"COLUMN_NAME": "Key Column"}, {"COLUMN_NAME": "RunName"}],
    )
    monkeypatch.setattr(db, "get_primary_key_columns", lambda database, table: ["Key Column"])
    monkeypatch.setattr(ds, "_rows", lambda database, sql, params=(): seen.append(sql) or [])
    ds.preview_deep_copy_rename("SomeDb")
    assert seen == [
        "SELECT [Key Column], [RunName] FROM [Odd Table] ORDER BY [Key Column]"
    ]


def test_deep_copy_preview_rejects_unsafe_table_metadata(monkeypatch):
    monkeypatch.setattr(db, "list_tables", lambda database: ["Odd Table]; DROP TABLE x"])
    monkeypatch.setattr(ds, "_rows", _boom)
    with pytest.raises(ValueError):
        ds.preview_deep_copy_rename("SomeDb")


# --- metadata write guard regressions: reused attached names -----------------

def _csrf_client():
    from app import app
    client = app.test_client()
    client.get("/")
    with client.session_transaction() as sess:
        return client, sess["_csrf"]


def _stage(upload_dir, base):
    (upload_dir / f"{base}.mdf").write_bytes(b"mdf")
    (upload_dir / f"{base}_log.ldf").write_bytes(b"ldf")


def test_attach_under_already_attached_name_preserves_library_metadata(monkeypatch, tmp_path):
    import config
    from app import app
    import app as app_module

    meta_path = tmp_path / "catalog_metadata.json"
    meta_path.write_text(json.dumps({
        "ExistingLib": {"catalog_type": "drawing style", "as_version": 2026,
                        "library": "astordetails"},
    }), encoding="utf-8")
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    _stage(uploads, "Ordinary")
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    monkeypatch.setattr(config, "METADATA_FILE", str(meta_path))
    calls = {"copies": [], "attached": [], "detached": []}
    monkeypatch.setattr(app_module.docker_ops, "copy_into_container",
                        lambda src, name: calls["copies"].append(name))
    monkeypatch.setattr(app_module.db, "attach_database",
                        lambda *a, **k: calls["attached"].append(a))
    monkeypatch.setattr(app_module.db, "detach_database",
                        lambda name: calls["detached"].append(name))
    monkeypatch.setattr(app_module.db, "list_databases", lambda: ["existinglib"])
    app.config["TESTING"] = True
    client, token = _csrf_client()

    resp = client.post("/attach", data={
        "csrf_token": token, "base": "Ordinary", "mdf": "Ordinary.mdf",
        "ldf": "Ordinary_log.ldf", "db_name": "ExistingLib", "as_version": "2026",
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert b"already attached" in resp.data
    assert calls == {"copies": [], "attached": [], "detached": []}
    saved = json.loads(meta_path.read_text(encoding="utf-8"))
    assert saved["ExistingLib"]["library"] == "astordetails"
    assert "delivered" in metadata.block_reason("ExistingLib")


def test_create_under_already_attached_name_preserves_library_metadata(monkeypatch, tmp_path):
    import config
    from app import app
    import app as app_module

    meta_path = tmp_path / "catalog_metadata.json"
    meta_path.write_text(json.dumps({
        "ExistingLib": {"catalog_type": "drawing style", "as_version": 2026,
                        "library": "astordetails"},
    }), encoding="utf-8")
    monkeypatch.setattr(config, "METADATA_FILE", str(meta_path))
    created = []
    monkeypatch.setattr(app_module.db, "list_databases", lambda: ["ExistingLib"])
    monkeypatch.setattr(app_module.db, "create_empty_database",
                        lambda name: created.append(name))
    monkeypatch.setattr(app_module.db, "run_script", lambda *a, **k: None)
    app.config["TESTING"] = True
    client, token = _csrf_client()

    resp = client.post("/create", data={
        "csrf_token": token, "db_name": "ExistingLib", "catalog_type": "bolt",
        "as_version": "2026",
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert b"already attached" in resp.data
    assert created == []
    saved = json.loads(meta_path.read_text(encoding="utf-8"))
    assert saved["ExistingLib"]["library"] == "astordetails"
    assert "delivered" in metadata.block_reason("ExistingLib")
