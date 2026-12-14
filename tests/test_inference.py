from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageOps

from main import ROOT, recognize


class InferenceTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / "model/model.safetensors").is_file(), "download model first")
    def test_dim_paper_is_not_inverted_and_white_transparent_ink_is_not_erased(self):
        paper = ROOT / "data/dataset/simple/images/0000041.png"
        self.assertEqual("".join(recognize(paper).split()), r"(3)y=\frac{1}{4}")
        with Image.open(ROOT / "tests/fixtures/simple.png") as source:
            white_ink = Image.new("RGBA", source.size, "white")
            white_ink.putalpha(ImageOps.invert(source.convert("L")))
        self.assertEqual("".join(recognize(white_ink).split()), "x^{2}+y^{2}=z^{2}")

    @unittest.skipUnless((ROOT / "model/model.safetensors").is_file(), "download model first")
    def test_dark_formula_with_and_without_margins_matches_light_source(self):
        with Image.open(ROOT / "tests/fixtures/simple.png") as source:
            dark = ImageOps.invert(source.convert("RGB"))
        for image in (dark, ImageOps.expand(dark, 40, "black")):
            with self.subTest(size=image.size):
                before = image.tobytes()
                self.assertEqual("".join(recognize(image).split()), "x^{2}+y^{2}=z^{2}")
                self.assertEqual(image.tobytes(), before)

    def test_blank_image_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "blank.png"
            Image.new("RGB", (100, 40), "white").save(path)
            with self.assertRaisesRegex(ValueError, "空白"):
                recognize(path)

    @unittest.skipUnless((ROOT / "model/model.safetensors").is_file(), "download model first")
    def test_real_formula_and_transparent_background(self):
        path = ROOT / "tests/fixtures/simple.png"
        expected = "x^{2}+y^{2}=z^{2}"
        progress = []
        self.assertEqual("".join(recognize(path, progress=lambda value, label: progress.append(value)).split()), expected)
        self.assertEqual(progress, [0, 1 / 3, 2 / 3, 1])
        with Image.open(path) as source:
            pixel = source.getpixel((0, 0))
            self.assertEqual("".join(recognize(source).split()), expected)
            self.assertEqual(source.getpixel((0, 0)), pixel)
        with tempfile.TemporaryDirectory() as directory:
            transparent_path = Path(directory) / "transparent.png"
            with Image.open(path) as source:
                image = Image.new("RGBA", source.size, (0, 0, 0, 0))
                image.putalpha(source.convert("L").point(lambda value: 255 - value))
                image.save(transparent_path)
            self.assertEqual("".join(recognize(transparent_path).split()), expected)


if __name__ == "__main__":
    unittest.main()
