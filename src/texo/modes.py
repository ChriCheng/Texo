"""Stable ordering shared with the macOS recognition preference and menu tags 20–22."""

MODE_KEYS = ("mixed", "formula", "text")
MODE_LABELS = ("中文与公式", "公式", "纯文字")
RESULT_TITLES = {"mixed": "Markdown（中文与公式）", "formula": "LaTeX", "text": "纯文字"}


def format_enabled(next_mode, result_mode, has_result):
    """Allow preselection without reinterpreting a previously recognized image."""
    if next_mode == "text":
        return False
    return next_mode == "formula" or not has_result or result_mode == "formula"
