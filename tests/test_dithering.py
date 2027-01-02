"""
Checks the fast dithering code against slow, easy to read reference versions.

The results must match pixel for pixel. Run from the repository root:

    python -m pytest tests/
"""

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import color_dithering
import dithering
from palettes import PALETTES

# Divisor, then (row offset, column offset, weight) for each pixel that gets error
KERNELS = {
    'floyd_steinberg': (16, [(0, 1, 7), (1, -1, 3), (1, 0, 5), (1, 1, 1)]),
    'atkinson': (8, [(0, 1, 1), (0, 2, 1), (1, -1, 1), (1, 0, 1), (1, 1, 1), (2, 0, 1)]),
    'stucki': (42, [(0, 1, 8), (0, 2, 4),
                    (1, -2, 2), (1, -1, 4), (1, 0, 8), (1, 1, 4), (1, 2, 2),
                    (2, -2, 1), (2, -1, 2), (2, 0, 4), (2, 1, 2), (2, 2, 1)]),
    'jarvis': (48, [(0, 1, 7), (0, 2, 5),
                    (1, -2, 3), (1, -1, 5), (1, 0, 7), (1, 1, 5), (1, 2, 3),
                    (2, -2, 1), (2, -1, 3), (2, 0, 5), (2, 1, 3), (2, 2, 1)]),
    'burkes': (32, [(0, 1, 8), (0, 2, 4),
                    (1, -2, 2), (1, -1, 4), (1, 0, 8), (1, 1, 4), (1, 2, 2)]),
    'sierra': (32, [(0, 1, 5), (0, 2, 3),
                    (1, -2, 2), (1, -1, 4), (1, 0, 5), (1, 1, 4), (1, 2, 2),
                    (2, -1, 2), (2, 0, 3), (2, 1, 2)]),
    'sierra_two_row': (16, [(0, 1, 4), (0, 2, 3),
                            (1, -2, 1), (1, -1, 2), (1, 0, 3), (1, 1, 2), (1, 2, 1)]),
    'sierra_lite': (4, [(0, 1, 2), (1, -1, 1), (1, 0, 1)]),
}
THRESHOLD_STYLES = ['ordered', 'bayer', 'blue_noise']
ALL_STYLES = [*KERNELS, *THRESHOLD_STYLES, 'halftone']
MATRIX = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
SIZES = [(1, 1), (1, 6), (6, 1), (2, 2), (3, 5), (37, 23), (70, 66)]


def make_images():
    rng = np.random.default_rng(0)
    images = [Image.fromarray(rng.integers(0, 256, (h, w, 3), dtype=np.uint8)) for w, h in SIZES]
    ramp = np.linspace(0, 255, 60).astype(np.uint8)
    images.append(Image.fromarray(np.dstack([np.tile(ramp, (40, 1))] * 3)))
    images.append(Image.new('RGB', (30, 20), 'white'))
    return images


def spread(arr, y, x, error, kernel):
    divisor, entries = kernel
    h, w = arr.shape[:2]
    for dy, dx, weight in entries:
        if y + dy < h and 0 <= x + dx < w:
            arr[y + dy, x + dx] += error * weight / divisor


def threshold(style, y, x):
    if style == 'blue_noise':
        return dithering.blue_noise_map()[y % 64, x % 64]
    return MATRIX[y % 4][x % 4] / 16


def luminance(color):
    return (0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]) / 255


def in_dot(y, x, radius):
    return np.sqrt((x - 1.5) ** 2 + (y - 1.5) ** 2) <= radius


def slow_gray(image, style):
    arr = np.array(image.convert('L'), dtype=float)
    h, w = arr.shape
    out = np.full((h, w), 255, dtype=np.uint8)
    if style == 'halftone':
        for y in range(h // 4 * 4):
            for x in range(w // 4 * 4):
                cell = arr[y // 4 * 4:y // 4 * 4 + 4, x // 4 * 4:x // 4 * 4 + 4]
                if in_dot(y % 4, x % 4, 2 * (1 - cell.mean() / 255)):
                    out[y, x] = 0
        return out
    for y in range(h):
        for x in range(w):
            old = arr[y, x]
            if style in KERNELS:
                out[y, x] = 255 if old > 127 else 0
                spread(arr, y, x, old - float(out[y, x]), KERNELS[style])
            elif style == 'ordered':  # compares on a 0-240 scale
                out[y, x] = 255 if old > MATRIX[y % 4][x % 4] * 16 else 0
            else:
                out[y, x] = 255 if old / 255 > threshold(style, y, x) else 0
    return out


def slow_color(image, style, palette):
    arr = np.array(image.convert('RGB'), dtype=float)
    h, w, _ = arr.shape
    n = len(palette)
    by_light = sorted(palette, key=lambda c: 0.299*c[0] + 0.587*c[1] + 0.114*c[2])
    out = np.zeros((h, w, 3), dtype=np.uint8)
    out[:] = by_light[-1]
    if style == 'halftone':
        for y in range(h // 4 * 4):
            for x in range(w // 4 * 4):
                cell = arr[y // 4 * 4:y // 4 * 4 + 4, x // 4 * 4:x // 4 * 4 + 4]
                light = luminance(cell.mean(axis=(0, 1)))
                if in_dot(y % 4, x % 4, 2 * (1 - light)):
                    out[y, x] = by_light[int(np.clip((1 - light) * n, 0, n - 1))]
        return out
    for y in range(h):
        for x in range(w):
            old = arr[y, x].copy()
            if style in KERNELS:
                whole = old.astype(int)
                distances = [sum((int(p) - int(v)) ** 2 for p, v in zip(c, whole)) for c in palette]
                out[y, x] = palette[distances.index(min(distances))]
                spread(arr, y, x, old - out[y, x], KERNELS[style])
            else:
                shifted = luminance(old) + (threshold(style, y, x) - 0.5) / n
                out[y, x] = by_light[int(np.clip(shifted * n, 0, n - 1))]
    return out


@pytest.mark.parametrize('style', ALL_STYLES)
def test_black_and_white_matches_reference(style):
    for image in make_images():
        result = getattr(dithering, f'{style}_dither')(image)
        assert result.mode == 'L'
        assert result.size == image.size
        assert np.array_equal(np.array(result), slow_gray(image, style)), image.size


@pytest.mark.parametrize('palette_id', ['gameboy', 'nes', 'bw'])
@pytest.mark.parametrize('style', ALL_STYLES)
def test_color_matches_reference(style, palette_id):
    palette = PALETTES[palette_id]
    for image in make_images():
        result = getattr(color_dithering, f'{style}_color_dither')(image, palette)
        assert result.mode == 'RGB'
        assert result.size == image.size
        assert np.array_equal(np.array(result), slow_color(image, style, palette)), image.size


@pytest.mark.parametrize('style', ALL_STYLES)
def test_empty_palette_is_rejected(style):
    with pytest.raises(ValueError):
        getattr(color_dithering, f'{style}_color_dither')(Image.new('RGB', (4, 4)), [])
