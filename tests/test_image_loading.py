"""Checks that photos are opened the right way up, whatever their orientation tag says."""

import io
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from image_loading import open_upright

ORIENTATION = 0x0112

# For a picture that should look like the array "seen", what is stored in the file
STORED = {
    1: lambda seen: seen,
    2: lambda seen: seen[:, ::-1],
    3: lambda seen: seen[::-1, ::-1],
    4: lambda seen: seen[::-1],
    5: lambda seen: seen.swapaxes(0, 1),
    6: lambda seen: np.rot90(seen),
    7: lambda seen: np.rot90(seen, 2).swapaxes(0, 1),
    8: lambda seen: np.rot90(seen, -1),
}


def picture():
    return np.random.default_rng(0).integers(0, 256, (30, 20, 3), dtype=np.uint8)


def encode(pixels, image_format='PNG', **options):
    data = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(pixels)).save(data, image_format, **options)
    data.seek(0)
    return data


@pytest.mark.parametrize('image_format, options', [('PNG', {}), ('WEBP', {'lossless': True})])
@pytest.mark.parametrize('orientation', STORED)
def test_orientation_is_applied(orientation, image_format, options):
    seen = picture()
    exif = Image.Exif()
    exif[ORIENTATION] = orientation
    data = encode(STORED[orientation](seen), image_format, exif=exif, **options)
    result = open_upright(data)
    assert result.mode == 'RGB'
    assert np.array_equal(np.array(result), seen)


@pytest.mark.parametrize('image_format', ['PNG', 'JPEG', 'GIF', 'WEBP'])
def test_no_tag_changes_nothing(image_format):
    data = encode(picture(), image_format)
    before = np.array(Image.open(data).convert('RGB'))
    data.seek(0)
    assert np.array_equal(np.array(open_upright(data)), before)


@pytest.mark.parametrize('exif', [b'Exif\x00\x00damaged', b'Exif\x00\x00MM\x00*\xff\xff\xff\xff'])
def test_damaged_metadata_is_ignored(exif):
    data = encode(picture(), 'JPEG', exif=exif)
    before = np.array(Image.open(data).convert('RGB'))
    data.seek(0)
    assert np.array_equal(np.array(open_upright(data)), before)


@pytest.mark.parametrize('orientation', [0, 9, 300])
def test_unknown_orientation_is_ignored(orientation):
    seen = picture()
    exif = Image.Exif()
    exif[ORIENTATION] = orientation
    assert np.array_equal(np.array(open_upright(encode(seen, exif=exif))), seen)
