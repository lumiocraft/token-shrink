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
    re.compile(r"^\s*(?:ok|PASS|PASSED|✓|√|\.)\b"),
    re.compile(r"^\s*test .* \.\.\. ok\b"),
    re.compile(r"^\s*#\s*pass\s+\d+\s*$"),
    re.compile(r"^\s*\.+$"),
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
    """Keep the first frames of each traceback and summarise the rest."""
    out: list[str] = []
    frames = 0
    hidden = 0
    for line in lines:
        if FRAME.match(line):
            frames += 1
            if frames <= keep_frames:
                out.append(line)
            else:
                hidden += 1
            continue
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
    lines = text.splitlines()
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
