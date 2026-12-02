"""Command line entry point: read stdin (or a file), write the shrunk text."""

from __future__ import annotations

import argparse
import os
import sys

from .shrink import shrink

USAGE_EPILOG = """examples:
  npm test 2>&1 | token-shrink --profile tests
  docker compose logs | token-shrink --profile logs --max-lines 200
  some-build 2>&1 | token-shrink --profile generic --max-width 200
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="token-shrink",
        description="Shrink command output before it reaches a language model.",
        epilog=USAGE_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="read this file instead of stdin, - for stdin")
    parser.add_argument(
        "--profile",
        choices=["generic", "tests", "logs"],
        default="generic",
        help="which noise to drop: tests drops passing test lines, logs drops DEBUG/TRACE and installer chatter",
    )
    parser.add_argument("--keep-pass", action="store_true", help="keep passing test lines")
    parser.add_argument("--keep-frames", type=int, default=3, help="stack frames to keep per traceback (default 3, 0 keeps none)")
    parser.add_argument("--max-width", type=int, default=0, help="cut long lines to this many characters, keeping both ends")
    parser.add_argument("--max-lines", type=int, default=0, help="keep this many lines, head and tail, with a marker between")
    parser.add_argument("--stats", action="store_true", help="print byte and line counts to stderr")
    parser.add_argument("--version", action="version", version="token-shrink 0.1.2")
    return parser


def _use_utf8() -> None:
    """Windows consoles default to a legacy code page; always read and write UTF-8."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _use_utf8()
    try:
        if args.file and args.file != "-":
            with open(args.file, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        else:
            text = sys.stdin.read()
    except OSError as error:
        sys.stderr.write(f"token-shrink: cannot read {args.file}: {error}\n")
        return 2

    result, stats = shrink(
        text,
        profile=args.profile,
        keep_pass=args.keep_pass,
        keep_frames=max(0, args.keep_frames),
        max_width=max(0, args.max_width),
        max_lines=max(0, args.max_lines),
    )
    try:
        sys.stdout.write(result)
        sys.stdout.flush()
    except BrokenPipeError:
        # the reader (for example `head`) closed early: exit quietly, no traceback
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        return 0
    if args.stats:
        saved = stats["bytes_in"] - stats["bytes_out"]
        percent = (saved / stats["bytes_in"] * 100) if stats["bytes_in"] else 0.0
        sys.stderr.write(
            f"token-shrink: {stats['lines_in']} -> {stats['lines_out']} lines, "
            f"{stats['bytes_in']} -> {stats['bytes_out']} bytes, {percent:.0f}% smaller\n"
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
