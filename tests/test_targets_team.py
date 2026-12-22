import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime

from timeleft.cli import main, parse_moment, parse_target


def run_cli(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class MoreNamedDatesTest(unittest.TestCase):
    def test_fixed_day_named_dates(self):
        base = datetime(2026, 1, 1)
        cases = {
            "independence day": datetime(2026, 7, 4),
            "st patrick's day": datetime(2026, 3, 17),
            "st patricks day": datetime(2026, 3, 17),
            "saint patrick's day": datetime(2026, 3, 17),
            "earth day": datetime(2026, 4, 22),
            "cinco de mayo": datetime(2026, 5, 5),
            "groundhog day": datetime(2026, 2, 2),
            "guy fawkes day": datetime(2026, 11, 5),
            "guy fawkes night": datetime(2026, 11, 5),
            "bonfire night": datetime(2026, 11, 5),
            "bastille day": datetime(2026, 7, 14),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_short_aliases(self):
        base = datetime(2026, 6, 10)
        cases = {
            "new year's": datetime(2027, 1, 1),
            "new years": datetime(2027, 1, 1),
            "valentine's": datetime(2027, 2, 14),
            "valentines": datetime(2027, 2, 14),
            "xmas eve": datetime(2026, 12, 24),
            "nye": datetime(2026, 12, 31),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_aliases_roll_forward_and_take_a_clock(self):
        base = datetime(2026, 12, 26)
        self.assertEqual(parse_moment("nye", now=base), datetime(2026, 12, 31))
        self.assertEqual(parse_moment("independence day", now=base), datetime(2027, 7, 4))
        self.assertEqual(
            parse_target("independence day at noon", base), datetime(2027, 7, 4, 12, 0)
        )
        self.assertEqual(
            parse_target("the st patrick's day at 9am", base),
            datetime(2027, 3, 17, 9, 0),
        )

    def test_named_date_through_cli(self):
        code, out = run_cli(
            "--at", "2026-11-09T12:00", "--until", "independence day"
        )
        self.assertEqual(code, 0)
        self.assertRegex(out.strip(), r"^\d+d \d+h$")


class SpelledDayOfMonthTest(unittest.TestCase):
    def test_spelled_ordinal_of_a_month(self):
        base = datetime(2026, 6, 10, 12, 0)
        cases = {
            "the first of May": datetime(2027, 5, 1),
            "first of may": datetime(2027, 5, 1),
            "second of january": datetime(2027, 1, 2),
            "third of march": datetime(2027, 3, 3),
            "the twenty first of june": datetime(2026, 6, 21),
            "twenty fifth of december": datetime(2026, 12, 25),
            "twenty-fifth of december": datetime(2026, 12, 25),
            "the thirty first of december": datetime(2026, 12, 31),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_spelled_ordinal_takes_a_year_and_a_clock(self):
        base = datetime(2026, 6, 10, 12, 0)
        self.assertEqual(
            parse_moment("first of may 2027", now=base), datetime(2027, 5, 1)
        )
        self.assertEqual(
            parse_target("first of may at noon", base), datetime(2027, 5, 1, 12, 0)
        )
        self.assertEqual(
            parse_target("twenty fifth of december at 5pm", base),
            datetime(2026, 12, 25, 17, 0),
        )

    def test_spelled_ordinal_rejects_impossible_days_and_months(self):
        base = datetime(2026, 6, 10, 12, 0)
        with self.assertRaises(ValueError):
            parse_moment("thirty second of may", now=base)
        with self.assertRaises(ValueError):
            parse_moment("first of notamonth", now=base)
        with self.assertRaises(ValueError):
            parse_moment("thirty first of april", now=base)


class ClockInDaypartTest(unittest.TestCase):
    def test_clock_hour_with_a_named_half_of_day(self):
        base = datetime(2026, 6, 10, 14, 30)
        cases = {
            "9 in the morning": datetime(2026, 6, 10, 9, 0),
            "nine in the morning": datetime(2026, 6, 10, 9, 0),
            "9:30 in the evening": datetime(2026, 6, 10, 21, 30),
            "7 in the afternoon": datetime(2026, 6, 10, 19, 0),
            "10 at night": datetime(2026, 6, 10, 22, 0),
            "12 in the morning": datetime(2026, 6, 10, 0, 0),
            "12 in the afternoon": datetime(2026, 6, 10, 12, 0),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_target(text, base), expected)

    def test_clock_in_daypart_combines_with_a_day_anchor(self):
        base = datetime(2026, 6, 10, 14, 30)
        cases = {
            "tomorrow at 9 in the morning": datetime(2026, 6, 11, 9, 0),
            "tomorrow 9 in the morning": datetime(2026, 6, 11, 9, 0),
            "9 in the morning tomorrow": datetime(2026, 6, 11, 9, 0),
            "next friday at 7 in the evening": datetime(2026, 6, 12, 19, 0),
            "tomorrow 10 at night": datetime(2026, 6, 11, 22, 0),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_target(text, base), expected)

    def test_existing_daypart_forms_still_work(self):
        base = datetime(2026, 6, 10, 14, 30)
        cases = {
            "tomorrow morning": datetime(2026, 6, 11, 9, 0),
            "tomorrow night": datetime(2026, 6, 11, 22, 0),
            "friday night": datetime(2026, 6, 12, 22, 0),
            "tomorrow at 9": datetime(2026, 6, 11, 9, 0),
            "tomorrow at noon": datetime(2026, 6, 11, 12, 0),
            "tomorrow morning at 7": datetime(2026, 6, 11, 7, 0),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_target(text, base), expected)

    def test_clock_in_daypart_rejects_bad_hours_and_minutes(self):
        base = datetime(2026, 6, 10, 14, 30)
        for text in ("0 in the morning", "13 in the morning", "9:75 in the morning"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_target(text, base)


class SpelledShiftedMonthTest(unittest.TestCase):
    def test_spelled_ordinal_of_a_shifted_month(self):
        base = datetime(2026, 6, 10, 12, 0)
        cases = {
            "first of next month": datetime(2026, 7, 1),
            "the first of next month": datetime(2026, 7, 1),
            "first of last month": datetime(2026, 5, 1),
            "twenty fifth of this month": datetime(2026, 6, 25),
            "next month's first": datetime(2026, 7, 1),
            "next month's twenty fifth": datetime(2026, 7, 25),
            "last month's first": datetime(2026, 5, 1),
            "this month's first": datetime(2026, 6, 1),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_moment(text, now=base), expected)

    def test_spelled_shifted_month_takes_a_clock_and_checks_the_month(self):
        base = datetime(2026, 6, 10, 12, 0)
        self.assertEqual(
            parse_target("the first of next month at noon", base),
            datetime(2026, 7, 1, 12, 0),
        )
        self.assertEqual(
            parse_target("next month's twenty fifth at 5pm", base),
            datetime(2026, 7, 25, 17, 0),
        )
        with self.assertRaises(ValueError):
            parse_moment("thirty first of next month", now=datetime(2026, 1, 15))


class DayAfterBeforeNamedDateTest(unittest.TestCase):
    def test_day_after_and_before_a_named_date(self):
        base = datetime(2026, 6, 10, 12, 0)
        cases = {
            "day after christmas": datetime(2026, 12, 26),
            "the day after christmas": datetime(2026, 12, 26),
            "day before christmas": datetime(2026, 12, 24),
            "the day before christmas": datetime(2026, 12, 24),
            "day after halloween": datetime(2026, 11, 1),
            "day after new year's": datetime(2027, 1, 2),
            "day after independence day": datetime(2026, 7, 5),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_target(text, base), expected)

    def test_day_after_before_takes_a_clock_time(self):
        base = datetime(2026, 6, 10, 12, 0)
        self.assertEqual(
            parse_target("day after christmas at noon", base),
            datetime(2026, 12, 26, 12, 0),
        )
        self.assertEqual(
            parse_target("the day before christmas at 9am", base),
            datetime(2026, 12, 24, 9, 0),
        )

    def test_relative_day_phrases_keep_their_meaning(self):
        base = datetime(2026, 6, 10, 12, 0)
        self.assertEqual(
            parse_target("the day after the day after tomorrow", base),
            datetime(2026, 6, 13),
        )
        self.assertEqual(
            parse_target("day after tomorrow at 9am", base),
            datetime(2026, 6, 12, 9, 0),
        )
        with self.assertRaises(ValueError):
            parse_target("day after not-a-date", base)
