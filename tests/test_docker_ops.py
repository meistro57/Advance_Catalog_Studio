"""The docker commands that move catalog files in and out of the scratch
container. No Docker daemon needed: `_run` is stubbed."""

from config import CONTAINER_ATTACH_PATH, CONTAINER_NAME
from utils import docker_ops


def _record(monkeypatch):
    calls = []
    monkeypatch.setattr(docker_ops, "_run", lambda cmd: calls.append(cmd) or "")
    return calls


def test_ensure_attach_dir_sets_the_owner_without_a_group(monkeypatch):
    """The SQL Server 2019 image has no `mssql` group, so `chown mssql:mssql`
    fails there with "invalid group". Set the owner only."""
    calls = _record(monkeypatch)
    docker_ops.ensure_attach_dir()

    assert calls[0] == ["docker", "exec", CONTAINER_NAME, "mkdir", "-p", CONTAINER_ATTACH_PATH]
    chown = [c for c in calls if "chown" in c]
    assert chown, calls
    assert chown[0][-1] == CONTAINER_ATTACH_PATH
    assert chown[0][-2] == "mssql"
    assert not any("mssql:mssql" in " ".join(c) for c in calls)


def test_copy_into_container_lands_in_the_attach_dir(monkeypatch):
    calls = _record(monkeypatch)
    docker_ops.copy_into_container("/host/A325.mdf", "A325.mdf")

    cp = [c for c in calls if c[1] == "cp"]
    assert cp == [["docker", "cp", "/host/A325.mdf",
                   f"{CONTAINER_NAME}:{CONTAINER_ATTACH_PATH}/A325.mdf"]]
    chown = [c for c in calls if "chown" in c]
    assert chown[-1][-1] == f"{CONTAINER_ATTACH_PATH}/A325.mdf"
    assert chown[-1][-2] == "mssql"


def test_local_mode_moves_files_without_calling_docker(monkeypatch, tmp_path):
    import config

    attach = tmp_path / "attach"
    monkeypatch.setattr(config, "LOCAL_SQL", True)
    monkeypatch.setattr(config, "CONTAINER_ATTACH_PATH", str(attach))
    monkeypatch.setattr(config, "MSSQL_UID", __import__("os").getuid())
    monkeypatch.setattr(config, "MSSQL_GID", __import__("os").getgid())
    monkeypatch.setattr(docker_ops, "_run", lambda cmd: (_ for _ in ()).throw(
        AssertionError(f"docker must not be called in local mode: {cmd}")))

    source = tmp_path / "source.mdf"
    source.write_bytes(b"MDFDATA")

    docker_ops.copy_into_container(str(source), "Catalog.mdf")
    copied = attach / "Catalog.mdf"
    assert copied.read_bytes() == b"MDFDATA"

    exported = tmp_path / "exports" / "Catalog.mdf"
    docker_ops.copy_out_of_container(str(copied), str(exported))
    assert exported.read_bytes() == b"MDFDATA"

    docker_ops.remove_in_container(str(copied))
    assert not copied.exists()
    docker_ops.remove_in_container(str(copied))  # missing file is harmless


def test_local_mode_checks_sql_server_with_tcp(monkeypatch):
    import config

    monkeypatch.setattr(config, "LOCAL_SQL", True)
    seen = {}

    class _Conn:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_connect(address, timeout):
        seen["address"] = address
        seen["timeout"] = timeout
        return _Conn()

    monkeypatch.setattr(docker_ops.socket, "create_connection", fake_connect)
    assert docker_ops.container_is_running() is True
    assert seen["address"] == (config.DB_CONFIG["server"], config.DB_CONFIG["port"])
    assert seen["timeout"] <= 3

    def refuse(address, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr(docker_ops.socket, "create_connection", refuse)
    assert docker_ops.container_is_running() is False
