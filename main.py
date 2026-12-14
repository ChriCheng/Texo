import argparse
from functools import lru_cache
import os
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from texo.latex import DELIMITERS, FORMAT_LABELS, format_result, normalize_latex, single_formula
from texo.modes import MODE_KEYS, MODE_LABELS, RESULT_TITLES, format_enabled


@lru_cache(maxsize=1)
def load_model(model_dir):
    if not (model_dir / "model.safetensors").is_file():
        raise FileNotFoundError("模型未下载。请先运行 python scripts/python/hf_hub.py pull")
    os.environ["NO_ALBUMENTATIONS_UPDATE"] = "1"
    import torch
    from transformers import AutoTokenizer, VisionEncoderDecoderModel
    import texo.utils.config  # Register Texo's custom encoder before loading weights.
    from texo.data.processor import EvalMERImageProcessor

    torch.set_num_threads(min(4, torch.get_num_threads()))
    model = VisionEncoderDecoderModel.from_pretrained(model_dir, local_files_only=True).eval()
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    return model, tokenizer, EvalMERImageProcessor()


def open_image(source):
    from PIL import Image, ImageOps, ImageStat

    with (source.copy() if isinstance(source, Image.Image) else Image.open(source)) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGBA")
        alpha = image.getchannel("A")
        low, high = alpha.getextrema()
        if low == 255:
            return image.convert("RGB")
        # White equations exported as transparent PNGs disappear on white.
        light_ink = high > 0 and ImageStat.Stat(image.convert("L"), mask=alpha).extrema[0][0] > 180
        background = Image.new("RGBA", image.size, "black" if light_ink else "white")
        return Image.alpha_composite(background, image).convert("RGB")


def recognize(image_path, model_dir=ROOT / "model", mode="formula", progress=None):
    from PIL import ImageOps, ImageStat

    image = open_image(image_path)
    gray = image.convert("L")
    low, high = gray.getextrema()
    if low == high:
        raise ValueError("图片为空白，请选择包含文字或公式的图片。")
    # Both the detector and the formula model expect dark ink on a light page.
    # Change only the OCR copy, leaving the captured preview untouched.
    if ImageStat.Stat(gray).median[0] < (low + high) / 2:
        image = ImageOps.invert(image)
        high = 255 - low
    if high < 192:
        # Dim paper can still have dark ink. Lift it without reversing polarity.
        image = ImageOps.autocontrast(image.convert("L")).convert("RGB")
    if mode == "text":
        from texo.chinese import recognize_plain_text

        return recognize_plain_text(image, progress=progress)
    if mode == "mixed":
        from texo.mixed import recognize_mixed

        return recognize_mixed(image, lambda crop: recognize(crop, model_dir), progress=progress)
    if mode != "formula":
        raise ValueError(f"未知识别模式：{mode}")
    if progress:
        progress(0, "正在准备公式模型…")
    model, tokenizer, processor = load_model(Path(model_dir).resolve())
    import torch

    if progress:
        progress(1 / 3, "正在识别公式…")
    with torch.inference_mode():
        tokens = model.generate(pixel_values=processor(image).unsqueeze(0), do_sample=False)
    if tokens.shape[-1] >= model.generation_config.max_length:
        raise ValueError("公式超过模型输出长度限制，请裁剪成更小的公式后重试。")
    if progress:
        progress(2 / 3, "正在整理公式结果…")
    latex = normalize_latex(tokenizer.batch_decode(tokens, skip_special_tokens=True)[0])
    if not latex:
        raise ValueError("未识别出公式，请检查图片并重新裁剪。")
    if progress:
        progress(1, "公式识别完成")
    return latex


class OCRWindow:
    def __init__(self, root, model_dir, mode="mixed"):
        import tkinter as tk
        from tkinter import ttk
        from tkinter.scrolledtext import ScrolledText

        self.root, self.model_dir = root, model_dir
        self.results = Queue()
        self.images = Queue()
        self.hotkey_events = Queue()
        self.busy = False
        self.result_mode = mode
        root.tk.call("tk", "appname", "Texo")
        root.title("Texo — 文字与公式识别")
        root.geometry("900x560")
        root.minsize(850, 400)
        toolbar = tk.Frame(root)
        toolbar.pack(fill="x", padx=16, pady=16)
        self.select_button = tk.Button(toolbar, text="选择图片", command=self.choose)
        self.select_button.pack(side="left")
        self.clipboard_button = tk.Button(toolbar, text="识别剪贴板", command=self.clipboard)
        self.clipboard_button.pack(side="left", padx=8)
        self.capture_button = tk.Button(toolbar, text="截图识别 ⌘L", command=self.screenshot)
        self.capture_button.pack(side="left")
        self.copy_button = tk.Button(toolbar, text="复制结果", command=self.copy, state="disabled")
        self.copy_button.pack(side="left", padx=12)
        options = tk.Frame(root)
        options.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(options, text="识别模式").pack(side="left")
        self.mode = tk.StringVar(value=MODE_LABELS[MODE_KEYS.index(mode)])
        self.mode_menu = ttk.Combobox(options, textvariable=self.mode, values=MODE_LABELS, state="readonly", width=12)
        self.mode_menu.pack(side="left", padx=8)
        self.mode_menu.bind("<<ComboboxSelected>>", self.mode_changed)
        tk.Label(options, text="公式复制格式").pack(side="left")
        self.copy_format = tk.StringVar(value="LaTeX")
        self.copy_format_menu = ttk.Combobox(options, textvariable=self.copy_format, values=FORMAT_LABELS, state="readonly", width=12)
        self.copy_format_menu.pack(side="left", padx=8)
        self.copy_format_menu.bind("<<ComboboxSelected>>", self.format_changed)
        tk.Label(options, text="公式格式仅用于单个公式").pack(side="left")
        self.status = tk.StringVar(value="选择图片、识别剪贴板，或按全局 ⌘L 截图。")
        tk.Label(root, textvariable=self.status, anchor="w", wraplength=740).pack(fill="x", padx=16)
        self.preview = tk.Label(root)
        self.preview.pack(padx=16, pady=12)
        self.result_title = tk.StringVar(value=RESULT_TITLES[mode])
        tk.Label(root, textvariable=self.result_title, anchor="w").pack(fill="x", padx=16)
        self.output = ScrolledText(root, wrap="word", font=("Menlo", 14), height=8)
        self.output.pack(fill="both", expand=True, padx=16, pady=(4, 16))
        self.set_busy(False)
        from texo.macos import GlobalHotkey

        self.hotkey = None
        try:
            self.hotkey = GlobalHotkey(lambda: self.hotkey_events.put(True))
        except RuntimeError as error:
            self.status.set(str(error))
        root.bind("<Destroy>", self.close, add="+")
        if sys.platform == "darwin":
            root.createcommand("::tk::mac::ReopenApplication", self.reopen)
            root.createcommand("::tk::mac::Quit", root.destroy)
        root.after(100, self.poll_hotkey)

    def reopen(self):
        if not self.busy:
            self.root.deiconify()
            self.root.lift()

    def close(self, event):
        if event.widget is self.root and self.hotkey is not None:
            self.hotkey.close()
            self.hotkey = None

    def poll_hotkey(self):
        pressed = False
        while not self.hotkey_events.empty():
            self.hotkey_events.get_nowait()
            pressed = True
        if pressed and not self.busy:
            self.screenshot()
        self.root.after(100, self.poll_hotkey)

    def set_busy(self, busy):
        self.busy = busy
        self.mode_menu.config(state="disabled" if busy else "readonly")
        for button in (self.select_button, self.clipboard_button, self.capture_button):
            button.config(state="disabled" if busy else "normal")
        has_result = bool(self.output.get("1.0", "end-1c").strip())
        enabled = format_enabled(MODE_KEYS[self.mode_menu.current()], self.result_mode, has_result)
        self.copy_format_menu.config(state="readonly" if enabled and not busy else "disabled")
        self.copy_button.config(state="normal" if has_result and not busy else "disabled")

    def mode_changed(self, event):
        if not self.busy:
            self.set_busy(False)
            self.status.set(f"下次识别使用「{self.mode.get()}」模式。")

    def format_changed(self, event):
        if self.busy:
            return
        if self.result_mode == "formula":
            current = self.output.get("1.0", "end-1c")
            text = format_result(current, DELIMITERS[self.copy_format_menu.current()])
            if current != text:
                self.output.replace("1.0", "end-1c", text)
                self.set_busy(False)
        self.status.set(f"单个公式将复制为 {self.copy_format.get()}。")

    def clipboard(self):
        from texo.macos import read_clipboard_image

        self.acquire(read_clipboard_image, "剪贴板图片")

    def screenshot(self):
        from texo.macos import capture_image

        self.acquire(capture_image, "临时截图", hide=True)

    def acquire(self, get_image, label, hide=False):
        if self.busy:
            return
        self.set_busy(True)
        self.status.set("请框选文字或公式，按 Esc 取消。" if hide else "正在读取剪贴板图片…")
        if hide:
            self.root.withdraw()
            self.root.update_idletasks()
        images = self.images

        def worker():
            try:
                images.put((get_image(), None))
            except Exception as error:
                images.put((None, str(error)))

        Thread(target=worker, daemon=True).start()
        self.root.after(100, lambda: self.poll_image(label, hide))

    def poll_image(self, label, hidden):
        try:
            image, error = self.images.get_nowait()
        except Empty:
            self.root.after(100, lambda: self.poll_image(label, hidden))
            return
        if hidden:
            self.root.deiconify()
            self.root.lift()
        self.set_busy(False)
        if error:
            self.status.set(error)
        elif image is None:
            self.status.set("已取消截图，保留上次结果。")
        else:
            self.start(image, label)

    def choose(self):
        from tkinter import filedialog

        path = filedialog.askopenfilename(title="选择文字或公式图片", filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"), ("所有文件", "*")])
        if path:
            self.start(path)

    def start(self, path, label=None):
        from PIL import ImageTk

        if self.busy:
            return
        self.result_mode = MODE_KEYS[self.mode_menu.current()]
        self.result_title.set(RESULT_TITLES[self.result_mode])
        self.set_busy(True)
        self.output.delete("1.0", "end")
        self.preview.config(image="")
        try:
            image = open_image(path)
            preview = image.copy()
            preview.thumbnail((740, 180))
            self.preview_image = ImageTk.PhotoImage(preview)
            self.preview.config(image=self.preview_image)
        except Exception as error:
            self.status.set(f"无法打开图片：{error}")
            self.set_busy(False)
            return
        name = label or (Path(path).name if isinstance(path, (str, Path)) else "图片")
        self.status.set(f"正在识别 {name}…")
        results, model_dir, mode = self.results, self.model_dir, self.result_mode

        def worker():
            started = time.monotonic()
            try:
                results.put((recognize(image, model_dir, mode), time.monotonic() - started, None))
            except Exception as error:
                results.put((None, 0, str(error)))

        Thread(target=worker, daemon=True).start()
        self.root.after(100, self.poll)

    def poll(self):
        try:
            latex, elapsed, error = self.results.get_nowait()
        except Empty:
            self.root.after(100, self.poll)
            return
        if error:
            self.status.set(f"识别失败：{error}")
        else:
            if self.result_mode == "mixed" and single_formula(latex) is not None:
                self.result_mode = "formula"
                self.result_title.set("LaTeX")
            if self.result_mode == "formula":
                latex = format_result(latex, DELIMITERS[self.copy_format_menu.current()])
            self.output.insert("1.0", latex)
            self.status.set(f"识别完成，用时 {elapsed:.2f} 秒。请核对结果后使用。")
        self.set_busy(False)

    def copy(self):
        text = self.output.get("1.0", "end-1c")
        if self.result_mode != "text":
            text = text.strip()
        if self.result_mode == "formula":
            text = format_result(text, DELIMITERS[self.copy_format_menu.current()])
        if not text.strip():
            self.status.set("结果为空，请先识别图片。")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status.set("结果已复制。")


def main():
    parser = argparse.ArgumentParser(description="Texo: recognize text and formulas, or open the desktop window.")
    parser.add_argument("image", nargs="?", type=Path, help="image; omit to open the desktop window")
    parser.add_argument("--model", type=Path, default=ROOT / "model", help="local model directory")
    parser.add_argument("--mode", choices=MODE_KEYS, help="text uses macOS Vision only. CLI defaults to formula, desktop to mixed")
    parser.add_argument("--background", action="store_true", help="start in the menu bar without showing results")
    args = parser.parse_args()
    if args.image:
        try:
            print(recognize(args.image, args.model, args.mode or "formula"), end="")
        except Exception as error:
            parser.exit(1, f"Texo: {error}\n")
    else:
        import tkinter as tk

        root = tk.Tk()
        from texo.popover import NativePopover

        if NativePopover.available():
            from texo.desktop import NativeOCRWindow

            root.withdraw()
            window = NativeOCRWindow(root, args.model, recognize, open_image, args.mode)
            if not args.background:
                window.show()
        else:
            OCRWindow(root, args.model, args.mode or "mixed")
        root.mainloop()


if __name__ == "__main__":
    main()
