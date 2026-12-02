# Changelog

## 0.1.2

- The tests profile no longer deletes real text. Only exact pass lines go: TAP `ok N - name`, jest `PASS path`, go `ok pkg 0.1s` and `--- PASS:`, mocha check marks, and `... ok` lines from unittest and rust. Lines like `PASS: expected 3 got 4` and `ok: connection failed` stay.
- `--max-width` below 3 is raised to 3, it used to print the whole line.
- Piping into `head` no longer prints a BrokenPipeError traceback.
- stdin, stdout and stderr are UTF-8 on every platform.
- A carriage-return progress line is reduced to its last segment.
- README: repeat rule and real-run numbers match the code.

## 0.1.1

- Re-captured docs/terminal.png: same real run of the tool over json-fixture's test suite. The output text is the real captured run, verbatim; the window frame around it (title bar, dots, colors) is a rendered terminal frame in the warm palette, not a photo of a screen.

## 0.1.0 - 2026-11-30

First release.

- Pipe any command's output through `token-shrink` and get a shorter version that keeps the findings.
- `--profile tests` drops passing test lines, TAP diagnostics and blank lines; `--profile logs` drops DEBUG/TRACE and installer chatter; `--profile generic` drops nothing.
- Collapse runs of identical lines, but only when the count is shorter than the lines it replaces.
- Trim stack frames to `--keep-frames`, truncate long lines with `--max-width`, keep a head and tail with `--max-lines`.
- `--stats` reports line and byte counts on stderr, so piped output stays clean.
