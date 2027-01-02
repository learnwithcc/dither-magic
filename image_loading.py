"""Opening uploaded images the way people see them."""

from PIL import ExifTags, Image

# How to turn the stored pixels upright for each EXIF orientation value.
# 1 means already upright, and anything else is not a valid value.
UPRIGHT = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


def open_upright(source):
    """
    Open an image as RGB, turned the way its orientation tag says.

    Phones often store portrait photos on their side with a tag that tells viewers
    to turn them. The dithered PNG has no such tag, so the pixels are turned here.

    Args:
        source: File path or file object, as accepted by PIL.Image.open.

    Returns:
        PIL.Image: RGB image. Unchanged if there is no usable orientation tag.
    """
    image = Image.open(source)
    try:
        orientation = image.getexif().get(ExifTags.Base.Orientation)
    except Exception:
        # Damaged metadata should not stop a picture that is otherwise fine.
        orientation = None
    rgb = image.convert('RGB')
    return rgb.transpose(UPRIGHT[orientation]) if orientation in UPRIGHT else rgb
