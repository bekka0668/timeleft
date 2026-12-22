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
