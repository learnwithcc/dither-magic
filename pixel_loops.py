"""
Shared, fast pixel processing for the dithering algorithms.

Error diffusion has to visit pixels one at a time, because each pixel depends on
the ones before it. Those loops are compiled to machine code with Numba. The
threshold and halftone styles treat every pixel (or cell) independently, so they
use plain NumPy array operations.

Every function does the same floating point operations in the same order as a
simple per-pixel loop would, so changes here must not change a single output pixel.
tests/test_dithering.py checks that against a slow reference version.
"""

import numpy as np
from numba import njit


def make_kernel(divisor, *rows):
    """
    Describe how an error diffusion algorithm spreads its error.

    Args:
        divisor (int): Number that every weight is divided by.
        *rows (dict): One dict per row, starting with the current row. Each maps
            a horizontal offset to its weight. At most 3 rows, offsets -2 to 2.

    Returns:
        tuple: (offsets, weights, divisor) arrays for the diffusion loops.
    """
    entries = [(dy, dx, weight) for dy, row in enumerate(rows) for dx, weight in row.items()]
    offsets = np.array([(dy, dx) for dy, dx, _ in entries], dtype=np.int64)
    weights = np.array([weight for _, _, weight in entries], dtype=np.float64)
    return offsets, weights, float(divisor)


FLOYD_STEINBERG = make_kernel(16, {1: 7}, {-1: 3, 0: 5, 1: 1})
ATKINSON = make_kernel(8, {1: 1, 2: 1}, {-1: 1, 0: 1, 1: 1}, {0: 1})
STUCKI = make_kernel(42, {1: 8, 2: 4}, {-2: 2, -1: 4, 0: 8, 1: 4, 2: 2},
                     {-2: 1, -1: 2, 0: 4, 1: 2, 2: 1})
JARVIS = make_kernel(48, {1: 7, 2: 5}, {-2: 3, -1: 5, 0: 7, 1: 5, 2: 3},
                     {-2: 1, -1: 3, 0: 5, 1: 3, 2: 1})
BURKES = make_kernel(32, {1: 8, 2: 4}, {-2: 2, -1: 4, 0: 8, 1: 4, 2: 2})
SIERRA = make_kernel(32, {1: 5, 2: 3}, {-2: 2, -1: 4, 0: 5, 1: 4, 2: 2},
                     {-1: 2, 0: 3, 1: 2})
SIERRA_TWO_ROW = make_kernel(16, {1: 4, 2: 3}, {-2: 1, -1: 2, 0: 3, 1: 2, 2: 1})
SIERRA_LITE = make_kernel(4, {1: 2}, {-1: 1, 0: 1})

# The loops keep only three rows of working values in memory, used in rotation.
# Two spare columns on each side catch error that falls outside the image.
ROWS = 3
PAD = 2


# The explicit signatures compile these when the module loads, so the first
# request does not wait. nogil lets other requests run at the same time.
@njit('void(u1[:,::1], u1[:,::1], i8[:,::1], f8[::1], f8)', nogil=True)
def _diffuse_gray(src, out, offsets, weights, divisor):
    h, w = src.shape
    work = np.zeros((ROWS, w + 2 * PAD))
    for y in range(min(ROWS - 1, h)):
        for x in range(w):
            work[y, x + PAD] = src[y, x]

    for y in range(h):
        if y + ROWS - 1 < h:
            row = (y + ROWS - 1) % ROWS
            for x in range(w):
                work[row, x + PAD] = src[y + ROWS - 1, x]

        for x in range(w):
            old = work[y % ROWS, x + PAD]
            new = 255 if old > 127 else 0
            out[y, x] = new
            error = old - new
            for k in range(len(weights)):
                row = (y + offsets[k, 0]) % ROWS
                work[row, x + PAD + offsets[k, 1]] += error * weights[k] / divisor


@njit('void(u1[:,:,::1], u1[:,:,::1], f8[:,::1], u1[:,::1], i8[:,::1], f8[::1], f8)', nogil=True)
def _diffuse_color(src, out, palette, colors, offsets, weights, divisor):
    h, w, _ = src.shape
    work = np.zeros((ROWS, w + 2 * PAD, 3))
    for y in range(min(ROWS - 1, h)):
        for x in range(w):
            for c in range(3):
                work[y, x + PAD, c] = src[y, x, c]

    for y in range(h):
        if y + ROWS - 1 < h:
            row = (y + ROWS - 1) % ROWS
            for x in range(w):
                for c in range(3):
                    work[row, x + PAD, c] = src[y + ROWS - 1, x, c]

        for x in range(w):
            r, g, b = work[y % ROWS, x + PAD]

            # Nearest palette color; the first one wins a tie. The pixel is cut to
            # whole numbers for the comparison only, not for the error.
            ri, gi, bi = np.trunc(r), np.trunc(g), np.trunc(b)
            best = 0
            best_distance = np.inf
            for i in range(len(palette)):
                distance = ((palette[i, 0] - ri) ** 2 + (palette[i, 1] - gi) ** 2
                            + (palette[i, 2] - bi) ** 2)
                if distance < best_distance:
                    best_distance = distance
                    best = i

            for c in range(3):
                out[y, x, c] = colors[best, c]
            r -= palette[best, 0]
            g -= palette[best, 1]
            b -= palette[best, 2]
            for k in range(len(weights)):
                row = (y + offsets[k, 0]) % ROWS
                col = x + PAD + offsets[k, 1]
                work[row, col, 0] += r * weights[k] / divisor
                work[row, col, 1] += g * weights[k] / divisor
                work[row, col, 2] += b * weights[k] / divisor


def luminance(rgb):
    """Brightness of RGB values (last axis) on the 0-255 scale."""
    return 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]


def palette_array(palette, by_luminance=False):
    """Palette as an (n, 3) float array, optionally sorted from dark to light."""
    if by_luminance:
        palette = sorted(palette, key=lambda c: 0.299*c[0] + 0.587*c[1] + 0.114*c[2])
    colors = np.array(palette, dtype=np.float64)
    if colors.ndim != 2 or colors.shape[1] != 3 or len(colors) == 0:
        raise ValueError('A palette needs at least one color, each with 3 values')
    return colors


def to_bytes(colors):
    """Palette colors as 0-255 bytes."""
    return np.clip(colors, 0, 255).astype(np.uint8)


def diffuse_gray(pixels, kernel):
    """
    Dither grayscale pixels to black and white with error diffusion.

    Args:
        pixels (np.ndarray): Height x width array of 0-255 values.
        kernel (tuple): Error pattern from make_kernel.

    Returns:
        np.ndarray: Array of the same shape holding only 0 and 255.
    """
    src = np.require(pixels, np.uint8, ['C', 'W'])  # Pillow's arrays are read-only
    out = np.empty_like(src)
    _diffuse_gray(src, out, *kernel)
    return out


def diffuse_color(pixels, palette, kernel):
    """
    Dither RGB pixels to a palette with error diffusion.

    Args:
        pixels (np.ndarray): Height x width x 3 array of 0-255 values.
        palette (list): List of RGB tuples representing available colors.
        kernel (tuple): Error pattern from make_kernel.

    Returns:
        np.ndarray: Array of the same shape holding only palette colors.
    """
    palette = palette_array(palette)
    src = np.require(pixels, np.uint8, ['C', 'W'])  # Pillow's arrays are read-only
    out = np.empty_like(src)
    _diffuse_color(src, out, palette, to_bytes(palette), *kernel)
    return out


def threshold_gray(pixels, threshold_map, scale=1):
    """
    Turn pixels black or white by comparing them with a repeating threshold map.

    Args:
        pixels (np.ndarray): Height x width array of 0-255 values.
        threshold_map (np.ndarray): Thresholds, tiled across the image.
        scale (float): Pixels are divided by this before the comparison.

    Returns:
        np.ndarray: Array of the same shape holding only 0 and 255.
    """
    h, w = pixels.shape
    map_h, map_w = threshold_map.shape
    thresholds = threshold_map[:, np.arange(w) % map_w]
    out = np.empty((h, w), dtype=np.uint8)
    # All rows that share a row of the map at once. Keeps memory use low.
    for i in range(min(map_h, h)):
        out[i::map_h] = np.where(pixels[i::map_h] / scale > thresholds[i], 255, 0)
    return out


def threshold_color(pixels, palette, threshold_map):
    """
    Map pixels to a palette by brightness, shifted by a repeating threshold map.

    Args:
        pixels (np.ndarray): Height x width x 3 array of 0-255 values.
        palette (list): List of RGB tuples representing available colors.
        threshold_map (np.ndarray): Thresholds from 0 to 1, tiled across the image.

    Returns:
        np.ndarray: Array of the same shape holding only palette colors.
    """
    colors = to_bytes(palette_array(palette, by_luminance=True))
    n_colors = len(colors)
    h, w, _ = pixels.shape
    map_h, map_w = threshold_map.shape
    thresholds = threshold_map[:, np.arange(w) % map_w]
    out = np.empty((h, w, 3), dtype=np.uint8)
    for i in range(min(map_h, h)):
        brightness = luminance(pixels[i::map_h].astype(np.float64)) / 255
        adjusted = brightness + (thresholds[i] - 0.5) / n_colors
        index = np.clip(adjusted * n_colors, 0, n_colors - 1).astype(np.intp)
        out[i::map_h] = colors[index]
    return out


def dot_distances(dot_size):
    """Distance of each pixel in a halftone cell from the center of the cell."""
    y_coords, x_coords = np.ogrid[:dot_size, :dot_size]
    center = dot_size / 2
    return np.sqrt((x_coords - center + 0.5) ** 2 + (y_coords - center + 0.5) ** 2)


def cell_means(pixels, dot_size):
    """Average of each whole dot_size x dot_size cell. Leftover edge pixels are ignored."""
    rows, cols = pixels.shape[0] // dot_size, pixels.shape[1] // dot_size
    cells = pixels[:rows * dot_size, :cols * dot_size]
    cells = cells.reshape(rows, dot_size, cols, dot_size, *pixels.shape[2:])
    return cells.sum(axis=(1, 3), dtype=np.uint64) / dot_size ** 2


def draw_dots(output, radius, dot_color, dot_size):
    """
    Draw one filled circle per halftone cell onto output, in place.

    Args:
        output (np.ndarray): Image array to draw on.
        radius (np.ndarray): Dot radius of each cell (rows x columns).
        dot_color: One value for every dot, or an array with one color per cell.
        dot_size (int): Size of halftone cells in pixels.
    """
    rows, cols = radius.shape
    distances = dot_distances(dot_size)
    for i in range(dot_size):
        for j in range(dot_size):
            # The same pixel of every cell at once.
            view = output[i:rows * dot_size:dot_size, j:cols * dot_size:dot_size]
            inside = distances[i, j] <= radius
            view[inside] = dot_color[inside] if np.ndim(dot_color) else dot_color
