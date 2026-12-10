# Advanced Pixel Resolution Calculator

A lightweight Windows desktop utility with a resolution calculator and a Paint-inspired image preparation editor. The application works offline after installation.

## Test build

**Version:** 0.7.0-test.1  
**Status:** Test-branch preview. It is not yet a stable release.

The current test branch is `test/paint-editor-prototype`. Windows test executables are published as GitHub Actions artifacts after the automated test suite and packaging step pass.

## Resolution Calculator

- Calculate width and height from a target megapixel value.
- Choose common aspect ratios or enter a custom ratio.
- Optionally make dimensions divisible by 8, 16, 32, or 64.
- See actual megapixels, aspect ratio, and difference from the requested target.
- Copy the resulting dimensions.

The calculator is kept separate from Image Preparation.

## Image Preparation

The editor uses one large canvas rather than separate source and output panels. Open an image or create a new blank document from the **File** menu.

### File operations

- **File → Open** loads an image into the editor.
- **File → New canvas** creates a white document at an exact width and height.
- **File → Save / Save as** exports the current document. The opened source file is protected and is not overwritten by the first Save.
- Drag and drop an image onto the editor when the optional Windows drag-and-drop dependency is available.

### Selecting and moving image content

- Rectangular, free-form lasso, and polygon lasso selections.
- Magic Wand selects a connected region of similar colors; the tolerance is adjustable.
- Add to or subtract from a selection, invert it, or select the whole image.
- Copy or cut a selection. Cut and delete fill the original area with white.
- Create a separate blank canvas, then paste the copied selection into it.
- A pasted selection stays selected so it can be repositioned by dragging.
- Drag a corner handle to resize proportionally. Use **Edit → Resize selection** to enter exact width and height.
- The document expands with a white background when a resized or rotated selection would otherwise extend beyond its old edges.

### Rotation

- Drag the round handle above a selection for freehand rotation.
- Use **Edit → Rotate by degrees** to enter an exact angle, including decimal degrees.
- Rotate left or right by 90 degrees from the Edit menu.
- With no active selection, rotation applies to the entire image.

### Drawing and editing

- Pen and eraser with adjustable size.
- Bucket fill with adjustable tolerance; with a selection, fill is limited to that selection.
- Color Picker samples a color from the image.
- Undo and redo for image edits.
- Zoom in, zoom out, fit image, and scroll around enlarged images.

### Select by Resolution

Use **Select → Select by Resolution** to choose an aspect ratio and a preset pixel resolution. Position the dashed preview with the mouse or arrow keys, press Enter to confirm, or Esc to cancel. If the requested rectangle is larger than the current image, the editor asks before enlarging the image to contain it.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+O | Open image |
| Ctrl+N | Create a new blank canvas |
| Ctrl+S | Save |
| Ctrl+Shift+S | Save as |
| Ctrl+A | Select all |
| Ctrl+X / Ctrl+C / Ctrl+V | Cut / copy / paste selection |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Delete | Delete selection and fill white |
| Esc | Clear selection or cancel a resolution-selection preview |
| + / - | Zoom in / out |
| Mouse wheel | Zoom over the image |
| Drag the round selection handle | Rotate selection freely |
| Drag a corner selection handle | Resize selection proportionally |
| Right-click | Finish polygon selection |

Additional hints are available from **Help → Keyboard shortcuts** in the application.

## Supported image formats

PNG, JPEG, WebP, BMP, TIFF, and GIF, depending on Pillow's format support. Animated images are opened as a still image.

## Install / run

### Windows executable

Download the `Advanced-Pixel-Resolution-Calculator-Windows` artifact from a successful run of the **Build Windows test executable** workflow in the repository's Actions tab. Extract the artifact ZIP and run the included `.exe`. No Python installation or ComfyUI environment changes are required.

The artifact is a test build until the test branch is approved for release.

### Run from source

Use Python 3.13 and install dependencies in a separate environment:

```powershell
python -m pip install -r requirements-build.txt
python main.py
```

Do not install these packages into an existing ComfyUI environment.

### Run tests

```powershell
python -m unittest discover -s tests -v
```

The Windows build workflow runs the test suite before packaging the executable.

## Technology

- Python 3.13 and Tkinter
- Pillow for image processing and drawing
- tkinterdnd2 for optional drag-and-drop support
- PyInstaller for the Windows executable
- unittest for automated tests

## License

MIT. See [LICENSE](LICENSE).
