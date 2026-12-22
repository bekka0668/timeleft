import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from timeleft.cli import main, parse_watch
from argparse import ArgumentTypeError


def run_cli(*argv):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class WatchCountTest(unittest.TestCase):
    def test_count_stops_watch_after_the_requested_frames(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch(
            "timeleft.cli.time.sleep"
        ) as sleep:
            code = main(
                ["--at", "2026-11-09T12:00", "--plain", "--watch", "5", "--count", "3", "day"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().count("left"), 3)
        self.assertEqual(sleep.call_count, 2)

    def test_count_one_draws_a_single_frame_without_sleeping(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch(
            "timeleft.cli.time.sleep"
        ) as sleep:
            code = main(
                ["--at", "2026-11-09T12:00", "--plain", "--watch", "5", "--count", "1", "day"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().count("left"), 1)
        sleep.assert_not_called()

    def test_count_works_with_until(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("timeleft.cli.time.sleep"):
            code = main(
                [
                    "--at", "2026-11-09T12:00", "--until", "2026-11-09T13:00",
                    "--watch", "1", "--count", "2",
                ]
            )
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), "1h 00m\n1h 00m\n")

    def test_count_requires_watch(self):
        with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
            run_cli("--count", "2", "day")
        self.assertEqual(caught.exception.code, 2)

    def test_count_must_be_a_positive_integer(self):
        for value in ("0", "-1", "abc"):
            with self.subTest(value=value):
                with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
                    run_cli("--watch", "1", "--count", value, "day")
                self.assertEqual(caught.exception.code, 2)


class CompoundWatchIntervalTest(unittest.TestCase):
    def test_compound_intervals_add_up(self):
        for text, seconds in (
            ("1m30s", 90.0),
            ("1h2m3s", 3723.0),
            ("1m 30s", 90.0),
            ("1h30m", 5400.0),
        ):
            with self.subTest(text=text):
                self.assertEqual(parse_watch(text), seconds)

    def test_compound_interval_is_passed_to_sleep(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch("timeleft.cli.time.sleep") as sleep:
            code = main(
                ["--at", "2026-11-09T12:00", "--plain", "--watch", "1m30s", "--count", "2", "day"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(sleep.call_args_list, [mock.call(90.0)])

    def test_bad_compound_intervals_are_rejected(self):
        for value in ("1m30", "m30s", "1m30x", "1m 30s 5", "1m30s5", "1m-30s", "30sx", "1m 30"):
            with self.subTest(value=value):
                with self.assertRaises(ArgumentTypeError):
                    parse_watch(value)

    def test_fractional_compound_interval(self):
        self.assertEqual(parse_watch("1.5h"), 5400.0)
        self.assertEqual(parse_watch("0.5m30s"), 60.0)
