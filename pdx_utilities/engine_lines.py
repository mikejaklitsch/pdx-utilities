"""Line numbers as the EU5 profiler reports them.

Inside the definitions in common/scripted_effects/ and common/scripted_triggers/
the engine numbers lines from the definition's own line counting only lines
that hold code: full-line comments and blank lines are skipped. It likely keeps
these bodies as comment-stripped text for $param$ expansion. Every other
folder's rows line up with the file as it is.

engine_line_map() turns those dump line numbers back into file lines;
read_dump() reads the dump itself, and dump_path() writes a file path the way
the dump does.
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


def read_dump(path):
    """A profiler dump (semicolon CSV, first column `kind @ path:line`) as
    {(path, dump line): [(kind, calls, self seconds, total seconds)]}. A line
    holding several conditions has a row for each."""
    rows = {}
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            kind, _, where = (r.get("File Location") or "").partition(" @ ")
            rel, _, line = where.rpartition(":")
            if not rel or not line.isdigit():
                continue
            rows.setdefault((rel.replace("\\", "/"), int(line)), []).append(
                (kind.strip(), int(_number(r.get("Call Count"))),
                 _number(r.get("Self Time")), _number(r.get("Total Time"))))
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
