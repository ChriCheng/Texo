import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).with_name("vision.swift")
_SCRIPT_BOUNDARY = re.compile(r"[\u4e00-\u9fff][a-zA-Z0-9]|[a-zA-Z0-9][\u4e00-\u9fff]")


def _native_helper():
    directory = ROOT / ".local" / "bin"
    binary = directory / "texo-vision"
    if binary.is_file() and binary.stat().st_mtime_ns >= SOURCE.stat().st_mtime_ns:
        return binary
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vision-build-", dir=directory) as build:
        temporary = Path(build) / "texo-vision"
        try:
            result = subprocess.run(
                ["/usr/bin/xcrun", "swiftc", str(SOURCE), "-module-cache-path", str(ROOT / ".local" / "swift-cache"), "-o", str(temporary)],
                capture_output=True, text=True, timeout=240,
            )
        except FileNotFoundError as error:
            raise RuntimeError("中文识别需要 Apple 命令行工具，请运行 xcode-select --install 后重试。") from error
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("首次准备中文识别工具超时，请稍后重试。") from error
        if result.returncode:
            raise RuntimeError(f"无法准备中文识别工具，请检查 Apple 命令行工具：{result.stderr.strip()[-1200:]}")
        os.replace(temporary, binary)
    return binary


def _pixel_box(box, size):
    if len(box) != 4 or not all(isinstance(value, (int, float)) and math.isfinite(value) for value in box):
        raise ValueError("无效的文字坐标")
    x, y, width, height = box
    if width < 0 or height < 0:
        raise ValueError("无效的文字坐标")
    image_width, image_height = size
    values = (x * image_width, (1 - y - height) * image_height, (x + width) * image_width, (1 - y) * image_height)
    return [max(0, min(limit, round(value))) for value, limit in zip(values, (image_width, image_height, image_width, image_height))]


def _restore_word_spaces(image, line):
    """Vision sometimes drops a visible space where Chinese and Latin scripts meet."""
    chars = line["chars"]
    if not _SCRIPT_BOUNDARY.search(line["text"]) or "".join(c["text"] for c in chars) != line["text"]:
        return
    spaced = []
    for char in chars:
        if spaced and _SCRIPT_BOUNDARY.fullmatch(spaced[-1]["text"] + char["text"]):
            a, b = spaced[-1]["box"], char["box"]
            top, bottom = max(a[1], b[1]), min(a[3], b[3])
            height = bottom - top
            if height >= 8 and a[0] < a[2] < b[2] and a[0] < b[0] < b[2]:
                # Look for actual whitespace between the ink, not a gap between
                # adjacent Vision boxes (they often touch or overlap).
                cut = (a[2] + b[0]) // 2
                ink = image.crop((a[0], top, b[2], bottom)).convert("L").point(lambda p: 255 if p < 160 else 0)
                left = ink.crop((0, 0, cut - a[0], height)).getbbox()
                right = ink.crop((cut - a[0], 0, ink.width, height)).getbbox()
                if left and right and cut + right[0] - (a[0] + left[2]) >= 0.30 * height:
                    spaced.append({"text": " ", "box": [a[0] + left[2], top, cut + right[0], bottom]})
        spaced.append(char)
    line["chars"] = spaced
    line["text"] = "".join(c["text"] for c in spaced)


def recognize_text(image):
    """Return Vision lines and source-ordered character boxes in PIL pixel coordinates."""
    if sys.platform != "darwin":
        raise RuntimeError("中文识别目前仅支持 macOS 13 或更新版本。")
    binary = _native_helper()
    with tempfile.TemporaryDirectory(prefix="texo-text-") as directory:
        path = Path(directory) / "image.png"
        image.save(path, "PNG")
        try:
            result = subprocess.run([str(binary), str(path)], capture_output=True, text=True, timeout=30)
        except (FileNotFoundError, PermissionError) as error:
            raise RuntimeError("无法启动中文识别工具，请重启 Texo 后重试。") from error
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("中文识别超时，请裁剪成更小的图片后重试。") from error
    if result.returncode:
        raise RuntimeError(f"中文识别失败：{result.stderr.strip()[-1200:] or 'Vision 无法读取图片，请重启 Texo 后重试。'}")
    try:
        lines = json.loads(result.stdout)
        if not isinstance(lines, list):
            raise ValueError("无效的识别结果")
        for line in lines:
            if not isinstance(line["text"], str):
                raise ValueError("无效的识别文字")
            line["box"] = _pixel_box(line["box"], image.size)
            for character in line["chars"]:
                if not isinstance(character["text"], str):
                    raise ValueError("无效的识别文字")
                character["box"] = _pixel_box(character["box"], image.size)
            _restore_word_spaces(image, line)
        return lines
    except (ValueError, KeyError, TypeError) as error:
        raise RuntimeError("中文识别返回了无效结果，请重试。") from error


def same_line(a, b):
    overlap = min(a[3], b[3]) - max(a[1], b[1])
    return overlap > 0.5 * min(a[3] - a[1], b[3] - b[1])


def nearest_text_row(rows, box):
    return min(
        (row for row in rows if row[0]["type"] == "text" and same_line(box, row[0]["box"])),
        key=lambda row: abs(row[0]["box"][1] + row[0]["box"][3] - box[1] - box[3]),
        default=None,
    )


def text_rows(lines):
    """Group single-column Vision fragments in top-to-bottom reading order."""
    rows = []
    for line in sorted(lines, key=lambda line: line["box"][1]):
        part = {**line, "type": "text"}
        row = nearest_text_row(rows, part["box"])
        if row is None:
            rows.append([part])
        else:
            row.append(part)
    return rows


def recognize_plain_text(image, progress=None):
    """Read the entire image as literal text, without detecting or decoding math."""
    if progress:
        progress(0, "正在识别文字…")
    lines = recognize_text(image)
    if progress:
        progress(0.5, "正在整理文字顺序…")
    rows = text_rows(line for line in lines if line["text"].strip())
    result = "\n".join(
        " ".join(part["text"].strip() for part in sorted(row, key=lambda part: part["box"][0]))
        for row in rows
    )
    if not result:
        raise ValueError("未识别出文字，请检查图片并重新裁剪。")
    if progress:
        progress(1, "纯文字识别完成")
    return result
