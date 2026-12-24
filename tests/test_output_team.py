import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from timeleft.cli import main


def run_cli(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


def run_cli_checked(*argv):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class FormatModeTest(unittest.TestCase):
    def test_format_renders_period_through_template(self):
        code, out = run_cli(
            "--at",
            "2026-11-09T12:00",
            "--format",
            "{period}: {remaining} left ({percent}%)",
            "day",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "day: 12h 00m left (50.0%)\n")

    def test_format_prints_one_line_per_period_in_order(self):
        code, out = run_cli(
            "--at", "2026-11-09T12:00", "--format", "{period}", "day", "week", "year"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "day\nweek\nyear\n")

    def test_short_format_option_works(self):
        code, out = run_cli(
            "--at", "2026-11-09T12:00", "-F", "{period}={remaining}", "day"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "day=12h 00m\n")

    def test_format_percent_uses_precision(self):
        for precision, expected in (("0", "60"), ("1", "60.4"), ("2", "60.42")):
            with self.subTest(precision=precision):
                code, out = run_cli(
                    "--at",
                    "2026-11-09T14:30",
                    "--precision",
                    precision,
                    "--format",
                    "{percent}",
                    "day",
                )
                self.assertEqual(code, 0)
                self.assertEqual(out, expected + "\n")

    def test_format_percent_left_uses_precision(self):
        code, out = run_cli(
            "--at",
            "2026-11-09T14:30",
            "--precision",
            "2",
            "--format",
            "{percent} {percent_left}",
            "day",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "60.42 39.58\n")

    def test_format_fraction_matches_fraction_mode(self):
        code, template_out = run_cli(
            "--at", "2026-11-09T14:30", "--format", "{fraction}", "day"
        )
        self.assertEqual(code, 0)
        code, flag_out = run_cli("--at", "2026-11-09T14:30", "--fraction", "day")
        self.assertEqual(code, 0)
        self.assertEqual(template_out, flag_out)
        self.assertEqual(template_out, "0.604167\n")

    def test_format_remaining_seconds(self):
        code, out = run_cli(
            "--at", "2026-11-09T14:30", "--format", "{remaining_seconds}", "day"
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "34200\n")

    def test_format_keeps_literal_text_and_escaped_braces(self):
        code, out = run_cli(
            "--at",
            "2026-11-09T12:00",
            "--format",
            "{{{period}}} is {remaining} (100% literal)",
            "day",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "{day} is 12h 00m (100% literal)\n")

    def test_json_takes_over_format(self):
        code, out = run_cli(
            "--at", "2026-11-09T12:00", "--json", "--format", "{period}", "day"
        )
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["periods"][0]["period"], "day")

    def test_json_takes_over_even_a_broken_template(self):
        code, out = run_cli(
            "--at", "2026-11-09T12:00", "--json", "--format", "{bogus", "day"
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["periods"][0]["period"], "day")

    def test_format_is_mutually_exclusive_with_other_value_modes(self):
        conflicts = (
            ("--countdown",),
            ("--percent",),
            ("--percent-left",),
            ("--seconds-left",),
            ("--seconds-elapsed",),
            ("--fraction",),
            ("--elapsed",),
            ("--total",),
            ("--start",),
            ("--end",),
            ("--until", "eod"),
            ("--since", "sod"),
        )
        for extra in conflicts:
            with self.subTest(extra=extra):
                code, _out, err = run_cli_checked(
                    *(("--format", "{period}", "day") + extra)
                )
                self.assertEqual(code, 2)
                self.assertTrue(err.startswith("usage:"))
                self.assertIn("timeleft: error:", err)

    def test_format_exposes_boundaries_and_totals(self):
        code, out = run_cli(
            "--at",
            "2026-11-09T12:00",
            "--format",
            "{start} -> {end} ({elapsed} / {total}, "
            "{elapsed_seconds}/{total_seconds}s)",
            "day",
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            out,
            "2026-11-09T00:00:00 -> 2026-11-10T00:00:00 "
            "(12h 00m / 1d 00h, 43200/86400s)\n",
        )

    def test_format_values_match_the_value_modes(self):
        pairs = (
            ("{start}", "--start"),
            ("{end}", "--end"),
            ("{total}", "--total"),
            ("{elapsed}", "--elapsed"),
            ("{elapsed_seconds}", "--seconds-elapsed"),
            ("{remaining}", "--countdown"),
            ("{remaining_seconds}", "--seconds-left"),
            ("{percent}", "--percent"),
            ("{percent_left}", "--percent-left"),
        )
        for placeholder, flag in pairs:
            with self.subTest(placeholder=placeholder):
                code, template_out = run_cli(
                    "--at", "2026-11-09T14:30", "--format", placeholder, "day"
                )
                self.assertEqual(code, 0)
                code, flag_out = run_cli(
                    "--at", "2026-11-09T14:30", flag, "day"
                )
                self.assertEqual(code, 0)
                if placeholder in ("{percent}", "{percent_left}"):
                    flag_out = flag_out.rstrip("%\n") + "\n"
                self.assertEqual(template_out, flag_out)

    def test_labels_are_rejected_with_format(self):
        code, out, err = run_cli_checked(
            "--at",
            "2026-11-09T12:00",
            "--format",
            "{period}: {remaining}",
            "--labels",
            "day",
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("timeleft: error:", err)
        self.assertIn("--labels", err)
        self.assertIn("--format", err)
        self.assertIn("{period}", err)

    def test_json_takes_over_labels_with_format(self):
        code, out = run_cli(
            "--at",
            "2026-11-09T12:00",
            "--json",
            "--format",
            "{period}",
            "--labels",
            "day",
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["periods"][0]["period"], "day")

    def test_help_lists_the_format_option(self):
        code, out, err = run_cli_checked("--help")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("-F, --format TEMPLATE", out)
        self.assertIn("({percent}%)", out)

    def test_help_option_layout_is_stable(self):
        code, out, err = run_cli_checked("--help")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("-b, --bar-style STYLE", out)
        self.assertIn("-w, --width N|auto", out)

    def test_format_rejects_unknown_placeholder(self):
        code, out, err = run_cli_checked(
            "--at", "2026-11-09T12:00", "--format", "{period} {bogus}", "day"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("timeleft: error:", err)
        self.assertIn("unknown placeholder {bogus}", err)
        self.assertIn("{period}", err)

    def test_format_rejects_malformed_template(self):
        for template in ("{period", "}", "{", "{{}"):
            with self.subTest(template=template):
                code, out, err = run_cli_checked(
                    "--at", "2026-11-09T12:00", "--format", template, "day"
                )
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("timeleft: error:", err)
                self.assertIn("malformed template", err)

    def test_format_rejects_empty_template(self):
        code, out, err = run_cli_checked(
            "--at", "2026-11-09T12:00", "--format", "", "day"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("timeleft: error:", err)
        self.assertIn("must not be empty", err)

    def test_format_rejects_empty_placeholder(self):
        code, out, err = run_cli_checked(
            "--at", "2026-11-09T12:00", "--format", "{}", "day"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("timeleft: error:", err)
        self.assertIn("empty placeholder {}", err)

    def test_format_rejects_invalid_format_spec(self):
        code, out, err = run_cli_checked(
            "--at", "2026-11-09T12:00", "--format", "{percent:.2f}", "day"
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("timeleft: error:", err)
        self.assertIn("invalid template", err)

    def test_format_supports_text_format_specs(self):
        code, out = run_cli(
            "--at",
            "2026-11-09T12:00",
            "--format",
            "{period:>5}|{percent:>6}|{remaining:<7}|",
            "day",
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "  day|  50.0|12h 00m|\n")

    def test_broken_template_fails_before_any_output(self):
        code, out, err = run_cli_checked(
            "--at",
            "2026-11-09T12:00",
            "--format",
            "{period} {bogus}",
            "day",
            "week",
        )
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("timeleft: error:", err)


if __name__ == "__main__":
    unittest.main()
