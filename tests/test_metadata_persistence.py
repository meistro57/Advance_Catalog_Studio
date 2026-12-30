"""Runtime metadata sidecar persistence and fail-closed guard tests (issue #27)."""

import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from utils import metadata

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def store(monkeypatch, tmp_path):
    path = tmp_path / "catalog_metadata.json"
    monkeypatch.setattr("config.METADATA_FILE", str(path))
    return path


# --- git hygiene / fresh clone ---------------------------------------------

def test_metadata_sidecar_is_gitignored_and_untracked():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "catalog_studio/catalog_metadata.json" in ignore.splitlines()
    if shutil.which("git"):
        result = subprocess.run(
            ["git", "ls-files", "--", "catalog_studio/catalog_metadata.json"],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert result.stdout.strip() == ""


def test_fresh_clone_without_metadata_starts_empty_and_fails_closed(store):
    assert not store.exists()
    assert metadata.all_meta() == {}
    assert metadata.get("Anything") == {}
    reason = metadata.block_reason("Anything")
    assert reason and "missing" in reason.lower()

    metadata.set_meta("Fresh", catalog_type="bolt", as_version=2026)
    assert store.is_file()
    assert "library" not in metadata.get("Fresh")
    assert metadata.block_reason("Fresh") is None


# --- existing runtime metadata migration -----------------------------------

def test_existing_metadata_loads_and_migrates_empty_library_flags(store):
    store.write_text(json.dumps({
        "OldOrdinary": {
            "catalog_type": "bolt", "as_version": 2026, "library": "",
        },
        "Library": {
            "catalog_type": "drawing style", "as_version": 2026,
            "library": "AstorDetails",
        },
    }), encoding="utf-8")

    assert metadata.get("OldOrdinary") == {"catalog_type": "bolt", "as_version": 2026}
    assert metadata.block_reason("OldOrdinary") is None
    assert metadata.get("Library")["library"] == "astordetails"
    assert "delivered" in metadata.block_reason("Library")

    metadata.set_meta("NewOrdinary", catalog_type="anchor", as_version=2026)
    saved = json.loads(store.read_text(encoding="utf-8"))
    assert "library" not in saved["OldOrdinary"]
    assert saved["Library"]["library"] == "astordetails"
    assert saved["NewOrdinary"] == {"catalog_type": "anchor", "as_version": 2026}


def test_ordinary_catalog_never_stores_an_empty_library_flag(store):
    metadata.set_meta("Ordinary", catalog_type="bolt", as_version=2026, library="")
    metadata.set_meta("Ordinary2", catalog_type="bolt", as_version=2026, library=None)
    saved = json.loads(store.read_text(encoding="utf-8"))
    assert "library" not in saved["Ordinary"]
    assert "library" not in saved["Ordinary2"]


def test_reused_name_clears_stale_library_flag(store):
    metadata.set_meta("Reuse", catalog_type="drawing style", as_version=2026,
                      library="astordetails")
    assert metadata.block_reason("Reuse")

    metadata.set_meta("Reuse", catalog_type="bolt", as_version=2026, library="")
    assert "library" not in metadata.get("Reuse")
    assert metadata.block_reason("Reuse") is None


def test_prepare_database_removes_stale_entry_before_reuse(store):
    metadata.set_meta("Reuse", catalog_type="drawing style", as_version=2026,
                      library="astordetails")
    metadata.prepare_database("Reuse")
    assert metadata.get("Reuse") == {}
    reason = metadata.block_reason("Reuse")
    assert reason and "No catalog metadata" in reason


# --- atomic writes / interrupted saves -------------------------------------

def test_interrupted_replace_preserves_original_and_cleans_temp(store, monkeypatch):
    metadata.set_meta("Alpha", catalog_type="bolt", as_version=2026)
    original = store.read_text(encoding="utf-8")

    with monkeypatch.context() as patch:
        patch.setattr(metadata.os, "replace",
                      lambda src, dst: (_ for _ in ()).throw(OSError("disk full")))
        with pytest.raises(OSError):
            metadata.set_meta("Beta", catalog_type="anchor", as_version=2026)

    assert store.read_text(encoding="utf-8") == original
    assert sorted(p.name for p in store.parent.iterdir()) == [store.name]

    # The lock was released and a later save still works.
    metadata.set_meta("Beta", catalog_type="anchor", as_version=2026)
    assert metadata.get("Beta") == {"catalog_type": "anchor", "as_version": 2026}
    assert sorted(p.name for p in store.parent.iterdir()) == [store.name]


def test_failed_flush_removes_temp_and_keeps_state_trusted(store, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(metadata.os, "fsync",
                      lambda fd: (_ for _ in ()).throw(OSError("io error")))
        with pytest.raises(OSError):
            metadata.set_meta("Broken", catalog_type="bolt", as_version=2026)

    assert not store.exists()
    assert list(store.parent.iterdir()) == []

    metadata.set_meta("Broken", catalog_type="bolt", as_version=2026)
    assert store.is_file()


def test_concurrent_metadata_writes_keep_every_entry(store):
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(
            lambda i: metadata.set_meta(f"Db{i}", catalog_type="bolt", as_version=2026),
            range(25),
        ))
    saved = json.loads(store.read_text(encoding="utf-8"))
    assert set(saved) == {f"Db{i}" for i in range(25)}
    assert sorted(p.name for p in store.parent.iterdir()) == [store.name]


# --- malformed / missing metadata must fail closed --------------------------

@pytest.mark.parametrize("content", [
    "{not json",
    "[]",
    '{"Db": []}',
    '{"Db": {"library": 123}}',
    '{"Db": {"library": "   "}}',
])
def test_malformed_metadata_fails_closed(store, content):
    store.write_text(content, encoding="utf-8")
    assert metadata.all_meta() == {}
    assert metadata.get("Db") == {}
    reason = metadata.block_reason("Db")
    assert reason and "unavailable" in reason.lower()
    assert metadata.state_problem()


def test_missing_entry_in_valid_metadata_is_blocked(store):
    metadata.set_meta("Known", catalog_type="bolt", as_version=2026)
    reason = metadata.block_reason("Unknown")
    assert reason and "No catalog metadata" in reason
    assert metadata.block_reason("Known") is None


def test_corrupt_metadata_refuses_to_overwrite(store):
    store.write_text("{broken", encoding="utf-8")
    with pytest.raises(metadata.MetadataError):
        metadata.set_meta("New", catalog_type="bolt", as_version=2026)
    assert store.read_text(encoding="utf-8") == "{broken"
    assert list(store.parent.iterdir()) == [store]


# --- route flows: attach/create reuse, failures after SQL attach ------------

def _csrf_client():
    from app import app
    client = app.test_client()
    client.get("/")
    with client.session_transaction() as sess:
        token = sess["_csrf"]
    return client, token


def _stage(upload_dir, base):
    (upload_dir / f"{base}.mdf").write_bytes(b"mdf")
    (upload_dir / f"{base}_log.ldf").write_bytes(b"ldf")


def _stub_attach(monkeypatch, tmp_path, meta_path):
    import config
    from app import app

    uploads = tmp_path / "uploads"
    uploads.mkdir(exist_ok=True)
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    monkeypatch.setattr(config, "METADATA_FILE", str(meta_path))
    calls = {"copies": [], "attached": [], "detached": [], "applied": []}

    import app as app_module
    monkeypatch.setattr(
        app_module.docker_ops, "copy_into_container",
        lambda src, name: calls["copies"].append((src, name)),
    )
    monkeypatch.setattr(
        app_module.db, "attach_database",
        lambda name, mdf, ldf: calls["attached"].append((name, mdf, ldf)),
    )
    monkeypatch.setattr(
        app_module.db, "detach_database",
        lambda name: calls["detached"].append(name),
    )
    monkeypatch.setattr(app_module.db, "guess_catalog_type", lambda name: "bolt")
    monkeypatch.setattr(app_module.db, "list_databases", lambda: [])
    app.config["TESTING"] = True
    client, token = _csrf_client()
    return client, token, uploads, calls


def test_attach_reused_name_clears_stale_library_and_omits_empty_flag(monkeypatch, tmp_path):
    meta_path = tmp_path / "catalog_metadata.json"
    meta_path.write_text(json.dumps({
        "Reuse": {"catalog_type": "drawing style", "as_version": 2026,
                  "library": "astordetails"},
    }), encoding="utf-8")
    client, token, uploads, calls = _stub_attach(monkeypatch, tmp_path, meta_path)
    _stage(uploads, "Ordinary")

    resp = client.post("/attach", data={
        "csrf_token": token, "base": "Ordinary", "mdf": "Ordinary.mdf",
        "ldf": "Ordinary_log.ldf", "db_name": "Reuse", "as_version": "2026",
    })

    assert resp.status_code == 302
    assert calls["attached"] == [("Reuse", "Reuse.mdf", "Reuse_log.ldf")]
    saved = json.loads(meta_path.read_text(encoding="utf-8"))
    assert "library" not in saved["Reuse"]
    assert saved["Reuse"]["catalog_type"] == "bolt"
    assert metadata.block_reason("Reuse") is None


def test_attach_fresh_clone_creates_metadata_and_delivered_library_blocks(monkeypatch, tmp_path):
    meta_path = tmp_path / "catalog_metadata.json"
    client, token, uploads, calls = _stub_attach(monkeypatch, tmp_path, meta_path)
    _stage(uploads, "AstorDetails")

    resp = client.post("/attach", data={
        "csrf_token": token, "base": "AstorDetails", "mdf": "AstorDetails.mdf",
        "ldf": "AstorDetails_log.ldf", "db_name": "LibCopy", "as_version": "2026",
    })

    assert resp.status_code == 302
    assert meta_path.is_file()
    saved = json.loads(meta_path.read_text(encoding="utf-8"))
    assert saved["LibCopy"]["library"] == "astordetails"
    assert "delivered" in metadata.block_reason("LibCopy")


def test_corrupt_metadata_blocks_attach_before_copy_or_sql(monkeypatch, tmp_path):
    meta_path = tmp_path / "catalog_metadata.json"
    meta_path.write_text("{broken", encoding="utf-8")
    client, token, uploads, calls = _stub_attach(monkeypatch, tmp_path, meta_path)
    _stage(uploads, "Ordinary")

    resp = client.post("/attach", data={
        "csrf_token": token, "base": "Ordinary", "mdf": "Ordinary.mdf",
        "ldf": "Ordinary_log.ldf", "db_name": "OrdinaryDb", "as_version": "2026",
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert b"Attach failed" in resp.data
    assert calls["copies"] == []
    assert calls["attached"] == []
    assert meta_path.read_text(encoding="utf-8") == "{broken"


def test_attach_rolls_back_when_metadata_save_fails_after_sql_attach(monkeypatch, tmp_path):
    import app as app_module
    meta_path = tmp_path / "catalog_metadata.json"
    client, token, uploads, calls = _stub_attach(monkeypatch, tmp_path, meta_path)
    _stage(uploads, "Ordinary")
    monkeypatch.setattr(
        app_module.metadata, "set_meta",
        lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")),
    )

    resp = client.post("/attach", data={
        "csrf_token": token, "base": "Ordinary", "mdf": "Ordinary.mdf",
        "ldf": "Ordinary_log.ldf", "db_name": "RollbackDb", "as_version": "2026",
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert b"rolled back (detached)" in resp.data
    assert calls["attached"] == [("RollbackDb", "RollbackDb.mdf", "RollbackDb_log.ldf")]
    assert calls["detached"] == ["RollbackDb"]
    assert metadata.get("RollbackDb") == {}
    assert metadata.block_reason("RollbackDb")


def test_attach_rollback_failure_blocks_writes_explicitly(monkeypatch, tmp_path):
    import app as app_module
    meta_path = tmp_path / "catalog_metadata.json"
    client, token, uploads, calls = _stub_attach(monkeypatch, tmp_path, meta_path)
    _stage(uploads, "Ordinary")
    monkeypatch.setattr(
        app_module.metadata, "set_meta",
        lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")),
    )
    monkeypatch.setattr(
        app_module.db, "detach_database",
        lambda name: (_ for _ in ()).throw(RuntimeError("detach refused")),
    )

    resp = client.post("/attach", data={
        "csrf_token": token, "base": "Ordinary", "mdf": "Ordinary.mdf",
        "ldf": "Ordinary_log.ldf", "db_name": "UnsafeRollbackDb", "as_version": "2026",
    }, follow_redirects=True)

    assert resp.status_code == 200
    assert b"automatic detach also failed" in resp.data
    assert "automatic detach also failed" in app_module._library_block("UnsafeRollbackDb")
    app_module._clear_database_unsafe("UnsafeRollbackDb")


def test_create_reused_name_clears_stale_library(monkeypatch, tmp_path):
    import config
    meta_path = tmp_path / "catalog_metadata.json"
    meta_path.write_text(json.dumps({
        "Reuse": {"catalog_type": "drawing style", "as_version": 2026,
                  "library": "astordetails"},
    }), encoding="utf-8")
    monkeypatch.setattr(config, "METADATA_FILE", str(meta_path))
    import app as app_module
    monkeypatch.setattr(app_module.db, "create_empty_database", lambda name: None)
    monkeypatch.setattr(app_module.db, "run_script", lambda name, script: None)
    monkeypatch.setattr(app_module.db, "list_databases", lambda: [])
    client, token = _csrf_client()
    resp = client.post("/create", data={
        "csrf_token": token, "db_name": "Reuse", "catalog_type": "bolt",
        "as_version": "2026",
    })
    assert resp.status_code == 302
    saved = json.loads(meta_path.read_text(encoding="utf-8"))
    assert "library" not in saved["Reuse"]
    assert metadata.block_reason("Reuse") is None


# --- write-route enforcement under missing/corrupt metadata -----------------

def test_missing_or_corrupt_metadata_blocks_writes_but_allows_reads(monkeypatch, tmp_path):
    import config
    applied = []
    monkeypatch.setattr("utils.db.apply_find_replace",
                        lambda *a, **k: applied.append(True) or {})
    monkeypatch.setattr("utils.db.guess_catalog_type", lambda database: "bolt")
    monkeypatch.setattr("utils.db.get_catalog_diameters", lambda database: [])
    monkeypatch.setattr("utils.db.list_tables", lambda database: ["SetBolts"])
    monkeypatch.setattr("utils.db.get_row_count", lambda database, table: 0)
    monkeypatch.setattr("utils.db.get_columns",
                        lambda database, table: [{"COLUMN_NAME": "Name"}])

    for content in (None, "{broken"):
        meta_path = tmp_path / ("missing.json" if content is None else "corrupt.json")
        if content is not None:
            meta_path.write_text(content, encoding="utf-8")
        monkeypatch.setattr(config, "METADATA_FILE", str(meta_path))

        client, token = _csrf_client()
        resp = client.post("/db/AstorDetails/find-replace", data={
            "csrf_token": token, "action": "apply", "find": "x", "replace": "y",
        })
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/db/AstorDetails")
        assert applied == []

        read = client.get("/db/AstorDetails")
        assert read.status_code == 200
