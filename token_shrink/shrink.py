"""Shrink command output before it reaches a language model.

Every rule here exists because a real command prints the same thing many
times: a test runner lists every passing file, a log repeats a retry, a stack
trace repeats the same twelve frames. The shrunk text keeps the information a
reader needs to act and drops the repetition.
"""

from __future__ import annotations

import re

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

PASS_PATTERNS = (
    # TAP: "ok 3 - name" or "ok 3". A bare "ok: something failed" is real text and stays.
    re.compile(r"^\s*ok\s+\d+(?:\s+-\s.*)?$"),
    # jest: "PASS path/to/file.test.js (1.2 s)". "PASS: expected 3 got 4" stays.
    re.compile(r"^\s*PASS\s+[\w@./\\-]+(?:\s+\([\d.]+\s*m?s\))?\s*$"),
    # go test: "ok  \tpkg\t0.003s" and "--- PASS: TestName (0.00s)"
    re.compile(r"^ok\s+\S+\s+[\d.]+s(?:\s+\(cached\))?(?:\s+coverage:.*)?$"),
    re.compile(r"^\s*--- PASS: "),
    # mocha and jest check marks
    re.compile(r"^\s*[✓√]\s"),
    # rust ("test a::b ... ok") and unittest ("test_x (mod.Class) ... ok")
    re.compile(r"^\s*\S.* \.\.\. ok\s*$"),
    re.compile(r"^\s*#\s*pass\s+\d+\s*$"),
    re.compile(r"^\s*\.+$"),
    # pytest: "path::test_name PASSED [ 12%]" and the dot rows "tests/x.py ....  [ 50%]"
    re.compile(r"^\S+::\S+.*\bPASSED\b(?:\s+\[\s*\d+%\])?\s*$"),
    re.compile(r"^\S+\.py\s+[.sxX]+\s*(?:\[\s*\d+%\])?\s*$"),
    # TAP diagnostics: duration, type and the --- / ... fences around them
    re.compile(r"^\s*duration_ms:"),
    re.compile(r"^\s*type: '(?:test|suite)'\s*$"),
    re.compile(r"^\s*(?:---|\.\.\.)\s*$"),
    re.compile(r"^\s*$"),
)

NOISE_PATTERNS = (
    re.compile(r"^\s*(?:DEBUG|TRACE|VERBOSE)\b", re.IGNORECASE),
    re.compile(r"^\s*(?:npm (?:WARN|notice)|yarn (?:info|verbose))\b"),
    re.compile(r"^\s*Downloading\s", re.IGNORECASE),
)

FRAME = re.compile(r"^\s+(?:at\s|File \"|#\d+\s+0x)")


def split_lines(text: str) -> list[str]:
    """Split on newlines only. A carriage-return progress line keeps its last segment."""
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = []
    for line in lines:
        if "\r" in line:
            parts = [part for part in line.split("\r") if part]
            line = parts[-1] if parts else ""
        out.append(line)
    return out


def strip_ansi(text: str) -> str:
    return ANSI.sub("", text)


def collapse_repeats(lines: list[str], minimum: int = 2) -> list[str]:
    """Replace a run of identical lines with the line and a count."""
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        run = 1
        while index + run < len(lines) and lines[index + run] == line:
            run += 1
        # A count only pays for itself when the repeated line is long enough
        # that the annotation is shorter than the lines it replaces.
        replacement = f"{line}  (x{run})"
        if run >= minimum and line.strip() and len(replacement) < len(line) * run + run - 1:
            out.append(replacement)
        else:
            out.extend([line] * run)
        index += run
    return out


def drop_noise(lines: list[str], profile: str, keep_pass: bool = False) -> tuple[list[str], int]:
    """Remove lines the profile says nobody reads. Returns the kept lines and a count."""
    if profile == "generic":
        return lines, 0
    patterns = NOISE_PATTERNS if profile == "logs" else NOISE_PATTERNS + (() if keep_pass else PASS_PATTERNS)
    kept: list[str] = []
    dropped = 0
    for line in lines:
        if any(pattern.match(line) for pattern in patterns):
            dropped += 1
            continue
        kept.append(line)
    return kept, dropped


def collapse_frames(lines: list[str], keep_frames: int = 3) -> list[str]:
    """Keep the first frames of each traceback and summarise the rest.

    A Python frame is two lines: the File line and the indented source line
    under it. The source line follows its frame, so it does not end the run.
    """
    out: list[str] = []
    frames = 0
    hidden = 0
    last_was_py_frame = False
    last_kept = False
    for line in lines:
        if FRAME.match(line):
            frames += 1
            last_kept = frames <= keep_frames
            last_was_py_frame = line.lstrip().startswith("File ")
            if last_kept:
                out.append(line)
            else:
                hidden += 1
            continue
        if last_was_py_frame and line.startswith("    "):
            last_was_py_frame = False
            if last_kept:
                out.append(line)
            continue
        last_was_py_frame = False
        if hidden:
            out.append(f"  ... {hidden} more frames")
            hidden = 0
        frames = 0
        out.append(line)
    if hidden:
        out.append(f"  ... {hidden} more frames")
    return out


def truncate_long_lines(lines: list[str], max_width: int) -> list[str]:
    """Cut the middle out of a very long line, keeping both ends."""
    if not max_width:
        return lines
    max_width = max(3, max_width)  # head, one ellipsis, tail
    out = []
    for line in lines:
        if len(line) <= max_width:
            out.append(line)
            continue
        head = max_width // 2
        tail = max_width - head - 1
        out.append(f"{line[:head]}…{line[-tail:]}")
    return out


def budget(lines: list[str], max_lines: int) -> list[str]:
    """Keep the head and the tail of a long output, with a marker in between."""
    if not max_lines or len(lines) <= max_lines:
        return lines
    head = max_lines // 2
    tail = max_lines - head
    omitted = len(lines) - max_lines
    return lines[:head] + [f"... {omitted} lines omitted ..."] + lines[-tail:]


def shrink(
    text: str,
    profile: str = "generic",
    keep_pass: bool = False,
    keep_frames: int = 3,
    max_width: int = 0,
    max_lines: int = 0,
) -> tuple[str, dict[str, int]]:
    original = text
    text = strip_ansi(text)
    lines = split_lines(text)
    before = len(lines)
    lines, dropped = drop_noise(lines, profile, keep_pass)
    lines = collapse_repeats(lines)
    lines = collapse_frames(lines, keep_frames)
    lines = truncate_long_lines(lines, max_width)
    lines = budget(lines, max_lines)
    result = "\n".join(lines)
    if text.endswith("\n") and result:
        result += "\n"
    stats = {
        "lines_in": before,
        "lines_out": len(lines),
        "lines_dropped": dropped,
        "bytes_in": len(original.encode()),
        "bytes_out": len(result.encode()),
    }
    return result, stats
