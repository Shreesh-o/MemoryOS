"""Fallback contract: current() lazily resolves from env; configure() wins;
the settings store and db wrapper follow the configured instance."""

from memoryos_shared.locations import Locations, configure, current


def test_current_falls_back_to_env_then_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMORYOS_QDRANT_URL", "http://127.0.0.1:6555")
    resolved = current()
    assert resolved.qdrant_url == "http://127.0.0.1:6555"

    configured = Locations.with_data_dir(tmp_path)
    assert configure(configured) is configured
    assert current() is configured


def test_settings_store_follows_configured_locations(tmp_path):
    from app.settings_store import load_settings, save_settings

    configure(Locations.with_data_dir(tmp_path))
    save_settings({"provider": "anthropic"})
    settings_file = tmp_path / "settings.json"
    assert settings_file.exists()
    assert load_settings() == {"provider": "anthropic"}
    assert (settings_file.stat().st_mode & 0o777) == 0o600


def test_server_db_wrapper_uses_injected_locations(tmp_path):
    from app.db import connect, init_db

    loc = Locations.with_data_dir(tmp_path)
    init_db(loc)
    assert (tmp_path / "memoryos.db").exists()

    with connect(loc) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    assert "files" in tables


def test_get_store_is_a_process_singleton():
    from memoryos_shared.qdrant_store import get_store

    assert get_store() is get_store()