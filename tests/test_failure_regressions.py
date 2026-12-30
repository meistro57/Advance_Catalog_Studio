"""Deterministic fault-injection regressions for issue #31 (TODO H3).

These tests use synthetic cursors and temporary files only; no SQL Server or
Docker daemon is required. They assert observable outcomes: rollback/no
commits, connection cleanup, preserved pairs, honest it/error messages, CSRF
and delivered-library guards.
"""

import contextlib
import json
import os
import pathlib

import pytest


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _client():
    from app import app
    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["_csrf"] = "tok"
    return client


def _flashes(client):
    with client.session_transaction() as sess:
        return list(sess.get("_flashes", []))


def _messages(client):
    return [message for _category, message in _flashes(client)]


class TxCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows = []
        self._row = None
        self.rowcount = 0

    def execute(self, sql, params=()):
        norm = " ".join(sql.split())
        self.conn.log.append((norm, tuple(params or ())))
        self.conn.executed += 1
        self._rows = []
        self._row = None
        self.rowcount = 0
        if norm.startswith("UPDATE "):
            self.rowcount = 1
        if norm.startswith("DELETE FROM DetObjReprMapItems"):
            self.rowcount = self.conn.delete_rowcount
        if self.conn.fail_on and self.conn.fail_on in norm:
            raise RuntimeError(f"simulated SQL failure: {self.conn.fail_on}")
        if self.conn.fail_on_call == self.conn.executed:
            raise RuntimeError(f"simulated SQL failure at call {self.conn.executed}")
        if self.conn.rows_hook:
            self._rows = self.conn.rows_hook(norm, params) or []
        if self.conn.row_hook:
            self._row = self.conn.row_hook(norm, params)

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._row


class TxConnection:
    def __init__(self, fail_on=None, fail_on_call=None, cursor_error=False,
                 rows_hook=None, row_hook=None, delete_rowcount=1):
        self.log = []
        self.executed = 0
        self.committed = 0
        self.rolled_back = 0
        self.closed = False
        self.fail_on = fail_on
        self.fail_on_call = fail_on_call
        self.cursor_error = cursor_error
        self.rows_hook = rows_hook
        self.row_hook = row_hook
        self.delete_rowcount = delete_rowcount

    def cursor(self, as_dict=True):
        if self.cursor_error:
            raise RuntimeError("cursor creation failed")
        return TxCursor(self)

    def autocommit(self, value):
        pass

    def commit(self):
        self.committed += 1

    def rollback(self):
        self.rolled_back += 1

    def close(self):
        self.closed = True


def _patch_tx(monkeypatch, conn):
    from utils import db
    monkeypatch.setattr(db, "_open_connection", lambda database=None, autocommit=True: conn)


# ---------------------------------------------------------------------------
# add-diameter apply failures
# ---------------------------------------------------------------------------

class BoltCloneCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows = []
        self._row = None
        self.rowcount = 0

    def execute(self, sql, params=()):
        norm = " ".join(sql.split())
        self.conn.log.append((norm, tuple(params or ())))
        self._rows = []
        self._row = None
        self.rowcount = 1
        if self.conn.fail_on and self.conn.fail_on in norm:
            raise RuntimeError(f"simulated SQL failure: {self.conn.fail_on}")
        if norm.startswith("SELECT COUNT(*) AS cnt FROM BoltsDiameters WHERE [Key]"):
            self._row = {"cnt": 0}
        elif norm.startswith("SELECT * FROM BoltsDistances WHERE Diameter"):
            self._rows = [{"Diameter": params[0], "HoleTolerance": 0.0,
                           "along": 10.0, "across": 10.0, "Description": " 10.00 hole"}]
        elif norm.startswith("SELECT * FROM ScrewNew WHERE Diameter"):
            self._rows = [{"Standard": "S", "Diameter": params[0], "Name": "x",
                           "GripLengthMin": 0.0, "GripLengthMax": 10.0,
                           "ScrewLengthBase": 20.0, "ScrewLengthDelta": 5.0}]
        elif norm.startswith("SELECT * FROM SetOfBolts WHERE Diameter"):
            self._rows = [{"Diameter": params[0], "SetName": "MuS", "Length": 1,
                           "DIN1": "DIN933", "Diameter1 (mm)": 10.0,
                           "Material1": "8.8", "Position1": 1.0}]
        elif norm.startswith("SELECT * FROM SetNutsBolts WHERE Diameter"):
            self._rows = [{"Standard": "S", "Diameter": params[0], "Name": "nut 10",
                           "OutsideDiameter": 19.0, "Height": 8.0, "Weight": 0.05}]
        elif norm.startswith("SELECT * FROM SetBolts WHERE Diameter"):
            self._rows = [{"Standard": "S", "Diameter": params[0], "Length": 50.0,
                           "Name": "bolt 10 x 50", "ScrewHeadOuterDiameter": 16.0,
                           "HeadHeight": 6.4, "Weight": 0.12}]

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._row


class BoltCloneConnection(TxConnection):
    def cursor(self, as_dict=True):
        if self.cursor_error:
            raise RuntimeError("cursor creation failed")
        return BoltCloneCursor(self)


def _patch_bolt_clone(monkeypatch, **conn_kwargs):
    from utils import db
    conn = BoltCloneConnection(**conn_kwargs)
    monkeypatch.setattr(db, "_open_connection", lambda database=None, autocommit=True: conn)
    monkeypatch.setattr(db, "list_tables", lambda database: [
        "BoltsDiameters", "BoltsDistances", "ScrewNew", "SetOfBolts",
        "SetNutsBolts", "SetBolts",
    ])
    monkeypatch.setattr(db, "guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr(db, "get_identity_columns", lambda database, table: [])
    return conn


def _clone():
    from utils import db
    return db.apply_clone_diameter(
        database="SomeBolt",
        source_dia=10.0,
        target_dia=12.0,
        target_name=" 12.00 mm",
        replace_from="10.00",
        replace_to="12.00",
    )


@pytest.mark.parametrize("fail_on", [
    "INSERT INTO BoltsDiameters",
    "DELETE FROM BoltsDistances",
    "INSERT INTO SetBolts",
])
def test_add_diameter_mid_statement_failure_rolls_back(monkeypatch, fail_on):
    conn = _patch_bolt_clone(monkeypatch, fail_on=fail_on)
    with pytest.raises(RuntimeError, match="simulated SQL failure"):
        _clone()
    assert conn.rolled_back == 1 and conn.committed == 0
    assert conn.closed is True
    assert any(fail_on in sql for sql, _ in conn.log)


def test_add_diameter_cursor_failure_closes_connection(monkeypatch):
    conn = _patch_bolt_clone(monkeypatch, cursor_error=True)
    with pytest.raises(RuntimeError, match="cursor creation failed"):
        _clone()
    assert conn.closed is True and conn.committed == 0


def test_add_diameter_schema_discovery_failure_opens_no_connection(monkeypatch):
    from utils import db
    opened = []
    monkeypatch.setattr(db, "_open_connection", lambda **kwargs: opened.append(kwargs))
    monkeypatch.setattr(db, "list_tables",
                        lambda database: (_ for _ in ()).throw(RuntimeError("no schema")))
    with pytest.raises(RuntimeError, match="no schema"):
        _clone()
    assert opened == []


def test_add_diameter_route_apply_failure_shows_error_without_success(monkeypatch):
    import app as app_module
    applied, snapshots = [], []
    monkeypatch.setattr(app_module.db, "guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr(app_module.db, "get_catalog_diameters", lambda database: [])
    monkeypatch.setattr(app_module.metadata, "get", lambda database: {})
    monkeypatch.setattr(app_module.metadata, "block_reason", lambda database: None)
    monkeypatch.setattr(
        app_module.snapshots, "create_snapshot",
        lambda database, reason: snapshots.append((database, reason)) or {"filename": "snap.bak"},
    )

    def boom(**kwargs):
        applied.append(kwargs)
        raise RuntimeError("mid-statement rollback")

    monkeypatch.setattr(app_module.db, "apply_clone_diameter", boom)
    client = _client()
    resp = client.post("/db/SomeBolt/add-diameter", data={
        "csrf_token": "tok", "action": "apply", "source_dia": "10",
        "target_dia": "12", "target_name": " 12.00 mm",
        "replace_from": "10.00", "replace_to": "12.00",
    })
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Diameter operation failed: mid-statement rollback" in body
    assert "Successfully added diameter" not in body
    assert len(snapshots) == 1 and len(applied) == 1


def test_apply_remove_diameter_schema_failure_opens_no_connection(monkeypatch):
    from utils import db
    opened = []
    monkeypatch.setattr(db, "_open_connection", lambda **kwargs: opened.append(kwargs))
    monkeypatch.setattr(db, "guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr(db, "list_tables",
                        lambda database: (_ for _ in ()).throw(RuntimeError("schema down")))
    with pytest.raises(RuntimeError, match="schema down"):
        db.apply_remove_diameter("SomeBolt", 10.0)
    assert opened == []


def test_apply_remove_diameter_cursor_failure_closes_connection(monkeypatch):
    from utils import db
    conn = TxConnection(cursor_error=True)
    _patch_tx(monkeypatch, conn)
    monkeypatch.setattr(db, "guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr(db, "list_tables", lambda database: ["SetBolts"])
    with pytest.raises(RuntimeError, match="cursor creation failed"):
        db.apply_remove_diameter("SomeBolt", 10.0)
    assert conn.closed is True and conn.committed == 0


def test_apply_find_replace_cursor_failure_closes_connection(monkeypatch):
    from utils import db
    conn = TxConnection(cursor_error=True)
    _patch_tx(monkeypatch, conn)
    with pytest.raises(RuntimeError, match="cursor creation failed"):
        db.apply_find_replace("SomeDb", "x", "y")
    assert conn.closed is True and conn.committed == 0


class AnchorCloneCursor(TxCursor):
    def execute(self, sql, params=()):
        norm = " ".join(sql.split())
        self.conn.log.append((norm, tuple(params or ())))
        self.conn.executed += 1
        self._rows = []
        self._row = None
        self.rowcount = 1
        if self.conn.fail_on and self.conn.fail_on in norm:
            raise RuntimeError(f"simulated SQL failure: {self.conn.fail_on}")
        if norm.startswith("SELECT * FROM SetNutsBolts WHERE Diameter"):
            self._rows = [{"Standard": "S", "Diameter": params[0], "Name": "nut 10",
                           "OutsideDiameter": 19.0, "Height": 8.0, "Weight": 0.05}]
        elif norm.startswith("SELECT * FROM AnchorsName WHERE Diameter"):
            self._rows = [{"ID": 1, "Diameter": params[0], "Diameter1": params[0]}]
        elif norm.startswith("SELECT MAX(ID) AS max_id FROM AnchorsName"):
            self._row = {"max_id": 100}
        elif norm.startswith("SELECT * FROM AnchorsDefinition WHERE AnchorID"):
            self._rows = [{"ID": 5, "AnchorID": params[0], "PartName": " 10.00 mm x 100"}]
        elif norm.startswith("SELECT MAX(ID) AS max_id FROM AnchorsDefinition"):
            self._row = {"max_id": 200}
        elif norm.startswith("SELECT * FROM AnchorsHoleDefinition WHERE AnchorNameID"):
            self._rows = [{"ID": 7, "AnchorNameID": params[0], "HeadDiameter": 18.0}]
        elif norm.startswith("SELECT MAX(ID) AS max_id FROM AnchorsHoleDefinition"):
            self._row = {"max_id": 300}


class AnchorCloneConnection(TxConnection):
    def cursor(self, as_dict=True):
        return AnchorCloneCursor(self)


def test_add_diameter_anchor_mid_statement_failure_rolls_back(monkeypatch):
    from utils import db
    conn = AnchorCloneConnection(fail_on="INSERT INTO AnchorsHoleDefinition")
    _patch_tx(monkeypatch, conn)
    monkeypatch.setattr(db, "list_tables", lambda database: [
        "AnchorsName", "AnchorsDefinition", "AnchorsHoleDefinition",
        "SetNutsBolts", "BoltsDistances",
    ])
    monkeypatch.setattr(db, "guess_catalog_type", lambda database: "anchor")
    monkeypatch.setattr(db, "is_identity_column",
                        lambda database, table, column: False)
    with pytest.raises(RuntimeError, match="simulated SQL failure"):
        db.apply_clone_diameter(
            database="SomeAnchor", source_dia=10.0, target_dia=12.0,
            target_name=" 12.00 mm", replace_from="10.00", replace_to="12.00",
        )
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True
    assert any("INSERT INTO AnchorsName" in sql for sql, _ in conn.log)
    assert any("INSERT INTO AnchorsHoleDefinition" in sql for sql, _ in conn.log)


# ---------------------------------------------------------------------------
# drawing-style save and rule-update failures
# ---------------------------------------------------------------------------

def _patch_style_edits(monkeypatch, conn):
    from utils import db
    monkeypatch.setattr(db, "list_tables", lambda database: ["DetailStyle"])
    monkeypatch.setattr(db, "get_columns", lambda database, table: [
        {"COLUMN_NAME": "Key", "DATA_TYPE": "int"},
        {"COLUMN_NAME": "RunName", "DATA_TYPE": "nvarchar"},
    ])
    monkeypatch.setattr(db, "get_primary_key_columns", lambda database, table: ["Key"])
    monkeypatch.setattr(db, "parse_row_token", lambda token, pk_cols: {"Key": int(token)})
    monkeypatch.setattr(db, "coerce_value", lambda raw, dtype: str(raw))
    _patch_tx(monkeypatch, conn)


def test_drawing_style_save_rolls_back_all_rows_on_mid_save_failure(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection(fail_on_call=2)
    _patch_style_edits(monkeypatch, conn)
    edits = [
        ("DetailStyle", "1", "RunName", "First"),
        ("DetailStyle", "2", "RunName", "Second"),
    ]
    n, errors = drawing_styles.apply_field_edits("Demo", edits, relations={})
    assert n == 0
    assert any("Save failed" in e for e in errors)
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True
    assert conn.executed == 2


def test_drawing_style_save_success_commits_once_and_closes(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection()
    _patch_style_edits(monkeypatch, conn)
    edits = [
        ("DetailStyle", "1", "RunName", "First"),
        ("DetailStyle", "2", "RunName", "Second"),
    ]
    n, errors = drawing_styles.apply_field_edits("Demo", edits, relations={})
    assert (n, errors) == (2, [])
    assert conn.committed == 1 and conn.rolled_back == 0 and conn.closed is True


def test_drawing_style_save_cursor_failure_returns_error_and_closes(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection(cursor_error=True)
    _patch_style_edits(monkeypatch, conn)
    n, errors = drawing_styles.apply_field_edits(
        "Demo", [("DetailStyle", "1", "RunName", "First")], relations={}
    )
    assert n == 0 and any("Save failed" in e for e in errors)
    assert conn.committed == 0 and conn.closed is True


def test_drawing_style_save_route_failure_shows_error_without_success(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module.metadata, "block_reason", lambda database: None)
    monkeypatch.setattr(
        app_module.drawing_styles, "apply_field_edits",
        lambda database, edits: (_ for _ in ()).throw(RuntimeError("db write failed")),
    )
    client = _client()
    resp = client.post("/db/Demo/drawing-style/save", data={
        "csrf_token": "tok", "f::DetailStyle::t::RunName": "New",
    }, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Save failed: db write failed" in body
    assert "Saved 1 field(s)" not in body
    assert "Saved" not in body


def test_drawing_style_save_route_partial_validation_does_not_claim_all_saved(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module.metadata, "block_reason", lambda database: None)
    monkeypatch.setattr(
        app_module.drawing_styles, "apply_field_edits",
        lambda database, edits: (1, ["DetailStyle.RunName: invalid"]),
    )
    client = _client()
    resp = client.post("/db/Demo/drawing-style/save", data={
        "csrf_token": "tok", "f::DetailStyle::t::RunName": "New",
    }, headers={"HX-Request": "true"})
    body = resp.get_data(as_text=True)
    assert "DetailStyle.RunName: invalid" in body
    assert "Saved 1 field(s)" not in body


def test_drawing_style_rule_move_failure_rolls_back_and_closes(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection(fail_on_call=2)
    _patch_tx(monkeypatch, conn)
    monkeypatch.setattr(
        drawing_styles, "_rows",
        lambda database, sql, params=(): [{"Order": 0}, {"Order": 1}],
    )
    with pytest.raises(RuntimeError, match="simulated SQL failure"):
        drawing_styles.move_repr_item("Demo", 22001, 0, 1)
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True
    assert conn.executed == 2


def test_drawing_style_rule_renumber_failure_rolls_back_and_closes(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection(fail_on_call=2)
    _patch_tx(monkeypatch, conn)
    monkeypatch.setattr(
        drawing_styles, "_rows",
        lambda database, sql, params=(): [{"Order": 0}, {"Order": 2}],
    )
    with pytest.raises(RuntimeError, match="simulated SQL failure"):
        drawing_styles.compact_repr_orders("Demo", 22001)
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True


def test_drawing_style_rule_copy_failure_rolls_back_and_closes(monkeypatch):
    from utils import db, drawing_styles
    conn = TxConnection(
        fail_on_call=2,
        rows_hook=lambda sql, params: [{"Order": 2}] if sql.startswith("SELECT [Order]") else [],
    )
    _patch_tx(monkeypatch, conn)
    monkeypatch.setattr(db, "get_row", lambda database, table, pk: {
        "Key": 22001, "Order": 0, "Appearance": 1,
    })
    with pytest.raises(RuntimeError, match="simulated SQL failure"):
        drawing_styles.insert_repr_item_after("Demo", 22001, 0)
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True
    assert conn.executed == 2


def test_drawing_style_rule_delete_failure_rolls_back_delete_and_compact(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection(
        fail_on_call=3,
        rows_hook=lambda sql, params: [{"Order": 0}, {"Order": 2}]
        if sql.startswith("SELECT [Order]") else [],
    )
    _patch_tx(monkeypatch, conn)
    with pytest.raises(RuntimeError, match="simulated SQL failure"):
        drawing_styles.delete_repr_item("Demo", 22001, 1)
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True
    assert any(sql.startswith("DELETE FROM DetObjReprMapItems") for sql, _ in conn.log)
    assert conn.executed == 3


def test_drawing_style_rule_delete_rejects_missing_rule(monkeypatch):
    from utils import drawing_styles
    conn = TxConnection(delete_rowcount=0)
    _patch_tx(monkeypatch, conn)
    with pytest.raises(ValueError, match="would affect 0 rows"):
        drawing_styles.delete_repr_item("Demo", 22001, 0)
    assert conn.committed == 0 and conn.rolled_back == 1 and conn.closed is True


def test_drawing_style_rule_route_failure_reports_error_without_success(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module.metadata, "block_reason", lambda database: None)
    monkeypatch.setattr(
        app_module.drawing_styles, "delete_repr_item",
        lambda database, key, order: (_ for _ in ()).throw(RuntimeError("delete failed")),
    )
    monkeypatch.setattr(app_module.drawing_styles, "repr_block",
                        lambda *a, **k: {
                            "uid": "22001", "map_key": 22001,
                            "repr_map": {"row": {"Key": 22001}, "token": "t"},
                            "repr_items": [], "options": {},
                        })
    monkeypatch.setattr(app_module, "_style_relations_or_none", lambda database: None)
    client = _client()
    resp = client.post("/db/Demo/drawing-style/rule", data={
        "csrf_token": "tok", "op": "delete:22001:0", "uid": "22001",
    }, headers={"HX-Request": "true"})
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Rule change failed: delete failed" in body
    assert "Rule deleted." not in body


def test_drawing_style_rule_route_renumber_failure_no_success(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module.metadata, "block_reason", lambda database: None)
    monkeypatch.setattr(
        app_module.drawing_styles, "compact_repr_orders",
        lambda database, key: (_ for _ in ()).throw(RuntimeError("compact failed")),
    )
    client = _client()
    resp = client.post("/db/Demo/drawing-style/rule", data={
        "csrf_token": "tok", "op": "renumber:22001:0", "uid": "22001",
    })
    assert resp.status_code == 302
    assert any("Rule change failed: compact failed" in m for m in _messages(client))
    assert not any("renumbered" in m for m in _messages(client))


def test_drawing_style_rows_helpers_close_connection_on_exception(monkeypatch):
    from utils import drawing_styles
    from utils import db

    class Cursor:
        def execute(self, sql, params=()):
            raise RuntimeError("select failed")

    class Conn:
        closed = False

        def close(self):
            self.closed = True

    conn = Conn()
    monkeypatch.setattr(db, "connect", lambda database: (conn, Cursor()))
    with pytest.raises(RuntimeError, match="select failed"):
        drawing_styles._rows("Demo", "SELECT 1")
    assert conn.closed is True


def test_drawing_style_library_guard_blocks_save_and_rule(monkeypatch, tmp_path):
    import app as app_module
    meta_path = tmp_path / "catalog_metadata.json"
    meta_path.write_text(json.dumps({
        "AstorDetails": {"library": "astordetails", "catalog_type": "drawing style"},
    }), encoding="utf-8")
    monkeypatch.setattr(app_module.config, "METADATA_FILE", str(meta_path))
    called = []
    monkeypatch.setattr(app_module.drawing_styles, "apply_field_edits",
                        lambda *a, **k: called.append("save") or (0, []))
    monkeypatch.setattr(app_module.drawing_styles, "delete_repr_item",
                        lambda *a, **k: called.append("rule"))
    client = _client()
    for path, data in (
        ("/db/AstorDetails/drawing-style/save",
         {"csrf_token": "tok", "f::DetailStyle::t::RunName": "New"}),
        ("/db/AstorDetails/drawing-style/rule",
         {"csrf_token": "tok", "op": "delete:22001:0"}),
    ):
        resp = client.post(path, data=data)
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/db/AstorDetails")
    assert called == []


# ---------------------------------------------------------------------------
# detach failure and export replacement / copy failures
# ---------------------------------------------------------------------------

class DetachCursor:
    def __init__(self, log, fail_on=()):
        self.log = log
        self.fail_on = set(fail_on)

    def execute(self, sql, params=()):
        norm = " ".join(sql.split())
        self.log.append(norm)
        if any(token in norm for token in self.fail_on):
            raise RuntimeError(f"simulated failure: {norm}")


class DetachConnection:
    def __init__(self, fail_on=()):
        self.log = []
        self.fail_on = set(fail_on)
        self.closed = False

    def cursor(self, as_dict=True):
        return DetachCursor(self.log, self.fail_on)

    def close(self):
        self.closed = True


@pytest.mark.parametrize("fail_on", [("sp_detach_db",), ("sp_detach_db", "SET MULTI_USER")])
def test_detach_failure_restores_multi_user_and_closes(monkeypatch, fail_on):
    from utils import db
    conn = DetachConnection(fail_on=fail_on)
    monkeypatch.setattr(db, "connect", lambda database=None: (conn, conn.cursor()))
    with pytest.raises(RuntimeError, match="simulated failure"):
        db.detach_database("SomeDb")
    assert any("SET SINGLE_USER" in s for s in conn.log)
    assert any("sp_detach_db" in s for s in conn.log)
    assert any("SET MULTI_USER" in s for s in conn.log)
    assert conn.closed is True


def _patch_export_route(monkeypatch, tmp_path, copy_impl=None):
    import app as app_module
    from utils import db
    monkeypatch.setattr(app_module.config, "EXPORT_DIR", str(tmp_path))
    monkeypatch.setattr(db, "ensure_windows_file_paths", lambda database: [])
    monkeypatch.setattr(db, "get_physical_files", lambda database: {
        "mdf": f"/var/opt/mssql/attach/{database}.mdf",
        "ldf": f"/var/opt/mssql/attach/{database}_log.ldf",
    })

    @contextlib.contextmanager
    def fake_offline(database):
        yield

    monkeypatch.setattr(db, "offline_database", fake_offline)
    monkeypatch.setattr(db, "detach_database", lambda database: None)

    def default_copy(src, dest):
        pathlib.Path(dest).write_bytes(b"new-mdf" if src.endswith(".mdf") else b"new-ldf")

    monkeypatch.setattr(app_module.docker_ops, "copy_out_of_container",
                        copy_impl or default_copy)
    return app_module


def test_detach_route_failure_flashes_error_without_export(monkeypatch, tmp_path):
    import app as app_module
    from utils import db
    (tmp_path / "SomeDb.mdf").write_bytes(b"old-mdf")
    (tmp_path / "SomeDb_log.ldf").write_bytes(b"old-ldf")
    _patch_export_route(monkeypatch, tmp_path)
    monkeypatch.setattr(app_module.metadata, "get", lambda database: {})
    detached = []
    monkeypatch.setattr(db, "detach_database",
                        lambda database: detached.append(database) or (_ for _ in ()).throw(
                            RuntimeError("detach refused")))
    client = _client()
    resp = client.post("/db/SomeDb/detach", data={"csrf_token": "tok"})
    assert resp.status_code == 302
    assert detached == ["SomeDb"]
    assert (tmp_path / "SomeDb.mdf").read_bytes() == b"old-mdf"
    assert (tmp_path / "SomeDb_log.ldf").read_bytes() == b"old-ldf"
    messages = _messages(client)
    assert any("Detach/export failed: detach refused" in m for m in messages)
    assert not any("Detached and exported" in m for m in messages)


def test_export_copy_mdf_copy_failure_preserves_previous_pair(monkeypatch, tmp_path):
    (tmp_path / "SomeDb.mdf").write_bytes(b"old-mdf")
    (tmp_path / "SomeDb_log.ldf").write_bytes(b"old-ldf")

    def fail_mdf(src, dest):
        if src.endswith(".mdf"):
            raise RuntimeError("mdf copy failed")
        pathlib.Path(dest).write_bytes(b"new-ldf")

    _patch_export_route(monkeypatch, tmp_path, copy_impl=fail_mdf)
    client = _client()
    resp = client.post("/db/SomeDb/export-copy", data={"csrf_token": "tok"})
    assert resp.status_code == 302
    assert (tmp_path / "SomeDb.mdf").read_bytes() == b"old-mdf"
    assert (tmp_path / "SomeDb_log.ldf").read_bytes() == b"old-ldf"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["SomeDb.mdf", "SomeDb_log.ldf"]
    messages = _messages(client)
    assert any("Export failed: mdf copy failed" in m for m in messages)
    assert not any("success" in m.lower() for m in messages)


@pytest.mark.parametrize("fail_call", [1, 2])
def test_export_copy_replacement_failure_restores_previous_pair(monkeypatch, tmp_path, fail_call):
    import app as app_module
    (tmp_path / "SomeDb.mdf").write_bytes(b"old-mdf")
    (tmp_path / "SomeDb_log.ldf").write_bytes(b"old-ldf")
    _patch_export_route(monkeypatch, tmp_path)
    real_replace = os.replace
    calls = {"n": 0}

    def failing_replace(src, dst):
        calls["n"] += 1
        if calls["n"] == fail_call:
            raise OSError("simulated replace failure")
        return real_replace(src, dst)

    monkeypatch.setattr(app_module.os, "replace", failing_replace)
    client = _client()
    resp = client.post("/db/SomeDb/export-copy", data={"csrf_token": "tok"})
    assert resp.status_code == 302
    assert (tmp_path / "SomeDb.mdf").read_bytes() == b"old-mdf"
    assert (tmp_path / "SomeDb_log.ldf").read_bytes() == b"old-ldf"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["SomeDb.mdf", "SomeDb_log.ldf"]
    messages = _messages(client)
    assert any("Export failed: simulated replace failure" in m for m in messages)
    assert not any("success" in m.lower() for m in messages)


def test_export_copy_replacement_failure_without_previous_pair_leaves_no_partial_files(monkeypatch, tmp_path):
    import app as app_module
    _patch_export_route(monkeypatch, tmp_path)
    real_replace = os.replace
    calls = {"n": 0}

    def failing_replace(src, dst):
        calls["n"] += 1
        if calls["n"] == 2:
            raise OSError("second replace failed")
        return real_replace(src, dst)

    monkeypatch.setattr(app_module.os, "replace", failing_replace)
    client = _client()
    resp = client.post("/db/SomeDb/export-copy", data={"csrf_token": "tok"})
    assert resp.status_code == 302
    assert list(tmp_path.iterdir()) == []
    assert any("Export failed: second replace failed" in m for m in _messages(client))


def test_export_copy_success_replaces_existing_pair_and_cleans_temp_files(monkeypatch, tmp_path):
    (tmp_path / "SomeDb.mdf").write_bytes(b"old-mdf")
    (tmp_path / "SomeDb_log.ldf").write_bytes(b"old-ldf")
    _patch_export_route(monkeypatch, tmp_path)
    client = _client()
    resp = client.post("/db/SomeDb/export-copy", data={"csrf_token": "tok"})
    assert resp.status_code == 200
    assert resp.data == b"new-mdf"
    assert (tmp_path / "SomeDb.mdf").read_bytes() == b"new-mdf"
    assert (tmp_path / "SomeDb_log.ldf").read_bytes() == b"new-ldf"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["SomeDb.mdf", "SomeDb_log.ldf"]


def test_detach_export_copy_failure_after_detach_preserves_pair_and_reports_failure(monkeypatch, tmp_path):
    (tmp_path / "SomeDb.mdf").write_bytes(b"old-mdf")
    (tmp_path / "SomeDb_log.ldf").write_bytes(b"old-ldf")
    app_module = _patch_export_route(monkeypatch, tmp_path)
    detached = []
    monkeypatch.setattr(app_module.metadata, "get", lambda database: {})
    monkeypatch.setattr(app_module.db, "detach_database",
                        lambda database: detached.append(database))

    def fail_ldf(src, dest):
        if src.endswith(".mdf"):
            pathlib.Path(dest).write_bytes(b"new-mdf")
        else:
            raise RuntimeError("post-detach copy failed")

    monkeypatch.setattr(app_module.docker_ops, "copy_out_of_container", fail_ldf)
    client = _client()
    resp = client.post("/db/SomeDb/detach", data={"csrf_token": "tok"})
    assert resp.status_code == 302
    assert detached == ["SomeDb"]
    assert (tmp_path / "SomeDb.mdf").read_bytes() == b"old-mdf"
    assert (tmp_path / "SomeDb_log.ldf").read_bytes() == b"old-ldf"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["SomeDb.mdf", "SomeDb_log.ldf"]
    messages = _messages(client)
    assert any("Detach/export failed: post-detach copy failed" in m for m in messages)
    assert not any("Detached and exported" in m for m in messages)


# ---------------------------------------------------------------------------
# snapshot creation cleanup and route rollback
# ---------------------------------------------------------------------------

FIXED_NOW = __import__("datetime").datetime(
    2026, 11, 2, 12, 30, 45, tzinfo=__import__("datetime").timezone.utc)


def test_snapshot_manifest_failure_removes_partial_files_and_container_backup(monkeypatch, tmp_path):
    from utils import snapshots
    removed = []
    monkeypatch.setattr(snapshots.config, "SNAPSHOT_DIR", str(tmp_path))
    monkeypatch.setattr("utils.db.backup_database", lambda *a, **k: None)
    monkeypatch.setattr("utils.db.guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr("utils.docker_ops.remove_in_container",
                        lambda path: removed.append(path))

    def fake_copy(container_path, host_path):
        os.makedirs(os.path.dirname(host_path), exist_ok=True)
        pathlib.Path(host_path).write_bytes(b"B" * 32)

    monkeypatch.setattr("utils.docker_ops.copy_out_of_container", fake_copy)
    monkeypatch.setattr(
        snapshots.os, "replace",
        lambda src, dst: (_ for _ in ()).throw(OSError("manifest replace failed")),
    )
    with pytest.raises(OSError, match="manifest replace failed"):
        snapshots.create_snapshot("A325TC_mark", "add diameter 12 mm", FIXED_NOW)
    assert removed and removed[0].endswith(".bak")
    assert list(tmp_path.rglob("*")) == [] or not any(
        p.is_file() for p in tmp_path.rglob("*")
    )


def test_add_diameter_snapshot_failure_cleans_up_and_never_applies(monkeypatch, tmp_path):
    import app as app_module
    removed = []
    monkeypatch.setattr(app_module.config, "SNAPSHOT_DIR", str(tmp_path))
    monkeypatch.setattr(app_module.db, "guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr(app_module.db, "get_catalog_diameters", lambda database: [])
    monkeypatch.setattr(app_module.metadata, "get", lambda database: {})
    monkeypatch.setattr(app_module.metadata, "block_reason", lambda database: None)
    monkeypatch.setattr(app_module.snapshots, "db", app_module.db)
    monkeypatch.setattr(app_module.db, "backup_database", lambda *a, **k: None)
    monkeypatch.setattr(app_module.snapshots.docker_ops, "remove_in_container",
                        lambda path: removed.append(path))
    monkeypatch.setattr(
        app_module.snapshots.docker_ops, "copy_out_of_container",
        lambda src, dst: (_ for _ in ()).throw(RuntimeError("copy failed")),
    )
    applied = []
    monkeypatch.setattr(app_module.db, "apply_clone_diameter",
                        lambda **kwargs: applied.append(kwargs))
    client = _client()
    resp = client.post("/db/SomeBolt/add-diameter", data={
        "csrf_token": "tok", "action": "apply", "source_dia": "10",
        "target_dia": "12", "target_name": " 12.00 mm",
        "replace_from": "10.00", "replace_to": "12.00",
    })
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "Pre-change snapshot failed" in body
    assert "Successfully added diameter" not in body
    assert applied == []
    assert removed and removed[0].endswith(".bak")
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


# ---------------------------------------------------------------------------
# staging-purge confirmation, CSRF and failure reporting
# ---------------------------------------------------------------------------

def _seed_upload(client, uploads):
    (uploads / "Alpha.mdf").write_bytes(b"mdf")
    (uploads / "Alpha_log.ldf").write_bytes(b"ldf")


def test_purge_requires_csrf_and_keeps_trash(monkeypatch, tmp_path):
    import config
    from app import app
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    client = app.test_client()
    client.get("/")
    _seed_upload(client, uploads)
    with client.session_transaction() as sess:
        csrf = sess["_csrf"]
    assert client.post("/uploads/flush", data={"csrf_token": csrf}).status_code == 302
    before = client.get("/uploads/status").get_json()["trash"]["count"]
    assert before == 2
    assert client.post("/uploads/purge").status_code == 400
    assert client.get("/uploads/status").get_json()["trash"]["count"] == before


def test_flush_requires_csrf_and_keeps_staged_files(monkeypatch, tmp_path):
    import config
    from app import app
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    _seed_upload(None, uploads)
    client = app.test_client()
    client.get("/")
    assert client.post("/uploads/flush").status_code == 400
    assert sorted(p.name for p in uploads.iterdir() if p.name != ".trash") == [
        "Alpha.mdf", "Alpha_log.ldf"
    ]


def test_purge_modal_describes_permanent_deletion_and_carries_csrf(monkeypatch, tmp_path):
    import config
    from app import app
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    _seed_upload(None, uploads)
    client = app.test_client()
    client.get("/")
    with client.session_transaction() as sess:
        token = sess["_csrf"]
    html = client.get("/").get_data(as_text=True)
    start = html.index('id="purgeModal"')
    modal = html[start:html.index("</form>", start)]
    assert "Permanently purge staging trash?" in modal
    assert "permanently deletes" in modal and "cannot be undone" in modal
    assert 'action="/uploads/purge"' in modal
    assert f'name="csrf_token" value="{token}"' in modal
    assert "Attached databases and exports are unaffected" in modal


def test_purge_failure_is_reported_without_success(monkeypatch, tmp_path):
    import config
    from app import app
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    _seed_upload(None, uploads)
    client = app.test_client()
    client.get("/")
    with client.session_transaction() as sess:
        csrf = sess["_csrf"]
    client.post("/uploads/flush", data={"csrf_token": csrf})
    monkeypatch.setattr(
        "utils.staging_cleanup.purge_trash",
        lambda directory: {"purged": 0, "bytes": 0,
                           "failed": [{"name": "Alpha.mdf", "error": "denied"}]},
    )
    resp = client.post("/uploads/purge", data={"csrf_token": csrf})
    assert resp.status_code == 302
    messages = _messages(client)
    assert any("Could not purge 1 item" in m for m in messages)
    assert not any(m.startswith("Purged") for m in messages)


def test_purge_trash_keeps_failed_entries_and_reports_them(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    trash = uploads / ".trash"
    trash.mkdir(parents=True)
    (trash / "Alpha.mdf").write_bytes(b"mdf")
    (trash / "Alpha_log.ldf").write_bytes(b"ldf")
    from utils import staging_cleanup as sc
    real_remove = os.remove

    def fail_remove(path):
        if str(path).endswith("Alpha.mdf"):
            raise PermissionError("locked")
        return real_remove(path)

    monkeypatch.setattr(sc.os, "remove", fail_remove)
    result = sc.purge_trash(str(uploads))
    assert result["purged"] == 1
    assert len(result["failed"]) == 1
    assert result["failed"][0]["name"] == "Alpha.mdf"
    assert (trash / "Alpha.mdf").exists()
    assert not (trash / "Alpha_log.ldf").exists()
