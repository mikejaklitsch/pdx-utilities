"""Line numbers as the EU5 profiler reports them.

Inside the definitions in common/scripted_effects/ and common/scripted_triggers/
the engine numbers lines from the definition's own line counting only lines
that hold code: full-line comments and blank lines are skipped. It likely keeps
these bodies as comment-stripped text for $param$ expansion. Every other
folder's rows line up with the file as it is.

engine_line_map() turns those dump line numbers back into file lines;
iter_dump() reads the dump row by row (read_dump() groups it by file line),
and dump_path() writes a file path the way the dump does. dumps.py finds
the dump files.
"""
import csv
import re
from bisect import bisect_left, bisect_right

from .constants import SCAN_TOPDIRS
from .script_parser import parse, tokenize

CODE_LINE_FOLDERS = ("common/scripted_effects/", "common/scripted_triggers/")


def dump_path(rel):
    """A script path as the dump writes it: relative to its domain folder, so
    in_game/common/x.txt and dlc/<DLC>/in_game/common/x.txt are common/x.txt."""
    parts = rel.replace("\\", "/").split("/")
    for i, part in enumerate(parts):
        if part in SCAN_TOPDIRS:
            return "/".join(parts[i + 1:])
    return "/".join(parts)


def _number(text):
    try:
        return float((text or "0").strip().replace(",", "."))
    except ValueError:
        return 0.0


COL_LOCATION = "File Location"


class DumpRow:
    """One row of a profiler dump. path and line are strings as the dump
    writes them (line is "?" when the location has no line); kind and path
    are empty when the location has no ` @ `."""
    __slots__ = ("kind", "path", "line", "calls", "self_time", "total_time",
                 "max_time", "bottleneck")

    def __init__(self, r, location):
        kind, sep, where = location.partition(" @ ")
        rel, _, line = where.rpartition(":")
        if not rel:
            rel, line = where, "?"
        self.kind = kind.strip() if sep else ""
        self.path = rel.replace("\\", "/") if sep else ""
        self.line = line if sep else ""
        self.calls = int(_number(r.get("Call Count")))
        self.self_time = _number(r.get("Self Time"))
        self.total_time = _number(r.get("Total Time"))
        self.max_time = _number(r.get("Max Time"))
        self.bottleneck = _number(r.get("Bottleneck Time"))


def iter_dump(path):
    """Every row of a profiler dump (semicolon CSV, first column
    `kind @ path:line`) with a non-empty location, as DumpRow. Raises
    ValueError when the file has no such header."""
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        if not reader.fieldnames or COL_LOCATION not in reader.fieldnames:
            raise ValueError(
                "not a profiling dump: expected a ';'-delimited header with a "
                f"'{COL_LOCATION}' column")
        for r in reader:
            location = (r.get(COL_LOCATION) or "").strip()
            if location:
                yield DumpRow(r, location)


def read_dump(path):
    """A profiler dump as {(path, dump line): [(kind, calls, self seconds,
    total seconds, max seconds, bottleneck seconds)]}. Max is the slowest
    single call. A line holding several conditions has a row for each."""
    rows = {}
    for r in iter_dump(path):
        if r.path and r.line.isdigit():
            rows.setdefault((r.path, int(r.line)), []).append(
                (r.kind, r.calls, r.self_time, r.total_time, r.max_time,
                 r.bottleneck))
    return rows


def line_starts(text):
    """Offset where each line of text begins; line_at() turns a parser
    offset (parse(..., positions=True)) into a line number with it."""
    return [0] + [m.end() for m in re.finditer("\n", text)]


def line_at(starts, offset):
    return bisect_right(starts, offset)


def uses_code_lines(path):
    """True when profiler rows for `path` (relative to in_game/ or main_menu/,
    as the dump writes it) use the code-line numbering."""
    return path.replace("\\", "/").startswith(CODE_LINE_FOLDERS)


def definitions(text, tokens=None):
    """Top-level blocks of a script as (name, first line, last line)."""
    if tokens is None:
        tokens = tokenize(text)
    starts = line_starts(text)
    try:
        nodes = parse(tokens, text, strict=False, positions=True)
    except ValueError:
        nodes = []
    return [(node.get("key"), line_at(starts, node["_start"]),
             line_at(starts, node["_end"] - 1))
            for node in nodes
            if node.get("type") == "node" and isinstance(node.get("val"), list)]


def code_lines(tokens):
    """Sorted lines holding at least one token that is not a comment."""
    return sorted({t["line"] for t in tokens if t["type"] != "comment"})


def engine_line_map(defs, lines):
    """{dump line: file line} for the code-line numbering.

    defs are definitions(), lines are code_lines(). The k-th code line of a
    definition is reported as its first line + k. The map stops at the
    definition's closing brace; lines outside every definition keep their own
    number (absent from the map).
    """
    remap = {}
    for _name, first, last in defs:
        lo = bisect_left(lines, first)
        hi = bisect_right(lines, last)
        for k, real in enumerate(lines[lo:hi]):
            remap[first + k] = real
    return remap


def engine_line_map_for_text(text):
    """engine_line_map() for one file's text."""
    tokens = tokenize(text)
    return engine_line_map(definitions(text, tokens), code_lines(tokens))
