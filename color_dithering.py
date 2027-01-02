"""
Color dithering algorithms with palette support.

These functions extend the original B&W dithering algorithms to work with
arbitrary color palettes by finding the closest palette color for each pixel
and diffusing the color error across RGB channels. The per-pixel work happens in
pixel_loops.py.
"""

import numpy as np
from PIL import Image

import pixel_loops
from dithering import BAYER_MATRIX, blue_noise_map


def floyd_steinberg_color_dither(image, palette):
    """
    Apply Floyd-Steinberg error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.FLOYD_STEINBERG))


def ordered_color_dither(image, palette):
    """
    Apply ordered dithering with a color palette using luminance-based thresholding.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.threshold_color(pixels, palette, BAYER_MATRIX / 16))


def atkinson_color_dither(image, palette):
    """
    Apply Atkinson error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.ATKINSON))


def bayer_color_dither(image, palette):
    """
    Apply Bayer matrix ordered dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.threshold_color(pixels, palette, BAYER_MATRIX / 16))


def stucki_color_dither(image, palette):
    """
    Apply Stucki error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.STUCKI))


def jarvis_color_dither(image, palette):
    """
    Apply Jarvis-Judice-Ninke error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.JARVIS))


def burkes_color_dither(image, palette):
    """
    Apply Burkes error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.BURKES))


def sierra_color_dither(image, palette):
    """
    Apply Sierra (3-row) error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.SIERRA))


def sierra_two_row_color_dither(image, palette):
    """
    Apply Sierra Two-Row error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.SIERRA_TWO_ROW))


def sierra_lite_color_dither(image, palette):
    """
    Apply Sierra Lite error diffusion dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Dithered image using only palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.diffuse_color(pixels, palette, pixel_loops.SIERRA_LITE))


def halftone_color_dither(image, palette, dot_size=4):
    """
    Apply halftone dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors
        dot_size (int): Size of halftone cells in pixels (default: 4).

    Returns:
        PIL.Image: Halftone dithered image using palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    colors = pixel_loops.to_bytes(pixel_loops.palette_array(palette, by_luminance=True))
    n_colors = len(colors)

    # Start from the lightest color, then draw one dot per cell (darker = larger)
    output = np.empty(pixels.shape, dtype=np.uint8)
    output[:] = colors[-1]
    brightness = pixel_loops.luminance(pixel_loops.cell_means(pixels, dot_size)) / 255
    radius = dot_size / 2 * (1 - brightness)
    dark_index = np.clip((1 - brightness) * n_colors, 0, n_colors - 1).astype(np.intp)
    pixel_loops.draw_dots(output, radius, colors[dark_index], dot_size)

    return Image.fromarray(output)


def blue_noise_color_dither(image, palette):
    """
    Apply blue noise dithering with a color palette.

    Args:
        image (PIL.Image): Input RGB image
        palette (list): List of RGB tuples representing available colors

    Returns:
        PIL.Image: Blue noise dithered image using palette colors
    """
    pixels = np.asarray(image.convert('RGB'))
    return Image.fromarray(pixel_loops.threshold_color(pixels, palette, blue_noise_map()))
