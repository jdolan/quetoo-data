#!/usr/bin/env python3
"""Paint aces' trees and grass in the seasons but summer, beside their summer textures.

The renderer loads a level's textures in its season, which the client game names: a texture <name>
loads as <name>_<season>, and its normal and specular maps as <name>_<season>_norm and
<name>_<season>_spec, where those exist, and as themselves where they do not. Summer's are the
textures themselves. This script writes the other seasons' for the trees fgtrees.py makes and for
the grass, and leaves summer's as they are:

    python3 -I scripts/aces/seasons.py <cache dir> [target/aces]

The cache dir holds FlightGear's tree sheets, as fgtrees.py fetches them, and they are fetched there
when they are not. The target defaults to target/aces beside this script's repository.

Trees, models/mapobjects/trees/<name>/<name>.png, of two kinds:

  broadleaf  oak, elm, beech and poplar
    autumn   The leaves turn: each tree's own mix of ochre, rust, copper and brown, in patches that
             a smooth noise lays over its crown, and a little green left in some. The oaks turn
             russet and brown, the beeches copper, the elms yellow and the poplar gold. The wood is
             as it was.
    winter   Bare: FlightGear's own winter cell of the tree's sheet, the same tree without its
             leaves, cut out and placed as the summer tree is, so that the model's quads fit it, with
             the winter cell of the normal sheet for its normal map, since its cut-out is not
             summer's. Its wood, which FlightGear paints nearly black, is lightened toward bark's
             grey-brown. A bare crown's twigs are thinner than a texel of the mipmaps a distant tree
             is drawn from, and averaged with the gaps between them they would fall under the alpha
             test, and the distant tree would be its trunk alone. So the gaps in the crown take an
             alpha just under the test's: near, they are cut, and the twigs stand bare; far, the
             twigs and the gaps average over it, and the crown stands as the brown-grey haze that a
             wood in winter is from the air.
    spring   The leaves are new: lighter, yellower and fresher, and two trees, an elm and a beech,
             are in blossom, as the orchards and the wild cherry of a Picardy spring would be.

  conifer    pine and fir
    autumn   As in summer.
    winter   Darker, as needles are in the cold, and dusted with snow along the upper edges of
             their boughs, where it settles.
    spring   As in summer.

The broadleaves' normal maps serve autumn's and spring's leaves, whose cut-outs are summer's, and
the conifers' serve winter's: only the bare trees have their own.

Grass, models/mapobjects/grass/<name>/<name>.png, grey tufts that the client game tints with the
ground's colour beneath each clump, and so with the season's ground:

    autumn   The tips of the blades dried to straw, warmer and lighter toward them.
    winter   None: the client game grows no grass under winter's snow.
    spring   Greener, so that the spring ground's yellow-green tints the new blades fresh, not olive.

Each texture is written from the summer one (or, for a bare tree, from FlightGear's sheet), so that
running this again writes the same files. Requires Pillow and numpy.
"""

import os
import sys
import zlib

import numpy as np
from PIL import Image, ImageFilter

# fgtrees.py, beside this script, crops and places FlightGear's tree cells; -I does not put this
# script's directory on the path, so it is put there by name
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fgtrees  # noqa: E402

WINTER_ROW = 1

BROADLEAVES = ('oak1', 'oak2', 'oak3', 'oak4', 'elm1', 'elm2', 'beech1', 'beech2', 'beech3', 'poplar1')
CONIFERS = ('fir1', 'fir2') + tuple('pine%d' % (i + 1) for i in range(8))

# Each broadleaf's autumn palette, a gradient from one end of its crown's patches to the other: the
# colours a smooth noise picks between, linear RGB at the leaves' mean brightness.
OAK_AUTUMN = ((0.40, 0.42, 0.16), (0.62, 0.42, 0.14), (0.58, 0.30, 0.10), (0.42, 0.25, 0.12))
BEECH_AUTUMN = ((0.70, 0.50, 0.14), (0.74, 0.38, 0.10), (0.60, 0.26, 0.08), (0.44, 0.24, 0.10))
ELM_AUTUMN = ((0.52, 0.52, 0.16), (0.80, 0.66, 0.16), (0.84, 0.58, 0.14), (0.62, 0.42, 0.12))
POPLAR_AUTUMN = ((0.70, 0.62, 0.14), (0.88, 0.72, 0.14), (0.86, 0.60, 0.12), (0.70, 0.50, 0.12))

AUTUMN = {
    'oak1': OAK_AUTUMN, 'oak2': OAK_AUTUMN, 'oak3': OAK_AUTUMN, 'oak4': OAK_AUTUMN,
    'elm1': ELM_AUTUMN, 'elm2': ELM_AUTUMN,
    'beech1': BEECH_AUTUMN, 'beech2': BEECH_AUTUMN, 'beech3': BEECH_AUTUMN,
    'poplar1': POPLAR_AUTUMN,
}

# Spring's leaves: the hue they turn to, in degrees, and how much lighter and more saturated.
SPRING_HUE = 88.0
SPRING_LIGHT = 1.22
SPRING_SATURATION = 1.08

BLOSSOM = ('elm2', 'beech3')
BLOSSOM_COLOUR = (0.97, 0.88, 0.91)
BLOSSOM_CHANCE = 0.16

# Winter's conifers: how much darker their needles are, and the colour of the snow on them, and how
# many texels deep it lies along the boughs' upper edges.
CONIFER_WINTER_DARKEN = 0.78
SNOW_COLOUR = (0.86, 0.88, 0.92)
SNOW_DEPTH = 5

# A bare crown's gaps: the alpha they take, under the material's alpha_test of 0.5, so that a mipmap
# that averages them with twigs covering a sixth of it, or more, holds the test; and the density of
# the twigs about them, over a radius of texels, from which they take none of it to all of it.
CROWN_GAP_ALPHA = 0.48
CROWN_RADIUS = 8
CROWN_SPARSE = 0.02
CROWN_DENSE = 0.12

# The bare wood, which FlightGear paints nearly black, lightened toward the grey-brown of bark in
# winter light: scaled, and then mixed this far toward it.
BARK = (0.30, 0.26, 0.23)
BARK_LIGHT = 1.6
BARK_MIX = 0.3

# Autumn grass: the straw the blades' tips dry to, and how much lighter they are.
STRAW = (1.0, 0.86, 0.58)
STRAW_LIGHT = 1.12

# Spring grass: what the grey tufts are multiplied by, which the ground's colour then tints.
SPRING_GRASS = (0.84, 1.04, 0.76)


def seed(name, season):
    return zlib.crc32(('%s_%s' % (name, season)).encode())


def load(path):
    return np.asarray(Image.open(path).convert('RGBA')).astype(np.float32) / 255.0


def save(rgba, path):
    out = np.clip(rgba * 255.0 + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(out).save(path, optimize=True)
    print('  %s' % os.path.relpath(path))


def noise(shape, sigma, rng):
    """Smooth noise from 0 to 1, in patches of about sigma texels."""
    field = Image.fromarray((rng.random(shape) * 255).astype(np.uint8))
    field = np.asarray(field.filter(ImageFilter.GaussianBlur(sigma))).astype(np.float32)
    lo, hi = np.percentile(field, (2, 98))
    return np.clip((field - lo) / max(hi - lo, 1e-6), 0, 1)


def hsv(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60.0
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    return h, s, mx


def rgb_from_hsv(h, s, v):
    h = (h % 360.0) / 60.0
    i = np.floor(h)
    f = h - i
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    i = i.astype(np.int32) % 6
    r = np.choose(i, (v, q, p, p, t, v))
    g = np.choose(i, (t, v, v, q, p, p))
    b = np.choose(i, (p, p, t, v, v, q))
    return np.stack((r, g, b), -1)


def leafiness(rgba):
    """How much each texel is leaf rather than wood, from 0 to 1: leaves are green to yellow-green
    and saturated, and the trunk and branches are dark brown and grey."""
    h, s, v = hsv(rgba[..., :3])
    hue = np.clip(1.0 - np.abs(h - 95.0) / 55.0, 0, 1) ** 0.5
    sat = np.clip((s - 0.18) / 0.2, 0, 1)
    return hue * sat * (rgba[..., 3] > 0)


def palette(colours, t):
    """The colour at t, from 0 to 1, along a gradient of colours."""
    colours = np.asarray(colours, np.float32)
    x = t * (len(colours) - 1)
    i = np.clip(np.floor(x).astype(np.int32), 0, len(colours) - 2)
    f = (x - i)[..., None]
    return colours[i] * (1 - f) + colours[i + 1] * f


def autumn_broadleaf(name, rgba):
    rng = np.random.default_rng(seed(name, 'autumn'))
    leaf = leafiness(rgba)[..., None]
    rgb = rgba[..., :3]

    # the leaves' brightness, against their mean, shades the season's colour as it shaded summer's
    luma = rgb @ np.array((0.299, 0.587, 0.114), np.float32)
    mean = np.sum(luma * leaf[..., 0]) / max(np.sum(leaf), 1.0)
    shade = np.clip(luma / max(mean, 1e-3), 0.25, 1.8)[..., None]

    # patches of the crown, and within them, leaves a little apart
    t = np.clip(0.8 * noise(luma.shape, 18, rng) + 0.2 * noise(luma.shape, 3, rng), 0, 1)
    colour = palette(AUTUMN[name], t) * shade

    out = rgba.copy()
    out[..., :3] = np.clip(rgb * (1 - leaf) + colour * leaf, 0, 1)
    return out


def spring_broadleaf(name, rgba):
    rng = np.random.default_rng(seed(name, 'spring'))
    leaf = leafiness(rgba)
    h, s, v = hsv(rgba[..., :3])

    hue = h + (SPRING_HUE - h) * 0.7
    fresh = rgb_from_hsv(hue, np.clip(s * SPRING_SATURATION, 0, 1), np.clip(v * SPRING_LIGHT, 0, 1))

    out = rgba.copy()
    out[..., :3] = rgba[..., :3] * (1 - leaf[..., None]) + fresh * leaf[..., None]

    if name in BLOSSOM:
        # sprigs of two or three texels, in sprays over the lit side of the leaves, shaded by them
        lit = np.clip(v / max(np.percentile(v[leaf > 0.5], 90), 1e-3), 0, 1.2)
        sprays = np.clip((noise(leaf.shape, 7, rng) - 0.45) / 0.3, 0, 1)
        chance = BLOSSOM_CHANCE * sprays
        seedmap = (rng.random(leaf.shape) < chance * lit) & (leaf > 0.5)
        sprig = np.asarray(Image.fromarray(seedmap.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
        sprig &= (rng.random(leaf.shape) < 0.7) & (leaf > 0.3)
        colour = np.asarray(BLOSSOM_COLOUR, np.float32) * np.clip(0.55 + 0.5 * lit, 0.5, 1.0)[..., None]
        out[..., :3] = np.where(sprig[..., None], colour, out[..., :3])

    return out


def crown_cover(rgba):
    """Fills the gaps between a bare crown's twigs with an alpha just under the alpha test's, so that
    near, where the gaps are drawn as they are, the alpha test cuts them, and the twigs stand bare;
    and far, where the mipmaps average the twigs and the gaps together, the crown holds the alpha
    test, and stands as the haze of twigs a bare tree is from a distance. Without it, the twigs
    average away with the gaps, and the crown is cut, and the distant wood with it. The gaps take the
    colour of the twigs about them, as fgtrees.dilate gives them, and are filled as the twigs about
    them are dense, so that the crown's sparse edge fills less."""
    rgba = rgba.copy()
    twigs = (rgba[..., 3] > 0.5).astype(np.float32)

    img = Image.fromarray((twigs * 255).astype(np.uint8))
    density = np.asarray(img.filter(ImageFilter.BoxBlur(CROWN_RADIUS))).astype(np.float32) / 255

    fill = np.clip((density - CROWN_SPARSE) / (CROWN_DENSE - CROWN_SPARSE), 0, 1)
    fill = fill * fill * (3 - 2 * fill)

    rgba[..., 3] = np.maximum(rgba[..., 3], CROWN_GAP_ALPHA * fill * (1 - twigs))
    return rgba


def winter_broadleaf(name, sheets, summer_path):
    """The tree's winter cell, bare, placed where the summer cell's tree is in its canvas."""
    sheet, col, cols = fgtrees.VARIANTS[name]
    summer_cell = fgtrees.crop_cell(sheets[sheet], col, cols, fgtrees.SUMMER_ROW)
    box = fgtrees.trim_box(summer_cell)
    canvas = (fgtrees.pow2(box[2] - box[0]), fgtrees.pow2(box[3] - box[1]))

    # the summer tree this script was given must be the one fgtrees.py made from this sheet, or the
    # bare one would not fit its model's quads
    shipped = np.asarray(Image.open(summer_path).convert('RGBA'))
    made, _ = fgtrees.place(summer_cell, box, canvas, (0, 0, 0, 0))
    if shipped.shape[:2] != (canvas[1], canvas[0]) or \
            np.mean((np.asarray(made)[..., 3] > fgtrees.ALPHA_EDGE) != (shipped[..., 3] > fgtrees.ALPHA_EDGE)) > 0.001:
        sys.exit('seasons: %s is not the tree fgtrees.py makes from %s; run fgtrees.py first' % (summer_path, sheet))

    cell = fgtrees.crop_cell(sheets[sheet], col, cols, WINTER_ROW)

    diffuse, _ = fgtrees.place(cell, box, canvas, (0, 0, 0, 0))
    diffuse = crown_cover(fgtrees.dilate(np.asarray(diffuse)).astype(np.float32) / 255)

    bark = np.asarray(BARK, np.float32)
    diffuse[..., :3] = np.clip(diffuse[..., :3] * BARK_LIGHT * (1 - BARK_MIX) + bark * BARK_MIX, 0, 1)

    normal_cell = fgtrees.crop_cell(sheets[sheet + '-normal'], col, cols, WINTER_ROW)
    normal, _ = fgtrees.place(normal_cell, box, canvas, fgtrees.NORMAL_FLAT)
    normal.putalpha(255)

    return diffuse, np.asarray(normal).astype(np.float32) / 255


def winter_conifer(name, rgba):
    rng = np.random.default_rng(seed(name, 'winter'))
    out = rgba.copy()
    leaf = leafiness(rgba)
    opaque = rgba[..., 3] > 0.5

    out[..., :3] = rgba[..., :3] * (1 - leaf[..., None] * (1 - CONIFER_WINTER_DARKEN))

    # snow lies along a bough's upper edge: the needles with the air a texel or a few above them,
    # deepest at the edge
    exposed = np.zeros(opaque.shape, np.float32)
    for k in range(1, SNOW_DEPTH + 1):
        air = np.ones_like(opaque)
        air[k:] = ~opaque[:-k]
        exposed = np.maximum(exposed, air * (1.0 - (k - 1) / SNOW_DEPTH))

    patchy = 0.5 + 0.5 * noise(opaque.shape, 2, rng)
    snow = np.clip(exposed * 1.3 - 0.2, 0, 1) * patchy * leaf * opaque

    # less of it toward the foot of the tree, sheltered by the boughs above
    rows = np.linspace(0, 1, opaque.shape[0], dtype=np.float32)[:, None]
    ys = np.nonzero(opaque.any(1))[0]
    top, foot = (ys.min(), ys.max()) if len(ys) else (0, opaque.shape[0] - 1)
    height = np.clip((rows * (opaque.shape[0] - 1) - top) / max(foot - top, 1), 0, 1)
    snow *= (1.0 - 0.6 * height)

    luma = rgba[..., :3] @ np.array((0.299, 0.587, 0.114), np.float32)
    lit = np.clip(0.75 + luma[..., None] * 1.2, 0.75, 1.0)
    colour = np.asarray(SNOW_COLOUR, np.float32) * lit
    out[..., :3] = out[..., :3] * (1 - snow[..., None]) + colour * snow[..., None]
    return out


def autumn_grass(rgba):
    """The blades' tips dried to straw: warmer and lighter toward the top of the tuft."""
    opaque = rgba[..., 3] > 0.05
    ys = np.nonzero(opaque.any(1))[0]
    top, foot = (ys.min(), ys.max()) if len(ys) else (0, rgba.shape[0] - 1)
    rows = np.arange(rgba.shape[0], dtype=np.float32)[:, None]
    up = np.clip((foot - rows) / max(foot - top, 1), 0, 1)
    dry = np.clip((up - 0.25) / 0.6, 0, 1)[..., None]

    straw = np.asarray(STRAW, np.float32) * STRAW_LIGHT
    out = rgba.copy()
    out[..., :3] = np.clip(rgba[..., :3] * (1 - dry + dry * straw), 0, 1)
    return out


def spring_grass(rgba):
    """New blades: greener, so that the spring ground's yellow-green tints them fresh, and not olive."""
    out = rgba.copy()
    out[..., :3] = np.clip(rgba[..., :3] * np.asarray(SPRING_GRASS, np.float32), 0, 1)
    return out


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)

    cache = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) == 3 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', '..', 'target', 'aces')

    trees = os.path.join(target, 'models', 'mapobjects', 'trees')
    grass = os.path.join(target, 'models', 'mapobjects', 'grass')

    sheets = {}
    for name in BROADLEAVES:
        sheet = fgtrees.VARIANTS[name][0]
        for kind in ('', '-normal'):
            if sheet + kind not in sheets:
                sheets[sheet + kind] = Image.open(fgtrees.fetch(cache, sheet + kind)).convert('RGBA')

    for name in BROADLEAVES:
        print(name)
        d = os.path.join(trees, name)
        summer = os.path.join(d, name + '.png')
        rgba = load(summer)

        save(autumn_broadleaf(name, rgba), os.path.join(d, name + '_autumn.png'))
        save(spring_broadleaf(name, rgba), os.path.join(d, name + '_spring.png'))

        diffuse, normal = winter_broadleaf(name, sheets, summer)
        save(diffuse, os.path.join(d, name + '_winter.png'))
        save(normal, os.path.join(d, name + '_winter_norm.png'))

    for name in CONIFERS:
        print(name)
        d = os.path.join(trees, name)
        save(winter_conifer(name, load(os.path.join(d, name + '.png'))), os.path.join(d, name + '_winter.png'))

    for name in sorted(os.listdir(grass)):
        path = os.path.join(grass, name, name + '.png')
        if os.path.exists(path):
            print(name)
            save(autumn_grass(load(path)), os.path.join(grass, name, name + '_autumn.png'))
            save(spring_grass(load(path)), os.path.join(grass, name, name + '_spring.png'))


if __name__ == '__main__':
    main()
