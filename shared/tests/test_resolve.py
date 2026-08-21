"""The one resolver test: defaults hold on a clean environment, explicit
overrides beat them, and derived paths follow an overridden data dir."""

from pathlib import Path

from memoryos_shared.locations import resolve


def test_defaults_and_precedence(tmp_path, monkeypatch):
    # Defaults with a clean environment.
    loc = resolve(environ={})
    assert loc.data_dir == Path(__file__).resolve().parents[2] / "data"
    assert loc.db_path == loc.data_dir / "memoryos.db"
    assert loc.settings_path == loc.data_dir / "settings.json"
    assert loc.qdrant_url == "http://localhost:6333"
    assert loc.model_cache == Path.home() / ".cache" / "huggingface"
    assert (loc.bind_host, loc.bind_port) == ("0.0.0.0", 8000)

    # Explicit overrides beat the defaults; derived paths follow an
    # overridden data dir unless individually overridden.
    env = {
        "MEMORYOS_DATA": str(tmp_path / "vault"),
        "MEMORYOS_QDRANT_URL": "http://127.0.0.1:6999",
        "MEMORYOS_MODEL_CACHE": str(tmp_path / "weights"),
        "MEMORYOS_BIND": "127.0.0.1:9001",
    }
    loc = resolve(environ=env)
    assert loc.data_dir == tmp_path / "vault"
    assert loc.db_path == tmp_path / "vault" / "memoryos.db"
    assert loc.settings_path == tmp_path / "vault" / "settings.json"
    assert loc.qdrant_url == "http://127.0.0.1:6999"
    assert loc.model_cache == tmp_path / "weights"
    assert (loc.bind_host, loc.bind_port) == ("127.0.0.1", 9001)

    # Individual override wins over the data-dir derivation.
    loc = resolve(
        environ={**env, "MEMORYOS_DB": str(tmp_path / "elsewhere.db")}
    )
    assert loc.db_path == tmp_path / "elsewhere.db"

    # The live environment is honoured too (monkeypatch sets os.environ).
    monkeypatch.setenv("MEMORYOS_QDRANT_URL", "http://127.0.0.1:7000")
    assert resolve().qdrant_url == "http://127.0.0.1:7000"