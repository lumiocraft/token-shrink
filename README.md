# token-shrink

[![CI](https://github.com/lumiocraft/token-shrink/actions/workflows/ci.yml/badge.svg)](https://github.com/lumiocraft/token-shrink/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE) ![python](https://img.shields.io/badge/python-%3E%3D3.9-2ea44f) ![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

Shrink command output before it reaches a language model. One pipe, less noise, the same information.

An agent that runs `npm test` pays for every line it reads: the passing cases, the TAP diagnostics, the forty identical retry lines, the twelve stack frames that all say the same thing. Almost none of that changes what the agent should do next. `token-shrink` reads a command's output and keeps the part that matters.

**1. Input.** A pytest run: 40 tests, 39 pass, one fails, 58 lines.

![Input: the raw pytest log](docs/1-input.png)

**2. Run.** The passing lines go, the failure and its traceback stay.

![Run: token-shrink --profile tests --stats](docs/2-run.png)

**3. Result.** `--keep-frames 1` keeps one frame and counts the rest.

![Result: shorter traceback](docs/3-result.png)

The screenshots show the real output of real runs, drawn as plain text on a dark page.

Real run, on the test output of a Node project (the test suite of [json-fixture](https://github.com/lumiocraft/json-fixture), run from its folder). The counts move as that suite grows and the timings change:

```console
$ node --test test/*.test.js 2>&1 | wc -c
5213

$ node --test test/*.test.js 2>&1 | token-shrink --profile tests --stats | head -8
token-shrink: 202 -> 41 lines, 5213 -> 1888 bytes, 64% smaller
TAP version 13
# Subtest: --help prints the usage and exits 0
# Subtest: --version prints the version
# Subtest: no file exits 1
# Subtest: an unknown option exits 1
# Subtest: a bad port exits 1
# Subtest: a missing data file exits 2
# Subtest: a JSON file that is not an object exits 2
```

Every test name is still there, and so is the summary line at the end. What went away is the `duration_ms`, the `type: 'test'` lines and the `---` fences around them.

Stack frames get the same treatment:

```console
$ python3 -c 'def f(n):\n  if n == 0: raise ValueError("cannot parse config: missing port")\n  return f(n-1)\nf(14)' 2>&1 | token-shrink --keep-frames 3
Traceback (most recent call last):
  File "<string>", line 7, in <module>
  File "<string>", line 6, in f  (x3)
  [Previous line repeated 11 more times]
  File "<string>", line 5, in f
ValueError: cannot parse config: missing port
```

## Start here

1. Install it:

   ```sh
   pipx install git+https://github.com/lumiocraft/token-shrink
   ```

2. Pipe a command through it:

   ```sh
   npm test 2>&1 | token-shrink
   ```

3. What reaches the model is the part that matters: failures, counts and the lines around them. `--profile tests`, `--profile logs` and `--stats` are in [Usage](#usage).

## Install

```console
$ pipx install git+https://github.com/lumiocraft/token-shrink
```

or run it straight from a checkout:

```console
$ ./bin/token-shrink --help
```

Python 3.9 or newer. No dependencies.

## Usage

```console
command 2>&1 | token-shrink [--profile generic|tests|logs] [--keep-pass]
                            [--keep-frames 3] [--max-width 0] [--max-lines 0] [--stats]
```

A file works too: `token-shrink build.log --profile logs`.

| Flag | What it does |
| --- | --- |
| `--profile tests` | Drops passing test lines (`ok 1 - ...`, `PASS`, `# pass 12`), TAP diagnostics and blank lines. |
| `--profile logs` | Drops `DEBUG`/`TRACE`/`VERBOSE` lines and installer chatter, keeps test lines. |
| `--profile generic` | Drops nothing; still collapses repeats, frames and budgets. |
| `--keep-pass` | Keep passing test lines under the `tests` profile. |
| `--keep-frames` | Stack frames to keep per traceback (default 3, `0` keeps none and prints only the count). |
| `--max-width` | Cut long lines to this width, keeping both ends (`…` marks the cut). Off by default. |
| `--max-lines` | Keep this many lines, half from the head and half from the tail, with `... N lines omitted ...` between. Off by default. |
| `--stats` | Print line and byte counts to stderr, so they never pollute the output you are piping on. |

Exit codes: `0` wrote the output, `2` the input file could not be read or the arguments were wrong.

## What it does to the text

1. **Strips ANSI colour codes.** Escape sequences are bytes the model cannot use.
2. **Drops noise for the profile.** Passing test lines, TAP diagnostics, `DEBUG` chatter.
3. **Collapses repeats.** Two or more identical consecutive lines become one line with `(x3)`, but only when the annotation is shorter than the lines it replaces: repeating a short line like `ok` stays as it is.
4. **Trims stack frames.** The first `--keep-frames` frames of each traceback survive, the rest become `... N more frames`.
5. **Cuts long lines** in the middle, keeping both ends.
6. **Budgets the whole output** with head and tail, when you ask for it.

## Using it from code

```python
from token_shrink import shrink

text, stats = shrink(log, profile="tests")
print(stats)  # {'lines_in': 202, 'lines_out': 41, 'lines_dropped': 161, 'bytes_in': 5213, 'bytes_out': 1888}
```

## Limits

- It is a line filter, not a summariser. It never rewrites or interprets a line; it only decides whether to keep it.
- The `tests` profile recognises common conventions (TAP, `unittest -v`, `pytest`'s `PASSED`, `ok`/`not ok`). A runner with its own format needs its own patterns.
- Collapsing repeats is exact-match and consecutive only. Interleaved repeats are left alone.
- Nothing is written back anywhere: input on stdin or a file, output on stdout.

## Tests

```console
$ python3 -m unittest discover -s test
```

35 tests: ANSI stripping, every noise profile, repeat collapsing with the length rule, frame trimming across two tracebacks, line truncation, head/tail budgeting, the byte statistics and the CLI exit codes.

## License

MIT. See [LICENSE](LICENSE).

---

Made by Lumiocraft - https://github.com/lumiocraft
