"""
Image dithering algorithms implementation.

This module provides the dithering algorithms for converting grayscale images
to black and white using various error diffusion and threshold-based techniques.
The per-pixel work happens in pixel_loops.py.
"""

from functools import lru_cache

import numpy as np
from PIL import Image

import pixel_loops

# 4x4 Bayer threshold matrix, shared by the ordered and Bayer styles
BAYER_MATRIX = np.array([
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5]
])


def floyd_steinberg_dither(image):
    """
    Apply Floyd-Steinberg error diffusion dithering to an image.

    Floyd-Steinberg is an error diffusion algorithm that distributes
    quantization error to neighboring pixels using the following pattern:

            X     7/16
        3/16  5/16  1/16

    Where X is the current pixel being processed.

    Args:
        image (PIL.Image): Input image to be dithered. Will be converted to grayscale.

    Returns:
        PIL.Image: Dithered black and white image (grayscale mode).

    Example:
        >>> from PIL import Image
        >>> img = Image.open('photo.jpg')
        >>> dithered = floyd_steinberg_dither(img)
        >>> dithered.save('output.png')
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.FLOYD_STEINBERG))


def ordered_dither(image):
    """
    Apply ordered (patterned) dithering using a 4x4 threshold map.

    Ordered dithering uses a fixed threshold matrix to determine whether
    each pixel should be black or white. This creates a consistent,
    pattern-based dithering effect suitable for retro-style graphics.

    The threshold map values range from 0-240 in steps of 16, creating
    a regular pattern across the image.

    Args:
        image (PIL.Image): Input image to be dithered. Will be converted to grayscale.

    Returns:
        PIL.Image: Dithered black and white image (grayscale mode).

    Example:
        >>> from PIL import Image
        >>> img = Image.open('photo.jpg')
        >>> dithered = ordered_dither(img)
        >>> dithered.save('output.png')
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.threshold_gray(pixels, BAYER_MATRIX * 16))


def atkinson_dither(image):
    """
    Apply Atkinson dithering algorithm to an image.

    Atkinson dithering is a modified error diffusion algorithm developed
    by Bill Atkinson for the original Macintosh. It distributes only 6/8
    (75%) of the quantization error to neighboring pixels, creating images
    with better contrast preservation and slightly brighter appearance.

    Error distribution pattern:
            X   1/8  1/8
        1/8 1/8  1/8
            1/8

    Where X is the current pixel (2/8 of error is discarded).

    Args:
        image (PIL.Image): Input image to be dithered. Will be converted to grayscale.

    Returns:
        PIL.Image: Dithered black and white image (grayscale mode).

    Example:
        >>> from PIL import Image
        >>> img = Image.open('photo.jpg')
        >>> dithered = atkinson_dither(img)
        >>> dithered.save('output.png')
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.ATKINSON))


def bayer_dither(image):
    """
    Apply Bayer matrix ordered dithering to an image.

    Bayer dithering uses a normalized 4x4 Bayer matrix for threshold
    comparison. This is a variant of ordered dithering that produces
    a regular, dispersed dot pattern. The Bayer matrix values are
    normalized to the range [0, 1] for comparison with pixel intensities.

    Args:
        image (PIL.Image): Input image to be dithered. Will be converted to grayscale.

    Returns:
        PIL.Image: Dithered black and white image (grayscale mode).

    Example:
        >>> from PIL import Image
        >>> img = Image.open('photo.jpg')
        >>> dithered = bayer_dither(img)
        >>> dithered.save('output.png')
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.threshold_gray(pixels, BAYER_MATRIX / 16, scale=255))


def stucki_dither(image):
    """
    Apply Stucki error diffusion dithering to an image.

    Stucki dithering uses a larger error distribution kernel than
    Floyd-Steinberg, resulting in smoother gradients and less visible
    patterning. The kernel extends 2 pixels right and 2 rows down.

    Error distribution pattern (denominator = 42):
                X     8    4
            2   4     8    4    2
            1   2     4    2    1

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Dithered black and white image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.STUCKI))


def jarvis_dither(image):
    """
    Apply Jarvis-Judice-Ninke error diffusion dithering to an image.

    This algorithm uses a large error distribution kernel similar to Stucki
    but with different weights optimized for photographic images. It produces
    high-quality results with excellent detail preservation.

    Error distribution pattern (denominator = 48):
                X     7    5
            3   5     7    5    3
            1   3     5    3    1

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Dithered black and white image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.JARVIS))


def burkes_dither(image):
    """
    Apply Burkes error diffusion dithering to an image.

    Burkes dithering uses a simplified 2-row kernel that's faster than
    Stucki or Jarvis while producing similar quality results. It offers
    a good balance between speed and output quality.

    Error distribution pattern (denominator = 32):
                X     8    4
            2   4     8    4    2

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Dithered black and white image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.BURKES))


def sierra_dither(image):
    """
    Apply Sierra (3-row) error diffusion dithering to an image.

    The full Sierra algorithm uses a 3-row kernel that produces excellent
    quality with minimal visible artifacts. It's particularly good for
    images with high contrast.

    Error distribution pattern (denominator = 32):
                X     5    3
            2   4     5    4    2
                2     3    2

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Dithered black and white image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.SIERRA))


def sierra_two_row_dither(image):
    """
    Apply Sierra Two-Row error diffusion dithering to an image.

    A simplified version of the full Sierra algorithm using only 2 rows.
    Faster processing while maintaining good output quality.

    Error distribution pattern (denominator = 16):
                X     4    3
            1   2     3    2    1

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Dithered black and white image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.SIERRA_TWO_ROW))


def sierra_lite_dither(image):
    """
    Apply Sierra Lite error diffusion dithering to an image.

    The fastest Sierra variant using a minimal kernel of just 3 pixels.
    Suitable for quick previews or when processing speed is critical.

    Error distribution pattern (denominator = 4):
            X    2
        1   1

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Dithered black and white image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.diffuse_gray(pixels, pixel_loops.SIERRA_LITE))


def halftone_dither(image, dot_size=4):
    """
    Apply halftone dithering to create a classic print-style effect.

    Creates circular dots of varying sizes based on local image intensity.
    Larger dots appear in darker areas, smaller dots in lighter areas.

    Args:
        image (PIL.Image): Input image to be dithered.
        dot_size (int): Size of halftone cells in pixels (default: 4).

    Returns:
        PIL.Image: Halftone dithered image.
    """
    pixels = np.asarray(image.convert('L'))

    # White background with one black dot per cell (darker = larger)
    output = np.full(pixels.shape, 255, dtype=np.uint8)
    average = pixel_loops.cell_means(pixels, dot_size)
    radius = dot_size / 2 * (1 - average / 255)
    pixel_loops.draw_dots(output, radius, 0, dot_size)

    return Image.fromarray(output)


def generate_blue_noise(size=64):
    """
    Generate a blue noise threshold map using a simplified algorithm.

    This is a simplified implementation using random noise with Gaussian
    filtering to approximate blue noise characteristics.

    Args:
        size (int): Size of the blue noise texture (size x size).

    Returns:
        np.ndarray: Blue noise threshold map normalized to [0, 1].
    """
    from scipy.ndimage import gaussian_filter

    np.random.seed(42)  # Reproducible
    noise = np.random.rand(size, size)

    # Apply Gaussian blur and normalize to spread values
    noise = gaussian_filter(noise, sigma=1.5)
    noise = (noise - noise.min()) / (noise.max() - noise.min())

    return noise


@lru_cache(maxsize=1)
def blue_noise_map():
    """Return the 64x64 blue noise texture, generated on first use."""
    return generate_blue_noise(64)


def blue_noise_dither(image):
    """
    Apply blue noise dithering to an image.

    Blue noise dithering uses a specially crafted threshold texture that
    produces evenly distributed dots without visible patterns. The result
    has a film grain-like quality that's pleasing to the eye.

    Args:
        image (PIL.Image): Input image to be dithered.

    Returns:
        PIL.Image: Blue noise dithered image.
    """
    pixels = np.asarray(image.convert('L'))
    return Image.fromarray(pixel_loops.threshold_gray(pixels, blue_noise_map(), scale=255.0))
