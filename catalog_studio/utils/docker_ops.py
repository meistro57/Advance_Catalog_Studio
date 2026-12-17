# utils/docker_ops.py
"""Move mdf/ldf files in and out of the scratch SQL Server.

Two backends:

- default ("docker"): wraps `docker cp` / `docker exec` / `docker inspect`
  against a separate scratch container named in config.CONTAINER_NAME.
- local (config.LOCAL_SQL, set by the self-contained compose stack): operates
  directly on the shared attach directory (`config.CONTAINER_ATTACH_PATH`) and
  checks SQL Server with a TCP connect. No Docker CLI or socket is used, so the
  app cannot reach any external SQL Server or manage unrelated containers.
"""

import os
import shutil
import socket
import subprocess

import config


def local_mode() -> bool:
    return bool(config.LOCAL_SQL)


def _run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{result.stderr}")
    return result.stdout


def _chown_for_sql_server(path: str):
    try:
        os.chown(path, config.MSSQL_UID, config.MSSQL_GID)
    except PermissionError:
        # Not running as root (e.g. manual local run); the compose app
        # container runs as root so this only affects host-side runs where
        # the developer controls ownership themselves.
        pass


def ensure_attach_dir():
    if local_mode():
        os.makedirs(config.CONTAINER_ATTACH_PATH, exist_ok=True)
        _chown_for_sql_server(config.CONTAINER_ATTACH_PATH)
        return
    _run(["docker", "exec", config.CONTAINER_NAME, "mkdir", "-p", config.CONTAINER_ATTACH_PATH])
    # Owner only, never `mssql:mssql`: the SQL Server 2019 image runs the mssql
    # user with gid 0 and has no mssql group, so a group name fails there.
    _run([
        "docker", "exec", "-u", "root", config.CONTAINER_NAME,
        "chown", "mssql", config.CONTAINER_ATTACH_PATH,
    ])


def copy_into_container(host_path: str, container_filename: str):
    """Copy a file from the WSL host into the container's attach folder
    and fix ownership so the mssql service account can read/write it."""
    if local_mode():
        ensure_attach_dir()
        dest = os.path.join(config.CONTAINER_ATTACH_PATH,
                            os.path.basename(container_filename))
        shutil.copyfile(host_path, dest)
        _chown_for_sql_server(dest)
        return
    ensure_attach_dir()
    dest = f"{config.CONTAINER_NAME}:{config.CONTAINER_ATTACH_PATH}/{container_filename}"
    _run(["docker", "cp", host_path, dest])
    _run([
        "docker", "exec", "-u", "root", config.CONTAINER_NAME,
        "chown", "mssql", f"{config.CONTAINER_ATTACH_PATH}/{container_filename}",
    ])


def copy_out_of_container(container_path: str, host_path: str):
    """Copy a file from an ABSOLUTE path inside the container back to the WSL
    host. Callers should get the real path from db.get_physical_files() rather
    than guessing a filename from the database name -- they don't always match."""
    if local_mode():
        if not os.path.isabs(container_path):
            raise ValueError(f"Expected an absolute server path, got {container_path!r}.")
        parent = os.path.dirname(os.path.abspath(host_path))
        os.makedirs(parent, exist_ok=True)
        shutil.copyfile(container_path, host_path)
        return
    src = f"{config.CONTAINER_NAME}:{container_path}"
    _run(["docker", "cp", src, host_path])


def remove_in_container(container_path: str):
    """Delete a server-side file (e.g. a .bak already copied to the host)."""
    if local_mode():
        try:
            os.remove(container_path)
        except FileNotFoundError:
            pass
        return
    _run(["docker", "exec", config.CONTAINER_NAME, "rm", "-f", container_path])


def container_is_running() -> bool:
    if local_mode():
        try:
            with socket.create_connection(
                (config.DB_CONFIG["server"], config.DB_CONFIG["port"]),
                timeout=min(config.DB_LOGIN_TIMEOUT, 3),
            ):
                return True
        except OSError:
            return False
    try:
        out = _run(["docker", "inspect", "-f", "{{.State.Running}}", config.CONTAINER_NAME])
        return out.strip() == "true"
    except RuntimeError:
        return False
