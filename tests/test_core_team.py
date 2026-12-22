import io
import unittest
from contextlib import redirect_stdout

from timeleft.cli import build_parser, main
from timeleft.core import BAR_STYLES, render_bar

NEW_STYLES = {
    "diamonds": ("\u25c6", "\u25c7"),
    "arrows": ("\u25b6", "\u25b7"),
    "squares": ("\u25a0", "\u25a1"),
    "triangles": ("\u25b2", "\u25b3"),
    "plus": ("\u271a", "\u2715"),
    "hearts": ("\u2665", "\u2661"),
}


class NewBarStylesTest(unittest.TestCase):
    def test_new_styles_have_distinct_fill_and_empty_characters(self):
        for style, (fill, empty) in NEW_STYLES.items():
            with self.subTest(style=style):
                self.assertEqual(BAR_STYLES[style], (fill, empty))
                self.assertNotEqual(fill, empty)

    def test_empty_bar(self):
        for style, (fill, empty) in NEW_STYLES.items():
            with self.subTest(style=style):
                self.assertEqual(render_bar(0.0, 4, style), empty * 4)

    def test_half_bar(self):
        for style, (fill, empty) in NEW_STYLES.items():
            with self.subTest(style=style):
                self.assertEqual(render_bar(0.5, 4, style), fill * 2 + empty * 2)

    def test_full_bar(self):
        for style, (fill, empty) in NEW_STYLES.items():
            with self.subTest(style=style):
                self.assertEqual(render_bar(1.0, 4, style), fill * 4)

    def test_unknown_style_is_rejected_with_the_available_choices(self):
        with self.assertRaises(ValueError) as caught:
            render_bar(0.5, 4, "frog")
        message = str(caught.exception)
        self.assertIn("unknown bar style 'frog'", message)
        for style in BAR_STYLES:
            with self.subTest(style=style):
                self.assertIn(style, message)


class NewBarStyleCliTest(unittest.TestCase):
    def test_bar_style_option_accepts_each_new_style(self):
        for style, (fill, empty) in NEW_STYLES.items():
            with self.subTest(style=style):
                out = io.StringIO()
                with redirect_stdout(out):
                    code = main(
                        [
                            "--at",
                            "2026-11-09T12:00",
                            "--width",
                            "10",
                            "--bar-style",
                            style,
                            "day",
                        ]
                    )
                self.assertEqual(code, 0)
                self.assertIn(fill * 5 + empty * 5, out.getvalue())

    def test_help_lists_each_new_style(self):
        help_text = build_parser().format_help()
        for style in NEW_STYLES:
            with self.subTest(style=style):
                self.assertIn(style, help_text)


if __name__ == "__main__":
    unittest.main()
