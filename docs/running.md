# Running MemoryOS

Three long-running pieces; all recover automatically after a crash or reboot.

| Piece | Managed by | Recovers via |
|---|---|---|
| Qdrant (vectors) | Docker container `memoryos-qdrant` | `--restart unless-stopped` |
| App server (API :8000) | systemd user unit `memoryos-server` | `Restart=on-failure` |
| Indexing worker | systemd user unit `memoryos-worker` | `Restart=on-failure` |

## Day-to-day

```bash
systemctl --user status memoryos-server memoryos-worker
journalctl --user -u memoryos-worker -f     # worker logs
docker logs memoryos-qdrant                 # qdrant logs
```

Stop/start everything:

```bash
systemctl --user stop memoryos-worker memoryos-server
docker stop memoryos-qdrant
```

The units live in `~/.config/systemd/user/`. Linger is enabled for the user so they start at boot without an active login session. Data lives in `data/` (SQLite + settings) and the `memoryos-qdrant-data` Docker volume.

## Manual dev runs (overrides)

Running a component by hand will conflict with its unit — stop the unit first:

```bash
systemctl --user stop memoryos-worker
cd worker && .venv/bin/python -m app.main          # foreground, from worker/
systemctl --user start memoryos-worker             # hand back to systemd
```

Env overrides (`MEMORYOS_*`) can be set via `systemctl --user edit memoryos-server` (drop-in) rather than shell prefixes, so they survive restarts.
