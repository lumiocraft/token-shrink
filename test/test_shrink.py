import unittest

from token_shrink.shrink import (
    budget,
    collapse_frames,
    collapse_repeats,
    drop_noise,
    shrink,
    strip_ansi,
    truncate_long_lines,
)


class StripAnsiTest(unittest.TestCase):
    def test_removes_colour_codes(self):
        self.assertEqual(strip_ansi("\x1b[31mFAIL\x1b[0m test"), "FAIL test")

    def test_leaves_plain_text_alone(self):
        self.assertEqual(strip_ansi("plain [text]"), "plain [text]")


class CollapseRepeatsTest(unittest.TestCase):
    def test_counts_a_run(self):
        line = "  retrying connection to the database"
        self.assertEqual(collapse_repeats(["a", line, line, line]), ["a", f"{line}  (x3)"])

    def test_short_repeats_are_left_alone(self):
        # the annotation would be longer than the lines it replaces
        self.assertEqual(collapse_repeats(["b", "b", "b"]), ["b", "b", "b"])

    def test_single_lines_are_untouched(self):
        self.assertEqual(collapse_repeats(["a", "b"]), ["a", "b"])

    def test_blank_runs_are_not_counted(self):
        self.assertEqual(collapse_repeats(["", "", ""]), ["", "", ""])

    def test_separated_runs_are_counted_separately(self):
        line = "  cache miss for a long key name"
        self.assertEqual(
            collapse_repeats([line, line, "y", line, line]),
            [f"{line}  (x2)", "y", f"{line}  (x2)"],
        )


class DropNoiseTest(unittest.TestCase):
    def test_tests_profile_drops_passing_lines(self):
        lines = ["ok 1 - first", "not ok 2 - second", "# pass 3", "FAIL suite"]
        kept, dropped = drop_noise(lines, "tests")
        self.assertEqual(kept, ["not ok 2 - second", "FAIL suite"])
        self.assertEqual(dropped, 2)

    def test_tests_profile_drops_pytest_passing_lines(self):
        lines = [
            "tests/test_a.py::test_one PASSED",
            "tests/test_a.py::test_two PASSED                 [ 50%]",
            "tests/test_a.py ..s.  [ 75%]",
            "tests/test_a.py::test_bad FAILED",
        ]
        kept, dropped = drop_noise(lines, "tests")
        self.assertEqual(kept, ["tests/test_a.py::test_bad FAILED"])
        self.assertEqual(dropped, 3)

    def test_real_text_that_starts_with_pass_or_ok_stays(self):
        lines = ["PASS: expected 3 got 4", "ok: connection failed", "ok 3 - works", "PASS src/a.test.js (1.2 s)",
                 "ok  \tgithub.com/x/y\t0.003s", "test_x (mod.Case) ... ok", "test a::b ... ok"]
        kept, dropped = drop_noise(lines, "tests")
        self.assertEqual(kept, ["PASS: expected 3 got 4", "ok: connection failed"])
        self.assertEqual(dropped, 5)

    def test_keep_pass_keeps_them(self):
        kept, dropped = drop_noise(["ok 1 - first"], "tests", keep_pass=True)
        self.assertEqual(kept, ["ok 1 - first"])
        self.assertEqual(dropped, 0)

    def test_logs_profile_drops_debug_but_keeps_pass_lines(self):
        kept, dropped = drop_noise(["DEBUG cache hit", "ok 1 - first", "ERROR boom"], "logs")
        self.assertEqual(kept, ["ok 1 - first", "ERROR boom"])
        self.assertEqual(dropped, 1)

    def test_generic_profile_drops_nothing(self):
        kept, dropped = drop_noise(["DEBUG x", "ok 1 - y"], "generic")
        self.assertEqual(len(kept), 2)
        self.assertEqual(dropped, 0)


class CollapseFramesTest(unittest.TestCase):
    def test_keeps_the_first_frames_and_counts_the_rest(self):
        lines = ["Traceback (most recent call last):"]
        lines += [f'  File "f{i}.py", line {i}, in f{i}' for i in range(6)]
        lines += ["ValueError: boom"]
        result = collapse_frames(lines, keep_frames=2)
        self.assertEqual(result[0], "Traceback (most recent call last):")
        self.assertEqual(len([line for line in result if line.startswith("  File")]), 2)
        self.assertIn("  ... 4 more frames", result)
        self.assertEqual(result[-1], "ValueError: boom")

    def test_python_source_lines_follow_their_frame(self):
        lines = ["Traceback (most recent call last):"]
        for i in range(4):
            lines += [f'  File "f{i}.py", line {i}, in f{i}', f"    call_{i}()"]
        lines += ["ValueError: boom"]
        result = collapse_frames(lines, keep_frames=1)
        self.assertEqual(
            result,
            ["Traceback (most recent call last):", '  File "f0.py", line 0, in f0', "    call_0()", "  ... 3 more frames", "ValueError: boom"],
        )

    def test_zero_frames_keeps_none(self):
        lines = ['  File "a.py", line 1, in a', "Error: x"]
        result = collapse_frames(lines, keep_frames=0)
        self.assertEqual(result, ["  ... 1 more frames", "Error: x"])

    def test_two_tracebacks_are_counted_separately(self):
        lines = [
            '  File "a.py", line 1, in a',
            '  File "a.py", line 2, in b',
            '  File "a.py", line 3, in c',
            "Error: one",
            '  File "b.py", line 1, in a',
            '  File "b.py", line 2, in b',
            "Error: two",
        ]
        result = collapse_frames(lines, keep_frames=1)
        self.assertEqual(result.count("  ... 2 more frames"), 1)
        self.assertEqual(result.count("  ... 1 more frames"), 1)


class TruncateTest(unittest.TestCase):
    def test_cuts_the_middle_of_a_long_line(self):
        result = truncate_long_lines(["x" * 100], 20)
        self.assertEqual(len(result[0]), 20)
        self.assertIn("…", result[0])

    def test_short_lines_pass_through(self):
        self.assertEqual(truncate_long_lines(["short"], 20), ["short"])

    def test_zero_width_disables_it(self):
        self.assertEqual(truncate_long_lines(["x" * 100], 0), ["x" * 100])


class BudgetTest(unittest.TestCase):
    def test_keeps_head_and_tail(self):
        lines = [str(i) for i in range(10)]
        result = budget(lines, 4)
        self.assertEqual(result[:2], ["0", "1"])
        self.assertEqual(result[2], "... 6 lines omitted ...")
        self.assertEqual(result[-2:], ["8", "9"])

    def test_short_output_is_untouched(self):
        lines = ["a", "b"]
        self.assertEqual(budget(lines, 10), lines)


class ShrinkTest(unittest.TestCase):
    def test_reports_before_and_after(self):
        repeated = "  retrying connection to the database"
        text = f"a\n{repeated}\n{repeated}\n{repeated}\nc\n"
        result, stats = shrink(text)
        self.assertEqual(result, f"a\n{repeated}  (x3)\nc\n")
        self.assertEqual(stats["lines_in"], 5)
        self.assertEqual(stats["lines_out"], 3)
        self.assertLess(stats["bytes_out"], stats["bytes_in"])

    def test_empty_input_is_safe(self):
        result, stats = shrink("")
        self.assertEqual(result, "")
        self.assertEqual(stats["bytes_in"], 0)

    def test_a_real_test_log_gets_smaller_and_keeps_the_failure(self):
        lines = []
        for index in range(40):
            lines.append(f"ok {index} - case {index}")
        lines.append("not ok 41 - the one that failed")
        lines.append('  File "app.py", line 12, in handler')
        lines.append("AssertionError: 1 != 2")
        text = "\n".join(lines) + "\n"
        result, stats = shrink(text, profile="tests")
        self.assertIn("not ok 41 - the one that failed", result)
        self.assertIn("AssertionError: 1 != 2", result)
        self.assertNotIn("ok 1 - case 1", result)
        self.assertLess(stats["bytes_out"] * 4, stats["bytes_in"])


if __name__ == "__main__":
    unittest.main()


class LineSplittingTest(unittest.TestCase):
    def test_progress_line_keeps_last_segment(self):
        from token_shrink.shrink import split_lines
        self.assertEqual(split_lines("a\r 10%\r 50%\r100%\nb\n"), ["100%", "b"])
        self.assertEqual(split_lines("a\r\nb\r\n"), ["a", "b"])

    def test_tiny_max_width_is_clamped(self):
        self.assertEqual(truncate_long_lines(["abcdefgh"], 1), ["a…h"])
