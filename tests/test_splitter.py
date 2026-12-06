"""Maintainer-owned regression tests for the image splitter core.

These tests are the verification oracle: the agent may never modify them
(central policy ``patch.test_files_immutable``). They exercise the pure pixel
logic -- colour normalization, background detection, border cropping, row
splitting -- with numpy arrays only: no Tkinter, no filesystem output.

Importing the application module imports ``tkinter``, which the slim sandbox
image does not ship. The GUI classes are never instantiated here, so a minimal
stub is injected when the real module is unavailable.
"""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

import numpy as np

APP_PATH = Path(__file__).resolve().parents[1] / "图片自动分割器.py"


def _load_module():
    try:
        import tkinter  # noqa: F401
    except ImportError:
        tk = types.ModuleType("tkinter")
        filedialog = types.ModuleType("tkinter.filedialog")
        messagebox = types.ModuleType("tkinter.messagebox")
        tk.filedialog = filedialog
        tk.messagebox = messagebox
        sys.modules.setdefault("tkinter", tk)
        sys.modules.setdefault("tkinter.filedialog", filedialog)
        sys.modules.setdefault("tkinter.messagebox", messagebox)
    spec = importlib.util.spec_from_file_location("splitter_app", APP_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["splitter_app"] = module
    spec.loader.exec_module(module)
    return module


splitter = _load_module()


class NormalizeColorTests(unittest.TestCase):
    def test_opaque_color_drops_alpha(self):
        self.assertEqual(splitter.normalize_picked_color((10, 20, 30, 255)), (10, 20, 30))

    def test_transparent_color_keeps_alpha(self):
        self.assertEqual(splitter.normalize_picked_color((10, 20, 30, 128)), (10, 20, 30, 128))

    def test_three_channel_unchanged(self):
        self.assertEqual(splitter.normalize_picked_color((1, 2, 3)), (1, 2, 3))


class ColorAppliesTests(unittest.TestCase):
    def test_rgb_applies_to_any_image(self):
        rgb = np.zeros((4, 4, 3), dtype=np.uint8)
        self.assertTrue(splitter.color_applies_to_image((1, 2, 3), rgb))

    def test_rgba_requires_alpha_channel(self):
        rgba = np.zeros((4, 4, 4), dtype=np.uint8)
        rgb = np.zeros((4, 4, 3), dtype=np.uint8)
        self.assertTrue(splitter.color_applies_to_image((1, 2, 3, 4), rgba))
        self.assertFalse(splitter.color_applies_to_image((1, 2, 3, 4), rgb))


class BackgroundTests(unittest.TestCase):
    def test_background_mask_and_transparency(self):
        img = np.zeros((3, 3, 4), dtype=np.uint8)
        img[0, 0] = (10, 10, 10, 255)
        mask = splitter.find_background(img, (200, 200, 200))
        self.assertFalse(mask[0, 0])          # distinct content pixel
        self.assertTrue(mask[1, 1])           # fully transparent pixel

    def test_tolerance_bounds(self):
        img = np.zeros((2, 2, 3), dtype=np.uint8)
        img[0, 0] = (210, 210, 210)
        self.assertTrue(splitter.find_background(img, (200, 200, 200), tolerance=10)[0, 0])
        self.assertFalse(splitter.find_background(img, (200, 200, 200), tolerance=5)[0, 0])


class CropSplitTests(unittest.TestCase):
    def _img(self):
        img = np.zeros((6, 6, 3), dtype=np.uint8)
        img[2:4, 2:4] = 255
        return img

    def test_crop_border(self):
        img = self._img()
        mask = splitter.find_background(img, (0, 0, 0))
        cropped, _ = splitter.crop_border(img, mask)
        self.assertEqual(cropped.shape[:2], (2, 2))

    def test_split_rows(self):
        img = np.zeros((6, 4, 3), dtype=np.uint8)
        img[1:2] = 255
        img[4:5] = 255
        mask = splitter.find_background(img, (0, 0, 0))
        cropped, cropped_mask = splitter.crop_border(img, mask)
        blocks = splitter.split_rows(cropped, cropped_mask)
        self.assertEqual(len(blocks), 2)
        self.assertTrue(all(block.shape[1] == cropped.shape[1] for block in blocks))

    def test_crop_split_without_color_returns_image(self):
        img = self._img()
        blocks = splitter.crop_split_internal(img, None)
        self.assertEqual(len(blocks), 1)
        self.assertTrue(np.array_equal(blocks[0], img))


if __name__ == "__main__":
    unittest.main()
