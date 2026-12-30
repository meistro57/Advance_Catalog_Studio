"""Trusted staged-pair validation on /attach (issue #26).

Every rejected request must fail before any file copy or SQL Server attach.
The copy, attach and metadata calls are stubbed, so no Docker or database is
needed.
"""

import os

import pytest


@pytest.fixture()
def client(monkeypatch, tmp_path):
    import config
    from app import app

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(config, "UPLOAD_DIR", str(uploads))
    monkeypatch.setattr(config, "METADATA_FILE", str(tmp_path / "catalog_metadata.json"))
    calls = {"copies": [], "attached": [], "meta": [], "library": []}

    import app as app_module
    monkeypatch.setattr(
        app_module.docker_ops, "copy_into_container",
        lambda src, name: calls["copies"].append((src, name)),
    )
    monkeypatch.setattr(
        app_module.db, "attach_database",
        lambda name, mdf, ldf: calls["attached"].append((name, mdf, ldf)),
    )
    monkeypatch.setattr(app_module.db, "guess_catalog_type", lambda name: "bolt")
    monkeypatch.setattr(app_module.db, "list_databases", lambda: [])
    monkeypatch.setattr(
        app_module.metadata, "library_kind",
        lambda name: calls["library"].append(name) or "",
    )
    monkeypatch.setattr(
        app_module.metadata, "set_meta",
        lambda *a, **k: calls["meta"].append((a, k)),
    )
    app.config["TESTING"] = True
    test_client = app.test_client()
    test_client.get("/")
    with test_client.session_transaction() as sess:
        csrf = sess["_csrf"]
    calls["csrf"] = csrf
    calls["app"] = test_client
    return calls


def stage(uploads, base, ldf_suffix="_log.ldf"):
    mdf = uploads / f"{base}.mdf"
    ldf = uploads / f"{base}{ldf_suffix}"
    mdf.write_bytes(b"mdf")
    ldf.write_bytes(b"ldf")
    return mdf, ldf


def post_attach(calls, base, mdf, ldf, db_name="Catalog"):
    return calls["app"].post("/attach", data={
        "csrf_token": calls["csrf"],
        "base": base,
        "mdf": mdf,
        "ldf": ldf,
        "db_name": db_name,
        "as_version": "2026",
    })


def assert_no_side_effects(calls):
    assert calls["copies"] == []
    assert calls["attached"] == []
    assert calls["meta"] == []


def test_valid_pair_copies_resolved_paths_and_attaches(client, tmp_path):
    uploads = tmp_path / "uploads"
    mdf, ldf = stage(uploads, "Alpha")

    resp = post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf", "AlphaDb")

    assert resp.status_code == 302
    assert client["copies"] == [
        (str(mdf.resolve()), "AlphaDb.mdf"),
        (str(ldf.resolve()), "AlphaDb_log.ldf"),
    ]
    assert client["attached"] == [("AlphaDb", "AlphaDb.mdf", "AlphaDb_log.ldf")]
    assert len(client["meta"]) == 1


def test_standard_basename_ldf_pair_is_accepted(client, tmp_path):
    uploads = tmp_path / "uploads"
    stage(uploads, "Beta", ldf_suffix=".ldf")

    resp = post_attach(client, "Beta", "Beta.mdf", "Beta.ldf", "BetaDb")

    assert resp.status_code == 302
    assert client["attached"] == [("BetaDb", "BetaDb.mdf", "BetaDb_log.ldf")]


def test_duplicate_attachment_under_two_names_still_works(client, tmp_path):
    uploads = tmp_path / "uploads"
    mdf, ldf = stage(uploads, "Alpha")

    post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf", "FirstCopy")
    post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf", "SecondCopy")

    assert [name for name, _m, _l in client["attached"]] == ["FirstCopy", "SecondCopy"]
    assert client["copies"] == [
        (str(mdf.resolve()), "FirstCopy.mdf"),
        (str(ldf.resolve()), "FirstCopy_log.ldf"),
        (str(mdf.resolve()), "SecondCopy.mdf"),
        (str(ldf.resolve()), "SecondCopy_log.ldf"),
    ]


def test_missing_staged_files_never_copy_or_attach(client):
    resp = post_attach(client, "Ghost", "Ghost.mdf", "Ghost_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_stale_selection_after_ldf_removed_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    _mdf, ldf = stage(uploads, "Alpha")
    ldf.unlink()

    resp = post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_orphan_mdf_without_ldf_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    (uploads / "Alpha.mdf").write_bytes(b"mdf")

    resp = post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_mismatched_pair_from_two_staged_files_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    stage(uploads, "Alpha")
    stage(uploads, "Beta")

    resp = post_attach(client, "Alpha", "Alpha.mdf", "Beta_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_mismatched_base_identity_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    stage(uploads, "Alpha")

    resp = post_attach(client, "Other", "Alpha.mdf", "Alpha_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_missing_form_fields_are_rejected_without_crashing(client):
    resp = client["app"].post("/attach", data={"csrf_token": client["csrf"]})

    assert resp.status_code == 302
    assert_no_side_effects(client)


@pytest.mark.parametrize("mdf,ldf", [
    ("../outside.mdf", "../outside_log.ldf"),
    ("/etc/passwd.mdf", "/etc/passwd_log.ldf"),
    ("dir/Alpha.mdf", "dir/Alpha_log.ldf"),
    ("Alpha.mdf.exe", "Alpha_log.ldf"),
    ("Alpha.txt", "Alpha_log.ldf"),
    ("Alpha.mdf", "Alpha_log.txt"),
    (".hidden.mdf", ".hidden_log.ldf"),
])
def test_traversal_and_bad_extensions_are_rejected(client, tmp_path, mdf, ldf):
    uploads = tmp_path / "uploads"
    stage(uploads, "Alpha")
    outside = tmp_path / "outside.mdf"
    outside.write_bytes(b"secret")

    resp = post_attach(client, "Alpha", mdf, ldf)

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_symlinked_mdf_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    outside = tmp_path / "outside.mdf"
    outside.write_bytes(b"secret")
    os.symlink(outside, uploads / "Alpha.mdf")
    (uploads / "Alpha_log.ldf").write_bytes(b"ldf")

    resp = post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_symlinked_ldf_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    outside = tmp_path / "outside_log.ldf"
    outside.write_bytes(b"secret")
    (uploads / "Alpha.mdf").write_bytes(b"mdf")
    os.symlink(outside, uploads / "Alpha_log.ldf")

    resp = post_attach(client, "Alpha", "Alpha.mdf", "Alpha_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_non_regular_staged_file_is_rejected(client, tmp_path):
    uploads = tmp_path / "uploads"
    (uploads / "Folder.mdf").mkdir()
    (uploads / "Folder_log.ldf").write_bytes(b"ldf")

    resp = post_attach(client, "Folder", "Folder.mdf", "Folder_log.ldf")

    assert resp.status_code == 302
    assert_no_side_effects(client)


def test_attach_route_still_requires_csrf(client):
    from app import app
    resp = app.test_client().post("/attach", data={
        "base": "Alpha", "mdf": "Alpha.mdf", "ldf": "Alpha_log.ldf",
        "db_name": "AlphaDb",
    })
    assert resp.status_code == 400
