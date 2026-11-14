"""Line numbers as the EU5 profiler reports them.

Inside the definitions in common/scripted_effects/ and common/scripted_triggers/
the engine numbers lines from the definition's own line counting only lines
that hold code: full-line comments and blank lines are skipped. It likely keeps
these bodies as comment-stripped text for $param$ expansion. Every other
folder's rows line up with the file as it is.

engine_line_map() turns those dump line numbers back into file lines.
"""
import re
from bisect import bisect_left, bisect_right

from .script_parser import parse, tokenize

CODE_LINE_FOLDERS = ("common/scripted_effects/", "common/scripted_triggers/")


def uses_code_lines(path):
    """True when profiler rows for `path` (relative to in_game/ or main_menu/,
    as the dump writes it) use the code-line numbering."""
    return path.replace("\\", "/").startswith(CODE_LINE_FOLDERS)


def definitions(text, tokens=None):
    """Top-level blocks of a script as (name, first line, last line)."""
    if tokens is None:
        tokens = tokenize(text)
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    try:
        nodes = parse(tokens, text, strict=False, positions=True)
    except ValueError:
        nodes = []
    return [(node.get("key"), bisect_right(starts, node["_start"]),
             bisect_right(starts, node["_end"] - 1))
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
