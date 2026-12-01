# Changelog

## 0.1.1

- Re-captured docs/terminal.png: same real run of the tool over lumio-json-fixture's test suite. The output text is the real captured run, verbatim; the window frame around it (title bar, dots, colors) is a rendered terminal frame in the warm Lumio palette, not a photo of a screen.

## 0.1.0 - 2026-11-30

First release.

- Pipe any command's output through `token-shrink` and get a shorter version that keeps the findings.
- `--profile tests` drops passing test lines, TAP diagnostics and blank lines; `--profile logs` drops DEBUG/TRACE and installer chatter; `--profile generic` drops nothing.
- Collapse runs of identical lines, but only when the count is shorter than the lines it replaces.
- Trim stack frames to `--keep-frames`, truncate long lines with `--max-width`, keep a head and tail with `--max-lines`.
- `--stats` reports line and byte counts on stderr, so piped output stays clean.
