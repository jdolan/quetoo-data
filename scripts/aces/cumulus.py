#!/usr/bin/env python3
"""Draws aces' cumulus puff sprite, target/aces/sprites/cumulus.png: a soft heap of billows, its alpha
its vapor's coverage, and its color lit from above, brightest at its top and grayest at its base, as the
sun and the sky light a cloud. The client game draws each puff of a cloud with it, upright, so that its
top is the cloud's top. Its generator is seeded, so that it draws the same sprite again.

    cumulus.py <output.png> [size]
"""
import sys
import numpy as np
from PIL import Image

out = sys.argv[1]
size = int(sys.argv[2]) if len(sys.argv) > 2 else 256
rng = np.random.default_rng(1916)

y, x = np.mgrid[0:size, 0:size].astype(np.float64)
u, v = (x + .5) / size - .5, (y + .5) / size - .5

def noise(octaves, base, persistence=.5):
    """Value noise, by bicubic upsampling of random grids, summed over octaves."""
    total = np.zeros((size, size))
    amplitude, weight = 1., 0.
    for o in range(octaves):
        cells = base * 2 ** o
        grid = rng.random((cells + 1, cells + 1))
        img = Image.fromarray((grid * 255).astype(np.uint8)).resize((size, size), Image.Resampling.BICUBIC)
        total += amplitude * np.asarray(img, dtype=np.float64) / 255.
        weight += amplitude
        amplitude *= persistence
    return total / weight

# billows heaped about the middle, a big one and smaller ones about its upper half
density = np.zeros((size, size))
billows = [(0., .04, .3)]
for _ in range(12):
    a = rng.uniform(-np.pi * 1.1, np.pi * .1)
    d = rng.uniform(.12, .2)
    billows.append((d * np.cos(a), d * np.sin(a) * .9, rng.uniform(.1, .17)))
for cx, cy, r in billows:
    q = np.sqrt((u - cx) ** 2 + (v - cy) ** 2) / r
    density = np.maximum(density, np.clip(1. - q * q, 0., 1.) ** .7)

# the billows' edges softened and broken a little by noise, and the base flattened
detail = noise(4, 5, .5)
density = density * (.8 + .4 * detail) - .1
density *= np.clip((.3 - v) / .12, 0., 1.)
core = np.clip(density / .45, 0., 1.)
edge = np.clip((.5 - np.sqrt(u * u + v * v)) / .05, 0., 1.)
alpha = core * core * (3. - 2. * core) * edge

# lit from above: the top bright, the base gray; and the thin vapor grayer than the body
light = .74 + .26 * np.clip(.5 - v * 1.6, 0., 1.)
shade = light * (.88 + .12 * np.clip(density * 2., 0., 1.)) * (.92 + .08 * noise(4, 10))

rgba = np.zeros((size, size, 4))
rgba[..., 0:3] = shade[..., None]
rgba[..., 3] = alpha
Image.fromarray((np.clip(rgba, 0., 1.) * 255. + .5).astype(np.uint8), 'RGBA').save(out)
print(f'Wrote {out}')
