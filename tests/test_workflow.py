from pathlib import Path
import subprocess
import sys
import unittest

from main import ROOT, format_result


class CopyFormatTests(unittest.TestCase):
    def test_reformatting_replaces_one_complete_wrapper_and_preserves_escapes(self):
        for body in (r"\frac{x}{y}", r"\text{cost \$5}", r"\begin{aligned}a&=b\\[2pt]x&=y\end{aligned}"):
            for source in (body, "$" + body + "$", "$$" + body + "$$", r"\(" + body + r"\)", "\\[\n" + body + "\n\\]"):
                for delimiter in ("", "$", "$$"):
                    with self.subTest(source=source, delimiter=delimiter):
                        expected = delimiter + body + delimiter
                        self.assertEqual(format_result(source, delimiter), expected)
                        self.assertEqual(format_result(expected, delimiter), expected)

    def test_prose_multiple_formulas_and_unmatched_markers_are_not_wrapped(self):
        for source in ("前 $x$ 后", "$x$ $y$", "$$x$$\n\n$$y$$", r"\(x\) 和 \(y\)", r"$x\$", r"\[x\)", "$"):
            with self.subTest(source=source):
                self.assertEqual(format_result(source, "$$"), source)

    def test_empty_math_never_creates_markers(self):
        for text in ("", "  ", "$$", "$$$$", r"\(\)", r"\[ \]"):
            with self.subTest(text=text):
                self.assertEqual(format_result(text, "$"), "")

    def test_three_copy_formats_have_no_trailing_newline(self):
        for delimiter, expected in (("", "x^2"), ("$", "$x^2$"), ("$$", "$$x^2$$")):
            with self.subTest(delimiter=delimiter):
                self.assertEqual(format_result("x^2\n", delimiter), expected)

    @unittest.skipUnless((ROOT / "model/model.safetensors").is_file(), "download model first")
    def test_cli_output_has_no_trailing_newline(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), str(ROOT / "tests/fixtures/simple.png")],
            capture_output=True, check=True,
        )
        self.assertFalse(result.stdout.endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
