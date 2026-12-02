import io
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINARY = ROOT / "bin" / "token-shrink"


def run(args, stdin=""):
    return subprocess.run(
        [sys.executable, str(BINARY), *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
    )


class CliTest(unittest.TestCase):
    def test_shrinks_stdin(self):
        line = "  retrying connection to the database"
        result = run([], f"a\n{line}\n{line}\n{line}\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, f"a\n{line}  (x3)\n")

    def test_stats_go_to_stderr(self):
        result = run(["--stats"], "a\nb\nb\n")
        self.assertIn("token-shrink:", result.stderr)
        self.assertNotIn("token-shrink:", result.stdout)

    def test_reads_a_file(self):
        path = ROOT / "test" / "sample.log"
        result = run([str(path), "--profile", "logs"])
        self.assertEqual(result.returncode, 0)
        self.assertIn("ERROR boom", result.stdout)
        self.assertNotIn("DEBUG", result.stdout)

    def test_missing_file_exits_2(self):
        result = run(["/tmp/definitely-not-here.log"])
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)

    def test_version(self):
        result = run(["--version"])
        self.assertIn("0.1.2", result.stdout)

    def test_bad_profile_exits_2(self):
        result = run(["--profile", "nonsense"], "")
        self.assertEqual(result.returncode, 2)

    def test_closed_pipe_exits_quietly(self):
        big = "".join(f"line {i}\n" for i in range(200000))
        proc = subprocess.Popen(
            [sys.executable, str(BINARY), "--max-lines", "0"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        proc.stdout.close()
        try:
            _, err = proc.communicate(big, timeout=60)
        except BrokenPipeError:
            err = proc.stderr.read()
        self.assertNotIn("Traceback", err)

    def test_utf8_output(self):
        result = subprocess.run(
            [sys.executable, str(BINARY), "--max-width", "3"],
            input="abcdefgh".encode(), capture_output=True, timeout=60,
        )
        self.assertEqual(result.stdout.decode("utf-8"), "a…h")


if __name__ == "__main__":
    unittest.main()
