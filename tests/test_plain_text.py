import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from PIL import ImageOps

from main import ROOT, open_image, recognize


class PlainTextTests(unittest.TestCase):
    image = ROOT / "tests/fixtures/chinese.png"

    def test_vision_only_sorts_rows_and_preserves_literal_markup(self):
        lines = [
            {"text": r"**literal** \larr", "box": [10, 50, 180, 72]},
            {"text": "$12.50", "box": [125, 8, 225, 26]},
            {"text": "总额", "box": [10, 12, 90, 30]},
            {"text": "$x^2$", "box": [10, 90, 80, 110]},
        ]
        progress = []
        with patch("texo.chinese.recognize_text", return_value=lines) as vision, \
                patch.dict(sys.modules, {"texo.mixed": None, "texo.detection": None, "torch": None, "cv2": None}), \
                patch("main.load_model", side_effect=AssertionError("unexpected model load")):
            text = recognize(self.image, ROOT / "missing-model", "text",
                             progress=lambda value, label: progress.append(value))
        vision.assert_called_once()
        self.assertEqual(text, "总额 $12.50\n**literal** \\larr\n$x^2$")
        self.assertEqual(progress[0], 0)
        self.assertEqual(progress[-1], 1)
        self.assertEqual(progress, sorted(progress))

    def test_empty_or_failed_vision_never_falls_back_to_math(self):
        for outcome, error, message in (([], ValueError, "未识别出文字"),
                                        ([{"text": "  ", "box": [0, 0, 30, 30]}], ValueError, "未识别出文字"),
                                        (RuntimeError("Vision unavailable"), RuntimeError, "Vision unavailable")):
            with self.subTest(outcome=outcome), patch("texo.chinese.recognize_text", side_effect=[outcome]):
                progress = []
                with self.assertRaisesRegex(error, message):
                    recognize(self.image, mode="text", progress=lambda value, label: progress.append(value))
                self.assertNotIn(1, progress)

    @unittest.skipUnless(sys.platform == "darwin" and os.environ.get("TEXO_TEST_GUI") == "1", "requires Vision")
    def test_real_cli_and_dark_image_match_without_formula_weights(self):
        expected = ("中文识别测试：这是一个离线文字识别工具。\n"
                    "请核对公式中的上下标、箭头和粗体。\n"
                    "Privacy 与效用：准确率 98.5%，损失为 0.125。")
        output = subprocess.run([sys.executable, str(ROOT / "main.py"), "--mode", "text",
                                 "--model", str(ROOT / "missing-model"), str(self.image)],
                                capture_output=True, timeout=270, check=True)
        self.assertEqual(output.stdout, expected.encode())
        self.assertEqual(recognize(ImageOps.invert(open_image(self.image)), mode="text"), expected)


if __name__ == "__main__":
    unittest.main()
