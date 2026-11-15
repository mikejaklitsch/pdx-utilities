"""Where EU5 script profiler dumps are, and which one a command means.

The game writes profiling_roots.csv to its logs folder each time profiling
data is dumped from the console (pdx-profiling keeps earlier runs beside it
as profiling_roots.N.csv). resolve_dump() turns a command-line argument into
a dump file: a path, a name in the logs folder, or nothing for the newest
dump. engine_lines.iter_dump() reads the file.
"""
import json
import os
from pathlib import Path

DEFAULT_LOGS_DIR = Path(
    "/mnt/c/Users/Mjaklitsch/Documents/Paradox Interactive/Europa Universalis V/logs")
# Read in this order; a later file's value wins.
CONFIG_PATHS = (Path.home() / ".config" / "pdx-logs.json",
                Path.home() / ".config" / "pdx-profiling.json")
# The file the game overwrites on every dump.
LIVE_DUMP = "profiling_roots.csv"


class DumpNotFound(LookupError):
    """No profiler dump matches the argument, or the logs folder has none."""


def read_config():
    """Non-empty settings of the config files, as strings
    (logs_dir, mod_dir, ...)."""
    cfg = {}
    for path in CONFIG_PATHS:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        cfg.update((k, str(v)) for k, v in data.items() if v)
    return cfg


def resolve_logs_dir(cfg=None):
    """The game's logs folder: $PDX_LOG_DIR, else logs_dir in the config
    files (read_config() when cfg is None), else the default."""
    env = os.environ.get("PDX_LOG_DIR")
    if env:
        return Path(env)
    if cfg is None:
        cfg = read_config()
    if cfg.get("logs_dir"):
        return Path(cfg["logs_dir"])
    return DEFAULT_LOGS_DIR


def find_dumps(logs_dir):
    """Profiler dumps (*.csv with "profiling" in the name), newest first."""
    if not logs_dir.is_dir():
        return []
    found = [p for p in logs_dir.glob("*.csv") if "profiling" in p.name.lower()]
    return sorted(found, key=lambda p: -p.stat().st_mtime)


def resolve_dump(arg=None, logs_dir=None):
    """The dump `arg` names: a path, or a file name in the logs folder with
    or without .csv. Without arg, the newest dump: the live one when it is
    there. Raises DumpNotFound."""
    if logs_dir is None:
        logs_dir = resolve_logs_dir()
    if arg:
        candidate = Path(arg)
        if candidate.is_file():
            return candidate
        for name in (arg, arg + ".csv"):
            candidate = logs_dir / name
            if candidate.is_file():
                return candidate
        raise DumpNotFound("no such profiling dump: %s" % arg)
    # The freshest archive shares its mtime with the live dump, so name the
    # live one outright rather than letting the sort pick between them.
    live = logs_dir / LIVE_DUMP
    if live.is_file():
        return live
    dumps = find_dumps(logs_dir)
    if not dumps:
        raise DumpNotFound("no profiling CSV in %s\n"
                           "Dump one from the in-game console first." % logs_dir)
    return dumps[0]
