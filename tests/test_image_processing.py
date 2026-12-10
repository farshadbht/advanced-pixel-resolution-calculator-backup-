import tkinter as tk
from tkinter import ttk
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from main import (
    calculate_image_output_dimensions,
    create_image_output,
    extract_selected_object,
    compose_canvas_layers,
    create_blank_canvas_image,
    resize_selected_region,
    PixelCalculatorApp,
)


class ImageProcessingTests(unittest.TestCase):
    def setUp(self):
        self.source = Image.new("RGB", (100, 80), (180, 90, 40))

    def test_crop_fit_returns_requested_dimensions(self):
        result = create_image_output(self.source, 64, 64, "Crop to fit")
        self.assertEqual(result.size, (64, 64))

    def test_fit_inside_preserves_full_source_with_canvas(self):
        result = create_image_output(self.source, 100, 100, "Fit inside")
        self.assertEqual(result.size, (100, 100))
        # Source is 5:4, so a square canvas receives top/bottom padding.
        self.assertEqual(result.getpixel((50, 0)), (255, 255, 255))

    def test_stretch_returns_requested_dimensions(self):
        result = create_image_output(self.source, 120, 72, "Stretch")
        self.assertEqual(result.size, (120, 72))

    def test_selection_mask_crops_to_selection_and_keeps_transparent_outside(self):
        mask = Image.new("L", self.source.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.polygon([(10, 10), (70, 10), (10, 70)], fill=255)

        result = create_image_output(
            self.source, 64, 64, "Fit inside", selection_mask=mask
        )
        self.assertEqual(result.size, (64, 64))
        self.assertEqual(result.mode, "RGBA")
        self.assertGreater(result.getpixel((5, 5))[3], 200)
        self.assertEqual(result.getpixel((60, 60))[3], 0)

    def test_selection_mask_does_not_modify_original(self):
        original_pixel = self.source.getpixel((20, 20))
        mask = Image.new("L", self.source.size, 0)
        ImageDraw.Draw(mask).rectangle((10, 10, 40, 40), fill=255)
        create_image_output(self.source, 64, 64, "Stretch", selection_mask=mask)
        self.assertEqual(self.source.getpixel((20, 20)), original_pixel)
        self.assertEqual(self.source.size, (100, 80))

    def test_empty_selection_is_rejected(self):
        mask = Image.new("L", self.source.size, 0)
        with self.assertRaises(ValueError):
            create_image_output(self.source, 64, 64, "Fit inside", selection_mask=mask)

    def test_selection_mask_size_must_match_source(self):
        mask = Image.new("L", (20, 20), 255)
        with self.assertRaises(ValueError):
            create_image_output(self.source, 64, 64, "Fit inside", selection_mask=mask)

    def test_exact_dimensions_can_be_left_unconstrained(self):
        size = calculate_image_output_dimensions(
            "Exact dimensions", "1.2", "1000", "800", 1, 1, 1
        )
        self.assertEqual(size, (1000, 800))

    def test_exact_dimensions_can_snap_to_divisibility(self):
        width, height = calculate_image_output_dimensions(
            "Exact dimensions", "1.2", "1000", "800", 1, 1, 32
        )
        self.assertEqual(width % 32, 0)
        self.assertEqual(height % 32, 0)

    def test_megapixel_dimensions_obey_divisibility(self):
        width, height = calculate_image_output_dimensions(
            "Target megapixels", "1.2", "1000", "800", 16, 9, 32
        )
        self.assertLess(abs(width * height - 1_200_000), 100_000)
        self.assertEqual(width % 32, 0)
        self.assertEqual(height % 32, 0)




class CanvasEditingHelperTests(unittest.TestCase):
    def setUp(self):
        self.source = Image.new("RGB", (100, 80), (180, 90, 40))
        self.mask = Image.new("L", self.source.size, 0)
        ImageDraw.Draw(self.mask).polygon(
            [(10, 10), (70, 10), (60, 60), (10, 70)], fill=255
        )

    def test_extract_selected_object_preserves_irregular_transparency(self):
        cutout, bounds = extract_selected_object(self.source, self.mask)
        self.assertEqual(bounds, self.mask.getbbox())
        self.assertEqual(cutout.size, (bounds[2] - bounds[0], bounds[3] - bounds[1]))
        self.assertEqual(cutout.mode, "RGBA")
        self.assertGreater(cutout.getchannel("A").getbbox()[0], -1)
        self.assertEqual(cutout.getpixel((cutout.width - 1, cutout.height - 1))[3], 0)

    def test_extract_selected_object_rejects_empty_mask(self):
        empty = Image.new("L", self.source.size, 0)
        with self.assertRaises(ValueError):
            extract_selected_object(self.source, empty)

    def test_transparent_canvas_composites_object_and_pen_layer(self):
        cutout, _ = extract_selected_object(self.source, self.mask)
        pen = Image.new("RGBA", (160, 120), (0, 0, 0, 0))
        ImageDraw.Draw(pen).line((5, 5, 30, 5), fill=(20, 20, 20, 255), width=3)
        result = compose_canvas_layers(
            (160, 120), "Transparent",
            object_image=cutout, object_position=(50, 20),
            drawing_layer=pen,
        )
        self.assertEqual(result.mode, "RGBA")
        self.assertEqual(result.size, (160, 120))
        self.assertEqual(result.getpixel((0, 119))[3], 0)
        self.assertGreater(result.getpixel((10, 5))[3], 0)
        self.assertGreater(result.getpixel((60, 30))[3], 0)

    def test_resizing_selection_expands_document_instead_of_clipping(self):
        source = Image.new("RGB", (40, 30), "white")
        ImageDraw.Draw(source).rectangle((30, 10, 39, 19), fill="red")
        mask = Image.new("L", source.size, 0)
        ImageDraw.Draw(mask).rectangle((30, 10, 39, 19), fill=255)
        result, resized_mask = resize_selected_region(source, mask, 30, 40)
        self.assertEqual(result.size, (50, 40))
        self.assertEqual(resized_mask.getbbox(), (20, 0, 50, 40))
        self.assertEqual(result.getpixel((49, 17)), (255, 0, 0))
        self.assertEqual(source.size, (40, 30))

    def test_new_blank_canvas_has_exact_dimensions_and_white_background(self):
        canvas = create_blank_canvas_image(1920, 1080)
        self.assertEqual(canvas.size, (1920, 1080))
        self.assertEqual(canvas.mode, "RGB")
        self.assertEqual(canvas.getpixel((0, 0)), (255, 255, 255))

    def test_new_blank_canvas_rejects_invalid_or_oversized_dimensions(self):
        for size in ((0, 10), (-1, 10), (10001, 10001)):
            with self.subTest(size=size):
                with self.assertRaises(ValueError):
                    create_blank_canvas_image(*size)

    def test_white_canvas_has_an_opaque_white_background(self):
        result = compose_canvas_layers((90, 60), "White")
        self.assertEqual(result.mode, "RGB")
        self.assertEqual(result.getpixel((0, 0)), (255, 255, 255))

    def test_canvas_composition_clips_objects_outside_canvas(self):
        object_image = Image.new("RGBA", (30, 30), (200, 30, 30, 255))
        result = compose_canvas_layers(
            (40, 40), "Transparent",
            object_image=object_image, object_position=(-10, -10),
        )
        self.assertEqual(result.size, (40, 40))
        self.assertEqual(result.getpixel((0, 0)), (200, 30, 30, 255))
        self.assertEqual(result.getpixel((39, 39))[3], 0)



class MainWindowSmokeTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = PixelCalculatorApp(self.root, drag_drop_enabled=False)
        self.root.update_idletasks()

    def tearDown(self):
        self.root.destroy()

    def test_startup_launcher_is_mapped_and_viewable(self):
        self.app.show_launcher()
        self.root.update()
        self.assertTrue(self.app.launcher.winfo_exists())
        self.assertEqual(self.app.launcher.state(), "normal")
        self.assertTrue(self.app.launcher.winfo_viewable())
        self.assertTrue(self.app.launcher.winfo_ismapped())

    def test_calculator_uses_compact_fixed_window_without_inner_title(self):
        self.assertEqual(self.app.root.resizable(), (0, 0))
        self.assertEqual(self.app.root.geometry().split("+")[0], "620x700")
        self.assertEqual(self.app.active_view, "calculator")
        def walk(widget):
            yield widget
            for child in widget.winfo_children():
                yield from walk(child)
        labels = [
            child.cget("text") for child in walk(self.app.calculator_tab)
            if isinstance(child, ttk.Label)
        ]
        self.assertNotIn("Advanced Pixel Resolution Calculator", labels)

    def test_image_workspace_is_one_canvas_with_paint_tools(self):
        self.app._show_view("image")
        self.assertTrue(hasattr(self.app, "preview_canvas"))
        self.assertTrue(self.app.preview_canvas.winfo_exists())
        self.assertEqual(
            set(self.app.paint_tool_buttons),
            {"Select", "Magic Wand", "Pen", "Eraser", "Fill", "Color Picker"},
        )
        self.assertFalse(hasattr(self.app, "resolution_workflow_button"))
        self.assertFalse(hasattr(self.app, "canvas_workflow_button"))
        self.assertFalse(hasattr(self.app, "output_canvas"))

    def test_open_image_loads_into_the_single_canvas(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.png"
            Image.new("RGB", (64, 48), (12, 34, 56)).save(path)
            self.app.load_image(path)
            self.assertEqual(self.app.current_image.size, (64, 48))
            self.assertEqual(self.app.current_image.getpixel((0, 0)), (12, 34, 56))
            self.assertEqual(self.app.original_image_path, path.resolve())
            self.assertIn("sample.png", self.app.image_status.get())

    def test_selection_tools_create_and_clear_masks(self):
        self.app.current_image = Image.new("RGB", (100, 80), (120, 80, 40))
        self.app._create_selection("Rectangle", [(10, 10), (50, 40)])
        self.assertEqual(self.app.selection_mask.getbbox(), (10, 10, 51, 41))
        self.app._create_selection(
            "Free-form Lasso", [(10, 10), (70, 10), (40, 60), (10, 10)]
        )
        self.assertIsNotNone(self.app.selection_mask.getbbox())
        self.app._create_selection(
            "Polygonal Lasso", [(20, 10), (80, 20), (50, 70)]
        )
        self.assertIsNotNone(self.app.selection_mask.getbbox())
        self.app.clear_selection()
        self.assertIsNone(self.app.selection_mask)

    def test_paste_places_clipboard_on_canvas_and_selects_it_for_moving(self):
        self.app.current_image = Image.new("RGB", (10, 8), "white")
        cutout = Image.new("RGBA", (2, 2), (220, 30, 40, 255))
        self.app.edit_clipboard = (cutout, (0, 0, 2, 2))
        self.app.paste_selection()
        self.assertEqual(self.app.current_image.getpixel((4, 3)), (220, 30, 40))
        self.assertEqual(self.app.selection_mask.getbbox(), (4, 3, 6, 5))
        self.assertIn("Pasted selection", self.app.selection_summary.get())

    def test_pen_and_eraser_edit_image_and_undo_restores(self):
        self.app.current_image = Image.new("RGB", (100, 80), "white")
        self.app._push_undo()
        self.app._paint_stroke((10, 10), (80, 10), "Pen")
        self.assertNotEqual(self.app.current_image.getpixel((40, 10)), (255, 255, 255))
        self.app.undo_edit()
        self.assertEqual(self.app.current_image.getpixel((40, 10)), (255, 255, 255))
        self.app.redo_edit()
        self.assertNotEqual(self.app.current_image.getpixel((40, 10)), (255, 255, 255))

    def test_rotate_original_image_without_selection(self):
        self.app.current_image = Image.new("RGB", (40, 20), "red")
        self.app.transform_selection(90)
        self.assertEqual(self.app.current_image.size, (20, 40))
        self.assertIsNone(self.app.selection_mask)
        self.app.undo_edit()
        self.assertEqual(self.app.current_image.size, (40, 20))

    def test_arbitrary_angle_rotation_of_original_image(self):
        self.app.current_image = Image.new("RGB", (40, 20), "white")
        self.app.transform_selection(17.5)
        self.assertGreater(self.app.current_image.width, 40)
        self.assertGreater(self.app.current_image.height, 20)

    def test_dragging_selection_corner_resizes_and_expands_canvas(self):
        self.app.current_image = Image.new("RGB", (100, 100), "white")
        ImageDraw.Draw(self.app.current_image).rectangle((80, 30, 99, 49), fill="red")
        self.app._create_selection("Rectangle", [(80, 30), (99, 49)])
        self.root.update_idletasks()
        bounds = self.app.selection_mask.getbbox()
        x2, y2 = self.app._image_to_canvas_point((bounds[2], bounds[3]))
        center_x, center_y = self.app._image_to_canvas_point((
            int((bounds[0] + bounds[2]) / 2),
            int((bounds[1] + bounds[3]) / 2),
        ))
        down = type("Event", (), {"x": int(x2), "y": int(y2)})()
        self.app._selection_mouse_down(down)
        self.assertIsNotNone(self.app.selection_resize_origin)
        drag = type("Event", (), {"x": int(center_x + 120), "y": int(center_y + 120)})()
        self.app._selection_mouse_drag(drag)
        self.app._selection_mouse_up(drag)
        self.assertIsNone(self.app.selection_resize_origin)
        self.assertGreater(self.app.current_image.width, 100)
        self.assertGreater(self.app.selection_mask.getbbox()[2], 100)

    def test_dragging_selection_rotation_handle_rotates_without_clipping(self):
        self.app.current_image = Image.new("RGB", (100, 100), "white")
        ImageDraw.Draw(self.app.current_image).rectangle((85, 20, 99, 80), fill="red")
        self.app._create_selection("Rectangle", [(85, 20), (99, 80)])
        self.root.update_idletasks()
        bounds = self.app.selection_mask.getbbox()
        x1, y1 = self.app._image_to_canvas_point((bounds[0], bounds[1]))
        x2, _ = self.app._image_to_canvas_point((bounds[2], bounds[3]))
        center_x, center_y = self.app._image_to_canvas_point((
            int((bounds[0] + bounds[2]) / 2),
            int((bounds[1] + bounds[3]) / 2),
        ))
        handle_x, handle_y = (x1 + x2) / 2, y1 - 18
        down = type("Event", (), {"x": int(handle_x), "y": int(handle_y)})()
        self.app._selection_mouse_down(down)
        self.assertIsNotNone(self.app.selection_rotation_origin)
        drag = type("Event", (), {"x": int(center_x + 30), "y": int(center_y)})()
        self.app._selection_mouse_drag(drag)
        self.app._selection_mouse_up(drag)
        self.assertIsNone(self.app.selection_rotation_origin)
        self.assertIsNone(self.app.selection_mask)
        self.assertGreater(self.app.current_image.width, 100)

    def test_rotated_selection_expands_document_instead_of_clipping(self):
        self.app.current_image = Image.new("RGB", (40, 30), "white")
        self.app._create_selection("Rectangle", [(30, 8), (39, 20)])
        self.app.transform_selection(35)
        self.assertGreaterEqual(self.app.current_image.width, 40)
        self.assertIsNone(self.app.selection_mask)

    def test_delete_selection_fills_white_and_undo_restores(self):
        self.app.current_image = Image.new("RGB", (50, 40), (10, 20, 30))
        self.app._create_selection("Rectangle", [(5, 5), (20, 20)])
        self.app.delete_selection()
        self.assertEqual(self.app.current_image.getpixel((10, 10)), (255, 255, 255))
        self.app.undo_edit()
        self.assertEqual(self.app.current_image.getpixel((10, 10)), (10, 20, 30))

    def test_bucket_fill_respects_selection_mask(self):
        self.app.current_image = Image.new("RGB", (30, 30), "white")
        mask = Image.new("L", (30, 30), 0)
        ImageDraw.Draw(mask).rectangle((2, 2, 10, 10), fill=255)
        self.app.selection_mask = mask
        self.app.brush_color = "#ff0000"
        self.app._bucket_fill((5, 5))
        self.assertEqual(self.app.current_image.getpixel((5, 5)), (255, 0, 0))
        self.assertEqual(self.app.current_image.getpixel((20, 20)), (255, 255, 255))

    def test_add_and_subtract_selection_modes(self):
        self.app.current_image = Image.new("RGB", (40, 30), "white")
        self.app._create_selection("Rectangle", [(2, 2), (10, 10)])
        self.app.selection_mode.set("Add")
        self.app._create_selection("Rectangle", [(20, 2), (28, 10)])
        self.assertEqual(self.app.selection_mask.getpixel((5, 5)), 255)
        self.assertEqual(self.app.selection_mask.getpixel((24, 5)), 255)
        self.app.selection_mode.set("Subtract")
        self.app._create_selection("Rectangle", [(4, 4), (8, 8)])
        self.assertEqual(self.app.selection_mask.getpixel((5, 5)), 0)
        self.assertEqual(self.app.selection_mask.getpixel((24, 5)), 255)

    def test_subtracting_entire_selection_leaves_valid_empty_state(self):
        self.app.current_image = Image.new("RGB", (20, 20), "white")
        self.app.select_all()
        self.app.selection_mode.set("Subtract")
        self.app._create_selection("Rectangle", [(0, 0), (19, 19)])
        self.assertIsNone(self.app.selection_mask.getbbox())
        self.assertEqual(self.app.selection_summary.get(), "No selection")

    def test_magic_wand_selects_connected_similar_pixels(self):
        self.app.current_image = Image.new("RGB", (30, 20), "white")
        ImageDraw.Draw(self.app.current_image).rectangle((2, 2, 10, 10), fill="red")
        self.app._magic_wand_select((5, 5))
        self.assertEqual(self.app.selection_mask.getpixel((5, 5)), 255)
        self.assertEqual(self.app.selection_mask.getpixel((20, 15)), 0)

    def test_select_all_and_resolution_selection_confirmation(self):
        self.app.current_image = Image.new("RGB", (100, 80), (120, 80, 40))
        self.app.select_all()
        self.assertEqual(self.app.selection_mask.getbbox(), (0, 0, 100, 80))
        self.app._begin_resolution_selection(60, 40)
        self.assertIsNotNone(self.app.pending_resolution_selection)
        self.assertIsNone(self.app.selection_mask)
        self.app._move_resolution_selection(5, 3)
        self.app._confirm_resolution_selection()
        self.assertIsNone(self.app.pending_resolution_selection)
        self.assertEqual(self.app.selection_mask.getbbox(), (25, 23, 85, 63))

    def test_cancel_after_oversized_selection_restores_original_image(self):
        self.app.current_image = Image.new("RGB", (50, 40), (40, 50, 60))
        original = self.app.current_image.copy()
        with patch("main.messagebox.askyesno", return_value=True):
            self.app._begin_resolution_selection(100, 80)
        self.assertEqual(self.app.current_image.size, (100, 80))
        self.assertIsNotNone(self.app.resolution_resize_backup)
        self.app.cancel_resolution_selection()
        self.assertEqual(self.app.current_image.size, (50, 40))
        self.assertEqual(list(self.app.current_image.getdata()), list(original.getdata()))
        self.assertIsNone(self.app.resolution_resize_backup)

    def test_resolution_selection_cancel_does_not_change_image(self):
        self.app.current_image = Image.new("RGB", (100, 80), (120, 80, 40))
        original = self.app.current_image.copy()
        self.app._begin_resolution_selection(60, 40)
        self.app.cancel_resolution_selection()
        self.assertIsNone(self.app.selection_mask)
        self.assertIsNone(self.app.pending_resolution_selection)
        self.assertEqual(list(self.app.current_image.getdata()), list(original.getdata())
        )



if __name__ == "__main__":
    unittest.main()
