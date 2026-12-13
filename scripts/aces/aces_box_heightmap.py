#!/usr/bin/env python3
"""
Generates the placeholder heightmap for aces-box: rolling farmland with a few valleys wandering across
it, as a 16 bit grayscale PNG. Black is the lowest ground and white the highest; aces_box.py sets the
heights they stand for.

The land is fractal value noise: random heights on ever finer lattices, each interpolated smoothly and
weighted half as much as the one before. The valleys follow the zero contours of a broader noise that
is stretched east to west and warped by another, so that a few of them meander across the map as
rivers do, and they are cut into the land with steep sides and gentle shoulders.

Any heightmap works in its place, at any resolution: brushfu samples it at the terrain's grid points.

Usage: python3 scripts/aces/aces_box_heightmap.py [src/aces/maps/aces-box-heightmap.png [PIXELS]]
"""

import math
import random
import sys
from array import array

from PIL import Image

from aces_box import TERRAIN_SIZE

PIXELS = 1024
SEED = 1915

# the land's octaves, from the broadest swells to the smallest knolls, in metres
LAND_WAVELENGTHS = (8000, 4000, 2000, 1000, 500, 250)
LAND_PERSISTENCE = 0.5

# the valleys' noise, in metres east to west and north to south, the warp that bends them and its
# reach, and the valleys' depth and width as a share of the land's relief and of the noise's range
VALLEY_WAVELENGTHS = ((10000, 6000), (5000, 3000))
WARP_WAVELENGTH = 3000
WARP_REACH = 900
VALLEY_DEPTH = 0.4
VALLEY_WIDTH = 0.08
SHOULDER_DEPTH = 0.2
SHOULDER_WIDTH = 0.15


def weights(f):
    """Catmull-Rom weights of the four lattice points around a point a fraction `f` past the second."""
    f2, f3 = f * f, f * f * f
    return ((-f3 + 2 * f2 - f) / 2, (3 * f3 - 5 * f2 + 2) / 2, (-3 * f3 + 4 * f2 + f) / 2, (f3 - f2) / 2)


def taps(pixels, wavelength):
    """The first lattice point and the weights of the four around each pixel, a lattice `wavelength` apart."""
    out = []
    for p in range(pixels):
        t = p / wavelength
        k = int(t)
        out.append((k, weights(t - k)))
    return out


def octave(rng, pixels, wavelength_x, wavelength_y):
    """Value noise from -1 to 1 on a lattice of the given spacing in metres, interpolated bicubically.

    The lattice is the same at any resolution, so that a larger image is the same land in finer detail.
    """
    metre = (pixels - 1) / TERRAIN_SIZE[0]
    tx, ty = taps(pixels, wavelength_x * metre), taps(pixels, wavelength_y * metre)
    columns = int(TERRAIN_SIZE[0] / wavelength_x) + 4
    rows = int(TERRAIN_SIZE[1] / wavelength_y) + 4
    lattice = [[rng.uniform(-1, 1) for _ in range(columns)] for _ in range(rows)]
    across = [[r[k] * w[0] + r[k + 1] * w[1] + r[k + 2] * w[2] + r[k + 3] * w[3] for k, w in tx] for r in lattice]
    out = []
    for k, w in ty:
        a, b, c, d = across[k:k + 4]
        out.append([p * w[0] + q * w[1] + r * w[2] + s * w[3] for p, q, r, s in zip(a, b, c, d)])
    return out


def accumulate(total, layer, amplitude):
    for row, add in zip(total, layer):
        row[:] = [t + amplitude * a for t, a in zip(row, add)]


def warp(image, dx, dy):
    """Samples `image` bilinearly at each pixel moved by (dx, dy) pixels, clamped to its edges."""
    last = len(image) - 1
    out = []
    for y, (row_dx, row_dy) in enumerate(zip(dx, dy)):
        row = []
        for x, (ox, oy) in enumerate(zip(row_dx, row_dy)):
            px, py = min(max(x + ox, 0.0), last), min(max(y + oy, 0.0), last)
            x0, y0 = min(int(px), last - 1), min(int(py), last - 1)
            tx, ty = px - x0, py - y0
            a, b = image[y0], image[y0 + 1]
            row.append((a[x0] * (1 - tx) + a[x0 + 1] * tx) * (1 - ty) + (b[x0] * (1 - tx) + b[x0 + 1] * tx) * ty)
        out.append(row)
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'src/aces/maps/aces-box-heightmap.png'
    pixels = int(sys.argv[2]) if len(sys.argv) > 2 else PIXELS
    metre = (pixels - 1) / TERRAIN_SIZE[0]

    rng = random.Random(SEED)

    land = [[0.0] * pixels for _ in range(pixels)]
    amplitude = 1.0
    for wavelength in LAND_WAVELENGTHS:
        accumulate(land, octave(rng, pixels, wavelength, wavelength), amplitude)
        amplitude *= LAND_PERSISTENCE
    relief = max(map(max, land)) - min(map(min, land))

    river = [[0.0] * pixels for _ in range(pixels)]
    amplitude = 1.0
    for wx, wy in VALLEY_WAVELENGTHS:
        accumulate(river, octave(rng, pixels, wx, wy), amplitude)
        amplitude *= 0.5
    reach = WARP_REACH * metre
    dx, dy = (octave(rng, pixels, WARP_WAVELENGTH, WARP_WAVELENGTH) for _ in range(2))
    river = warp(river, [[reach * d for d in row] for row in dx], [[reach * d for d in row] for row in dy])
    spread = max(map(max, river)) - min(map(min, river))

    width, shoulder = VALLEY_WIDTH * spread, SHOULDER_WIDTH * spread
    depth, shoulders = VALLEY_DEPTH * relief, SHOULDER_DEPTH * relief
    for row, along in zip(land, river):
        row[:] = [h - depth * math.exp(-(v / width) ** 2) - shoulders * math.exp(-(v / shoulder) ** 2)
                  for h, v in zip(row, along)]

    low, high = min(map(min, land)), max(map(max, land))
    values = array('H', (round((h - low) / (high - low) * 65535) for row in land for h in row))
    if sys.byteorder == 'big':
        values.byteswap()
    Image.frombytes('I;16', (pixels, pixels), values.tobytes()).save(path, optimize=True)
    print('Wrote %s: %d x %d, 16 bit' % (path, pixels, pixels))


if __name__ == '__main__':
    main()
