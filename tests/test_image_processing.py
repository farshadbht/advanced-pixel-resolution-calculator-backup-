import tkinter as tk
from tkinter import ttk
import unittest

from PIL import Image, ImageDraw

from main import (
    calculate_image_output_dimensions,
    create_image_output,
    extract_selected_object,
    compose_canvas_layers,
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
        # Exercise the same launcher path used by main(), with the root hidden.
        self.app.show_launcher()
        self.root.update()

        self.assertTrue(self.app.launcher.winfo_exists())
        self.assertEqual(self.app.launcher.state(), "normal")
        self.assertTrue(
            self.app.launcher.winfo_viewable(),
            "The startup chooser exists but is not viewable.",
        )
        self.assertTrue(self.app.launcher.winfo_ismapped())

    def test_calculator_uses_compact_fixed_window_without_inner_title(self):
        self.assertEqual(self.app.root.resizable(), (0, 0))
        self.assertEqual(self.app.root.geometry().split("+")[0], "620x700")
        self.assertEqual(self.app.active_view, "calculator")

        def walk(widget):
            yield widget
            for child in widget.winfo_children():
                yield from walk(child)

        visible_labels = [
            child.cget("text")
            for child in walk(self.app.calculator_tab)
            if isinstance(child, ttk.Label)
        ]
        self.assertNotIn("Advanced Pixel Resolution Calculator", visible_labels)
        self.assertNotIn(
            "Find ComfyUI-ready image dimensions from megapixels and aspect ratio.",
            visible_labels,
        )

    def test_theme_switch_and_workspace_navigation(self):
        self.assertEqual(self.app.theme_mode, "light")
        self.assertEqual(self.app.theme_button.cget("text"), "☾")

        self.app.toggle_theme()
        self.assertEqual(self.app.theme_mode, "dark")
        self.assertEqual(self.app.theme_button.cget("text"), "☀")

        self.app._show_view("image")
        self.assertEqual(self.app.active_view, "image")
        self.assertEqual(self.app.image_tab.winfo_manager(), "pack")

        self.app._show_view("calculator")
        self.assertEqual(self.app.active_view, "calculator")
        self.assertEqual(self.app.calculator_tab.winfo_manager(), "pack")

    def test_selection_controls_initialize_and_create_masks(self):
        self.assertIsInstance(self.app.selection_summary, tk.StringVar)
        self.assertEqual(
            set(self.app.selection_tool_buttons),
            {"Rectangle", "Free-form Lasso", "Polygonal Lasso"},
        )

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



    def test_image_workflow_switches_show_only_relevant_controls(self):
        self.assertEqual(self.app.image_workflow, "resolution")
        self.assertEqual(self.app.resolution_actions.winfo_manager(), "pack")
        self.assertEqual(self.app.canvas_actions.winfo_manager(), "")

        self.app.set_image_workflow("canvas")
        self.assertEqual(self.app.image_workflow, "canvas")
        self.assertEqual(self.app.canvas_actions.winfo_manager(), "pack")
        self.assertEqual(self.app.selection_toolbar.winfo_manager(), "grid")
        self.assertEqual(self.app.resolution_actions.winfo_manager(), "")

        self.app.set_image_workflow("resolution")
        self.assertEqual(self.app.canvas_actions.winfo_manager(), "")
        self.assertEqual(self.app.selection_toolbar.winfo_manager(), "")

    def test_original_preview_zoom_buttons_change_zoom_factor(self):
        self.app.current_image = Image.new("RGB", (800, 600), (90, 120, 160))
        self.app.preview_canvas.configure(width=320, height=220)
        self.root.update_idletasks()
        self.app._redraw_preview()
        self.app.zoom_original(1)
        self.assertAlmostEqual(self.app.preview_zoom, 1.25)
        self.assertEqual(self.app.zoom_label.get(), "125%")

        self.app.reset_original_zoom()
        self.assertAlmostEqual(self.app.preview_zoom, 1.0)

    def test_canvas_workflow_imports_and_edits_selection(self):
        self.app.set_image_workflow("canvas")
        self.app.output_size_mode.set("Exact dimensions")
        self.app.output_target_width.set("640")
        self.app.output_target_height.set("480")
        self.app.output_divisibility.set("None")
        self.app._toggle_output_size_mode()
        self.app.create_blank_canvas()
        self.assertTrue(self.app.edit_canvas_ready)
        self.assertEqual(self.app.edit_canvas_size, (640, 480))

        self.app.current_image = Image.new("RGB", (100, 80), (120, 80, 40))
        self.app._create_selection("Rectangle", [(10, 10), (60, 60)])
        self.assertTrue(self.app.edit_canvas_ready)
        self.app.import_selection_to_canvas()
        self.assertIsNotNone(self.app.edit_object_image)

        object_center = (
            self.app.edit_object_position[0] + self.app.edit_object_image.width // 2,
            self.app.edit_object_position[1] + self.app.edit_object_image.height // 2,
        )
        self.assertGreater(
            self.app.edit_object_image.getpixel(
                (self.app.edit_object_image.width // 2, self.app.edit_object_image.height // 2)
            )[3],
            0,
        )
        self.app._erase_object_at(object_center)
        self.assertEqual(
            self.app.edit_object_image.getpixel(
                (self.app.edit_object_image.width // 2, self.app.edit_object_image.height // 2)
            )[3],
            0,
        )

        original_width = self.app.edit_object_image.width
        self.app.scale_imported_object(1.1)
        self.assertGreater(self.app.edit_object_image.width, original_width)

        original_center = (
            self.app.edit_object_position[0] + self.app.edit_object_image.width / 2,
            self.app.edit_object_position[1] + self.app.edit_object_image.height / 2,
        )
        self.app.rotate_imported_object(15)
        new_center = (
            self.app.edit_object_position[0] + self.app.edit_object_image.width / 2,
            self.app.edit_object_position[1] + self.app.edit_object_image.height / 2,
        )
        self.assertAlmostEqual(original_center[0], new_center[0], delta=2)
        self.assertAlmostEqual(original_center[1], new_center[1], delta=2)

        self.app._draw_pen_stroke((20, 20), (80, 20))
        self.assertGreater(self.app.edit_draw_layer.getpixel((50, 20))[3], 0)

        transparent_result = self.app._get_canvas_edit_image()
        self.assertEqual(transparent_result.mode, "RGBA")
        self.assertEqual(transparent_result.size, (640, 480))

        self.app.edit_background.set("White")
        white_result = self.app._get_canvas_edit_image()
        self.assertEqual(white_result.mode, "RGB")
        self.assertEqual(white_result.getpixel((0, 0)), (255, 255, 255))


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

    def test_resolution_selection_cancel_does_not_commit_selection(self):
        self.app.current_image = Image.new("RGB", (100, 80), (120, 80, 40))
        original = self.app.current_image.copy()
        self.app._begin_resolution_selection(60, 40)
        self.app.cancel_resolution_selection()
        self.assertIsNone(self.app.selection_mask)
        self.assertIsNone(self.app.pending_resolution_selection)
        self.assertEqual(list(self.app.current_image.getdata()), list(original.getdata()))


if __name__ == "__main__":
    unittest.main()
