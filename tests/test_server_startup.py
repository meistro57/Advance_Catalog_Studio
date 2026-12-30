"""Regression tests for safe-by-default server startup (issue #25)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_manual_defaults_bind_loopback_without_debug():
    import config
    settings = config.server_settings({})
    assert settings == {
        "host": "127.0.0.1",
        "port": 5050,
        "debug": False,
        "debug_suppressed": False,
    }


def test_manual_explicit_overrides():
    import config

    lan = config.server_settings({"CATALOG_STUDIO_HOST": "0.0.0.0", "PORT": "6060"})
    assert lan["host"] == "0.0.0.0"
    assert lan["port"] == 6060
    assert lan["debug"] is False

    local_debug = config.server_settings({"CATALOG_STUDIO_DEBUG": "1"})
    assert local_debug["host"] == "127.0.0.1"
    assert local_debug["debug"] is True
    assert local_debug["debug_suppressed"] is False

    bad_port = config.server_settings({"PORT": "not-a-number"})
    assert bad_port["port"] == 5050


def test_debugger_refused_on_non_loopback_bind():
    import config

    settings = config.server_settings({
        "CATALOG_STUDIO_HOST": "0.0.0.0",
        "CATALOG_STUDIO_DEBUG": "1",
    })
    assert settings["host"] == "0.0.0.0"
    assert settings["debug"] is False
    assert settings["debug_suppressed"] is True


def test_loopback_host_detection():
    import config

    for host in ("127.0.0.1", "127.0.0.2", "localhost", "::1", "[::1]", " LOCALHOST "):
        assert config.is_loopback_host(host), host
    for host in ("0.0.0.0", "::", "10.0.0.5", "", "example.com"):
        assert not config.is_loopback_host(host), host


def test_run_server_uses_resolved_settings(monkeypatch, capsys):
    import app as app_module

    calls = {}
    monkeypatch.setattr(app_module.app, "run", lambda **kw: calls.update(kw))

    app_module.run_server({})
    assert calls == {"debug": False, "host": "127.0.0.1", "port": 5050}

    calls.clear()
    app_module.run_server({"CATALOG_STUDIO_HOST": "0.0.0.0", "CATALOG_STUDIO_DEBUG": "1"})
    assert calls == {"debug": False, "host": "0.0.0.0", "port": 5050}
    assert "ignored" in capsys.readouterr().out

    calls.clear()
    app_module.run_server({"CATALOG_STUDIO_DEBUG": "1", "PORT": "6060"})
    assert calls == {"debug": True, "host": "127.0.0.1", "port": 6060}


def test_compose_and_image_configure_explicit_bind_and_loopback_port():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert 'CATALOG_STUDIO_HOST: "0.0.0.0"' in compose
    assert 'CATALOG_STUDIO_DEBUG: "0"' in compose
    assert (
        '"${CATALOG_STUDIO_BIND_ADDRESS:-127.0.0.1}:'
        '${CATALOG_STUDIO_HOST_PORT:-5050}:5050"'
    ) in compose
    assert '"5050:5050"' not in compose

    assert "CATALOG_STUDIO_HOST=0.0.0.0" in dockerfile
    assert "CATALOG_STUDIO_DEBUG=0" in dockerfile


def test_readme_documents_loopback_default_and_lan_opt_in():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "CATALOG_STUDIO_BIND_ADDRESS=0.0.0.0" in readme
    assert "CATALOG_STUDIO_HOST=0.0.0.0" in readme
    assert "CATALOG_STUDIO_DEBUG=1" in readme
    assert "127.0.0.1:5050" in readme
