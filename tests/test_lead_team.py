import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from unittest import mock

from timeleft.cli import main, parse_clock_time, parse_moment, parse_watch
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


class HalfOfDayClockTest(unittest.TestCase):
    def test_twelve_at_night_is_midnight(self):
        self.assertEqual(parse_clock_time("12 at night"), (0, 0, 0))
        self.assertEqual(parse_clock_time("12 in the morning"), (0, 0, 0))

    def test_twelve_in_the_afternoon_and_evening_is_noon(self):
        self.assertEqual(parse_clock_time("12 in the afternoon"), (12, 0, 0))
        self.assertEqual(parse_clock_time("12 in the evening"), (12, 0, 0))

    def test_other_hours_keep_their_half_of_day(self):
        self.assertEqual(parse_clock_time("9 in the morning"), (9, 0, 0))
        self.assertEqual(parse_clock_time("9 at night"), (21, 0, 0))
        self.assertEqual(parse_clock_time("3:15 in the afternoon"), (15, 15, 0))


class ClockPhraseHalfOfDayTest(unittest.TestCase):
    def test_half_past_in_the_afternoon(self):
        self.assertEqual(parse_clock_time("half past 3 in the afternoon"), (15, 30, 0))

    def test_quarter_to_in_the_evening(self):
        self.assertEqual(parse_clock_time("quarter to 5 in the evening"), (16, 45, 0))

    def test_past_at_night(self):
        self.assertEqual(parse_clock_time("10 to 5 at night"), (16, 50, 0))

    def test_midnight_phrase_in_the_morning(self):
        self.assertEqual(parse_clock_time("quarter past 12 in the morning"), (0, 15, 0))
        self.assertEqual(parse_clock_time("quarter to 12 at night"), (23, 45, 0))

    def test_marker_still_wins_without_daypart(self):
        self.assertEqual(parse_clock_time("quarter past 4pm"), (16, 15, 0))
        self.assertEqual(parse_clock_time("half past 3"), (3, 30, 0))

    def test_day_anchor_with_qualified_phrase(self):
        self.assertEqual(
            parse_moment("tomorrow half past 3 in the afternoon", now=None).hour, 15
        )


class SignedLongOffsetTest(unittest.TestCase):
    def test_signed_spelled_offsets(self):
        base = datetime(2026, 11, 9, 12, 0)
        cases = {
            "+2 days": datetime(2026, 11, 11, 12, 0),
            "-2 days": datetime(2026, 11, 7, 12, 0),
            "+1 week": datetime(2026, 11, 16, 12, 0),
            "-90 minutes": datetime(2026, 11, 9, 10, 30),
            "+1.5 hours": datetime(2026, 11, 9, 13, 30),
            "+3 fortnights": datetime(2026, 12, 21, 12, 0),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_signed_spelled_offset_contradictions_are_rejected(self):
        base = datetime(2026, 11, 9, 12, 0)
        for text in ("+2 days ago", "-2 days ago", "+in 2 days", "-in 2 days"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_moment(text, now=base)

    def test_signed_spelled_offset_through_the_cli(self):
        code, out, _ = run_cli("--at", "-2 days", "--plain", "day")
        self.assertEqual(code, 0)
        self.assertIn("left", out)


class MonthDayRolloverTest(unittest.TestCase):
    def test_bare_leap_day_moves_to_the_next_leap_year(self):
        base = datetime(2026, 11, 9, 12, 0)
        self.assertEqual(parse_moment("feb 29", now=base), datetime(2028, 2, 29))
        self.assertEqual(parse_moment("29 feb", now=base), datetime(2028, 2, 29))
        self.assertEqual(
            parse_moment("the twenty ninth of february", now=base),
            datetime(2028, 2, 29),
        )
        self.assertEqual(parse_moment("feb 29", now=datetime(2028, 3, 1)), datetime(2032, 2, 29))

    def test_explicit_leap_day_year_is_respected(self):
        base = datetime(2026, 11, 9, 12, 0)
        self.assertEqual(parse_moment("feb 29 2028", now=base), datetime(2028, 2, 29))
        self.assertEqual(
            parse_moment("29th of february 2028", now=base), datetime(2028, 2, 29)
        )

    def test_impossible_month_day_reports_the_month(self):
        base = datetime(2026, 11, 9, 12, 0)
        for text, month in (("feb 30", "February"), ("apr 31", "April")):
            with self.subTest(text=text):
                with self.assertRaises(ValueError) as caught:
                    parse_moment(text, now=base)
                self.assertIn("does not exist in %s" % month, str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            parse_moment("feb 29 2027", now=base)
        self.assertIn("does not exist in February 2027", str(caught.exception))

    def test_ordinary_month_days_still_roll_into_next_year(self):
        base = datetime(2026, 11, 9, 12, 0)
        self.assertEqual(parse_moment("jan 5", now=base), datetime(2027, 1, 5))
        self.assertEqual(parse_moment("dec 25", now=base), datetime(2026, 12, 25))


class TheDayMonthPhraseTest(unittest.TestCase):
    def test_leading_the_before_a_numeric_day(self):
        base = datetime(2026, 11, 9, 12, 0)
        cases = {
            "the 25th of december": datetime(2026, 12, 25),
            "the 25th december": datetime(2026, 12, 25),
            "the 25 of december": datetime(2026, 12, 25),
            "the 3rd of may": datetime(2027, 5, 3),
            "the 29th of february": datetime(2028, 2, 29),
            "the 25th of december 2027": datetime(2027, 12, 25),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_leading_the_with_a_clock_time(self):
        base = datetime(2026, 11, 9, 12, 0)
        self.assertEqual(
            parse_moment("the 25th of december at 9am", now=base),
            datetime(2026, 12, 25, 9, 0),
        )


class CommaBeforeClockTest(unittest.TestCase):
    def test_comma_between_day_and_clock(self):
        base = datetime(2026, 11, 9, 12, 0)
        cases = {
            "monday, 9am": datetime(2026, 11, 9, 9, 0),
            "tomorrow, 9am": datetime(2026, 11, 10, 9, 0),
            "friday, noon": datetime(2026, 11, 13, 12, 0),
            "next friday, 9am": datetime(2026, 11, 13, 9, 0),
            "tomorrow, morning": datetime(2026, 11, 10, 9, 0),
            "yesterday, 23:30": datetime(2026, 11, 8, 23, 30),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)


class WeekdayOfPeriodTest(unittest.TestCase):
    def test_the_before_the_period_is_optional(self):
        base = datetime(2026, 11, 9, 12, 0)
        cases = {
            "last friday of the month": datetime(2026, 11, 27),
            "first monday of the month": datetime(2026, 11, 2),
            "last friday of the year": datetime(2026, 12, 25),
            "first monday of the year": datetime(2026, 1, 5),
            "last friday of the next month": datetime(2026, 12, 25),
            "first monday of the last year": datetime(2025, 1, 6),
            "second tuesday of next month": datetime(2026, 12, 8),
            "fifth friday of next year": datetime(2027, 1, 29),
            "first monday of next month at 9am": datetime(2026, 12, 7, 9, 0),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_a_missing_weekday_is_an_error(self):
        base = datetime(2026, 11, 9, 12, 0)
        with self.assertRaises(ValueError) as caught:
            parse_moment("fifth friday of next month", now=base)
        self.assertIn("does not occur in December 2026", str(caught.exception))


class WeekdayOfExplicitYearTest(unittest.TestCase):
    def test_explicit_year_picks_january_or_december(self):
        base = datetime(2026, 11, 9, 12, 0)
        cases = {
            "first monday of 2027": datetime(2027, 1, 4),
            "second tuesday of 2027": datetime(2027, 1, 12),
            "last friday of 2027": datetime(2027, 12, 31),
            "first monday of 2026": datetime(2026, 1, 5),
            "last friday of 2026": datetime(2026, 12, 25),
            "first monday of 2027 at 9am": datetime(2027, 1, 4, 9, 0),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)


class WeekdayHolidayTest(unittest.TestCase):
    def test_moving_holidays_resolve_to_the_next_occurrence(self):
        base = datetime(2026, 11, 9, 12, 0)
        cases = {
            "thanksgiving": datetime(2026, 11, 26),
            "thanksgiving day": datetime(2026, 11, 26),
            "memorial day": datetime(2027, 5, 31),
            "labor day": datetime(2027, 9, 6),
            "labour day": datetime(2027, 9, 6),
            "mother's day": datetime(2027, 5, 9),
            "mothers day": datetime(2027, 5, 9),
            "father's day": datetime(2027, 6, 20),
            "columbus day": datetime(2027, 10, 11),
            "indigenous peoples day": datetime(2027, 10, 11),
            "martin luther king day": datetime(2027, 1, 18),
            "mlk day": datetime(2027, 1, 18),
            "presidents day": datetime(2027, 2, 15),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_holiday_on_today_stays_today_and_takes_a_clock(self):
        base = datetime(2026, 11, 26, 12, 0)
        self.assertEqual(parse_moment("thanksgiving", now=base), datetime(2026, 11, 26))
        self.assertEqual(
            parse_moment("thanksgiving at 9am", now=datetime(2026, 11, 9, 12, 0)),
            datetime(2026, 11, 26, 9, 0),
        )
