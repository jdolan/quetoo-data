#!/usr/bin/env python3
"""Paints the crater decals, target/default/decals/crater_<n>.png: what a bomb or a crashed aircraft
leaves in the ground, seen from above.

    craters.py [SIZE]

Each is drawn from nothing but noise, so it carries no one's work. The decal is round, its radius the
image's half-width, and is projected onto the ground at whatever turn the game gives it, under
whatever sun, so the crater is drawn alike all round: no side lit, none in shadow.

From the middle out:
- the pit, dark, scorched earth, darkest at its floor, where it is deepest;
- its wall, rising to the lip, and the lip itself, a ring of lighter, freshly turned earth, ragged as
  the blast threw it;
- the ejecta, clods and spatters of earth thrown out, in streaks along the way they flew, thinning to
  nothing at the decal's edge, where the grass shows through.

The decal shader multiplies this by the decal's colour and lights it, so its colours are the earth's
own, and its alpha is where earth lies. SIZE is the images' width and height (512 by default).
"""
import os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'target', 'default', 'decals'))

# Earth: the pit's scorched floor, the lip's fresh earth, and the thrown clods'.
PIT = np.array([.15, .12, .09])
WALL = np.array([.30, .24, .17])
LIP = np.array([.52, .43, .31])
EJECTA = np.array([.42, .34, .24])
SCORCH = np.array([.05, .045, .04])


def noise(rng, size, cells):
    """Smooth value noise in 0..1: random cells, resized up bicubically."""
    small = rng.random((cells, cells)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), 'L').resize((size, size), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255


def fractal(rng, size, cells, octaves=4):
    out, amp, total = np.zeros((size, size), np.float32), 1., 0.
    for o in range(octaves):
        out += amp * noise(rng, size, cells * 2 ** o)
        total += amp
        amp *= .5
    return out / total


def angular(rng, theta, lobes, octaves=3):
    """Noise around the circle, periodic in theta: a sum of sines of random phase."""
    out = np.zeros_like(theta)
    for o in range(octaves):
        k = lobes * 2 ** o
        for _ in range(3):
            out += rng.uniform(.3, 1.) / 2 ** o * np.sin(k * rng.uniform(.8, 1.2) * theta + rng.uniform(0, 2 * np.pi))
    return out / np.abs(out).max()


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def crater(seed, size):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (x + .5) / size * 2 - 1, (y + .5) / size * 2 - 1
    r, theta = np.hypot(x, y), np.arctan2(y, x)

    mottle = fractal(rng, size, 8)
    grain = noise(rng, size, 96)
    clods = fractal(rng, size, 24, 3)

    # the lip, ragged, and the bowl within it: a small floor, and a wall rising to the lip
    lip = .33 + .03 * angular(rng, theta, 5) + .025 * (mottle - .5)
    floor = lip * .3

    # the bowl darkens toward its floor, where it is deepest, from the lip's fresh earth through the
    # wall's to the floor's, scorched in blotches about the middle
    climb = smooth(floor, lip, r)[..., None]
    bowl = PIT * (1 - smooth(0, .7, climb)) + WALL * smooth(0, .7, climb)
    bowl = bowl * (1 - smooth(.7, 1, climb)) + LIP * smooth(.7, 1, climb)
    scorch = (smooth(.6, .78, fractal(rng, size, 6)) * (1 - smooth(.2, .8, r / lip)))[..., None]
    bowl = bowl * (1 - scorch) + SCORCH * scorch

    # beyond the lip the turned earth falls away, a band of light earth that darkens as it thins
    out = smooth(lip, lip + .12, r)[..., None]
    rim = LIP * (1 - out) + EJECTA * out
    colour = np.where((r < lip)[..., None], bowl, rim)

    # the ejecta: streaks along the ways it flew, reaching out unevenly, and clods beyond them
    streaks = .5 + .5 * angular(rng, theta, 23, 2)
    reach = lip + .2 + .4 * (.5 + .5 * angular(rng, theta, 7))
    falloff = 1 - smooth(lip + .05, np.minimum(reach, .96), r)
    spatter = smooth(.42, .6, .5 * clods + .5 * streaks) * falloff
    thrown = smooth(.72, .8, noise(rng, size, 72)) * (1 - smooth(lip + .1, .97, r)) * (r > lip)
    band = 1 - smooth(lip + .04, lip + .14, r)
    alpha = np.where(r < lip, 1., np.maximum(np.maximum(band, spatter), thrown))
    alpha *= 1 - smooth(.95, 1., r)

    # mottle and grain, so it reads as earth and not paint
    colour *= (.82 + .36 * mottle[..., None]) * (.9 + .2 * grain[..., None])
    colour = np.clip(colour, 0, 1)

    rgba = np.concatenate([colour, alpha[..., None]], -1)
    return Image.fromarray(np.round(rgba * 255).astype(np.uint8), 'RGBA')


def main():
    size = int(sys.argv[1]) if len(sys.argv) > 1 else 512
    for i, seed in enumerate((1917, 1918, 1916)):
        path = os.path.join(OUT, 'crater_%d.png' % i)
        crater(seed, size).save(path, optimize=True)
        print(path)


if __name__ == '__main__':
    main()
