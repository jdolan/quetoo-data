#!/usr/bin/env python3
"""Make aces' crossed-quad trees from FlightGear's tree sheets.

FlightGear draws a tree as a few vertical quads, crossed about the trunk, each textured with one cell
of a sheet of tree photographs-in-the-round (FGData Textures/Trees, GPL v2). This script crops the
summer cell of each wanted variant out of its sheet, and writes an OBJ of three crossed quads, a
material, and (from the matching normal sheet) a normal map for each.

Rows: FGData's Shaders/HDR/tree.vert adds 0.25 * snow + 0.5 * season to the sheet's texture
coordinate v, which runs bottom to top. Season 0 is summer and snow 0 is no snow, so the summer,
snow-free tree is the bottom row of the image (index 3 of 0..3 from the top).

Requires Pillow and numpy. Usage:

    python3 scripts/aces/fgtrees.py <cache dir> target/aces/models/mapobjects/trees

The sheets are downloaded into the cache dir when they are not there.
"""

import math
import os
import sys
import urllib.request

import numpy as np
from PIL import Image

BASE = 'https://gitlab.com/flightgear/fgdata/-/raw/next/Textures/Trees/'
SHEET = 2048
ROWS = 4
SUMMER_ROW = 3
MARGIN = 4
ALPHA_EDGE = 8

# name -> (sheet, column, columns in that sheet)
VARIANTS = {
    'oak1': ('deciduous', 0, 4),
    'oak2': ('deciduous', 1, 4),
    'oak3': ('deciduous', 2, 4),
    'oak4': ('deciduous', 3, 4),
    'elm1': ('deciduous-alt', 0, 4),
    'elm2': ('deciduous-alt', 1, 4),
    'beech1': ('deciduous-alt', 2, 4),
    'poplar1': ('deciduous-alt', 3, 4),
    'beech2': ('mixed-alt', 0, 4),
    'beech3': ('mixed-alt', 1, 4),
    'fir1': ('mixed', 2, 4),
    'fir2': ('mixed-alt', 3, 4),
}
for i in range(8):
    VARIANTS['pine%d' % (i + 1)] = ('coniferous', i, 8)

NORMAL_FLAT = (128, 128, 255, 255)


def fetch(cache, sheet):
    path = os.path.join(cache, sheet + '.png')
    if not os.path.exists(path):
        os.makedirs(cache, exist_ok=True)
        urllib.request.urlretrieve(BASE + sheet + '.png', path)
    return path


def pow2(n):
    return 1 << (n - 1).bit_length()


def dilate(rgba):
    """Spread the colour of opaque pixels into the transparent ones, so that mipmaps do not darken."""
    rgb = rgba[..., :3].astype(np.float32)
    known = rgba[..., 3] > ALPHA_EDGE
    for _ in range(512):
        if known.all():
            break
        w = known.astype(np.float32)
        acc = np.zeros_like(rgb)
        cnt = np.zeros(known.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                acc += np.roll(rgb * w[..., None], (dy, dx), (0, 1))
                cnt += np.roll(w, (dy, dx), (0, 1))
        grow = ~known & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        known |= grow
    out = rgba.copy()
    out[..., :3] = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    return out


def crop_cell(sheet_img, col, cols, row):
    cw, ch = SHEET // cols, SHEET // ROWS
    return sheet_img.crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))


def trim_box(cell):
    """The tree's box in its cell: symmetric about the trunk at the cell's centre, base on the bottom."""
    a = np.array(cell)[..., 3]
    ys, xs = np.nonzero(a > ALPHA_EDGE)
    w, h = cell.size
    half = max(w / 2 - xs.min(), xs.max() + 1 - w / 2) + MARGIN
    half = min(math.ceil(half), w // 2)
    top = max(int(ys.min()) - MARGIN, 0)
    return (w // 2 - half, top, w // 2 + half, h)


def place(img, box, canvas, fill):
    """The box of img, bottom-centred in a power-of-two canvas, and where it landed: (x, y, w, h)."""
    part = img.crop(box)
    out = Image.new('RGBA', canvas, fill)
    x0 = (canvas[0] - part.width) // 2
    y0 = canvas[1] - part.height
    out.paste(part, (x0, y0))
    return out, (x0, y0, part.width, part.height)


def write_obj(path, name, canvas, placed):
    """Three quads through the trunk at 0, 60 and 120 degrees, each with both windings, one unit tall.

    The OBJ is Y-up, as the engine's loader expects; it swaps Y and Z. Normals point outward from the
    trunk, tilted up, so that the crown reads as round and is lit from every side. Both windings
    share their vertices and so their normals."""
    cw, ch = canvas
    x0, y0, pw, ph = placed
    u0, u1, v1 = x0 / cw, (x0 + pw) / cw, 1.0 - y0 / ch
    half = 0.5 * pw / ph

    lines = ['# three crossed quads from FlightGear Textures/Trees by scripts/aces/fgtrees.py']
    lines += ['vt %.6f 0.000000' % u0, 'vt %.6f 0.000000' % u1,
              'vt %.6f %.6f' % (u1, v1), 'vt %.6f %.6f' % (u0, v1)]
    for k in range(3):
        a = math.radians(60 * k)
        dx, dz = math.cos(a), math.sin(a)
        for side, h in ((-1, 0.0), (1, 0.0), (1, 1.0), (-1, 1.0)):
            lines.append('v %.6f %.6f %.6f' % (side * half * dx, h, side * half * dz))
    for k in range(3):
        a = math.radians(60 * k)
        dx, dz = math.cos(a), math.sin(a)
        for side in (-1, 1, 1, -1):
            n = (side * dx * 0.8, 0.6, side * dz * 0.8)
            lines.append('vn %.6f %.6f %.6f' % n)
    lines.append('usemtl mapobjects/trees/%s/%s' % (name, name))
    for k in range(3):
        v = [4 * k + 1 + j for j in range(4)]
        t = [1, 2, 3, 4]
        f = lambda a, b, c: 'f %d/%d/%d %d/%d/%d %d/%d/%d' % (
            v[a], t[a], v[a], v[b], t[b], v[b], v[c], t[c], v[c])
        # counter-clockwise from the front, then from the back
        lines += [f(0, 1, 2), f(0, 2, 3), f(0, 2, 1), f(0, 3, 2)]
    with open(path, 'w') as fp:
        fp.write('\n'.join(lines) + '\n')


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    cache, out_dir = sys.argv[1:]

    sheets = {}
    for name, (sheet, col, cols) in VARIANTS.items():
        for kind in ('', '-normal'):
            key = sheet + kind
            if key not in sheets:
                sheets[key] = Image.open(fetch(cache, key)).convert('RGBA')
        if sheets[sheet].size != (SHEET, SHEET):
            sys.exit('fgtrees: %s is not %dx%d' % (sheet, SHEET, SHEET))

        cell = crop_cell(sheets[sheet], col, cols, SUMMER_ROW)
        box = trim_box(cell)
        canvas = (pow2(box[2] - box[0]), pow2(box[3] - box[1]))

        diffuse, placed = place(cell, box, canvas, (0, 0, 0, 0))
        diffuse = Image.fromarray(dilate(np.array(diffuse)))
        normal_cell = crop_cell(sheets[sheet + '-normal'], col, cols, SUMMER_ROW)
        normal, _ = place(normal_cell, box, canvas, NORMAL_FLAT)
        # the sheet's normals carry their own alpha; the diffuse map's cut-out is the one that counts
        normal.putalpha(255)

        d = os.path.join(out_dir, name)
        os.makedirs(d, exist_ok=True)
        diffuse.save(os.path.join(d, name + '.png'), optimize=True)
        normal.save(os.path.join(d, name + '_norm.png'), optimize=True)
        write_obj(os.path.join(d, name + '.obj'), name, canvas, placed)
        with open(os.path.join(d, name + '.mat'), 'w') as fp:
            fp.write('{\n\tdiffusemap mapobjects/trees/%s/%s\n\troughness 0\n\thardness 0\n'
                     '\tspecularity 0.163265\n\tsurface "alpha_test"\n\talpha_test 0.5\n}\n' % (name, name))
        print('%-8s %-14s col %d  %dx%d  tree %dx%d' % (name, sheet, col, canvas[0], canvas[1],
                                                         placed[2], placed[3]))


if __name__ == '__main__':
    main()
