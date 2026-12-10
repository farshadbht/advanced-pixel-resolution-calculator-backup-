"""
Advanced Pixel Resolution Calculator
A lightweight, offline Windows desktop utility.

Version 0.3.0 adds the first Image Editor stage: image loading, preview,
and basic file/image information. Image editing is intentionally not part
of this stage; the source image is never modified or overwritten.
"""

from __future__ import annotations

import math
import os
import tkinter as tk
from fractions import Fraction
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageTk, UnidentifiedImageError

    PIL_AVAILABLE = True
except ImportError:  # Keep the original calculator usable without Pillow.
    Image = ImageChops = ImageDraw = ImageOps = ImageTk = None  # type: ignore[assignment]
    UnidentifiedImageError = OSError  # type: ignore[assignment,misc]
    PIL_AVAILABLE = False

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DND_AVAILABLE = True
except ImportError:  # Browse remains available when the optional DnD module is absent.
    DND_FILES = None
    TkinterDnD = None  # type: ignore[assignment]
    DND_AVAILABLE = False


APP_TITLE = "Advanced Pixel Resolution Calculator"
APP_VERSION = "0.7.0-test.1"

ASPECT_RATIOS = {
    "1:1": [(1024, 1024), (1080, 1080), (1440, 1440), (2048, 2048)],
    "4:3": [(800, 600), (1024, 768), (1600, 1200), (2048, 1536)],
    "3:2": [(900, 600), (1200, 800), (1800, 1200), (3000, 2000)],
    "5:4": [(1280, 1024), (1600, 1280), (2560, 2048)],
    "16:10": [(1280, 800), (1440, 900), (1920, 1200), (2560, 1600)],
    "16:9": [(1280, 720), (1600, 900), (1920, 1080), (2560, 1440), (3840, 2160)],
    "21:9": [(1680, 720), (2560, 1080), (3440, 1440), (5120, 2160)],
    "9:16": [(720, 1280), (1080, 1920), (1440, 2560)],
    "2:3": [(600, 900), (800, 1200), (1200, 1800)],
    "3:4": [(600, 800), (768, 1024), (1200, 1600)],
}
RATIO_CHOICES = list(ASPECT_RATIOS) + ["Custom"]
DIVISIBILITY_CHOICES = ["8", "16", "32", "64"]
IMAGE_DIVISIBILITY_CHOICES = ["None", "8", "16", "32", "64"]
IMAGE_FIT_MODES = ["Crop to fit", "Fit inside", "Stretch"]
IMAGE_OUTPUT_FILE_TYPES = (("PNG image", "*.png"), ("JPEG image", "*.jpg *.jpeg"))
MAX_OUTPUT_PIXELS = 100_000_000
IMAGE_FILE_TYPES = (
    ("Image files", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.gif"),
    ("PNG images", "*.png"),
    ("JPEG images", "*.jpg *.jpeg"),
    ("WebP images", "*.webp"),
    ("Bitmap images", "*.bmp"),
    ("TIFF images", "*.tif *.tiff"),
    ("GIF images", "*.gif"),
    ("All files", "*.*"),
)


def parse_ratio(value: str) -> tuple[int, int]:
    """Parse a ratio such as 16:9 and return its reduced integer terms."""
    try:
        left, right = value.strip().replace("/", ":").split(":")
        ratio = Fraction(int(left.strip()), int(right.strip()))
    except (ValueError, ZeroDivisionError):
        raise ValueError("Enter an aspect ratio such as 16:9 or 7:5.") from None

    if ratio.numerator <= 0 or ratio.denominator <= 0:
        raise ValueError("Aspect-ratio values must be greater than zero.")
    return ratio.numerator, ratio.denominator


def calculate_resolution(
    target_megapixels: float,
    ratio_width: int,
    ratio_height: int,
    divisor: int,
) -> tuple[int, int]:
    """Find divisible dimensions close to the target MP and requested ratio."""
    if not math.isfinite(target_megapixels) or target_megapixels <= 0:
        raise ValueError("Target megapixels must be a positive number.")
    if divisor not in (1, 8, 16, 32, 64):
        raise ValueError("Choose no divisibility, 8, 16, 32, or 64.")

    target_pixels = target_megapixels * 1_000_000
    ideal_width = math.sqrt(target_pixels * ratio_width / ratio_height)
    ideal_height = math.sqrt(target_pixels * ratio_height / ratio_width)

    center_width_units = max(1, round(ideal_width / divisor))
    best_score = float("inf")
    best_dimensions = (divisor, divisor)

    for width_units in range(max(1, center_width_units - 100), center_width_units + 101):
        width = width_units * divisor
        ideal_height_units = width * ratio_height / ratio_width / divisor
        center_height_units = max(1, round(ideal_height_units))

        for height_units in range(max(1, center_height_units - 2), center_height_units + 3):
            height = height_units * divisor
            pixels = width * height
            actual_ratio = width / height
            requested_ratio = ratio_width / ratio_height

            pixel_error = abs(pixels - target_pixels) / target_pixels
            ratio_error = abs(actual_ratio - requested_ratio) / requested_ratio
            score = pixel_error + 0.5 * ratio_error

            if score < best_score:
                best_score = score
                best_dimensions = (width, height)

    return best_dimensions


def format_file_size(size_bytes: int) -> str:
    """Return a human-readable file size using binary units."""
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size_bytes:,} B"



def calculate_image_output_dimensions(
    size_mode: str,
    target_megapixels: str,
    target_width: str,
    target_height: str,
    ratio_width: int,
    ratio_height: int,
    divisor: int,
) -> tuple[int, int]:
    """Resolve and validate the output dimensions for the Image Editor."""
    if size_mode == "Target megapixels":
        try:
            megapixels = float(target_megapixels.strip().replace(",", "."))
        except ValueError:
            raise ValueError("Enter a valid target megapixel value.") from None
        if not math.isfinite(megapixels) or megapixels <= 0:
            raise ValueError("Target megapixels must be greater than zero.")
        if megapixels > MAX_OUTPUT_PIXELS / 1_000_000:
            raise ValueError("For memory safety, image output is limited to 100 MP.")
        width, height = calculate_resolution(
            megapixels, ratio_width, ratio_height, divisor
        )
    else:
        try:
            requested_width = int(target_width.strip())
            requested_height = int(target_height.strip())
        except ValueError:
            raise ValueError("Enter whole-number output width and height.") from None
        if requested_width <= 0 or requested_height <= 0:
            raise ValueError("Output width and height must be greater than zero.")
        if requested_width * requested_height > MAX_OUTPUT_PIXELS:
            raise ValueError("For memory safety, image output is limited to 100 MP.")

        if divisor > 1:
            width = max(divisor, int(math.floor(requested_width / divisor + 0.5)) * divisor)
            height = max(divisor, int(math.floor(requested_height / divisor + 0.5)) * divisor)
        else:
            width, height = requested_width, requested_height

    if width * height > MAX_OUTPUT_PIXELS:
        raise ValueError("The adjusted output would exceed the 100 MP safety limit.")
    return width, height


def create_image_output(
    source_image,
    target_width: int,
    target_height: int,
    fit_mode: str,
    selection_mask=None,
):
    """Create a resized working copy, optionally limited to a selection mask."""
    if Image is None:
        raise RuntimeError("Pillow is required for image processing.")
    if fit_mode not in IMAGE_FIT_MODES:
        raise ValueError("Choose Crop to fit, Fit inside, or Stretch.")

    working_source = source_image
    selection_alpha = None
    if selection_mask is not None:
        if selection_mask.size != source_image.size:
            raise ValueError("The selection mask does not match the source image.")
        bounds = selection_mask.getbbox()
        if bounds is None:
            raise ValueError("The selection is empty. Select an area or clear the selection.")
        working_source = source_image.crop(bounds)
        selection_alpha = selection_mask.crop(bounds)

    has_alpha = "A" in working_source.getbands() or "transparency" in working_source.info
    if has_alpha or selection_alpha is not None:
        working = working_source.convert("RGBA")
        background = (0, 0, 0, 0)
        if selection_alpha is not None:
            working.putalpha(ImageChops.multiply(working.getchannel("A"), selection_alpha))
    elif working_source.mode == "L":
        working = working_source.copy()
        background = 255
    else:
        working = working_source.convert("RGB")
        background = (255, 255, 255)

    resampling = Image.Resampling.LANCZOS
    if fit_mode == "Stretch":
        return working.resize((target_width, target_height), resampling)

    if fit_mode == "Crop to fit":
        source_width, source_height = working.size
        target_ratio = target_width / target_height
        source_ratio = source_width / source_height
        if source_ratio > target_ratio:
            crop_width = max(1, min(source_width, int(round(source_height * target_ratio))))
            left = (source_width - crop_width) // 2
            crop_box = (left, 0, left + crop_width, source_height)
        else:
            crop_height = max(1, min(source_height, int(round(source_width / target_ratio))))
            top = (source_height - crop_height) // 2
            crop_box = (0, top, source_width, top + crop_height)
        return working.crop(crop_box).resize((target_width, target_height), resampling)

    scale = min(target_width / working.width, target_height / working.height)
    fitted_width = max(1, min(target_width, int(round(working.width * scale))))
    fitted_height = max(1, min(target_height, int(round(working.height * scale))))
    fitted = working.resize((fitted_width, fitted_height), resampling)
    canvas = Image.new(working.mode, (target_width, target_height), background)
    offset = ((target_width - fitted_width) // 2, (target_height - fitted_height) // 2)
    canvas.paste(fitted, offset)
    return canvas



def extract_selected_object(source_image, selection_mask):
    """Return a transparent RGBA cutout from a source image and its mask."""
    if Image is None or ImageChops is None:
        raise RuntimeError("Pillow is required for selection import.")
    if selection_mask.size != source_image.size:
        raise ValueError("The selection mask does not match the source image.")
    bounds = selection_mask.getbbox()
    if bounds is None:
        raise ValueError("The selection is empty. Select an area before importing.")

    cutout = source_image.crop(bounds).convert("RGBA")
    cropped_mask = selection_mask.crop(bounds)
    alpha = ImageChops.multiply(cutout.getchannel("A"), cropped_mask)
    cutout.putalpha(alpha)
    return cutout, bounds


def compose_canvas_layers(
    canvas_size: tuple[int, int],
    background_mode: str,
    object_image=None,
    object_position: tuple[int, int] = (0, 0),
    drawing_layer=None,
    preview_max_side: int | None = None,
):
    """Composite the editable layers, optionally creating a smaller preview."""
    if Image is None:
        raise RuntimeError("Pillow is required for canvas editing.")
    width, height = canvas_size
    if width <= 0 or height <= 0 or width * height > MAX_OUTPUT_PIXELS:
        raise ValueError("Canvas dimensions are invalid or exceed the 100 MP limit.")
    if background_mode not in ("Transparent", "White"):
        raise ValueError("Choose a transparent or white canvas background.")

    render_scale = 1.0
    if preview_max_side and max(width, height) > preview_max_side:
        render_scale = preview_max_side / max(width, height)
    render_width = max(1, int(round(width * render_scale)))
    render_height = max(1, int(round(height * render_scale)))

    base_color = (255, 255, 255, 255) if background_mode == "White" else (0, 0, 0, 0)
    result = Image.new("RGBA", (render_width, render_height), base_color)

    if object_image is not None:
        obj = object_image
        if render_scale != 1.0:
            obj = obj.resize(
                (max(1, int(round(obj.width * render_scale))),
                 max(1, int(round(obj.height * render_scale)))),
                Image.Resampling.LANCZOS,
            )
        obj_x = int(round(object_position[0] * render_scale))
        obj_y = int(round(object_position[1] * render_scale))

        left = max(0, obj_x)
        top = max(0, obj_y)
        right = min(render_width, obj_x + obj.width)
        bottom = min(render_height, obj_y + obj.height)
        if right > left and bottom > top:
            visible_object = obj.crop((
                left - obj_x, top - obj_y, right - obj_x, bottom - obj_y
            ))
            result.alpha_composite(visible_object, (left, top))

    if drawing_layer is not None:
        drawing = drawing_layer
        if drawing.size != canvas_size:
            raise ValueError("The drawing layer does not match the canvas size.")
        if render_scale != 1.0:
            drawing = drawing.resize(
                (render_width, render_height), Image.Resampling.LANCZOS
            )
        result.alpha_composite(drawing)

    if background_mode == "White":
        return result.convert("RGB")
    return result



def resize_selected_region(source_image, selection_mask, width: int, height: int):
    """Resize a selected cutout around its center, expanding the white document when needed."""
    if Image is None or ImageChops is None:
        raise RuntimeError("Pillow is required to resize a selection.")
    if selection_mask.size != source_image.size:
        raise ValueError("The selection mask must match the source image.")
    if width <= 0 or height <= 0 or width * height > MAX_OUTPUT_PIXELS:
        raise ValueError("Selection dimensions must be positive and within the 100 MP limit.")
    cutout, bounds = extract_selected_object(source_image, selection_mask)
    scaled = cutout.resize((width, height), Image.Resampling.LANCZOS)
    scaled_mask = selection_mask.crop(bounds).resize((width, height), Image.Resampling.NEAREST)
    center_x = (bounds[0] + bounds[2]) / 2
    center_y = (bounds[1] + bounds[3]) / 2
    x = int(round(center_x - width / 2))
    y = int(round(center_y - height / 2))

    base = source_image.convert("RGBA")
    white = Image.new("RGBA", source_image.size, (255, 255, 255, 255))
    base.paste(white, (0, 0), selection_mask)
    left, top = min(0, x), min(0, y)
    right = max(base.width, x + width)
    bottom = max(base.height, y + height)
    if (left, top, right, bottom) != (0, 0, base.width, base.height):
        expanded = Image.new("RGBA", (right - left, bottom - top), (255, 255, 255, 255))
        expanded.alpha_composite(base, (-left, -top))
        base = expanded
        x -= left
        y -= top
    base.alpha_composite(scaled, (x, y))
    result = base.convert("RGB")
    new_mask = Image.new("L", result.size, 0)
    new_mask.paste(scaled_mask, (x, y))
    return result, new_mask


def create_blank_canvas_image(width: int, height: int):
    """Create a white RGB document after validating its pixel dimensions."""
    if Image is None:
        raise RuntimeError("Pillow is required to create a canvas.")
    if width <= 0 or height <= 0 or width * height > MAX_OUTPUT_PIXELS:
        raise ValueError("Canvas dimensions must be positive and within the 100 MP limit.")
    return Image.new("RGB", (width, height), "white")


def build_root() -> tuple[tk.Tk, bool]:
    """Create a Tk root and enable native drag-and-drop when available."""
    if DND_AVAILABLE and TkinterDnD is not None:
        try:
            return TkinterDnD.Tk(), True
        except tk.TclError:
            # Some Tcl/Tk installations cannot load the optional tkdnd extension.
            pass
    return tk.Tk(), False


class PixelCalculatorApp:
    def __init__(self, root: tk.Tk, drag_drop_enabled: bool = False) -> None:
        self.root = root
        self.drag_drop_enabled = drag_drop_enabled
        self.theme_mode = "light"
        self.root.title(f"{APP_TITLE}  |  v{APP_VERSION}")
        self.root.geometry("620x700")
        self.root.resizable(False, False)
        self.root.configure(bg="#f3f5f8")

        self.target_megapixels = tk.StringVar(value="1.2")
        self.target_ratio = tk.StringVar(value="16:9")
        self.custom_target_ratio = tk.StringVar(value="5:4")
        self.divisibility = tk.StringVar(value="32")

        self.result_width = 0
        self.result_height = 0
        self.target_pixels = 0

        # The loaded image is kept in memory only. No operation in Stage 1
        # writes to, resizes, or otherwise changes the user's source file.
        self.current_image = None
        self.current_image_path: Path | None = None
        self.original_image_path: Path | None = None
        self.preview_photo = None
        self.output_image = None
        self.output_photo = None
        self.output_is_current = False
        self.image_info_vars: dict[str, tk.StringVar] = {}

        self.output_size_mode = tk.StringVar(value="Target megapixels")
        self.output_target_megapixels = tk.StringVar(value="1.2")
        self.output_target_width = tk.StringVar(value="1024")
        self.output_target_height = tk.StringVar(value="1024")
        self.output_ratio = tk.StringVar(value="16:9")
        self.output_custom_ratio = tk.StringVar(value="5:4")
        self.output_divisibility = tk.StringVar(value="32")
        self.output_fit_mode = tk.StringVar(value="Crop to fit")
        self.output_format = tk.StringVar(value="PNG")
        self.output_summary = None

        # Image Preparation has two separate workflows.
        self.image_workflow = "resolution"
        self.preview_zoom = 1.0
        self.preview_scale = 1.0
        self.output_preview_geometry = None
        self.info_canvas = None

        # Canvas Editing state: a blank background, one imported image layer,
        # and a simple transparent drawing layer.
        self.edit_canvas_ready = False
        self.edit_canvas_size: tuple[int, int] | None = None
        self.edit_background = tk.StringVar(value="Transparent")
        self.edit_tool = tk.StringVar(value="Move")
        self.edit_brush_size = tk.StringVar(value="24")
        self.edit_draw_layer = None
        self.edit_object_image = None
        self.edit_object_position = (0, 0)
        self.edit_drag_offset = None
        self.edit_last_point = None

        # Selection tools work in original-image coordinates so that the
        # mask stays accurate regardless of preview zoom or window size.
        self.selection_tool = tk.StringVar(value="Rectangle")
        self.selection_mask = None
        self.pending_resolution_selection = None
        self.resolution_resize_backup = None
        self.resolution_selection_drag_offset = None
        self.preview_geometry = None
        self.selection_start_image = None
        self.selection_start_canvas = None
        self.selection_drag_current = None
        self.active_image_points: list[tuple[int, int]] = []
        self.active_canvas_points: list[tuple[float, float]] = []
        self.polygon_active = False
        self.selection_photo = None
        self.selection_summary = tk.StringVar(value="No selection")
        self.active_tool = tk.StringVar(value="Select")
        self.brush_color = "#202020"
        self.brush_size = tk.StringVar(value="3")
        self.edit_undo_stack = []
        self.edit_redo_stack = []
        self.edit_clipboard = None
        self.paint_last_point = None
        self.paint_history_limit = 30
        self.selection_mode = tk.StringVar(value="Replace")
        self.selection_move_offset = None
        self.selection_move_origin = None
        self.selection_move_cutout = None
        self.selection_move_original_mask = None
        self.selection_move_position = None
        self.selection_rotation_origin = None
        self.selection_rotation_current_angle = 0.0
        self.selection_rotation_current_point = None
        self.selection_resize_origin = None
        self.selection_resize_preview = None
        self.selection_resize_dimensions = None

        self._configure_style()
        self._build_interface()
        self._build_menu_bar()
        self.calculate()

    def show_launcher(self) -> None:
        """Show the compact startup workspace chooser."""
        self.launcher = tk.Toplevel(self.root)
        self.launcher.title(APP_TITLE)
        self.launcher.geometry("470x330")
        self.launcher.resizable(False, False)
        # The root is intentionally withdrawn while the workspace chooser is
        # shown. Do not mark this Toplevel transient to that hidden root:
        # Windows may suppress the owned window and leave the process running
        # with no visible application window.
        self.launcher.protocol("WM_DELETE_WINDOW", self.root.destroy)
        panel = ttk.Frame(self.launcher, padding=28)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=APP_TITLE, style="Title.TLabel").pack(pady=(8, 4))
        ttk.Label(panel, text="Choose a workspace", style="Subtitle.TLabel").pack(pady=(0, 22))
        ttk.Button(panel, text="Resolution Calculator", style="Accent.TButton", command=lambda: self._launch_workspace("calculator")).pack(fill="x", ipady=7, pady=(0, 10))
        ttk.Button(panel, text="Image Preparation", style="Accent.TButton", command=lambda: self._launch_workspace("image")).pack(fill="x", ipady=7)
        self.launcher_theme_button = ttk.Button(panel, text="Switch theme", command=self._toggle_launcher_theme)
        self.launcher_theme_button.pack(pady=(18, 0))
        self.launcher.update_idletasks()
        x = max(0, (self.launcher.winfo_screenwidth() - self.launcher.winfo_width()) // 2)
        y = max(0, (self.launcher.winfo_screenheight() - self.launcher.winfo_height()) // 2)
        self.launcher.geometry(f"+{x}+{y}")
        self.launcher.deiconify()
        self.launcher.lift()
        self.launcher.focus_force()
        self.launcher.grab_set()

    def _toggle_launcher_theme(self) -> None:
        self.toggle_theme()

    def _launch_workspace(self, view_name: str) -> None:
        self._show_view(view_name)
        if hasattr(self, "launcher") and self.launcher.winfo_exists():
            self.launcher.grab_release()
            self.launcher.destroy()
        self.root.deiconify()
        if view_name == "calculator":
            self.root.geometry("620x700")
            self.root.resizable(False, False)
        else:
            self.root.resizable(True, True)
            self.root.geometry("1200x800")
        self.root.focus_force()

    def _build_menu_bar(self) -> None:
        bar = tk.Menu(self.root)
        file_menu = tk.Menu(bar, tearoff=False)
        file_menu.add_command(label="Open…", accelerator="Ctrl+O", command=self.browse_image)
        file_menu.add_command(label="New canvas…", accelerator="Ctrl+N", command=self.create_blank_canvas)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save_image)
        file_menu.add_command(label="Save as…", accelerator="Ctrl+Shift+S", command=self.save_image_as)
        file_menu.add_separator()
        file_menu.add_command(label="Back to Home", command=self.return_to_launcher)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.destroy)
        bar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(bar, tearoff=False)
        edit_menu.add_command(label="Undo", accelerator="Ctrl+Z", command=self.undo_edit)
        edit_menu.add_command(label="Redo", accelerator="Ctrl+Y", command=self.redo_edit)
        edit_menu.add_separator()
        edit_menu.add_command(label="Cut", accelerator="Ctrl+X", command=self.cut_selection)
        edit_menu.add_command(label="Copy", accelerator="Ctrl+C", command=self.copy_selection)
        edit_menu.add_command(label="Paste", accelerator="Ctrl+V", command=self.paste_selection)
        edit_menu.add_command(label="Delete", accelerator="Del", command=self.delete_selection)
        edit_menu.add_separator()
        edit_menu.add_command(label="Resize selection…", command=self.resize_selection)
        edit_menu.add_command(label="Rotate left 90°", command=lambda: self.transform_selection(90))
        edit_menu.add_command(label="Rotate right 90°", command=lambda: self.transform_selection(-90))
        edit_menu.add_command(label="Rotate by degrees…", command=self.rotate_by_degrees_dialog)
        bar.add_cascade(label="Edit", menu=edit_menu)

        select_menu = tk.Menu(bar, tearoff=False)
        select_menu.add_command(label="Select all", accelerator="Ctrl+A", command=self.select_all)
        select_menu.add_command(label="Select by Resolution…", command=self.select_by_resolution)
        select_menu.add_command(label="Invert selection", command=self.invert_selection)
        select_menu.add_separator()
        select_menu.add_command(label="Clear selection", accelerator="Esc", command=self.clear_selection)
        bar.add_cascade(label="Select", menu=select_menu)

        view_menu = tk.Menu(bar, tearoff=False)
        view_menu.add_command(label="Zoom in", accelerator="+", command=lambda: self.zoom_original(1))
        view_menu.add_command(label="Zoom out", accelerator="-", command=lambda: self.zoom_original(-1))
        view_menu.add_command(label="Fit image", command=self.reset_original_zoom)
        bar.add_cascade(label="View", menu=view_menu)

        help_menu = tk.Menu(bar, tearoff=False)
        help_menu.add_command(label="Keyboard shortcuts", command=self.show_shortcuts)
        bar.add_cascade(label="Help", menu=help_menu)
        self.root.configure(menu=bar)
        bindings = (
            ("<Control-o>", self.browse_image), ("<Control-O>", self.browse_image),
            ("<Control-n>", self.create_blank_canvas), ("<Control-N>", self.create_blank_canvas),
            ("<Control-s>", self.save_image), ("<Control-S>", self.save_image),
            ("<Control-Shift-S>", self.save_image_as),
            ("<Control-a>", self.select_all), ("<Control-A>", self.select_all),
            ("<Control-z>", self.undo_edit), ("<Control-Z>", self.undo_edit),
            ("<Control-y>", self.redo_edit), ("<Control-Y>", self.redo_edit),
            ("<Control-x>", self.cut_selection), ("<Control-X>", self.cut_selection),
            ("<Control-c>", self.copy_selection), ("<Control-C>", self.copy_selection),
            ("<Control-v>", self.paste_selection), ("<Control-V>", self.paste_selection),
            ("<Delete>", self.delete_selection),
        )
        for sequence, callback in bindings:
            self.root.bind_all(sequence, lambda _event, fn=callback: (fn(), "break")[1])
        self.root.bind_all("<Escape>", self._escape_editor_action)
    def show_shortcuts(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Keyboard shortcuts")
        window.geometry("460x360")
        window.transient(self.root)
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Keyboard shortcuts", style="Section.TLabel").pack(anchor="w", pady=(0, 10))
        table = ttk.Treeview(frame, columns=("key", "action"), show="headings", height=9)
        table.heading("key", text="Shortcut")
        table.heading("action", text="Action")
        table.column("key", width=130, stretch=False)
        table.column("action", width=270)
        for key, action in (("Ctrl + O", "Open image"), ("Ctrl + N", "New blank canvas"), ("Ctrl + S", "Save edited copy"), ("Ctrl + A", "Select entire image"), ("Ctrl + Z / Y", "Undo / redo"), ("Ctrl + X / C / V", "Cut / copy / paste selection"), ("Delete", "Delete selection and fill white"), ("Esc", "Clear selection"), ("+ / -", "Zoom in / out"), ("Mouse wheel", "Zoom over image"), ("Drag rotation handle", "Rotate selected pixels freely"), ("Drag corner handles", "Resize selection proportionally"), ("Resize selection", "Canvas expands to prevent clipping"), ("Right-click", "Finish polygon selection")):
            table.insert("", "end", values=(key, action))
        table.pack(fill="both", expand=True)
        ttk.Button(frame, text="Close", command=window.destroy).pack(anchor="e", pady=(10, 0))

    def return_to_launcher(self) -> None:
        if self.pending_resolution_selection is not None:
            self.cancel_resolution_selection()
        self.root.withdraw()
        self.show_launcher()

    def select_by_resolution(self) -> None:
        if self.current_image is None:
            messagebox.showwarning("No image loaded", "Load an image first.")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Select by Resolution")
        dialog.geometry("410x230")
        dialog.transient(self.root)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        ratio = tk.StringVar(value="16:9")
        size = tk.StringVar()
        ttk.Label(body, text="Aspect ratio").grid(row=0, column=0)
        ratios = ttk.Combobox(body, textvariable=ratio, values=list(ASPECT_RATIOS), state="readonly")
        ratios.grid(row=1, column=0, padx=(0, 10))
        ttk.Label(body, text="Resolution").grid(row=0, column=1)
        sizes = ttk.Combobox(body, textvariable=size, state="readonly")
        sizes.grid(row=1, column=1)
        def refresh(_event=None):
            choices = [f"{w} × {h}" for w, h in ASPECT_RATIOS[ratio.get()]]
            sizes.configure(values=choices)
            size.set(choices[0])
        ratios.bind("<<ComboboxSelected>>", refresh)
        refresh()
        def begin():
            try:
                w, h = [int(v.strip()) for v in size.get().replace(",", "").split("×")]
            except ValueError:
                return
            dialog.destroy()
            self._begin_resolution_selection(w, h)
        ttk.Label(body, text="Drag to position. Enter confirms; Esc cancels.").grid(row=2, column=0, columnspan=2, pady=14)
        ttk.Button(body, text="Cancel", command=dialog.destroy).grid(row=3, column=0)
        ttk.Button(body, text="Preview selection", command=begin).grid(row=3, column=1)
        dialog.bind("<Return>", lambda _event: begin())

    def _begin_resolution_selection(self, width: int, height: int) -> None:
        if self.current_image is None:
            return
        iw, ih = self.current_image.size
        if width > iw or height > ih:
            if not messagebox.askyesno("Image too small", "Resize the entire image proportionally just enough to fit the requested selection?"):
                return
            scale = max(width / iw, height / ih)
            new_size = (max(width, math.ceil(iw * scale)), max(height, math.ceil(ih * scale)))
            if new_size[0] * new_size[1] > MAX_OUTPUT_PIXELS:
                messagebox.showerror("Image too large", "The required resize exceeds the safety limit.")
                return
            self.resolution_resize_backup = self.current_image.copy()
            self.current_image = self.current_image.resize(new_size, Image.Resampling.LANCZOS)
            self.image_status.set(
                f"Working image resized to {new_size[0]:,} × {new_size[1]:,} px."
            )
        self.selection_mask = None
        self.pending_resolution_selection = {"x": (self.current_image.width-width)//2, "y": (self.current_image.height-height)//2, "width": width, "height": height}
        self.root.bind_all("<Return>", self._confirm_resolution_selection)
        self.root.bind_all("<Left>", lambda e: self._move_resolution_selection(-1, 0))
        self.root.bind_all("<Right>", lambda e: self._move_resolution_selection(1, 0))
        self.root.bind_all("<Up>", lambda e: self._move_resolution_selection(0, -1))
        self.root.bind_all("<Down>", lambda e: self._move_resolution_selection(0, 1))
        self._redraw_preview()
        self.image_status.set(f"Previewing {width} × {height}. Enter confirms; Esc cancels.")

    def _move_resolution_selection(self, dx: int, dy: int) -> str:
        r = self.pending_resolution_selection
        if r is not None:
            r["x"] = max(0, min(self.current_image.width-r["width"], r["x"]+dx))
            r["y"] = max(0, min(self.current_image.height-r["height"], r["y"]+dy))
            self._redraw_preview()
        return "break"

    def _confirm_resolution_selection(self, _event=None) -> str:
        r = self.pending_resolution_selection
        if r is None:
            return "break"
        mask = Image.new("L", self.current_image.size, 0)
        ImageDraw.Draw(mask).rectangle((r["x"], r["y"], r["x"]+r["width"]-1, r["y"]+r["height"]-1), fill=255)
        self.pending_resolution_selection = None
        self._unbind_resolution_selection_keys()
        if self.resolution_resize_backup is not None:
            resized_image = self.current_image
            self.current_image = self.resolution_resize_backup
            self._push_undo()
            self.current_image = resized_image
            self.resolution_resize_backup = None
        else:
            self._push_undo()
        self.selection_mask = mask
        self._create_selection_summary_from_mask("Resolution")
        self._redraw_preview()
        return "break"

    def _create_selection_summary_from_mask(self, label: str) -> None:
        bounds = self.selection_mask.getbbox()
        if bounds is None:
            self.selection_summary.set("No selection")
            self.clear_selection_button.configure(state="disabled")
            self.import_selection_button.configure(state="disabled")
            return
        width, height = bounds[2]-bounds[0], bounds[3]-bounds[1]
        self.selection_summary.set(f"{label}: {width} × {height} px")
        self.clear_selection_button.configure(state="normal")
        self.import_selection_button.configure(state="normal")

    def cancel_resolution_selection(self) -> None:
        self.pending_resolution_selection = None
        if self.resolution_resize_backup is not None:
            self.current_image = self.resolution_resize_backup
            self.resolution_resize_backup = None
            self.image_status.set("Resolution selection cancelled. The image was restored.")
        self._unbind_resolution_selection_keys()
        self._redraw_preview()

    def _unbind_resolution_selection_keys(self) -> None:
        for key in ("<Return>", "<Left>", "<Right>", "<Up>", "<Down>"):
            self.root.unbind_all(key)

    def _escape_editor_action(self, _event=None) -> str:
        if self.pending_resolution_selection is not None:
            self.cancel_resolution_selection()
        else:
            self.clear_selection()
        return "break"

    def select_all(self) -> None:
        if self.current_image is None or Image is None:
            self.image_status.set("Load an image before selecting it.")
            return
        self._discard_active_selection_gesture()
        self._push_undo()
        self.selection_mask = Image.new("L", self.current_image.size, 255)
        width, height = self.current_image.size
        self.selection_summary.set(f"Selected entire image: {width:,} × {height:,} px")
        self.clear_selection_button.configure(state="normal")
        self.import_selection_button.configure(state="normal")
        self.image_status.set("Entire image selected.")
        self._redraw_preview()
    def _configure_style(self) -> None:
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self._apply_theme()

    def _theme_colors(self) -> dict[str, str]:
        if self.theme_mode == "dark":
            return {
                "background": "#171c26", "card": "#232b39",
                "text": "#e6edf7", "muted": "#a7b3c5",
                "title": "#f5f7fb", "accent": "#347bd5",
                "accent_hover": "#4c91ed", "accent_text": "#ffffff",
                "border": "#3a4659", "input": "#1b2330",
                "preview": "#101722", "preview_text": "#d5deeb",
                "selection": "#37a3ff",
            }
        return {
            "background": "#f3f5f8", "card": "#ffffff",
            "text": "#253247", "muted": "#64748b",
            "title": "#17243a", "accent": "#2163c5",
            "accent_hover": "#174fa5", "accent_text": "#ffffff",
            "border": "#d8dee8", "input": "#ffffff",
            "preview": "#202b3b", "preview_text": "#d5deeb",
            "selection": "#147fe8",
        }

    def _apply_theme(self) -> None:
        colors = self._theme_colors()
        style = self.style
        style.configure("TFrame", background=colors["background"])
        style.configure("Card.TFrame", background=colors["card"])
        style.configure("TLabel", background=colors["background"],
                        foreground=colors["text"], font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=colors["card"],
                        foreground=colors["text"], font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=colors["background"],
                        foreground=colors["title"], font=("Segoe UI", 19, "bold"))
        style.configure("Subtitle.TLabel", background=colors["background"],
                        foreground=colors["muted"], font=("Segoe UI", 9))
        style.configure("CardSubtitle.TLabel", background=colors["card"],
                        foreground=colors["muted"], font=("Segoe UI", 9))
        style.configure("Section.TLabel", background=colors["card"],
                        foreground=colors["title"], font=("Segoe UI", 12, "bold"))
        style.configure("Value.TLabel", background=colors["card"],
                        foreground=colors["accent"], font=("Segoe UI", 17, "bold"))
        style.configure("TLabelframe", background=colors["card"],
                        foreground=colors["text"], bordercolor=colors["border"])
        style.configure("TLabelframe.Label", background=colors["card"],
                        foreground=colors["title"], font=("Segoe UI", 10, "bold"))
        style.configure("TEntry", padding=6, font=("Segoe UI", 10),
                        fieldbackground=colors["input"], foreground=colors["text"],
                        insertcolor=colors["text"])
        style.configure("TCombobox", padding=6, font=("Segoe UI", 10),
                        fieldbackground=colors["input"], background=colors["card"],
                        foreground=colors["text"], arrowcolor=colors["text"])
        style.map("TCombobox",
                  fieldbackground=[("readonly", colors["input"])],
                  foreground=[("readonly", colors["text"])],
                  selectbackground=[("readonly", colors["accent"])],
                  selectforeground=[("readonly", colors["accent_text"])])
        style.configure("TButton", padding=(12, 7), font=("Segoe UI", 10),
                        background=colors["card"], foreground=colors["text"],
                        bordercolor=colors["border"])
        style.map("TButton",
                  background=[("active", colors["border"]), ("disabled", colors["background"])],
                  foreground=[("disabled", colors["muted"])])
        style.configure("Accent.TButton", background=colors["accent"],
                        foreground=colors["accent_text"], bordercolor=colors["accent"])
        style.map("Accent.TButton", background=[("active", colors["accent_hover"])],
                  foreground=[("active", colors["accent_text"])])
        style.configure("Theme.TButton", padding=(8, 5),
                        font=("Segoe UI Symbol", 17, "bold"),
                        background=colors["card"], foreground=colors["title"],
                        bordercolor=colors["border"])
        style.configure("Nav.TButton", padding=(18, 10),
                        font=("Segoe UI", 10, "bold"),
                        background=colors["card"], foreground=colors["text"],
                        bordercolor=colors["border"])
        style.map("Nav.TButton", background=[("active", colors["border"])])
        style.configure("NavActive.TButton", padding=(18, 10),
                        font=("Segoe UI", 10, "bold"),
                        background=colors["accent"], foreground=colors["accent_text"],
                        bordercolor=colors["accent"])
        style.map("NavActive.TButton",
                  background=[("active", colors["accent_hover"])],
                  foreground=[("active", colors["accent_text"])])
        style.configure("Selection.TButton", padding=(9, 6),
                        font=("Segoe UI", 9, "bold"),
                        background=colors["card"], foreground=colors["text"],
                        bordercolor=colors["border"])
        style.configure("SelectionActive.TButton", padding=(9, 6),
                        font=("Segoe UI", 9, "bold"),
                        background=colors["accent"], foreground=colors["accent_text"],
                        bordercolor=colors["accent"])

        self.root.configure(bg=colors["background"])
        if hasattr(self, "preview_canvas"):
            self.preview_canvas.configure(background=colors["preview"])
        if hasattr(self, "output_canvas"):
            self.output_canvas.configure(background=colors["preview"])
        if hasattr(self, "info_canvas") and self.info_canvas is not None:
            self.info_canvas.configure(background=colors["card"])
        if hasattr(self, "theme_button"):
            self.theme_button.configure(text="☾" if self.theme_mode == "light" else "☀")
        if hasattr(self, "calculator_nav_button"):
            self._update_navigation_styles()
        if hasattr(self, "preview_canvas") and self.current_image is not None:
            self._redraw_preview()
        if hasattr(self, "output_canvas") and (
            self.output_image is not None or self.edit_canvas_ready
        ):
            self._redraw_output_preview()

    def toggle_theme(self) -> None:
        self.theme_mode = "dark" if self.theme_mode == "light" else "light"
        self._apply_theme()
        self.image_status.set(
            f"{'Dark' if self.theme_mode == 'dark' else 'Light'} mode enabled."
        )

    def _build_interface(self) -> None:
        outer = ttk.Frame(self.root, padding=8)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 12))
        title_area = ttk.Frame(header)
        title_area.pack(side="left", fill="x", expand=True)
        ttk.Label(title_area, text=APP_TITLE, style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            title_area,
            text="Plan resolutions and prepare reference images for image generation.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        self.theme_button = ttk.Button(
            header, text="☾", width=4, style="Theme.TButton",
            command=self.toggle_theme,
        )
        self.theme_button.pack(side="right", padx=(12, 0), anchor="center")

        navigation = ttk.Frame(outer)
        navigation.pack(fill="x", pady=(0, 12))
        self.calculator_nav_button = ttk.Button(
            navigation, text="Resolution Calculator",
            style="NavActive.TButton",
            command=lambda: self._show_view("calculator"),
        )
        self.calculator_nav_button.pack(side="left", padx=(0, 8))
        self.image_nav_button = ttk.Button(
            navigation, text="Image Preparation",
            style="Nav.TButton",
            command=lambda: self._show_view("image"),
        )
        self.image_nav_button.pack(side="left")

        self.view_host = ttk.Frame(outer)
        self.view_host.pack(fill="both", expand=True)
        self.calculator_tab = ttk.Frame(self.view_host)
        self.image_tab = ttk.Frame(self.view_host)

        self._build_calculator_tab()
        self._build_image_tab()
        self._show_view("calculator")
        self._apply_theme()
        header.pack_forget()
        navigation.pack_forget()

    def _update_navigation_styles(self) -> None:
        if not hasattr(self, "calculator_nav_button"):
            return
        calculator_active = getattr(self, "active_view", "calculator") == "calculator"
        self.calculator_nav_button.configure(
            style="NavActive.TButton" if calculator_active else "Nav.TButton"
        )
        self.image_nav_button.configure(
            style="NavActive.TButton" if not calculator_active else "Nav.TButton"
        )

    def _show_view(self, view_name: str) -> None:
        self.active_view = "image" if view_name == "image" else "calculator"
        self.calculator_tab.pack_forget()
        self.image_tab.pack_forget()
        if self.active_view == "calculator":
            self.calculator_tab.pack(fill="both", expand=True)
        else:
            self.image_tab.pack(fill="both", expand=True)
        self._update_navigation_styles()

    # ------------------------------------------------------------------
    # Existing calculator tab — workflow and calculation behavior kept.
    # ------------------------------------------------------------------
    def _build_calculator_tab(self) -> None:
        """Build a compact, fixed-size calculator matching the reference layout.

        The title is intentionally kept only in the native window title bar.
        """
        outer = ttk.Frame(self.calculator_tab, padding=(28, 22))
        outer.pack(fill="both", expand=True)

        input_card = ttk.Frame(outer, style="Card.TFrame", padding=(18, 14))
        input_card.pack(fill="x", pady=(0, 12))

        ttk.Label(input_card, text="Target megapixels (MP)", style="Card.TLabel").pack(
            anchor="w"
        )
        self.mp_entry = ttk.Entry(
            input_card, textvariable=self.target_megapixels, width=20
        )
        self.mp_entry.pack(anchor="w", fill="x", pady=(3, 8))

        ttk.Label(input_card, text="Aspect ratio", style="Card.TLabel").pack(anchor="w")
        self.target_ratio_combo = ttk.Combobox(
            input_card, textvariable=self.target_ratio, values=RATIO_CHOICES,
            state="readonly", width=18
        )
        self.target_ratio_combo.pack(anchor="w", fill="x", pady=(3, 8))
        self.target_ratio_combo.bind("<<ComboboxSelected>>", self._toggle_custom_ratio)

        ttk.Label(input_card, text="Dimensions divisible by", style="Card.TLabel").pack(
            anchor="w"
        )
        self.divisibility_combo = ttk.Combobox(
            input_card, textvariable=self.divisibility, values=DIVISIBILITY_CHOICES,
            state="readonly", width=18
        )
        self.divisibility_combo.pack(anchor="w", fill="x", pady=(3, 8))

        ttk.Label(input_card, text="Custom aspect ratio", style="Card.TLabel").pack(
            anchor="w"
        )
        self.custom_ratio_entry = ttk.Entry(
            input_card, textvariable=self.custom_target_ratio, width=20,
            state="disabled"
        )
        self.custom_ratio_entry.pack(anchor="w", fill="x", pady=(3, 0))

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=(0, 8))
        ttk.Button(
            buttons, text="Calculate", style="Accent.TButton",
            command=self.calculate
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(
            buttons, text="Copy resolution", command=self.copy_result
        ).pack(side="left", fill="x", expand=True, padx=(6, 0))

        result_card = ttk.Frame(outer, style="Card.TFrame", padding=(18, 16))
        result_card.pack(fill="both", expand=True)

        self.result_value = ttk.Label(
            result_card, text="—", style="Value.TLabel"
        )
        self.result_value.pack(anchor="w", pady=(0, 2))
        ttk.Label(
            result_card, text="Width × Height (pixels)", style="Card.TLabel"
        ).pack(anchor="w")

        self.actual_mp_value = ttk.Label(
            result_card, text="Actual size: —", style="Card.TLabel"
        )
        self.actual_mp_value.pack(anchor="w", pady=(16, 0))
        self.ratio_value = ttk.Label(
            result_card, text="Aspect ratio: —", style="Card.TLabel"
        )
        self.ratio_value.pack(anchor="w", pady=(7, 0))
        self.divisibility_value = ttk.Label(
            result_card, text="Divisibility: —", style="Card.TLabel"
        )
        self.divisibility_value.pack(anchor="w", pady=(7, 0))
        self.difference_value = ttk.Label(
            result_card, text="Difference from target: —", style="Card.TLabel"
        )
        self.difference_value.pack(anchor="w", pady=(7, 0))
        self.status_value = ttk.Label(
            result_card, text="Enter a target megapixel size to calculate.",
            style="Card.TLabel", wraplength=500, justify="left"
        )
        self.status_value.pack(anchor="w", pady=(16, 0))

        self.mp_entry.bind("<KeyRelease>", lambda _event: self.calculate())
        self.custom_ratio_entry.bind("<KeyRelease>", lambda _event: self.calculate())
        self.mp_entry.bind("<Return>", lambda _event: self.calculate())
        self.custom_ratio_entry.bind("<Return>", lambda _event: self.calculate())
        self.divisibility_combo.bind(
            "<<ComboboxSelected>>", lambda _event: self.calculate()
        )

    # ------------------------------------------------------------------
    # Stage 1 image workspace: loading, display and source information.
    # ------------------------------------------------------------------
    def _build_image_tab(self) -> None:
        """Build one Paint-style image workspace with a single editing canvas."""
        outer = ttk.Frame(self.image_tab, padding=6)
        outer.pack(fill="both", expand=True)

        ribbon = ttk.Frame(outer, padding=(4, 3))
        ribbon.pack(fill="x", pady=(0, 5))

        tool_specs = (
            ("Select", "Select"),
            ("Magic wand", "Magic Wand"),
            ("Pen", "Pen"),
            ("Eraser", "Eraser"),
            ("Fill", "Fill"),
            ("Picker", "Color Picker"),
        )
        self.paint_tool_buttons = {}
        for label, tool in tool_specs:
            button = ttk.Button(
                ribbon, text=label, style="SelectionActive.TButton" if tool == "Select"
                else "Selection.TButton",
                command=lambda selected=tool: self.set_paint_tool(selected),
            )
            button.pack(side="left", padx=(0, 4))
            self.paint_tool_buttons[tool] = button

        ttk.Label(ribbon, text="Brush / tolerance").pack(side="left", padx=(8, 3))
        self.paint_brush_spinbox = ttk.Spinbox(
            ribbon, textvariable=self.brush_size, from_=1, to=200, width=5
        )
        self.paint_brush_spinbox.pack(side="left", padx=(0, 8))
        ttk.Button(ribbon, text="Undo", command=self.undo_edit).pack(side="left", padx=2)
        ttk.Button(ribbon, text="Redo", command=self.redo_edit).pack(side="left", padx=2)
        ttk.Button(ribbon, text="Zoom −", command=lambda: self.zoom_original(-1)).pack(
            side="right", padx=2
        )
        self.zoom_label = tk.StringVar(value="100%")
        ttk.Label(ribbon, textvariable=self.zoom_label).pack(side="right", padx=5)
        ttk.Button(ribbon, text="Zoom +", command=lambda: self.zoom_original(1)).pack(
            side="right", padx=2
        )
        ttk.Button(ribbon, text="Fit", command=self.reset_original_zoom).pack(
            side="right", padx=2
        )

        self.selection_toolbar = ttk.Frame(outer)
        self.selection_toolbar.pack(fill="x", pady=(0, 5))
        self.selection_tool_buttons = {}
        for label, tool in (
            ("Rectangle", "Rectangle"),
            ("Free-form", "Free-form Lasso"),
            ("Polygon", "Polygonal Lasso"),
        ):
            button = ttk.Button(
                self.selection_toolbar, text=label,
                style="SelectionActive.TButton" if tool == "Rectangle"
                else "Selection.TButton",
                command=lambda selected=tool: self._set_selection_tool(selected),
            )
            button.pack(side="left", padx=(0, 4))
            self.selection_tool_buttons[tool] = button
        ttk.Button(
            self.selection_toolbar, text="Select all", command=self.select_all
        ).pack(side="left", padx=(8, 4))
        ttk.Button(
            self.selection_toolbar, text="Invert", command=self.invert_selection
        ).pack(side="left", padx=4)
        self.selection_mode_combo = ttk.Combobox(
            self.selection_toolbar, textvariable=self.selection_mode,
            values=("Replace", "Add", "Subtract"), state="readonly", width=9
        )
        self.selection_mode_combo.pack(side="left", padx=4)
        ttk.Button(
            self.selection_toolbar, text="Clear selection", command=self.clear_selection
        ).pack(side="left", padx=4)
        self.finish_polygon_button = ttk.Button(
            self.selection_toolbar, text="Finish polygon",
            command=self.finish_polygon_selection, state="disabled"
        )
        self.finish_polygon_button.pack(side="left", padx=4)
        self.clear_selection_button = ttk.Button(
            self.selection_toolbar, text="Clear selection",
            command=self.clear_selection, state="disabled"
        )
        # Kept as a state handle for selection operations; the visible action
        # is the menu/toolbar command above.
        self.import_selection_button = ttk.Button(
            self.selection_toolbar, text="Selection ready", state="disabled"
        )

        canvas_frame = ttk.Frame(outer)
        canvas_frame.pack(fill="both", expand=True)
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)
        self.preview_canvas = tk.Canvas(
            canvas_frame, background="#bfc5ce", highlightthickness=0,
            width=900, height=600, xscrollincrement=24, yscrollincrement=24,
        )
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.preview_vscroll = ttk.Scrollbar(
            canvas_frame, orient="vertical", command=self.preview_canvas.yview
        )
        self.preview_vscroll.grid(row=0, column=1, sticky="ns")
        self.preview_hscroll = ttk.Scrollbar(
            canvas_frame, orient="horizontal", command=self.preview_canvas.xview
        )
        self.preview_hscroll.grid(row=1, column=0, sticky="ew")
        self.preview_canvas.configure(
            xscrollcommand=self.preview_hscroll.set,
            yscrollcommand=self.preview_vscroll.set,
        )
        self.preview_canvas.bind("<Configure>", self._redraw_preview)
        self.preview_canvas.bind("<ButtonPress-1>", self._paint_mouse_down)
        self.preview_canvas.bind("<B1-Motion>", self._paint_mouse_drag)
        self.preview_canvas.bind("<ButtonRelease-1>", self._paint_mouse_up)
        self.preview_canvas.bind("<Button-3>", self._finish_polygon_event)
        self.preview_canvas.bind("<Double-Button-1>", self._finish_polygon_event)
        self.preview_canvas.bind("<Motion>", self._selection_mouse_move)
        self.preview_canvas.bind("<MouseWheel>", self._on_original_mousewheel)
        self.preview_canvas.bind("<Button-4>", self._on_original_mousewheel)
        self.preview_canvas.bind("<Button-5>", self._on_original_mousewheel)
        self.selection_summary = tk.StringVar(value="No selection")
        self.image_status = tk.StringVar(
            value="Open an image from File > Open, or drag an image onto the canvas."
        )
        status = ttk.Frame(outer)
        status.pack(fill="x", pady=(5, 0))
        ttk.Label(
            status, textvariable=self.image_status, style="Subtitle.TLabel"
        ).pack(side="left", fill="x", expand=True)
        ttk.Label(
            status, textvariable=self.selection_summary, style="Subtitle.TLabel"
        ).pack(side="right", padx=(8, 0))

        self.image_info_vars = {}
        self._draw_preview_placeholder()
        if self.drag_drop_enabled:
            self._register_drop_target(self.preview_canvas)
        if not PIL_AVAILABLE:
            self.image_status.set("Pillow is required for Image Preparation.")

    def _on_info_mousewheel(self, event) -> str:
        if getattr(event, "delta", 0):
            self.info_canvas.yview_scroll(int(-event.delta / 120), "units")
        return "break"

    def set_image_workflow(self, workflow: str) -> None:
        self.image_workflow = "canvas" if workflow == "canvas" else "resolution"
        is_canvas = self.image_workflow == "canvas"
        self.resolution_workflow_button.configure(
            style="Nav.TButton" if is_canvas else "NavActive.TButton"
        )
        self.canvas_workflow_button.configure(
            style="NavActive.TButton" if is_canvas else "Nav.TButton"
        )
        if is_canvas:
            self.selection_toolbar.grid()
            self.resolution_actions.pack_forget()
            self.canvas_actions.pack(fill="x")
            self.output_fit_combo.configure(state="disabled")
            self.output_save_bar.pack(fill="x", pady=(5, 0))
            self.output_card.configure(text="Canvas preview")
            self.save_output_button.configure(
                state="normal" if self.edit_canvas_ready else "disabled"
            )
            self.image_status.set(
                "Canvas Editing: choose the final canvas size, create it, select an area in the source, then import it."
            )
        else:
            self.selection_toolbar.grid_remove()
            self.canvas_actions.pack_forget()
            self.resolution_actions.pack(fill="x")
            self.output_fit_combo.configure(state="readonly")
            self.output_save_bar.pack(fill="x", pady=(5, 0))
            self.output_card.configure(text="Output preview")
            self.save_output_button.configure(
                state="normal" if self.output_image is not None and self.output_is_current
                else "disabled"
            )
            self.image_status.set(
                "Resolution Change: load an image, choose output settings, generate a preview, and save."
            )
        self._redraw_output_preview()

    def _register_drop_target(self, widget: tk.Widget) -> None:
        if not self.drag_drop_enabled:
            return
        try:
            widget.drop_target_register(DND_FILES)  # type: ignore[attr-defined]
            widget.dnd_bind("<<Drop>>", self._handle_file_drop)  # type: ignore[attr-defined]
        except (AttributeError, tk.TclError):
            self.drag_drop_enabled = False
            self.image_status.set("Drag-and-drop is unavailable here. Use Browse image instead.")

    def _draw_preview_placeholder(self) -> None:
        self.preview_geometry = None
        self.preview_canvas.delete("all")
        width = max(1, self.preview_canvas.winfo_width())
        height = max(1, self.preview_canvas.winfo_height())
        self.preview_canvas.configure(scrollregion=(0, 0, width, height))
        self.preview_canvas.create_text(
            width // 2, height // 2,
            text="Your image preview will appear here\n\nChoose File > Open, or drag an image into this area",
            fill=self._theme_colors()["preview_text"],
            font=("Segoe UI", 13),
            justify="center",
        )

    def _handle_file_drop(self, event) -> str:
        try:
            dropped_paths = self.root.tk.splitlist(event.data)
        except (tk.TclError, TypeError):
            self.image_status.set("The dropped file could not be read. Try Browse image instead.")
            return "break"

        if not dropped_paths:
            return "break"
        if len(dropped_paths) > 1:
            self.image_status.set("Multiple files were dropped; loading the first one.")
        self.load_image(dropped_paths[0])
        return "break"

    def browse_image(self) -> None:
        if not PIL_AVAILABLE:
            messagebox.showerror(
                "Image support unavailable",
                "The image viewer component is missing. Please use the packaged Windows executable.",
            )
            return
        path = filedialog.askopenfilename(
            title="Choose an image",
            filetypes=IMAGE_FILE_TYPES,
        )
        if path:
            self.load_image(path)

    def load_image(self, image_path: str | os.PathLike[str]) -> None:
        if not PIL_AVAILABLE or Image is None or ImageOps is None:
            messagebox.showerror(
                "Image support unavailable",
                "Pillow is required for image preview. Please use the packaged Windows executable.",
            )
            return

        path = Path(image_path).expanduser()
        if not path.is_file():
            messagebox.showerror("Unable to open image", f"File not found:\n{path}")
            return

        try:
            with Image.open(path) as opened_image:
                image_format = opened_image.format or path.suffix.lstrip(".").upper() or "Unknown"
                color_mode = opened_image.mode
                frame_count = getattr(opened_image, "n_frames", 1)
                dpi_value = opened_image.info.get("dpi")
                oriented_image = ImageOps.exif_transpose(opened_image)
                oriented_image.load()
                loaded_copy = oriented_image.copy()
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError if PIL_AVAILABLE else OSError) as error:
            messagebox.showerror(
                "Unable to open image",
                f"This file could not be opened as an image.\n\n{path.name}\n\nDetails: {error}",
            )
            return
        except Exception as error:  # Guard against damaged or unusual image metadata.
            messagebox.showerror(
                "Unable to open image",
                f"An unexpected error occurred while reading this image.\n\n{error}",
            )
            return

        try:
            file_size = path.stat().st_size
        except OSError:
            file_size = 0

        width, height = loaded_copy.size
        if width <= 0 or height <= 0:
            messagebox.showerror("Unable to open image", "The image has invalid dimensions.")
            return

        self.current_image = loaded_copy
        self.pending_resolution_selection = None
        self.resolution_resize_backup = None
        self._unbind_resolution_selection_keys()
        self.current_image_path = path.resolve()
        self.original_image_path = path.resolve()
        self.preview_zoom = 1.0
        self.selection_mask = None
        self.edit_undo_stack.clear()
        self.edit_redo_stack.clear()
        self.edit_clipboard = None
        self._discard_active_selection_gesture()
        self.selection_summary.set("No selection")
        self.clear_selection_button.configure(state="disabled")
        self.import_selection_button.configure(state="disabled")
        ratio = Fraction(width, height)
        megapixels = width * height / 1_000_000
        self.image_status.set(
            f"Loaded {path.name}  •  {width:,} × {height:,} px  •  "
            f"{megapixels:.3f} MP. The original file is protected."
        )
        self._redraw_preview()

    def _redraw_preview(self, _event=None) -> None:
        if not hasattr(self, "preview_canvas"):
            return
        canvas_width = max(1, self.preview_canvas.winfo_width())
        canvas_height = max(1, self.preview_canvas.winfo_height())
        try:
            old_xview = self.preview_canvas.xview()[0]
            old_yview = self.preview_canvas.yview()[0]
        except tk.TclError:
            old_xview = old_yview = 0.0
        self.preview_canvas.delete("all")

        if self.current_image is None or not PIL_AVAILABLE or ImageTk is None or Image is None:
            self.preview_geometry = None
            self.preview_canvas.configure(scrollregion=(0, 0, canvas_width, canvas_height))
            self._draw_preview_placeholder()
            return

        image_width, image_height = self.current_image.size
        fit_scale = min(
            max(1, canvas_width - 20) / image_width,
            max(1, canvas_height - 20) / image_height,
        )
        self.preview_scale = max(0.01, fit_scale * self.preview_zoom)
        display_width = max(1, int(round(image_width * self.preview_scale)))
        display_height = max(1, int(round(image_height * self.preview_scale)))
        offset_x = 8
        offset_y = 8
        self.preview_geometry = (
            offset_x, offset_y, display_width, display_height, self.preview_scale
        )

        preview = self.current_image.resize(
            (display_width, display_height), Image.Resampling.LANCZOS
        )
        if preview.mode not in ("RGB", "RGBA"):
            preview = preview.convert("RGBA" if "transparency" in preview.info else "RGB")
        self.preview_photo = ImageTk.PhotoImage(preview)
        self.preview_canvas.create_image(
            offset_x, offset_y, image=self.preview_photo, anchor="nw", tags=("source_image",)
        )
        self.preview_canvas.configure(
            scrollregion=(
                0, 0, max(canvas_width, display_width + 16),
                max(canvas_height, display_height + 16),
            )
        )
        self.preview_canvas.xview_moveto(old_xview)
        self.preview_canvas.yview_moveto(old_yview)
        self.zoom_label.set(f"{self.preview_zoom * 100:.0f}%")
        self._draw_selection_overlay()
        self._draw_live_selection()

    def zoom_original(self, direction: int) -> None:
        if self.current_image is None:
            return
        if direction > 0:
            self.preview_zoom = min(8.0, self.preview_zoom * 1.25)
        elif direction < 0:
            self.preview_zoom = max(0.25, self.preview_zoom / 1.25)
        self._redraw_preview()
        self.image_status.set(
            f"Original image zoom: {self.preview_zoom * 100:.0f}%. Use the scrollbars to move around the enlarged image."
        )

    def reset_original_zoom(self) -> None:
        self.preview_zoom = 1.0
        self._redraw_preview()

    def _on_original_mousewheel(self, event) -> str:
        if getattr(event, "num", None) == 4:
            self.zoom_original(1)
        elif getattr(event, "num", None) == 5:
            self.zoom_original(-1)
        elif getattr(event, "delta", 0) > 0:
            self.zoom_original(1)
        elif getattr(event, "delta", 0) < 0:
            self.zoom_original(-1)
        return "break"

    def _event_canvas_point(self, event) -> tuple[float, float]:
        return (
            self.preview_canvas.canvasx(event.x),
            self.preview_canvas.canvasy(event.y),
        )

    def _image_to_canvas_point(self, point: tuple[int, int]) -> tuple[float, float]:
        if self.preview_geometry is None:
            return (0.0, 0.0)
        left, top, _width, _height, scale = self.preview_geometry
        return (left + point[0] * scale, top + point[1] * scale)

    def _canvas_to_image_point(self, event_x: float, event_y: float):
        if self.current_image is None or self.preview_geometry is None:
            return None
        canvas_x = self.preview_canvas.canvasx(event_x)
        canvas_y = self.preview_canvas.canvasy(event_y)
        left, top, display_width, display_height, scale = self.preview_geometry
        if not (
            left <= canvas_x < left + display_width
            and top <= canvas_y < top + display_height
        ):
            return None
        image_width, image_height = self.current_image.size
        x = int((canvas_x - left) / scale)
        y = int((canvas_y - top) / scale)
        return (
            max(0, min(image_width - 1, x)),
            max(0, min(image_height - 1, y)),
        )

    def _draw_selection_overlay(self) -> None:
        self.selection_photo = None
        if (
            self.selection_mask is None or self.preview_geometry is None
            or Image is None or ImageTk is None
        ):
            return
        left, top, display_width, display_height, _scale = self.preview_geometry
        resized_mask = self.selection_mask.resize(
            (display_width, display_height), Image.Resampling.NEAREST
        )
        alpha = resized_mask.point(lambda value: int(value * 0.34))
        overlay = Image.new(
            "RGBA", (display_width, display_height),
            self._theme_colors()["selection"],
        )
        overlay.putalpha(alpha)
        self.selection_photo = ImageTk.PhotoImage(overlay)
        self.preview_canvas.create_image(
            left, top, image=self.selection_photo, anchor="nw", tags=("selection",)
        )
        bounds = self.selection_mask.getbbox()
        if bounds is not None:
            x1, y1 = self._image_to_canvas_point((bounds[0], bounds[1]))
            x2, y2 = self._image_to_canvas_point((bounds[2], bounds[3]))
            handle_x = (x1 + x2) / 2
            handle_y = y1 - 18
            color = self._theme_colors()["selection"]
            self.preview_canvas.create_rectangle(
                x1, y1, x2, y2, outline=color, width=1, dash=(4, 3), tags=("selection_bounds",)
            )
            self.preview_canvas.create_line(
                handle_x, y1, handle_x, handle_y, fill=color, width=2, tags=("rotation_handle",)
            )
            self.preview_canvas.create_oval(
                handle_x - 5, handle_y - 5, handle_x + 5, handle_y + 5,
                fill="#ffffff", outline=color, width=2, tags=("rotation_handle",)
            )
            for hx, hy in ((x1, y1), (x2, y1), (x1, y2), (x2, y2)):
                self.preview_canvas.create_rectangle(
                    hx - 4, hy - 4, hx + 4, hy + 4,
                    fill="#ffffff", outline=color, width=2, tags=("resize_handle",)
                )

    def _draw_live_selection(self) -> None:
        color = self._theme_colors()["selection"]
        if self.pending_resolution_selection is not None:
            r = self.pending_resolution_selection
            p1 = self._image_to_canvas_point((r["x"], r["y"]))
            p2 = self._image_to_canvas_point((r["x"] + r["width"], r["y"] + r["height"]))
            self.preview_canvas.create_rectangle(*p1, *p2, outline="#ffffff", width=3, dash=(5, 3), tags=("live",))
            self.preview_canvas.create_rectangle(*p1, *p2, outline="#111111", width=1, dash=(5, 3), tags=("live",))
            return
        if self.pending_resolution_selection is not None:
            r = self.pending_resolution_selection
            p1 = self._image_to_canvas_point((r["x"], r["y"]))
            p2 = self._image_to_canvas_point((r["x"] + r["width"], r["y"] + r["height"]))
            self.preview_canvas.create_rectangle(*p1, *p2, outline="#ffffff", width=3, dash=(5, 3), tags=("live",))
            self.preview_canvas.create_rectangle(*p1, *p2, outline="#111111", width=1, dash=(5, 3), tags=("live",))
            return
        if self.selection_tool.get() == "Rectangle" and self.selection_start_canvas:
            end = self.selection_drag_current or self.selection_start_canvas
            self.preview_canvas.create_rectangle(
                self.selection_start_canvas[0], self.selection_start_canvas[1],
                end[0], end[1], outline=color, width=2, dash=(5, 3), tags=("live",),
            )
        elif len(self.active_image_points) >= 2:
            canvas_points = [
                self._image_to_canvas_point(point) for point in self.active_image_points
            ]
            flattened = [coordinate for point in canvas_points for coordinate in point]
            self.preview_canvas.create_line(
                *flattened, fill=color, width=2, dash=(5, 3),
                smooth=False, tags=("live",),
            )
        if (
            self.selection_tool.get() == "Polygonal Lasso"
            and self.polygon_active and self.active_image_points
        ):
            x, y = self._image_to_canvas_point(self.active_image_points[0])
            self.preview_canvas.create_oval(
                x - 4, y - 4, x + 4, y + 4, outline=color, width=2, tags=("live",)
            )
        if getattr(self, "selection_resize_preview", None) is not None:
            x1, y1, x2, y2 = self.selection_resize_preview
            self.preview_canvas.create_rectangle(
                x1, y1, x2, y2, outline="#ffffff", width=3, dash=(5, 3), tags=("resize_preview",)
            )
            self.preview_canvas.create_rectangle(
                x1, y1, x2, y2, outline=color, width=1, dash=(5, 3), tags=("resize_preview",)
            )
        if (
            getattr(self, "selection_rotation_origin", None) is not None
            and getattr(self, "selection_rotation_current_point", None) is not None
        ):
            cx, cy, _start = self.selection_rotation_origin
            pointer = self.selection_rotation_current_point
            self.preview_canvas.create_line(
                cx, cy, pointer[0], pointer[1],
                fill=color, width=2, tags=("rotation_preview",)
            )

    def _update_selection_tool_styles(self) -> None:
        for tool_name, button in self.selection_tool_buttons.items():
            button.configure(
                style="SelectionActive.TButton"
                if tool_name == self.selection_tool.get() else "Selection.TButton"
            )

    def _set_selection_tool(self, tool_name: str) -> None:
        if tool_name not in ("Rectangle", "Free-form Lasso", "Polygonal Lasso"):
            return
        self._discard_active_selection_gesture()
        self.selection_tool.set(tool_name)
        self._update_selection_tool_styles()
        instructions = {
            "Rectangle": "Rectangular Marquee: press and drag to select an area.",
            "Free-form Lasso": "Free-form Lasso: press and drag around the area.",
            "Polygonal Lasso": "Polygonal Lasso: click corners, then Finish or right-click.",
        }
        self.image_status.set(instructions[tool_name])
        self._redraw_preview()

    def _discard_active_selection_gesture(self) -> None:
        self.selection_start_image = None
        self.selection_start_canvas = None
        self.selection_drag_current = None
        self.active_image_points = []
        self.active_canvas_points = []
        self.polygon_active = False
        if hasattr(self, "finish_polygon_button"):
            self.finish_polygon_button.configure(state="disabled")

    def _selection_mouse_down(self, event) -> str:
        if self.pending_resolution_selection is not None:
            point = self._canvas_to_image_point(event.x, event.y)
            r = self.pending_resolution_selection
            if point and r["x"] <= point[0] < r["x"] + r["width"] and r["y"] <= point[1] < r["y"] + r["height"]:
                self.resolution_selection_drag_offset = (point[0] - r["x"], point[1] - r["y"])
            return "break"
        if self.current_image is None:
            return "break"
        canvas_point = self._event_canvas_point(event)
        if self.selection_mask is not None:
            bounds = self.selection_mask.getbbox()
            if bounds is not None:
                x1, y1 = self._image_to_canvas_point((bounds[0], bounds[1]))
                x2, y2 = self._image_to_canvas_point((bounds[2], bounds[3]))
                handle = ((x1 + x2) / 2, y1 - 18)
                if math.hypot(canvas_point[0] - handle[0], canvas_point[1] - handle[1]) <= 9:
                    cx = (bounds[0] + bounds[2]) / 2
                    cy = (bounds[1] + bounds[3]) / 2
                    center = self._image_to_canvas_point((int(cx), int(cy)))
                    self.selection_rotation_origin = (
                        center[0], center[1],
                        math.atan2(canvas_point[1] - center[1], canvas_point[0] - center[0]),
                    )
                    self.selection_rotation_current_angle = 0.0
                    self.selection_rotation_current_point = canvas_point
                    self.image_status.set("Drag the rotation handle to rotate the selection; release to apply.")
                    return "break"
                corners = ((x1, y1), (x2, y1), (x1, y2), (x2, y2))
                for hx, hy in corners:
                    if math.hypot(canvas_point[0] - hx, canvas_point[1] - hy) <= 9:
                        center = ((x1 + x2) / 2, (y1 + y2) / 2)
                        self.selection_resize_origin = (
                            center, bounds[2] - bounds[0], bounds[3] - bounds[1],
                            abs(x2 - x1) / 2, abs(y2 - y1) / 2,
                            self.selection_mask.copy(),
                        )
                        self.selection_resize_preview = (x1, y1, x2, y2)
                        self.image_status.set("Drag a corner handle to resize proportionally; release to apply.")
                        return "break"
        point = self._canvas_to_image_point(event.x, event.y)
        if point is None:
            return "break"

        if (
            self.selection_mode.get() == "Replace"
            and self.selection_mask is not None
            and self.selection_mask.getpixel(point) > 0
        ):
            bounds = self.selection_mask.getbbox()
            if bounds is not None:
                self.selection_move_offset = (point[0] - bounds[0], point[1] - bounds[1])
                self.selection_move_origin = bounds
                self.selection_move_cutout = self._selection_cutout()[0]
                self.selection_move_original_mask = self.selection_mask.copy()
                self.selection_move_position = (bounds[0], bounds[1])
                return "break"

        if self.selection_tool.get() == "Polygonal Lasso":
            if not self.polygon_active:
                self.polygon_active = True
                self.active_image_points = []
                self.active_canvas_points = []
            self.active_image_points.append(point)
            self.active_canvas_points.append(canvas_point)
            self.finish_polygon_button.configure(
                state="normal" if len(self.active_image_points) >= 3 else "disabled"
            )
            self._redraw_preview()
            return "break"

        self._discard_active_selection_gesture()
        self.selection_start_image = point
        self.selection_start_canvas = canvas_point
        self.active_image_points = [point]
        self.active_canvas_points = [canvas_point]
        self.selection_drag_current = canvas_point
        return "break"

    def _selection_mouse_drag(self, event) -> str:
        if self.pending_resolution_selection is not None:
            if self.resolution_selection_drag_offset is not None:
                point = self._canvas_to_image_point(event.x, event.y)
                if point:
                    r = self.pending_resolution_selection
                    ox, oy = self.resolution_selection_drag_offset
                    r["x"] = max(0, min(self.current_image.width-r["width"], point[0]-ox))
                    r["y"] = max(0, min(self.current_image.height-r["height"], point[1]-oy))
                    self._redraw_preview()
            return "break"
        if getattr(self, "selection_resize_origin", None) is not None:
            point = self._event_canvas_point(event)
            center, start_width, start_height, half_width, half_height, _mask = self.selection_resize_origin
            scale_x = abs(point[0] - center[0]) / max(1.0, half_width)
            scale_y = abs(point[1] - center[1]) / max(1.0, half_height)
            factor = max(0.02, scale_x, scale_y)
            width = max(1, int(round(start_width * factor)))
            height = max(1, int(round(start_height * factor)))
            display_half_width = width * self.preview_scale / 2
            display_half_height = height * self.preview_scale / 2
            self.selection_resize_preview = (
                center[0] - display_half_width, center[1] - display_half_height,
                center[0] + display_half_width, center[1] + display_half_height,
            )
            self.selection_resize_dimensions = (width, height)
            self._redraw_preview()
            return "break"
        if getattr(self, "selection_rotation_origin", None) is not None:
            point = self._event_canvas_point(event)
            cx, cy, start_angle = self.selection_rotation_origin
            current_angle = math.atan2(point[1] - cy, point[0] - cx)
            self.selection_rotation_current_angle = math.degrees(current_angle - start_angle)
            self.selection_rotation_current_point = point
            self._redraw_preview()
            return "break"
        if self.selection_move_offset is not None:
            point = self._canvas_to_image_point(event.x, event.y)
            if point is not None:
                ox, oy = self.selection_move_offset
                x = max(0, min(self.current_image.width - self.selection_move_cutout.width,
                               point[0] - ox))
                y = max(0, min(self.current_image.height - self.selection_move_cutout.height,
                               point[1] - oy))
                self.selection_move_position = (x, y)
                moved = Image.new("L", self.current_image.size, 0)
                moved.paste(self.selection_move_original_mask.crop(self.selection_move_origin), (x, y))
                self.selection_mask = moved
                self._redraw_preview()
            return "break"
        if (
            self.selection_tool.get() == "Polygonal Lasso"
            or self.selection_start_image is None
        ):
            return "break"
        point = self._canvas_to_image_point(event.x, event.y)
        if point is None and self.preview_geometry is not None:
            left, top, width, height, _scale = self.preview_geometry
            view_x = self.preview_canvas.canvasx(event.x)
            view_y = self.preview_canvas.canvasy(event.y)
            point = self._canvas_to_image_point(
                min(max(event.x, 0), self.preview_canvas.winfo_width() - 1),
                min(max(event.y, 0), self.preview_canvas.winfo_height() - 1),
            )
            if point is None:
                image_width, image_height = self.current_image.size
                x = int((min(max(view_x, left), left + width - 1) - left) / self.preview_scale)
                y = int((min(max(view_y, top), top + height - 1) - top) / self.preview_scale)
                point = (max(0, min(image_width - 1, x)),
                         max(0, min(image_height - 1, y)))
        if point is None:
            return "break"

        canvas_point = self._event_canvas_point(event)
        self.selection_drag_current = canvas_point
        if self.selection_tool.get() == "Free-form Lasso":
            if (
                not self.active_image_points
                or abs(canvas_point[0] - self.active_canvas_points[-1][0])
                + abs(canvas_point[1] - self.active_canvas_points[-1][1]) >= 2
            ):
                self.active_image_points.append(point)
                self.active_canvas_points.append(canvas_point)
        self._redraw_preview()
        return "break"

    def _selection_mouse_up(self, event) -> str:
        if self.pending_resolution_selection is not None:
            self.resolution_selection_drag_offset = None
            return "break"
        if self.current_image is None:
            return "break"
        if getattr(self, "selection_resize_origin", None) is not None:
            _center, _start_width, _start_height, _half_width, _half_height, original_mask = self.selection_resize_origin
            dimensions = getattr(self, "selection_resize_dimensions", None)
            self.selection_resize_origin = None
            self.selection_resize_preview = None
            self.selection_resize_dimensions = None
            if dimensions is not None:
                self._push_undo()
                self.current_image, self.selection_mask = resize_selected_region(
                    self.current_image, original_mask, dimensions[0], dimensions[1]
                )
                self._create_selection_summary_from_mask("Resized")
                self.image_status.set(
                    f"Selection resized to {dimensions[0]:,} × {dimensions[1]:,} px; canvas expanded if needed."
                )
            self._redraw_preview()
            return "break"
        if getattr(self, "selection_rotation_origin", None) is not None:
            degrees = float(getattr(self, "selection_rotation_current_angle", 0.0))
            self.selection_rotation_origin = None
            self.selection_rotation_current_angle = 0.0
            self.selection_rotation_current_point = None
            if abs(degrees) >= 0.5:
                # Pointer movement uses screen coordinates (Y increases downward),
                # opposite to Pillow rotation angles.
                self.transform_selection(-degrees)
            else:
                self._redraw_preview()
            return "break"
        if self.selection_move_offset is not None:
            cutout = self.selection_move_cutout
            original_mask = self.selection_move_original_mask
            moved_mask = self.selection_mask
            self.selection_mask = original_mask
            self._push_undo()
            self.selection_mask = moved_mask
            x, y = self.selection_move_position
            base = self.current_image.convert("RGBA")
            white = Image.new("RGBA", self.current_image.size, (255, 255, 255, 255))
            base.paste(white, (0, 0), original_mask)
            base.alpha_composite(cutout, (x, y))
            self.current_image = base.convert("RGB")
            self.selection_move_offset = None
            self.selection_move_origin = None
            self.selection_move_cutout = None
            self.selection_move_original_mask = None
            self.selection_move_position = None
            self._redraw_preview()
            self.image_status.set("Selection moved. Original area filled white.")
            return "break"
        tool = self.selection_tool.get()
        if tool == "Polygonal Lasso" or self.selection_start_image is None:
            return "break"
        end_point = self._canvas_to_image_point(event.x, event.y)
        if end_point is None and self.preview_geometry is not None:
            left, top, width, height, _scale = self.preview_geometry
            view_x = self.preview_canvas.canvasx(event.x)
            view_y = self.preview_canvas.canvasy(event.y)
            image_width, image_height = self.current_image.size
            x = int((min(max(view_x, left), left + width - 1) - left) / self.preview_scale)
            y = int((min(max(view_y, top), top + height - 1) - top) / self.preview_scale)
            end_point = (max(0, min(image_width - 1, x)),
                         max(0, min(image_height - 1, y)))
        if end_point is not None:
            if tool == "Rectangle":
                self._create_selection("Rectangle", [self.selection_start_image, end_point])
            else:
                if not self.active_image_points or self.active_image_points[-1] != end_point:
                    self.active_image_points.append(end_point)
                self._create_selection("Free-form Lasso", self.active_image_points)
        self._discard_active_selection_gesture()
        self._redraw_preview()
        return "break"

    def _selection_mouse_move(self, event) -> None:
        if (
            self.current_image is not None
            and self.selection_tool.get() == "Polygonal Lasso"
            and self.polygon_active and self.active_image_points
        ):
            self.preview_canvas.delete("live")
            self._draw_live_selection()
            x, y = self._image_to_canvas_point(self.active_image_points[-1])
            current = self._event_canvas_point(event)
            self.preview_canvas.create_line(
                x, y, current[0], current[1],
                fill=self._theme_colors()["selection"], width=2,
                dash=(5, 3), tags=("live",),
            )

    def _create_selection(self, tool_name: str, points: list[tuple[int, int]]) -> None:
        if Image is None or ImageDraw is None or self.current_image is None:
            return
        if len(points) < 2:
            self.image_status.set("The selection was too small. Please try again.")
            return

        mask = Image.new("L", self.current_image.size, 0)
        draw = ImageDraw.Draw(mask)
        if tool_name == "Rectangle":
            x1, y1 = points[0]
            x2, y2 = points[-1]
            left, right = sorted((x1, x2))
            top, bottom = sorted((y1, y2))
            if left == right or top == bottom:
                self.image_status.set("The rectangular selection is too small.")
                return
            draw.rectangle((left, top, right, bottom), fill=255)
        else:
            if len(points) < 3:
                self.image_status.set("A lasso selection needs at least three points.")
                return
            draw.polygon(points, fill=255)

        if self.selection_mask is not None and self.selection_mode.get() != "Replace":
            if self.selection_mode.get() == "Add":
                mask = ImageChops.lighter(self.selection_mask, mask)
            else:
                mask = ImageChops.subtract(self.selection_mask, mask)
        self._push_undo()
        self.selection_mask = mask
        self._create_selection_summary_from_mask(tool_name)
        self.image_status.set(
            f"{tool_name} selection updated. Use Edit to copy, cut, move, rotate, resize, or fill it."
        )
        self._redraw_preview()

    def finish_polygon_selection(self, _event=None) -> str:
        if not self.polygon_active:
            return "break"
        if len(self.active_image_points) >= 3:
            self._create_selection("Polygonal Lasso", list(self.active_image_points))
        else:
            self.image_status.set("Add at least three polygon points before finishing.")
        self._discard_active_selection_gesture()
        self._redraw_preview()
        return "break"

    def _finish_polygon_event(self, _event=None) -> str:
        if self.selection_tool.get() == "Polygonal Lasso":
            return self.finish_polygon_selection()
        return "break"

    def clear_selection(self) -> None:
        if self.pending_resolution_selection is not None:
            self.cancel_resolution_selection()
            return
        if self.selection_mask is not None and self.current_image is not None:
            self._push_undo()
        self.selection_mask = None
        self._discard_active_selection_gesture()
        self.selection_summary.set("No selection")
        self.clear_selection_button.configure(state="disabled")
        self.import_selection_button.configure(state="disabled")
        self.image_status.set("Selection cleared.")
        self._redraw_preview()

    def clear_image(self) -> None:
        self.current_image = None
        self.current_image_path = None
        self.preview_photo = None
        self.preview_zoom = 1.0
        self.selection_mask = None
        self._discard_active_selection_gesture()
        self.selection_summary.set("No selection. Select an area before importing.")
        self.clear_selection_button.configure(state="disabled")
        self.import_selection_button.configure(state="disabled")
        for variable in self.image_info_vars.values():
            variable.set("—")

        if self.image_workflow == "canvas":
            self.edit_object_image = None
            self.edit_object_position = (0, 0)
            self.edit_drag_offset = None
            if self.edit_canvas_ready:
                self._redraw_output_preview()
            else:
                self._draw_output_placeholder()
        else:
            self.output_image = None
            self.output_photo = None
            self.output_is_current = False
            self.save_output_button.configure(state="disabled")
            self._draw_output_placeholder()
            self.output_summary.set("No output preview generated yet.")

        self._draw_preview_placeholder()
        self.image_status.set("Image closed. The original file remains unchanged.")

    def _draw_output_placeholder(self) -> None:
        if not hasattr(self, "output_canvas"):
            return
        self.output_canvas.delete("all")
        if self.image_workflow == "canvas":
            text = (
                "Choose the final canvas size below\n\n"
                "Then press Create blank canvas"
            )
        else:
            text = "Load an image, choose output settings,\nthen generate an output preview"
        self.output_canvas.create_text(
            max(1, self.output_canvas.winfo_width() // 2),
            max(1, self.output_canvas.winfo_height() // 2),
            text=text,
            fill=self._theme_colors()["preview_text"],
            font=("Segoe UI", 13),
            justify="center",
        )

    def _get_canvas_edit_image(self, preview: bool = False):
        if not self.edit_canvas_ready or self.edit_canvas_size is None:
            raise ValueError("Create a blank canvas before editing or saving.")
        return compose_canvas_layers(
            self.edit_canvas_size,
            self.edit_background.get(),
            object_image=self.edit_object_image,
            object_position=self.edit_object_position,
            drawing_layer=self.edit_draw_layer,
            preview_max_side=1600 if preview else None,
        )

    def _redraw_output_preview(self, _event=None) -> None:
        if not hasattr(self, "output_canvas"):
            return
        canvas_width = max(1, self.output_canvas.winfo_width())
        canvas_height = max(1, self.output_canvas.winfo_height())
        self.output_canvas.delete("all")
        self.output_preview_geometry = None

        if not PIL_AVAILABLE or ImageTk is None or Image is None:
            self._draw_output_placeholder()
            return

        image_to_preview = None
        if self.image_workflow == "canvas":
            if self.edit_canvas_ready:
                try:
                    image_to_preview = self._get_canvas_edit_image(preview=True)
                except (ValueError, RuntimeError) as error:
                    self.output_summary.set(str(error))
                    self._draw_output_placeholder()
                    return
            else:
                self._draw_output_placeholder()
                return
        elif self.output_image is not None:
            image_to_preview = self.output_image

        if image_to_preview is None:
            self._draw_output_placeholder()
            return

        max_width = max(1, canvas_width - 24)
        max_height = max(1, canvas_height - 24)
        display_scale = min(max_width / image_to_preview.width,
                            max_height / image_to_preview.height)
        display_width = max(1, int(round(image_to_preview.width * display_scale)))
        display_height = max(1, int(round(image_to_preview.height * display_scale)))
        offset_x = (canvas_width - display_width) // 2
        offset_y = (canvas_height - display_height) // 2
        self.output_preview_geometry = (
            offset_x, offset_y, display_width, display_height, display_scale
        )
        preview = image_to_preview.resize(
            (display_width, display_height), Image.Resampling.LANCZOS
        )
        if preview.mode not in ("RGB", "RGBA"):
            preview = preview.convert("RGBA" if "A" in preview.getbands() else "RGB")
        self.output_photo = ImageTk.PhotoImage(preview)
        self.output_canvas.create_image(
            offset_x, offset_y, image=self.output_photo, anchor="nw"
        )

    def _output_canvas_to_image_point(self, event_x: float, event_y: float):
        if not self.edit_canvas_ready or self.output_preview_geometry is None:
            return None
        left, top, display_width, display_height, scale = self.output_preview_geometry
        if not (left <= event_x < left + display_width
                and top <= event_y < top + display_height):
            return None
        canvas_width, canvas_height = self.edit_canvas_size
        x = int((event_x - left) / scale)
        y = int((event_y - top) / scale)
        return (max(0, min(canvas_width - 1, x)),
                max(0, min(canvas_height - 1, y)))

    def create_blank_canvas(self) -> None:
        """Create a new, independent white image document in the main editor."""
        if Image is None:
            messagebox.showerror("Image support unavailable", "Pillow is required to create a canvas.")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("New canvas")
        dialog.geometry("330x190")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        width_var = tk.StringVar(value="1920")
        height_var = tk.StringVar(value="1080")
        ttk.Label(body, text="Width (pixels)").grid(row=0, column=0, sticky="w")
        ttk.Label(body, text="Height (pixels)").grid(row=0, column=1, sticky="w")
        width_entry = ttk.Entry(body, textvariable=width_var, width=13)
        height_entry = ttk.Entry(body, textvariable=height_var, width=13)
        width_entry.grid(row=1, column=0, padx=(0, 8), pady=(4, 10))
        height_entry.grid(row=1, column=1, pady=(4, 10))
        ttk.Label(body, text="A new white document is created; copied selections remain available.").grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )

        def create() -> None:
            try:
                width, height = int(width_var.get()), int(height_var.get())
                if width <= 0 or height <= 0 or width * height > MAX_OUTPUT_PIXELS:
                    raise ValueError("Enter positive dimensions within the 100 MP limit.")
            except ValueError as error:
                messagebox.showerror("Invalid canvas size", str(error), parent=dialog)
                return
            self._push_undo()
            self.current_image = create_blank_canvas_image(width, height)
            self.current_image_path = None
            self.original_image_path = None
            self.selection_mask = None
            self.pending_resolution_selection = None
            self.resolution_resize_backup = None
            self.preview_zoom = 1.0
            self.edit_undo_stack.clear()
            self.edit_redo_stack.clear()
            self._discard_active_selection_gesture()
            self.selection_summary.set("No selection")
            self.clear_selection_button.configure(state="disabled")
            self.import_selection_button.configure(state="disabled")
            self.image_status.set(
                f"New blank canvas: {width:,} × {height:,} px. Use Ctrl+V to paste a copied selection."
            )
            dialog.destroy()
            self._redraw_preview()

        buttons = ttk.Frame(body)
        buttons.grid(row=3, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Create", command=create).pack(side="right", padx=(0, 6))
        width_entry.focus_set()
        width_entry.bind("<Return>", lambda _event: create())
        height_entry.bind("<Return>", lambda _event: create())

    def import_selection_to_canvas(self) -> None:
        if not self.edit_canvas_ready or self.edit_canvas_size is None:
            messagebox.showwarning(
                "Create a canvas first", "Choose the final output size and create a blank canvas first."
            )
            return
        if self.current_image is None or self.selection_mask is None:
            messagebox.showwarning(
                "No selection", "Select an area in the Original image panel before importing it."
            )
            return
        try:
            imported, _bounds = extract_selected_object(
                self.current_image, self.selection_mask
            )
            canvas_width, canvas_height = self.edit_canvas_size
            maximum_width = max(1, int(canvas_width * 0.72))
            maximum_height = max(1, int(canvas_height * 0.72))
            scale = min(1.0, maximum_width / imported.width,
                        maximum_height / imported.height)
            if scale < 1.0:
                imported = imported.resize(
                    (max(1, int(round(imported.width * scale))),
                     max(1, int(round(imported.height * scale)))),
                    Image.Resampling.LANCZOS,
                )
            self.edit_object_image = imported
            self.edit_object_position = (
                (canvas_width - imported.width) // 2,
                (canvas_height - imported.height) // 2,
            )
            self.edit_tool.set("Move")
            self.output_summary.set(
                f"Selection imported: {imported.width:,} × {imported.height:,} px. "
                "Drag it in the canvas preview to position it."
            )
            self.image_status.set(
                "Selection imported. Move it with the Move tool, resize or rotate it, or use Eraser and Pen."
            )
            self.save_output_button.configure(state="normal")
            self._redraw_output_preview()
        except (ValueError, RuntimeError, OSError) as error:
            messagebox.showerror("Could not import selection", str(error))

    def _canvas_edit_mouse_down(self, event) -> str:
        if self.image_workflow != "canvas" or not self.edit_canvas_ready:
            return "break"
        point = self._output_canvas_to_image_point(event.x, event.y)
        if point is None:
            return "break"

        tool = self.edit_tool.get()
        if tool == "Move":
            if self.edit_object_image is None:
                self.image_status.set("Import a selection before using the Move tool.")
                return "break"
            x, y = self.edit_object_position
            if x <= point[0] < x + self.edit_object_image.width and y <= point[1] < y + self.edit_object_image.height:
                self.edit_drag_offset = (point[0] - x, point[1] - y)
                self.image_status.set("Moving imported selection. Release the mouse to place it.")
            else:
                self.image_status.set("Click inside the imported object to move it.")
            return "break"

        if tool == "Eraser":
            self._erase_object_at(point)
        elif tool == "Pen":
            self.edit_last_point = point
            self._draw_pen_stroke(point, point)
        return "break"

    def _canvas_edit_mouse_drag(self, event) -> str:
        if self.image_workflow != "canvas" or not self.edit_canvas_ready:
            return "break"
        point = self._output_canvas_to_image_point(event.x, event.y)
        if point is None:
            return "break"

        tool = self.edit_tool.get()
        if tool == "Move" and self.edit_drag_offset is not None:
            self.edit_object_position = (
                point[0] - self.edit_drag_offset[0],
                point[1] - self.edit_drag_offset[1],
            )
            self._redraw_output_preview()
        elif tool == "Eraser":
            self._erase_object_at(point)
        elif tool == "Pen":
            if self.edit_last_point is not None:
                self._draw_pen_stroke(self.edit_last_point, point)
            self.edit_last_point = point
        return "break"

    def _canvas_edit_mouse_up(self, _event=None) -> str:
        self.edit_drag_offset = None
        self.edit_last_point = None
        return "break"

    def _get_brush_size(self) -> int:
        try:
            value = int(float(self.edit_brush_size.get()))
        except (ValueError, TypeError):
            value = 24
        return max(1, min(500, value))

    def _erase_object_at(self, canvas_point: tuple[int, int]) -> None:
        if self.edit_object_image is None or ImageDraw is None:
            self.image_status.set("Import a selection before using the Eraser.")
            return
        x = canvas_point[0] - self.edit_object_position[0]
        y = canvas_point[1] - self.edit_object_position[1]
        if not (0 <= x < self.edit_object_image.width and 0 <= y < self.edit_object_image.height):
            return
        radius = max(1, self._get_brush_size() // 2)
        draw = ImageDraw.Draw(self.edit_object_image)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                     fill=(0, 0, 0, 0))
        self._redraw_output_preview()

    def _draw_pen_stroke(
        self, start: tuple[int, int], end: tuple[int, int]
    ) -> None:
        if self.edit_draw_layer is None or ImageDraw is None:
            return
        brush = self._get_brush_size()
        draw = ImageDraw.Draw(self.edit_draw_layer)
        color = (25, 25, 25, 255)
        draw.line((start, end), fill=color, width=brush)
        radius = max(1, brush // 2)
        draw.ellipse((start[0] - radius, start[1] - radius,
                      start[0] + radius, start[1] + radius), fill=color)
        draw.ellipse((end[0] - radius, end[1] - radius,
                      end[0] + radius, end[1] + radius), fill=color)
        self._redraw_output_preview()

    def scale_imported_object(self, factor: float) -> None:
        if self.edit_object_image is None or Image is None:
            self.image_status.set("Import a selection before resizing it.")
            return
        center_x = self.edit_object_position[0] + self.edit_object_image.width / 2
        center_y = self.edit_object_position[1] + self.edit_object_image.height / 2
        width = max(1, int(round(self.edit_object_image.width * factor)))
        height = max(1, int(round(self.edit_object_image.height * factor)))
        if width * height > MAX_OUTPUT_PIXELS:
            messagebox.showwarning("Object too large", "This resize would exceed the image safety limit.")
            return
        self.edit_object_image = self.edit_object_image.resize(
            (width, height), Image.Resampling.LANCZOS
        )
        self.edit_object_position = (
            int(round(center_x - width / 2)), int(round(center_y - height / 2))
        )
        self._redraw_output_preview()

    def rotate_imported_object(self, degrees: float) -> None:
        if self.edit_object_image is None or Image is None:
            self.image_status.set("Import a selection before rotating it.")
            return
        center_x = self.edit_object_position[0] + self.edit_object_image.width / 2
        center_y = self.edit_object_position[1] + self.edit_object_image.height / 2
        rotated = self.edit_object_image.rotate(
            degrees, resample=Image.Resampling.BICUBIC, expand=True
        )
        self.edit_object_image = rotated
        self.edit_object_position = (
            int(round(center_x - rotated.width / 2)),
            int(round(center_y - rotated.height / 2)),
        )
        self._redraw_output_preview()

    def remove_imported_object(self) -> None:
        self.edit_object_image = None
        self.edit_object_position = (0, 0)
        self._redraw_output_preview()
        if self.edit_canvas_ready:
            self.image_status.set("Imported object removed. The blank canvas and pen layer are preserved.")

    def clear_canvas_drawing(self) -> None:
        if not self.edit_canvas_ready or self.edit_canvas_size is None or Image is None:
            return
        self.edit_draw_layer = Image.new(
            "RGBA", self.edit_canvas_size, (0, 0, 0, 0)
        )
        self._redraw_output_preview()
        self.image_status.set("Pen strokes cleared.")

    def _toggle_output_size_mode(self, _event=None) -> None:
        mode = self.output_size_mode.get()
        mp_state = "normal" if mode == "Target megapixels" else "disabled"
        dimensions_state = "disabled" if mode == "Target megapixels" else "normal"
        ratio_state = "readonly" if mode == "Target megapixels" else "disabled"
        self.output_mp_entry.configure(state=mp_state)
        self.output_width_entry.configure(state=dimensions_state)
        self.output_height_entry.configure(state=dimensions_state)
        self.output_ratio_combo.configure(state=ratio_state)
        self._toggle_output_custom_ratio()
        self._mark_output_settings_dirty()

    def _on_output_ratio_selected(self, _event=None) -> None:
        self._toggle_output_custom_ratio()
        self._mark_output_settings_dirty()

    def _toggle_output_custom_ratio(self, _event=None) -> None:
        enabled = (
            self.output_size_mode.get() == "Target megapixels"
            and self.output_ratio.get() == "Custom"
        )
        self.output_custom_ratio_entry.configure(
            state="normal" if enabled else "disabled"
        )

    def _mark_output_settings_dirty(self, _event=None) -> None:
        if self.image_workflow == "canvas":
            if self.edit_canvas_ready:
                self.edit_canvas_ready = False
                self.edit_canvas_size = None
                self.edit_draw_layer = None
                self.edit_object_image = None
                self.edit_object_position = (0, 0)
                self.save_output_button.configure(state="disabled")
                self.output_summary.set(
                    "Canvas settings changed. Create a new blank canvas to apply the updated dimensions."
                )
                self._draw_output_placeholder()
        elif self.output_image is not None:
            self.output_is_current = False
            self.save_output_button.configure(state="disabled")
            self.output_summary.set(
                "Settings changed. Generate a new output preview before saving."
            )

    def _get_image_output_dimensions(self) -> tuple[int, int]:
        divisor_text = self.output_divisibility.get()
        divisor = 1 if divisor_text == "None" else int(divisor_text)

        if self.output_size_mode.get() == "Target megapixels":
            ratio_text = (
                self.output_custom_ratio.get()
                if self.output_ratio.get() == "Custom"
                else self.output_ratio.get()
            )
            ratio_width, ratio_height = parse_ratio(ratio_text)
        else:
            ratio_width, ratio_height = 1, 1

        return calculate_image_output_dimensions(
            self.output_size_mode.get(),
            self.output_target_megapixels.get(),
            self.output_target_width.get(),
            self.output_target_height.get(),
            ratio_width,
            ratio_height,
            divisor,
        )

    def generate_output_preview(self) -> None:
        if self.image_workflow != "resolution":
            return
        if self.current_image is None:
            messagebox.showwarning(
                "No source image", "Load an image before generating an output preview."
            )
            return
        if not PIL_AVAILABLE or Image is None:
            messagebox.showerror(
                "Image support unavailable",
                "Pillow is required for image processing. Use the packaged Windows executable.",
            )
            return

        try:
            width, height = self._get_image_output_dimensions()
            # Resolution Change is intentionally a whole-image workflow:
            # selection masks from Canvas Editing are never used here.
            result = create_image_output(
                self.current_image, width, height, self.output_fit_mode.get(),
                selection_mask=None,
            )
        except (ValueError, RuntimeError, OSError) as error:
            messagebox.showerror("Could not generate preview", str(error))
            return
        except Exception as error:
            messagebox.showerror(
                "Could not generate preview",
                f"An unexpected image-processing error occurred.\n\n{error}",
            )
            return

        self.output_image = result
        self.output_is_current = True
        self.save_output_button.configure(state="normal")
        self._redraw_output_preview()
        actual_pixels = width * height
        actual_mp = actual_pixels / 1_000_000
        ratio = Fraction(width, height)
        self.output_summary.set(
            f"{width:,} × {height:,} px  •  {actual_mp:.3f} MP  •  "
            f"{ratio.numerator}:{ratio.denominator}  •  {self.output_fit_mode.get()}"
        )
        self.image_status.set(
            "Resolution Change preview generated. The source image has not been modified."
        )

    def save_output_image(self) -> None:
        if self.image_workflow == "canvas":
            if not self.edit_canvas_ready:
                messagebox.showwarning(
                    "No canvas to save",
                    "Create a blank canvas and then save your edited result.",
                )
                return
            try:
                image_to_save = self._get_canvas_edit_image(preview=False)
            except (ValueError, RuntimeError, OSError) as error:
                messagebox.showerror("Could not prepare canvas", str(error))
                return
            default_suffix = "_canvas"
        else:
            if self.output_image is None or not self.output_is_current:
                messagebox.showwarning(
                    "No current output",
                    "Generate an output preview with the current settings before saving.",
                )
                return
            image_to_save = self.output_image
            default_suffix = "_prepared"

        extension = ".png" if self.output_format.get() == "PNG" else ".jpg"
        initial_name = f"prepared_image{default_suffix}{extension}"
        initial_dir = None
        if self.current_image_path is not None:
            initial_name = f"{self.current_image_path.stem}{default_suffix}{extension}"
            initial_dir = str(self.current_image_path.parent)

        selected_path = filedialog.asksaveasfilename(
            title="Save prepared image",
            initialdir=initial_dir,
            initialfile=initial_name,
            defaultextension=extension,
            filetypes=IMAGE_OUTPUT_FILE_TYPES,
        )
        if not selected_path:
            return

        destination = Path(selected_path).expanduser()
        suffix = destination.suffix.lower()
        if not suffix:
            destination = destination.with_suffix(extension)
            suffix = extension
        if suffix not in (".png", ".jpg", ".jpeg"):
            messagebox.showerror(
                "Unsupported output format",
                "Please save the prepared image as PNG or JPEG.",
            )
            return

        try:
            resolved_destination = destination.resolve()
            if self.current_image_path is not None and (
                resolved_destination == self.current_image_path.resolve()
            ):
                messagebox.showwarning(
                    "Original image protected",
                    "Choose a different filename. The original source image will never be overwritten.",
                )
                return
        except OSError:
            resolved_destination = destination

        if destination.exists():
            if not messagebox.askyesno(
                "Replace existing file?",
                f"The following file already exists:\n\n{destination}\n\nDo you want to replace it?",
            ):
                return

        try:
            if suffix in (".jpg", ".jpeg"):
                if image_to_save.mode == "RGBA":
                    background = Image.new("RGB", image_to_save.size, (255, 255, 255))
                    background.paste(
                        image_to_save, mask=image_to_save.getchannel("A")
                    )
                    image_to_save = background
                elif image_to_save.mode not in ("RGB", "L"):
                    image_to_save = image_to_save.convert("RGB")
                image_to_save.save(
                    destination, format="JPEG", quality=95, subsampling=0, optimize=True
                )
            else:
                if image_to_save.mode not in ("RGB", "RGBA", "L", "P"):
                    image_to_save = image_to_save.convert("RGB")
                image_to_save.save(destination, format="PNG", optimize=True)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Could not save image",
                f"The prepared image could not be saved.\n\n{error}",
            )
            return

        self.image_status.set(
            f"Saved prepared image: {destination}. The original source file remains unchanged."
        )
        messagebox.showinfo(
            "Image saved",
            f"Your prepared image was saved successfully:\n\n{destination}",
        )

    def reset_output_settings(self) -> None:
        self.output_size_mode.set("Target megapixels")
        self.output_target_megapixels.set("1.2")
        self.output_target_width.set("1024")
        self.output_target_height.set("1024")
        self.output_ratio.set("16:9")
        self.output_custom_ratio.set("5:4")
        self.output_divisibility.set("32")
        self.output_fit_mode.set("Crop to fit")
        self._toggle_output_size_mode()
        self._mark_output_settings_dirty()


    def _push_undo(self) -> None:
        if self.current_image is None:
            return
        self.edit_undo_stack.append((self.current_image.copy(), self.selection_mask.copy() if self.selection_mask else None))
        if len(self.edit_undo_stack) > self.paint_history_limit:
            self.edit_undo_stack.pop(0)
        self.edit_redo_stack.clear()

    def undo_edit(self) -> None:
        if not self.edit_undo_stack or self.current_image is None:
            return
        self.edit_redo_stack.append((self.current_image.copy(), self.selection_mask.copy() if self.selection_mask else None))
        self.current_image, self.selection_mask = self.edit_undo_stack.pop()
        self._redraw_preview()
        self.image_status.set("Undo")

    def redo_edit(self) -> None:
        if not self.edit_redo_stack or self.current_image is None:
            return
        self.edit_undo_stack.append((self.current_image.copy(), self.selection_mask.copy() if self.selection_mask else None))
        self.current_image, self.selection_mask = self.edit_redo_stack.pop()
        self._redraw_preview()
        self.image_status.set("Redo")

    def set_paint_tool(self, tool: str) -> None:
        if tool not in ("Select", "Magic Wand", "Pen", "Eraser", "Fill", "Color Picker"):
            return
        self.active_tool.set(tool)
        for name, button in self.paint_tool_buttons.items():
            button.configure(style="SelectionActive.TButton" if name == tool else "Selection.TButton")
        self.image_status.set(f"{tool} tool selected.")

    def _paint_mouse_down(self, event) -> str:
        if self.current_image is None:
            return "break"
        point = self._canvas_to_image_point(event.x, event.y)
        if point is None:
            return "break"
        tool = self.active_tool.get()
        if tool == "Select":
            return self._selection_mouse_down(event)
        if tool == "Magic Wand":
            self._magic_wand_select(point)
        elif tool == "Color Picker":
            pixel = self.current_image.convert("RGB").getpixel(point)
            self.brush_color = "#%02x%02x%02x" % pixel
            self.image_status.set(f"Picked color {self.brush_color}")
        elif tool == "Fill":
            self._push_undo()
            self._bucket_fill(point)
        elif tool in ("Pen", "Eraser"):
            self._push_undo()
            self.paint_last_point = point
            self._paint_stroke(point, point, tool)
        return "break"

    def _paint_mouse_drag(self, event) -> str:
        if self.current_image is None:
            return "break"
        if self.active_tool.get() == "Select":
            return self._selection_mouse_drag(event)
        if self.active_tool.get() in ("Pen", "Eraser"):
            point = self._canvas_to_image_point(event.x, event.y)
            if point is not None and self.paint_last_point is not None:
                self._paint_stroke(self.paint_last_point, point, self.active_tool.get())
                self.paint_last_point = point
        return "break"

    def _paint_mouse_up(self, event) -> str:
        if self.active_tool.get() == "Select":
            return self._selection_mouse_up(event)
        self.paint_last_point = None
        return "break"

    def _paint_stroke(self, start, end, tool: str) -> None:
        if Image is None or ImageDraw is None or self.current_image is None:
            return
        layer = Image.new("RGBA", self.current_image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        try:
            width = max(1, min(200, int(self.brush_size.get())))
        except (ValueError, tk.TclError):
            width = 3
        color = (255, 255, 255, 255) if tool == "Eraser" else tuple(bytes.fromhex(self.brush_color.lstrip("#"))) + (255,)
        draw.line((start, end), fill=color, width=width)
        radius = width // 2
        draw.ellipse((end[0]-radius, end[1]-radius, end[0]+radius, end[1]+radius), fill=color)
        if self.selection_mask is not None:
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), self.selection_mask))
        base = self.current_image.convert("RGBA")
        base.alpha_composite(layer)
        self.current_image = base.convert("RGB") if self.current_image.mode != "RGBA" else base
        self._redraw_preview()

    def _magic_wand_select(self, point) -> None:
        if Image is None or ImageDraw is None or self.current_image is None:
            return
        source = self.current_image.convert("RGB").copy()
        marker = (1, 2, 3)
        if source.getpixel(point) == marker:
            marker = (4, 5, 6)
        try:
            tolerance = max(0, min(255, int(self.brush_size.get()) * 4))
        except ValueError:
            tolerance = 24
        ImageDraw.floodfill(source, point, marker, thresh=tolerance)
        mask = Image.new("L", source.size, 0)
        pixels, mp = source.load(), mask.load()
        for y in range(source.height):
            for x in range(source.width):
                if pixels[x, y] == marker:
                    mp[x, y] = 255
        if self.selection_mask is not None and self.selection_mode.get() != "Replace":
            mask = ImageChops.lighter(self.selection_mask, mask) if self.selection_mode.get() == "Add" else ImageChops.subtract(self.selection_mask, mask)
        self._push_undo()
        self.selection_mask = mask
        self._create_selection_summary_from_mask("Magic Wand")
        self._redraw_preview()

    def _bucket_fill(self, point) -> None:
        if self.current_image is None or Image is None or ImageDraw is None:
            return
        if self.selection_mask is not None:
            mask = self.selection_mask
        else:
            source = self.current_image.convert("RGB").copy()
            marker = (1, 2, 3)
            if source.getpixel(point) == marker:
                marker = (4, 5, 6)
            try:
                tolerance = max(0, min(255, int(self.brush_size.get()) * 4))
            except ValueError:
                tolerance = 24
            ImageDraw.floodfill(source, point, marker, thresh=tolerance)
            mask = Image.new("L", source.size, 0)
            src, dst = source.load(), mask.load()
            for y in range(source.height):
                for x in range(source.width):
                    if src[x, y] == marker:
                        dst[x, y] = 255
        fill = Image.new("RGB", self.current_image.size, self.brush_color)
        base = self.current_image.convert("RGB")
        base.paste(fill, (0, 0), mask)
        self.current_image = base
        self._redraw_preview()

    def invert_selection(self) -> None:
        if self.current_image is None or ImageChops is None:
            return
        if self.selection_mask is None:
            self.select_all()
        else:
            self._push_undo()
            self.selection_mask = ImageChops.invert(self.selection_mask)
            self._create_selection_summary_from_mask("Inverted")
            self._redraw_preview()

    def _selection_cutout(self):
        if self.current_image is None:
            return None
        mask = self.selection_mask or Image.new("L", self.current_image.size, 255)
        bounds = mask.getbbox()
        if bounds is None:
            return None
        cutout = self.current_image.crop(bounds).convert("RGBA")
        cropped = mask.crop(bounds)
        cutout.putalpha(ImageChops.multiply(cutout.getchannel("A"), cropped))
        return cutout, bounds

    def copy_selection(self) -> None:
        result = self._selection_cutout()
        if result is None:
            self.image_status.set("Select an area before copying.")
            return
        self.edit_clipboard = result
        self.image_status.set("Selection copied.")

    def delete_selection(self) -> None:
        if self.current_image is None or self.selection_mask is None:
            self.image_status.set("Select an area before deleting.")
            return
        self._push_undo()
        base = self.current_image.convert("RGB")
        white = Image.new("RGB", base.size, "white")
        base.paste(white, (0, 0), self.selection_mask)
        self.current_image = base
        self.selection_mask = None
        self.selection_summary.set("No selection")
        self.clear_selection_button.configure(state="disabled")
        self.import_selection_button.configure(state="disabled")
        self._redraw_preview()

    def cut_selection(self) -> None:
        self.copy_selection()
        if self.edit_clipboard is not None:
            self.delete_selection()

    def paste_selection(self) -> None:
        if self.edit_clipboard is None:
            self.image_status.set("Nothing to paste. Copy or cut a selection first.")
            return
        if self.current_image is None:
            self.image_status.set("Create a blank canvas or open an image before pasting.")
            return
        cutout, _bounds = self.edit_clipboard
        self._push_undo()
        x = max(0, (self.current_image.width - cutout.width) // 2)
        y = max(0, (self.current_image.height - cutout.height) // 2)
        base = self.current_image.convert("RGBA")
        base.alpha_composite(cutout.convert("RGBA"), (x, y))
        self.current_image = base.convert("RGB") if self.current_image.mode != "RGBA" else base
        alpha = cutout.getchannel("A")
        pasted_mask = Image.new("L", self.current_image.size, 0)
        pasted_mask.paste(alpha, (x, y))
        self.selection_mask = pasted_mask
        self._create_selection_summary_from_mask("Pasted selection")
        self.image_status.set(
            "Selection pasted. Drag inside it to reposition; use Resize or Rotate from Edit before continuing."
        )
        self._redraw_preview()


    def resize_selection(self) -> None:
        result = self._selection_cutout()
        if result is None:
            self.image_status.set("Select an area before resizing.")
            return
        cutout, bounds = result
        dialog = tk.Toplevel(self.root)
        dialog.title("Resize selection")
        dialog.geometry("300x180")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Width (pixels)").grid(row=0, column=0, sticky="w")
        ttk.Label(body, text="Height (pixels)").grid(row=0, column=1, sticky="w")
        width_var = tk.StringVar(value=str(cutout.width))
        height_var = tk.StringVar(value=str(cutout.height))
        width_entry = ttk.Entry(body, textvariable=width_var, width=12)
        height_entry = ttk.Entry(body, textvariable=height_var, width=12)
        width_entry.grid(row=1, column=0, padx=(0, 8), pady=5)
        height_entry.grid(row=1, column=1, pady=5)

        def apply() -> None:
            try:
                width, height = int(width_var.get()), int(height_var.get())
                if width <= 0 or height <= 0 or width * height > MAX_OUTPUT_PIXELS:
                    raise ValueError("Enter positive dimensions within the 100 MP limit.")
            except ValueError as error:
                messagebox.showerror("Invalid dimensions", str(error), parent=dialog)
                return
            self._push_undo()
            self.current_image, self.selection_mask = resize_selected_region(
                self.current_image, self.selection_mask, width, height
            )
            dialog.destroy()
            self._create_selection_summary_from_mask("Resized")
            self._redraw_preview()

        buttons = ttk.Frame(body)
        buttons.grid(row=2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Resize", command=apply).pack(side="right", padx=(0, 6))
        width_entry.focus_set()
        width_entry.bind("<Return>", lambda _event: apply())
        height_entry.bind("<Return>", lambda _event: apply())

    def rotate_by_degrees_dialog(self) -> None:
        """Rotate the active selection, or the entire source image when none exists."""
        if self.current_image is None:
            self.image_status.set("Open an image before rotating.")
            return
        dialog = tk.Toplevel(self.root)
        dialog.title("Rotate")
        dialog.geometry("300x145")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        target = "selection" if self.selection_mask is not None else "entire image"
        ttk.Label(body, text=f"Rotation angle for {target} (degrees):").pack(anchor="w")
        angle = tk.StringVar(value="0")
        entry = ttk.Entry(body, textvariable=angle, width=16)
        entry.pack(anchor="w", pady=(6, 12))
        def apply() -> None:
            try:
                degrees = float(angle.get().strip().replace(",", "."))
                if not math.isfinite(degrees):
                    raise ValueError
            except ValueError:
                messagebox.showerror("Invalid angle", "Enter a finite number of degrees.", parent=dialog)
                return
            dialog.destroy()
            self.transform_selection(degrees)
        buttons = ttk.Frame(body)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Rotate", command=apply).pack(side="right", padx=(0, 6))
        entry.bind("<Return>", lambda _event: apply())
        entry.focus_set()
        entry.selection_range(0, "end")

    def transform_selection(self, degrees: float) -> None:
        if self.current_image is None or Image is None:
            return
        self._push_undo()
        if self.selection_mask is None:
            # With no active selection, rotation applies to the whole image.
            source = self.current_image
            fill = (255, 255, 255, 255) if source.mode == "RGBA" else "white"
            rotated = source.rotate(
                degrees, resample=Image.Resampling.BICUBIC,
                expand=True, fillcolor=fill,
            )
            self.current_image = rotated
            self._redraw_preview()
            self.image_status.set(f"Image rotated by {degrees:g}°.")
            return

        result = self._selection_cutout()
        if result is None:
            return
        cutout, bounds = result
        rotated = cutout.rotate(
            degrees, resample=Image.Resampling.BICUBIC, expand=True,
        )
        base = self.current_image.convert("RGBA")
        white = Image.new("RGBA", self.current_image.size, (255, 255, 255, 255))
        base.paste(white, (0, 0), self.selection_mask)
        cx = (bounds[0] + bounds[2]) / 2
        cy = (bounds[1] + bounds[3]) / 2
        # Expand the document when a rotated selection would cross an edge;
        # this prevents the transformed pixels from being clipped by the old bounds.
        left = min(0, int(math.floor(cx - rotated.width / 2)))
        top = min(0, int(math.floor(cy - rotated.height / 2)))
        right = max(base.width, int(math.ceil(cx + rotated.width / 2)))
        bottom = max(base.height, int(math.ceil(cy + rotated.height / 2)))
        if (left, top, right, bottom) != (0, 0, base.width, base.height):
            expanded = Image.new("RGBA", (right - left, bottom - top), (255, 255, 255, 255))
            expanded.alpha_composite(base, (-left, -top))
            base = expanded
            cx -= left
            cy -= top
        base.alpha_composite(
            rotated, (int(round(cx - rotated.width / 2)), int(round(cy - rotated.height / 2)))
        )
        self.current_image = base.convert("RGB")
        self.selection_mask = None
        self._redraw_preview()
        self.image_status.set(f"Selection rotated by {degrees:g}°.")

    def save_image(self) -> None:
        # Never overwrite the original file that was opened. The first Save
        # always creates a separate edited copy; later Saves update that copy.
        if self.current_image is None:
            self.image_status.set("Open an image before saving.")
            return
        if self.current_image_path is None or self.current_image_path == self.original_image_path:
            self.save_image_as()
            return
        self._save_image_to(self.current_image_path)

    def save_image_as(self) -> None:
        if self.current_image is None:
            self.image_status.set("Open an image before saving.")
            return
        path = filedialog.asksaveasfilename(
            title="Save image as", defaultextension=".png",
            filetypes=(("PNG image", "*.png"), ("JPEG image", "*.jpg *.jpeg"), ("BMP image", "*.bmp")),
        )
        if path:
            self._save_image_to(Path(path))

    def _save_image_to(self, path: Path) -> None:
        try:
            image = self.current_image
            if path.suffix.lower() in (".jpg", ".jpeg") and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            image.save(path)
            self.current_image_path = path.resolve()
            self.image_status.set(f"Saved edited copy: {path.name}")
        except (OSError, ValueError) as error:
            messagebox.showerror("Could not save image", str(error))


    # ------------------------------------------------------------------
    # Existing calculator operations.
    # ------------------------------------------------------------------
    def _toggle_custom_ratio(self, _event=None) -> None:
        state = "normal" if self.target_ratio.get() == "Custom" else "disabled"
        self.custom_ratio_entry.configure(state=state)
        self.calculate()

    def _get_target_ratio(self) -> tuple[int, int]:
        value = (
            self.custom_target_ratio.get()
            if self.target_ratio.get() == "Custom"
            else self.target_ratio.get()
        )
        return parse_ratio(value)

    def calculate(self) -> None:
        try:
            mp_text = self.target_megapixels.get().strip().replace(",", ".")
            target_mp = float(mp_text)
            if not math.isfinite(target_mp) or target_mp <= 0:
                raise ValueError("Target megapixels must be greater than zero.")
            if target_mp > 1000:
                raise ValueError("Please enter a target size of 1000 MP or less.")

            ratio_w, ratio_h = self._get_target_ratio()
            divisor = int(self.divisibility.get())
            width, height = calculate_resolution(target_mp, ratio_w, ratio_h, divisor)
        except ValueError as error:
            self.result_width = 0
            self.result_height = 0
            self.target_pixels = 0
            self.result_value.configure(text="—")
            self.actual_mp_value.configure(text="Actual size: —")
            self.ratio_value.configure(text="Aspect ratio: —")
            self.divisibility_value.configure(text="Divisibility: —")
            self.difference_value.configure(text="Difference from target: —")
            self.status_value.configure(text=str(error))
            return

        target_pixels = target_mp * 1_000_000
        result_pixels = width * height
        actual_mp = result_pixels / 1_000_000
        difference_mp = actual_mp - target_mp
        actual_ratio = Fraction(width, height)

        self.result_width = width
        self.result_height = height
        self.target_pixels = target_pixels

        self.result_value.configure(text=f"{width:,} × {height:,}")
        self.actual_mp_value.configure(
            text=f"Actual size: {result_pixels:,} pixels  ({actual_mp:.4f} MP)"
        )
        self.ratio_value.configure(
            text=(
                f"Aspect ratio: {width / height:.5f}:1  "
                f"(requested {ratio_w}:{ratio_h}; actual {actual_ratio.numerator}:{actual_ratio.denominator})"
            )
        )
        self.divisibility_value.configure(
            text=f"Divisibility: width and height are both divisible by {divisor}"
        )
        self.difference_value.configure(
            text=f"Difference from target: {difference_mp:+.4f} MP ({difference_mp / target_mp * 100:+.2f}%)"
        )
        self.status_value.configure(
            text=f"Target: {target_mp:.4f} MP  •  Selected divisor: {divisor}"
        )

    def copy_result(self) -> None:
        if not self.result_width or not self.result_height:
            messagebox.showwarning("Nothing to copy", "Please enter valid settings first.")
            return
        value = f"{self.result_width}x{self.result_height}"
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.status_value.configure(text=f"Copied {value} to clipboard.")

    def reset(self) -> None:
        self.target_megapixels.set("1.2")
        self.target_ratio.set("16:9")
        self.custom_target_ratio.set("5:4")
        self.divisibility.set("32")
        self.custom_ratio_entry.configure(state="disabled")
        self.calculate()


def main() -> None:
    root, drag_drop_enabled = build_root()
    root.withdraw()
    app = PixelCalculatorApp(root, drag_drop_enabled=drag_drop_enabled)
    app.show_launcher()
    root.mainloop()


if __name__ == "__main__":
    main()
