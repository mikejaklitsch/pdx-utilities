"""The profiler dump locator and the dump reader's columns."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pdx_utilities import dumps  # noqa: E402
from pdx_utilities.dumps import (LIVE_DUMP, DumpNotFound, find_dumps,  # noqa: E402
                                 resolve_dump, resolve_logs_dir)
from pdx_utilities.engine_lines import read_dump  # noqa: E402

HEADER = ("File Location;Bottleneck Time;Call Count;Max Time;Min Time;"
          "Self Time;Total Time;Average Time (Inclusive);Average Time (Exclusive)")


def touch(path, mtime):
    path.write_text(HEADER + "\n")
    os.utime(path, (mtime, mtime))
    return path


def test_resolve_dump(tmp_path):
    old = touch(tmp_path / "profiling_old.csv", 1000)
    new = touch(tmp_path / "profiling_roots.1.csv", 3000)
    touch(tmp_path / "error.csv", 4000)
    assert find_dumps(tmp_path) == [new, old]
    # Newest dump without the live one; the live one wins when it is there.
    assert resolve_dump(None, tmp_path) == new
    live = touch(tmp_path / LIVE_DUMP, 2000)
    assert resolve_dump(None, tmp_path) == live
    # A path, a name in the logs folder, a name without .csv.
    assert resolve_dump(str(old), tmp_path) == old
    assert resolve_dump("profiling_old.csv", tmp_path) == tmp_path / "profiling_old.csv"
    assert resolve_dump("profiling_old", tmp_path) == tmp_path / "profiling_old.csv"
    with pytest.raises(DumpNotFound, match="no such profiling dump: nope"):
        resolve_dump("nope", tmp_path)
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(DumpNotFound, match="no profiling CSV in"):
        resolve_dump(None, empty)
    assert find_dumps(tmp_path / "missing") == []


def test_logs_dir(tmp_path, monkeypatch):
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    first.write_text('{"logs_dir": "/one", "mod_dir": "/mods"}')
    second.write_text('{"logs_dir": "/two", "mod_dir": ""}')
    monkeypatch.setattr(dumps, "CONFIG_PATHS", (first, second, tmp_path / "none"))
    monkeypatch.delenv("PDX_LOG_DIR", raising=False)
    # A later config file wins; empty values are skipped.
    assert dumps.read_config() == {"logs_dir": "/two", "mod_dir": "/mods"}
    assert resolve_logs_dir() == Path("/two")
    assert resolve_logs_dir({}) == dumps.DEFAULT_LOGS_DIR
    monkeypatch.setenv("PDX_LOG_DIR", str(tmp_path))
    assert resolve_logs_dir() == tmp_path
    # resolve_dump looks in that folder when none is given.
    live = touch(tmp_path / LIVE_DUMP, 1000)
    assert resolve_dump() == live


def test_read_dump_columns(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text(HEADER + "\neffect @ common/x.txt:3;0,25;10;0,125;0;0,5;2;0;0\n")
    assert read_dump(p) == {("common/x.txt", 3): [("effect", 10, 0.5, 2.0, 0.125, 0.25)]}


def test_thread_class():
    # Serial rows read near 1; rows worker threads shared read 0.05 to 0.3.
    assert dumps.thread_class("trigger", 0.98, 1.0) == dumps.BLOCKING
    assert dumps.thread_class("script_value", 0.1, 1.0) == dumps.PARALLEL
    # A small row's share is a range: unclear, unless it is an effect.
    assert dumps.thread_class("trigger", 0.001, 0.002) == dumps.UNCERTAIN
    assert dumps.thread_class("effect", 0.001, 0.002) == dumps.BLOCKING
    # A clear parallel share wins over the effect kind.
    assert dumps.thread_class("effect", 0.1, 1.0) == dumps.PARALLEL
