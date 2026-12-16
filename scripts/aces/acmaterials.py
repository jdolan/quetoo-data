#!/usr/bin/env python3
"""The materials post-pass for one aces aircraft directory: texture sizes, normal maps, .mat values.

Run it on an aircraft's directory after its conversion script (xp2obj.py, ac2obj.py, ...), with
Q the quetoo-data checkout:

    python3 $Q/scripts/aces/acmaterials.py $Q/target/aces/models/aircraft/sopwith-camel

It does four things, and running it again changes nothing more:

1. Sizes. Every texture's longest side is capped at 2048 by Lanczos, never upscaled. A normal map is
   resampled in float and renormalized; a texture with alpha is resampled premultiplied, so that
   the colour of an alpha-tested edge does not bleed.
2. Normal maps. An authored map (the Fokker D.VII's, or any aircraft named with --authored) is kept
   as it is, apart from its size. Every other `_norm` map is remade from its diffuse map and the
   model's geometry, with normalgen.py's method, --strength times stronger than the first generation
   (default 6, the middle of the 4 to 10 that suit the renderer's r_roughness). A `_norm` map whose
   diffuse map is missing is amplified in float instead. A texture with no `_norm` map is given one
   only where RECIPES names it, since the script cannot tell which textures want relief. A map is
   made from the lossless diffuse map: once the diffuse is a JPEG (a rerun), its map is kept, since
   the JPEG's blocking would be noise to the detail pass (--regenerate remakes it anyway).
3. Formats. A texture that needs no alpha channel is stored as a JPEG, as Quetoo's own models mostly
   are, and its PNG is removed: diffuse and specular maps at quality 90, normal maps at 98 with no
   chroma subsampling, since their colour channels carry the normal. A PNG stays where its alpha is
   used, or where a material using it is alpha tested or blended (surface "alpha_test", "blend_*").
   The engine finds a texture with or without its extension (Material_Resolve probes png, jpg, tga).
4. Materials. Every material with a normal map (named by its `normalmap` key, or found by the
   `_norm` suffix) is rough, roughness 1, so that it applies. Hardness is multiplied by 3 where it
   is not 0; where it is 0 the material gets hardness 1.5 and specularity 1. Glass (surface
   "blend_100") and every other key are left alone.

What it did is recorded in acmaterials.json beside the .mat files: the values it wrote, so that a
second run does not multiply hardness again (a conversion script rewrites the .mat files, and then
the record no longer matches and the rule applies afresh), and the method of each normal map.

The relief of a generated map is of two kinds, each confined (for a livery) to the texels that some
face uses:
- detail: the diffuse's luminance less an edge-preserving (guided) blur of itself, so that weave,
  grain and scratches stand up while the flat steps of painted markings stay out; what step remains
  at a strong colour edge is faded out.
- ribs: rib tapes, their stitching and the fabric's sag between them, or smooth ridges where the
  fabric is rounded over each rib, drawn in metres from each texel's place on the model, so they
  cross every UV seam straight. Rib sets are known for the
  aircraft in RECIPES; for any other the livery gets its detail only.

Convention: tangent space, red along +u, green down the image (Quetoo's OBJ loader negates v), no
heightmap in alpha.
"""
import argparse, glob, json, os, re, sys
import numpy as np
from PIL import Image, ImageFile
from scipy import ndimage

# optimize=True needs an encoder buffer as big as the JPEG, or it fails with 'broken data stream'.
ImageFile.MAXBLOCK = 2 ** 27
MAX_SIZE = 2048
STRENGTH = 6.0
AUTHORED = {'fokker-d7'}
SIDECAR = 'acmaterials.json'

# One unit of detail strength gives a slope of this per unit of luminance per texel; the first
# generation's strengths, in the tables below, are multiplied by it and by --strength.
DETAIL_UNIT = 1.0
# Per-aircraft strength, a factor on --strength, for an aircraft whose maps want more (or less) than
# the rest; a recipe's own `factor` does the same for one texture. Tuned by eye in the engine, where
# r_roughness scales a map: the SPAD XIII's painted wings wanted r_roughness 4 on the first maps.
FACTORS = {}

# ---------------------------------------------------------------------------------------------
# Normal map recipes: the first generation's, by aircraft and texture.

FABRIC = [(2, 0.0004, 1.0), (8, 0.0009, 0.5)]
WOOD = [(2, 0.0006, 1.0), (6, 0.0012, 0.6)]
WOOD_B = [(3, 0.0006, 0.4), (8, 0.0012, 1.0)]


def atlas(ribs=(), strength=10.0, bands=FABRIC, factor=1.0, relative=0.0):
    """A livery, whose faces use only part of it: relief kept to the texels they use."""
    return dict(mask=True, bands=bands, strength=strength, ribs=list(ribs), factor=factor,
                relative=relative)


def tiling(strength=8.0, bands=WOOD, flat=(), factor=1.0):
    """A material texture the whole of which is the surface."""
    return dict(mask=False, bands=bands, strength=strength, ribs=[], flat=list(flat), factor=factor)


def mapped(strength, bands, flat=(), factor=1.0, relative=0.0):
    """A texture whose faces use only part of it, with no ribs."""
    return dict(mask=True, bands=bands, strength=strength, ribs=[], flat=list(flat), factor=factor,
                relative=relative)


def wing(name, y, spacing, offset=0.0, x=(-9, 9), normal=0.7, **kw):
    rs = dict(name=name, range={'y': y, 'x': x}, normal={'y': normal}, span='z', mirror=True,
              spacing=spacing, offset=offset, chord='x', stitch=0.065)
    rs.update(kw)
    return rs


def wing_xy(name, x, y, spacing, offset, normal=0.6):
    return wing(name, y, spacing, offset, x, normal)


def rudder(name, rng, spacing, offset=0.0, **kw):
    rs = dict(name=name, range=rng, normal={'z': 0.7}, span='y', spacing=spacing, offset=offset,
              chord='x', stitch=0.065)
    rs.update(kw)
    return rs


def _beside_fuselage(P, N):
    """Off the plywood fuselage, whose half-width runs from 0.48 m at x -0.35 to nothing at the tail."""
    return abs(P['z']) > 0.48 * (P['x'] + 3.8) / 3.45 + 0.02


def _off_booms(P, N):
    return ~((np.abs(P['z']) > 1.9) & (np.abs(P['z']) < 2.55) & (P['x'] > -4.4))


def _ca3_rudders(P, N):
    z = np.abs(P['z'])
    return (z < 0.08) | ((z > 2.0) & (z < 2.6))


def _g4_rudders(P, N):
    z = abs(P['z'])
    return (abs(z - 0.528) < 0.03) | (abs(z - 1.578) < 0.03)


G4_UPPER = [0.02, 0.398, 0.827, 1.165, 1.503, 1.841, 2.231, 2.647, 3.063, 3.531, 3.999, 4.454,
            4.948, 5.416, 5.845, 6.300, 6.729, 7.171, 7.600, 7.990, 8.407]
G4_LOWER = [0.157, 0.398, 0.657, 0.988, 1.411, 1.831, 2.317, 2.800, 3.273, 3.754, 4.200, 4.739,
            5.260, 5.740]

# Positions are in each OBJ's own axes: x toward the nose, y up, z toward the left wing.
RECIPES = {
    'albatros-b2': {
        'texture': atlas([
            wing('upper wing', (1.30, 1.60), 0.30, 0.0, x=(0.75, 2.65)),
            wing('lower wing', (-0.52, -0.22), 0.30, 0.48, x=(0.75, 2.65)),
            wing('tailplane', (0.15, 0.26), 0.25, 0.0, x=(-3.85, -0.3), where=_beside_fuselage),
            rudder('rudder', {'x': (-3.9, -3.27), 'y': (-0.05, 1.3), 'z': (-0.2, 0.2)}, 0.22)]),
        'interior': tiling(10.0, WOOD_B), 'panel': tiling(8.0, WOOD_B), 'seat': tiling(8.0, WOOD_B),
    },
    # The D.Va's authored maps, X-Plane's, are weak (fuselage 1.4 degrees mean tilt), a fine weave
    # that aliases, and on both wings OpenGL's green (inverted against Quetoo's, so they are replaced).
    # Its liveries paint the rib tapes: their spacing (0.34 m) and offsets (0.035 m upper, 0.277 m
    # lower, from the centre line) were fitted to the painted tapes' positions on the model, so the
    # geometric ribs sit in them. The fuselage is dark paint with nothing but mottle and markings.
    'albatros-d5': {
        'wings_left': atlas([
            wing('upper wing', (0.9, 1.3), 0.34, 0.035, x=(0.7, 2.5)),
            wing('lower wing', (-0.5, -0.05), 0.34, 0.277, x=(1.2, 2.3))], strength=6.0),
        'wings_right': atlas([
            wing('upper wing', (0.9, 1.3), 0.34, 0.035, x=(0.7, 2.5)),
            wing('lower wing', (-0.5, -0.05), 0.34, 0.277, x=(1.2, 2.3))], strength=6.0),
        'fuselage': atlas(strength=24.0, relative=0.05),
        'parts': mapped(20.0, WOOD_B, relative=0.05),
    },
    # The Sopwith Triplane's SketchUp UVs are a palette: 80 to 100 per cent of the texels that its
    # textures use are shared by two or more faces from different places on the model (a mapped
    # aircraft such as the SPAD VII has 0 to 20), so a rib drawn in metres from a texel's place on
    # the model is wrong for all but one of its faces. It has no ribs, and its wings (flat paint)
    # and the rudder's fabric have no map. What the diffuse itself shows (wood, weave, metal) is the
    # same wherever it is sampled, so that is the relief.
    'sopwith-triplane': {
        'fuselage': mapped(8.0, WOOD), 'cockpit': mapped(4.0, WOOD), 'gear': mapped(8.0, WOOD),
        'tank': mapped(6.0, WOOD), 'gun': mapped(6.0, WOOD), 'propeller': mapped(8.0, WOOD),
    },
    # The Siemens-Schuckert D.IV's UVs are a palette too: every texel its textures use is shared by
    # two or more faces from different places on the model, so no rib can be drawn. What the diffuse
    # shows is relief wherever it is sampled: the engine's cooling fins and the wood. The wings'
    # hexagon fabric is flat colour (tried: 0.5 degrees), and the spandau flat black and white, so
    # neither has a map.
    'siemens-schuckert-d4': {
        'engine': mapped(8.0, WOOD), 'fuselage': mapped(6.0, WOOD, relative=0.3),
    },
    'breguet-14': {
        'texture': atlas([
            wing_xy('upper wing', (0.45, 2.8), (1.0, 1.75), 0.30, 0.0),
            wing_xy('lower wing', (0.7, 3.05), (-0.6, -0.1), 0.30, 0.45),
            wing_xy('tailplane and elevator', (-4.05, -2.25), (0.45, 0.8), 0.25, 0.0),
            rudder('fin and rudder', {'x': (-4.45, -2.0), 'z': (-0.12, 0.12)}, 0.25,
                   normal={'z': 0.6}, where=lambda P, N: (P['x'] < -3.45) | (P['y'] > 0.62))]),
        'interior': tiling(10.0, WOOD_B, flat=[(0.0, 0.48, 0.5, 1.0)]),
        'panel': tiling(8.0, WOOD_B), 'seat': tiling(8.0, WOOD_B),
        'pedals-yoke': mapped(8.0, WOOD_B),
    },
    'caproni-ca3': {
        'texture': atlas([
            wing('upper wing', (1.2, 1.8), 0.38, x=(0.2, 2.7)),
            wing('lower wing', (-1.1, -0.45), 0.38, x=(0.2, 2.7)),
            wing('tailplane and elevator', (0.065, 0.3), 0.3, x=(-5.3, -3.5), where=_off_booms),
            rudder('rudders', {'x': (-6.0, -3.6), 'y': (0.14, 1.45)}, 0.25, 0.14,
                   where=_ca3_rudders)]),
        'interior': mapped(8.0, WOOD), 'panel': mapped(8.0, WOOD), 'seat': mapped(8.0, WOOD),
    },
    'sopwith-camel': {
        'camel_plan': atlas(strength=18.0, bands=FABRIC + [(16, 0.0015, 0.5)]),
        'camel_side': atlas(strength=14.0, bands=FABRIC + [(16, 0.0015, 0.5)]),
        'camel_side_brown': atlas(strength=14.0, bands=FABRIC + [(16, 0.0015, 0.5)]),
        'leather': tiling(8.0), 'wicker-small_a97617': tiling(8.0), 'woundstring': tiling(8.0),
        'wood1': tiling(8.0), 'bolt-m8': tiling(6.0), 'cast': tiling(6.0),
        'brushed_alloy': tiling(3.0), 'brushed_brass2': tiling(3.0),
    },
    'caudron-g3': {
        'texture': atlas([
            wing('upper wing and ailerons', (0.70, 1.25), 0.3, x=(0.95, 2.56),
                 where=lambda P, N: (np.abs(P['z']) > 0.5) | (P['y'] > 0.86)),
            wing('lower wing', (-0.70, -0.27), 0.3, x=(1.33, 2.56),
                 where=lambda P, N: np.abs(P['z']) > 0.48),
            wing('tailplane and elevator', (-0.34, -0.08), 0.25, x=(-3.40, -2.18)),
            rudder('fins and rudders', {'x': (-3.30, -2.18), 'y': (-0.25, 1.25)}, 0.2,
                   where=lambda P, N: (np.abs(P['z']) > 0.58) & (np.abs(P['z']) < 0.66))]),
        'interior': mapped(8.0, WOOD_B), 'panel': mapped(8.0, WOOD_B), 'seat': mapped(8.0, WOOD_B),
    },
    'caudron-g4': {
        'texture': atlas([
            wing('upper wing', (0.80, 1.32), None, x=(1.19, 2.82), stations=G4_UPPER,
                 uv=[(0.025, 0.010, 0.975, 0.215)], mpp=(0.006, 0.012)),
            wing('lower wing', (-0.66, -0.29), None, x=(1.40, 2.87), stations=G4_LOWER,
                 uv=[(0.028, 0.257, 0.793, 0.472)], mpp=(0.006, 0.012)),
            wing('tailplane and elevator', (-0.26, 0.03), 0.29, 0.268, x=(-3.63, -2.22),
                 uv=[(0.0, 0.506, 0.865, 0.647)], mpp=(0.0035, 0.007)),
            rudder('rudders', {'x': (-3.55, -2.64), 'y': (0.0, 1.37)}, 0.2, where=_g4_rudders,
                   uv=[(0.373, 0.810, 0.483, 0.953), (0.826, 0.235, 0.968, 0.461),
                       (0.431, 0.663, 0.573, 0.770)])]),
        'interior': mapped(8.0, WOOD), 'seat': tiling(8.0),
    },
    'airco-dh2': {
        'texture': atlas([
            wing('upper wing', (0.95, 1.45), 0.2575, 0.155, x=(0.55, 2.05)),
            wing('lower wing', (-0.45, 0.05), 0.2575, 0.155, x=(0.55, 2.05)),
            dict(name='tailplane and elevator', range={'x': (-3.5, -1.95), 'y': (0.45, 1.15)},
                 normal={'y': 0.7}, span='z', mirror=True, spacing=0.22, offset=0.0, chord='x',
                 stitch=0.065),
            rudder('rudder', {'x': (-3.95, -2.85), 'y': (-0.2, 1.25), 'z': (-0.25, 0.25)}, 0.2,
                   -0.15)]),
        'interior': tiling(10.0, WOOD_B), 'panel': tiling(10.0, WOOD_B),
        'seat': tiling(10.0, WOOD_B),
    },
    'fokker-e3': {
        'texture': atlas([
            dict(name='wing', range={'x': (0.85, 2.75), 'y': (0.0, 0.4)}, normal={'y': 0.6},
                 where=lambda P, N: abs(P['z']) > 0.36, span='z', mirror=True, spacing=0.30,
                 offset=0.37, chord='x', stitch=0.065),
            dict(name='elevator', range={'x': (-3.5, -2.6), 'y': (0.08, 0.27)}, normal={'y': 0.7},
                 span='z', mirror=True, spacing=0.22, offset=0.0, chord='x', stitch=0.065),
            rudder('rudder', {'x': (-3.6, -2.7), 'z': (-0.07, 0.07)}, 0.2,
                   where=lambda P, N: (P['x'] < -2.96) | (P['y'] > 0.30))]),
        'interior': mapped(10.0, WOOD_B), 'panel': tiling(6.0, WOOD_B),
    },
    'gotha-g5': {
        'texture': atlas([
            wing('upper wing', (1.6, 2.25), 0.35),
            wing('lower wing', (-0.85, -0.3), 0.35),
            wing('tailplane', (0.2, 0.47), 0.25, x=(-5.7, -3.4)),
            rudder('rudder', {'x': (-6.35, -5.0), 'y': (0.1, 2.25), 'z': (-0.06, 0.06)}, 0.25)]),
        'interior': tiling(), 'panel': tiling(), 'seat': tiling(), 'guns': tiling(8.0, FABRIC),
    },
    'handley-page-o400': {
        'texture': atlas([
            dict(name='upper wing', range={'y': (1.5, 3.0), 'x': (2.2, 5.95)}, normal={'y': 0.6},
                 span='z', mirror=True, spacing=0.33, offset=0.0, chord='x', stitch=0.065),
            dict(name='lower wing', range={'y': (-1.8, -0.8), 'x': (2.75, 5.95)},
                 normal={'y': 0.7}, where=lambda P, N: abs(P['z']) >= 0.72, span='z',
                 mirror=True, spacing=0.33, offset=0.71, chord='x', stitch=0.065),
            dict(name='tailplanes', range={'x': (-8.75, -6.8)}, normal={'y': 0.7},
                 where=lambda P, N: ((P['y'] > -0.55) & (P['y'] < -0.2))
                 | ((P['y'] > 1.5) & (P['y'] < 1.85)),
                 span='z', mirror=True, spacing=0.25, offset=0.0, chord='x', stitch=0.065),
            dict(name='fins and rudders', range={'x': (-9.25, -6.8)}, normal={'z': 0.7},
                 where=lambda P, N: (abs(P['z']) >= 2.0) & (abs(P['z']) <= 2.5),
                 span='y', spacing=0.25, offset=0.0, chord='x', stitch=0.065)], strength=8.0),
        'interior': mapped(10.0, WOOD_B, flat=[(0.0, 0.5, 1.0, 1.0)]),
        'panel': mapped(8.0, WOOD), 'pedals': mapped(6.0, WOOD), 'yoke': mapped(6.0, WOOD),
        'alt': mapped(6.0, WOOD, flat=[(0.0, 0.0, 0.5, 0.5)]),
    },
    'nieuport-11': {
        'texture': atlas([
            wing_xy('upper wing', (0.80, 2.40), (0.80, 1.04), 0.30, 0.0),
            wing_xy('lower wing', (0.85, 1.75), (-0.40, -0.10), 0.30, 0.42),
            wing_xy('tailplane', (-2.65, -1.60), (0.27, 0.56), 0.20, 0.0),
            rudder('rudder', {'x': (-2.95, -2.0), 'y': (0.13, 0.93), 'z': (-0.03, 0.03)}, 0.18,
                   0.3, where=lambda P, N: (P['x'] < -2.2) | (P['y'] > 0.45))]),
        'interior': tiling(8.0), 'panel': tiling(8.0),
    },
    'raf-se5a': {
        'texture': atlas([
            wing('upper wing', (0.90, 1.42), 0.30, 0.0, x=(0.58, 2.15)),
            wing('lower wing', (-0.45, 0.04), 0.30, 0.30, x=(0.13, 1.70)),
            wing('tailplane', (0.02, 0.09), 0.22, 0.0, x=(-3.18, -2.10)),
            rudder('fin and rudder', {'x': (-3.2, -1.62), 'z': (-0.035, 0.035)}, 0.2,
                   where=lambda P, N: (P['y'] > 0.2) | (P['x'] < -2.73))]),
        'interior': tiling(8.0), 'panel': tiling(8.0),
    },
    'spad-s7': {
        'texture': atlas([
            wing('upper wing', (0.75, 1.05), 0.29, 0.0, x=(0.85, 2.3)),
            wing('lower wing', (-0.35, -0.08), 0.29, 0.40, x=(0.85, 2.3)),
            wing('tailplane', (0.44, 0.57), 0.22, 0.0, x=(-2.9, -1.55)),
            rudder('fin and rudder', {'x': (-3.1, -2.15), 'y': (0.42, 1.3), 'z': (-0.07, 0.07)},
                   0.2, 0.5)]),
        'interior': tiling(10.0, WOOD_B, flat=[(0.0, 0.5, 1.0, 1.0)]),
        'panel': tiling(8.0), 'seat': tiling(8.0, WOOD_B),
    },
    # These two had no normal maps: a recipe here makes one for each texture it names. The cockpit's
    # dials and lettering are kept flat. Rib stations are estimated from the meshes' extents.
    # The Nieuport 17's wings are a mapped texture, not a palette: 10 per cent of the cells of ali that
    # faces use are shared by faces more than half a metre apart (the bracing wires, which share a
    # steel texel), so ribs can be drawn in metres. Rib spacing is the SPAD's, estimated.
    'nieuport-17': {
        'fuso': atlas(strength=2.0, factor=5.0),
        'ali': atlas(strength=2.0, factor=2.4, ribs=[
            wing_xy('upper wing', (0.95, 2.55), (0.85, 1.16), 0.30, 0.0),
            wing_xy('lower wing', (0.70, 2.00), (-0.36, -0.05), 0.30, 0.40),
            wing_xy('tailplane', (-2.65, -1.60), (0.10, 0.56), 0.22, 0.0)]),
        'dentro': mapped(6.0, WOOD), 'cockpit': mapped(4.0, WOOD),
        'panel': mapped(8.0, WOOD, flat=[(0.0, 0.55, 0.8, 1.0)]),
        'propeller': mapped(8.0, WOOD),
    },
    'spad-s13': {
        'fuso': atlas(strength=2.0, factor=5.0), 'stab': atlas(strength=2.0, factor=2.4, ribs=[
            wing('tailplane', (0.30, 0.55), 0.22, 0.0, x=(-2.85, -1.6))]),
        'ali': atlas(strength=2.0, factor=2.4, ribs=[
            wing('upper wing', (0.85, 1.1), 0.29, 0.0, x=(0.7, 2.3)),
            wing('lower wing', (-0.35, -0.1), 0.29, 0.40, x=(0.7, 2.3))]),
        'dentro': mapped(6.0, WOOD), 'cockpit': mapped(6.0, WOOD),
        'panel': mapped(8.0, WOOD, flat=[(0.0, 0.0, 1.0, 0.45)]),
        'propeller': mapped(8.0, WOOD),
    },
    'pfalz-d3': {
        'pfalz': atlas(strength=2.0, ribs=[
            wing('upper wing', (0.9, 1.4), 0.30, 0.0, x=(0.8, 2.5)),
            wing('lower wing', (-0.5, -0.15), 0.30, 0.30, x=(0.8, 2.2)),
            wing('tailplane', (0.1, 0.3), 0.22, 0.0, x=(-3.3, -2.0)),
            rudder('fin and rudder', {'x': (-3.55, -2.0), 'y': (-0.25, 1.3), 'z': (-0.17, 0.17)},
                   0.2)]),
        'panel': mapped(8.0, WOOD, flat=[(0.0, 0.0, 1.0, 0.42), (0.0, 0.42, 0.35, 1.0)]),
        'propeller': mapped(8.0, WOOD),
    },
    'ansaldo-sva5': {
        'texture': atlas([
            wing('upper wing', (0.95, 1.25), 0.30, 0.0, x=(0.85, 2.9)),
            wing('lower wing', (-0.6, -0.2), 0.30, 0.414, x=(1.15, 2.9)),
            wing('tailplane', (-0.05, 0.22), 0.22, 0.0, x=(-4.05, -2.7)),
            rudder('fin and rudder', {'x': (-4.05, -2.1), 'y': (-0.25, 1.25), 'z': (-0.17, 0.17)},
                   0.2, 0.1, where=lambda P, N: (P['x'] < -3.37) | (P['y'] > 0.14))]),
        'interior': tiling(8.0), 'panel': tiling(8.0), 'seat': tiling(8.0), 'yoke': tiling(6.0),
    },
}

# A material's own roughness, by aircraft and .mat file name (without the extension), where the map
# it shares is too strong for it. The D.Va's cockpit is a .mat-only alias of `parts`, so it shares
# parts_norm.png and its wood grain, which is seen from inches away: a third of the strength.
ROUGHNESS = {'albatros-d5': {'cockpit': 0.3}, 'siemens-schuckert-d4': {'interior': 0.3}}

# What a texture with no recipe gets: a livery (the texture's faces use under 85% of it) takes
# the fabric's bands and no ribs; anything else is a material's.
DEFAULT_ATLAS = atlas()
DEFAULT_TILING = tiling(6.0)

# ---------------------------------------------------------------------------------------------
# Geometry


class Faces:
    """Triangles as arrays: positions P (n, 3, 3), normals N (n, 3; length is the face's area times
    two), UVs T (n, 3, 2)."""

    def __init__(self, P, N, T):
        self.P, self.N, self.T = P, N, T

    def __len__(self):
        return len(self.P)

    @staticmethod
    def concat(parts):
        if not parts:
            return Faces(np.zeros((0, 3, 3)), np.zeros((0, 3)), np.zeros((0, 3, 2)))
        return Faces(np.concatenate([f.P for f in parts]), np.concatenate([f.N for f in parts]),
                     np.concatenate([f.T for f in parts]))


def load_objs(paths):
    """{material: Faces}: every triangle of every OBJ, by material."""
    parts = {}
    for path in paths:
        v, vt, cur, tris = [], [], None, {}
        with open(path) as f:
            for line in f:
                if line.startswith('v '):
                    v.append(line.split()[1:4])
                elif line.startswith('vt '):
                    vt.append(line.split()[1:3])
                elif line.startswith('usemtl '):
                    cur = line.split()[1].strip()
                elif line.startswith('f '):
                    idx = [tok.split('/')[:2] for tok in line.split()[1:]]
                    out = tris.setdefault(cur, [])
                    for i in range(1, len(idx) - 1):
                        out.append((idx[0][0], idx[i][0], idx[i + 1][0], idx[0][1], idx[i][1], idx[i + 1][1]))
        V = np.array(v, np.float64)
        VT = np.array(vt, np.float64)
        for mat, rows in tris.items():
            r = np.array(rows, np.int64) - 1
            P = V[r[:, :3]]
            T = VT[r[:, 3:]]
            N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            parts.setdefault(mat, []).append(Faces(P, N, T))
    return {m: Faces.concat(fs) for m, fs in parts.items()}


def tangent_frames(P, T, N):
    """Each face's tangent and bitangent as Quetoo builds them (Winding_Tangents, Vec3_Tangents):
    along +s and +t, where t = -v runs down the image, made orthonormal about the face normal.
    Returns (frames (n, 2, 3), valid (n,))."""
    n = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-300)
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    x1, x2 = T[:, 1, 0] - T[:, 0, 0], T[:, 2, 0] - T[:, 0, 0]
    y1, y2 = -(T[:, 1, 1] - T[:, 0, 1]), -(T[:, 2, 1] - T[:, 0, 1])
    det = x1 * y2 - x2 * y1
    ok = np.abs(det) >= 1e-12
    det = np.where(ok, det, 1.0)
    sdir = (e1 * y2[:, None] - e2 * y1[:, None]) / det[:, None]
    tdir = (e2 * x1[:, None] - e1 * x2[:, None]) / det[:, None]
    tan = sdir - n * (sdir * n).sum(1, keepdims=True)
    tl = np.linalg.norm(tan, axis=1)
    ok &= tl >= 1e-12
    tan = tan / np.maximum(tl, 1e-300)[:, None]
    bit = np.cross(n, tan)
    flip = (bit * tdir).sum(1) < 0
    bit[flip] = -bit[flip]
    return np.stack([tan, bit], axis=1).astype(np.float32), ok


def rasterize(faces, w, h):
    """Per texel: the model-space position, face normal, metres per texel, coverage count, and the
    index of its face, with each face's tangent and bitangent. A face of a few texels (a
    SketchUp export's million) takes the texel its centre falls in; a larger one, all that it covers."""
    pos = np.zeros((h, w, 3), np.float32)
    nrm = np.zeros((h, w, 3), np.float32)
    mpp = np.zeros((h, w), np.float32)
    count = np.zeros((h, w), np.uint8)
    index = np.full((h, w), -1, np.int32)
    if not len(faces):
        return pos, nrm, mpp, count, index, np.zeros((0, 2, 3), np.float32)
    # Where faces share texels (a cable mapped across a wing), the largest face keeps them.
    area = np.linalg.norm(faces.N, axis=1)
    order = np.argsort(-area, kind='stable')
    P, N, T, area = faces.P[order], faces.N[order], faces.T[order], area[order]
    frames, ok = tangent_frames(P, T, N)
    ok &= area > 0
    n = N / np.maximum(area, 1e-300)[:, None]
    T = T - np.floor(T.min(axis=1, keepdims=True))
    x = T[..., 0] * w
    y = (1.0 - T[..., 1]) * h
    d = (y[:, 1] - y[:, 2]) * (x[:, 0] - x[:, 2]) + (x[:, 2] - x[:, 1]) * (y[:, 0] - y[:, 2])
    ok &= np.abs(d) >= 1e-9
    span = np.maximum(np.ptp(x, axis=1), np.ptp(y, axis=1))
    small = ok & (span <= 2.0)
    big = np.nonzero(ok & ~small)[0]
    for k in big:
        xk, yk, pk = x[k], y[k], P[k]
        x0, x1 = int(np.floor(xk.min())), int(np.ceil(xk.max()))
        y0, y1 = int(np.floor(yk.min())), int(np.ceil(yk.max()))
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        dk = d[k]
        w0 = ((yk[1] - yk[2]) * (gx - xk[2]) + (xk[2] - xk[1]) * (gy - yk[2])) / dk
        w1 = ((yk[2] - yk[0]) * (gx - xk[2]) + (xk[0] - xk[2]) * (gy - yk[2])) / dk
        w2 = 1 - w0 - w1
        eps = -1.0 / max(1.0, span[k])
        inside = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not inside.any():
            continue
        px = (gx[inside] - 0.5).astype(int) % w
        py = (gy[inside] - 0.5).astype(int) % h
        free = count[py, px] == 0
        wp = w0[inside, None] * pk[0] + w1[inside, None] * pk[1] + w2[inside, None] * pk[2]
        pos[py[free], px[free]] = wp[free]
        nrm[py[free], px[free]] = n[k]
        mpp[py[free], px[free]] = np.sqrt(0.5 * area[k] / (0.5 * abs(dk)))
        index[py[free], px[free]] = k
        count[py, px] = np.minimum(count[py, px].astype(int) + 1, 255)
    sm = np.nonzero(small)[0]
    if len(sm):
        # The centroid's texel; where several fall in one, the largest (first in order) keeps it.
        cx = (x[sm].mean(1)).astype(int) % w
        cy = (y[sm].mean(1)).astype(int) % h
        key = cy * w + cx
        _, first = np.unique(key, return_index=True)
        k = sm[first]
        cy, cx = cy[first], cx[first]
        free = count[cy, cx] == 0
        k, cy, cx = k[free], cy[free], cx[free]
        pos[cy, cx] = P[k].mean(1)
        nrm[cy, cx] = n[k]
        mpp[cy, cx] = np.sqrt(0.5 * area[k] / (0.5 * np.abs(d[k])))
        index[cy, cx] = k
        count[cy, cx] = 1
    return pos, nrm, mpp, count, index, frames


# ---------------------------------------------------------------------------------------------
# Relief


def box(a, r):
    return ndimage.uniform_filter(a, 2 * r + 1, mode='wrap')


def guided(i, r, eps):
    """He et al.'s guided filter, guided by the image itself: smooths below eps, keeps edges."""
    mean = box(i, r)
    var = box(i * i, r) - mean * mean
    a = var / (var + eps)
    b = mean - a * mean
    return box(a, r) * i + box(b, r)


def grad(hgt):
    """Central differences, wrapping: d/dcolumn and d/drow."""
    gx = (np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)) * 0.5
    gy = (np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)) * 0.5
    return gx, gy


def detail(rgb, recipe, strength):
    lum = rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722
    if recipe.get('relative'):
        # Mottle on dark paint is as much relief as on light, but a hundredth of the luminance: take
        # the detail relative to the local brightness, so that white markings do not crinkle.
        lum = lum / (ndimage.gaussian_filter(lum, 8, mode='wrap') + recipe['relative'])
    hgt = np.zeros_like(lum)
    for r, eps, weight in recipe['bands']:
        hgt += weight * (lum - guided(lum, r, eps))
    # A texel of upscaler noise is not relief: soften the height a little before taking slopes.
    gx, gy = grad(hgt)
    # Fade what survives of strong colour steps: the edges of markings, roundels and crosses.
    soft = ndimage.gaussian_filter(rgb, (1.5, 1.5, 0), mode='wrap')
    edge = np.zeros_like(lum)
    for c in range(3):
        ex = ndimage.sobel(soft[..., c], axis=1, mode='wrap')
        ey = ndimage.sobel(soft[..., c], axis=0, mode='wrap')
        edge = np.maximum(edge, np.hypot(ex, ey) / 8.0)
    lo, hi = recipe.get('edge_fade', (0.02, 0.06))
    fade = np.clip((edge - lo) / (hi - lo), 0, 1)
    fade = ndimage.maximum_filter(fade, recipe.get('edge_grow', 7), mode='wrap')
    fade = ndimage.gaussian_filter(fade, 2.0, mode='wrap')
    keep = 1.0 - fade
    s = recipe['strength'] * strength * DETAIL_UNIT
    gx, gy = gx * keep * s, gy * keep * s
    h, w = lum.shape
    for x0, y0, x1, y1 in recipe.get('flat', []):
        gx[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = 0
        gy[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = 0
    return gx, gy


def bump(d, half, soft):
    """A flat-topped bump of half-width `half`, rising smoothly over `soft` (metres)."""
    x = np.clip((half + soft - np.abs(d)) / soft, 0, 1)
    return x * x * (3 - 2 * x)


def profile(P, rs, soft):
    """The height, in metres, of the rib set's surface at positions P (a dict of axis arrays)."""
    s = P[rs['span']]
    if rs.get('mirror'):
        s = np.abs(s)
    if 'stations' in rs:
        # Explicit rib stations, as the model's own ribs stand: each bay sags across its own width.
        st = np.asarray(sorted(rs['stations']), float)
        k = np.clip(np.searchsorted(st, s), 1, len(st) - 1)
        lo, hi = st[k - 1], st[k]
        d = np.where((hi - s) < (s - lo), s - hi, s - lo)
        bay = np.where((s < st[0]) | (s > st[-1]), np.maximum(hi - lo, 2 * np.abs(d) + 1e-3), hi - lo)
    else:
        u = (s - rs.get('offset', 0.0)) / rs['spacing']
        d = (u - np.round(u)) * rs['spacing']                   # metres to the nearest rib
        bay = rs['spacing']
    hgt = bump(d, rs.get('tape', 0.018), soft) * rs.get('tape_height', 0.0012)
    if rs.get('ridge'):
        # A rib under the fabric, with no tape over it: a smooth ridge, a Gaussian of deviation `ridge`.
        hgt = hgt + np.exp(-0.5 * (d / rs['ridge']) ** 2) * rs.get('ridge_height', 0.003)
    hgt = hgt - (1 - np.cos(2 * np.pi * d / bay)) * 0.5 * rs.get('sag', 0.004)
    if rs.get('stitch'):
        c = P[rs['chord']] / rs['stitch']
        dc = (c - np.round(c)) * rs['stitch']
        hgt = hgt + bump(d, 0.0025, soft) * bump(dc, 0.003, soft) * rs.get('stitch_height', 0.0008)
    return hgt


def ribs(pos, nrm, mpp, count, index, frames, recipe, strength):
    """Slopes along each texel's tangent and bitangent, from the rib sets' height in metres, taken
    in model space by central differences of 0.5 mm and projected on the texel's face's own tangent
    frame, so that it is continuous across faces however the UVs are laid out."""
    h, w = count.shape
    sx = np.zeros((h, w), np.float32)
    sy = np.zeros((h, w), np.float32)
    used = np.zeros((h, w), bool)
    P = {'x': pos[..., 0], 'y': pos[..., 1], 'z': pos[..., 2]}
    N = {'x': nrm[..., 0], 'y': nrm[..., 1], 'z': nrm[..., 2]}
    axes = {'x': 0, 'y': 1, 'z': 2}
    eps = 0.0005
    for rs in recipe['ribs']:
        m = (count > 0) & (index >= 0)
        for axis, (lo, hi) in rs.get('range', {}).items():
            m &= (P[axis] >= lo) & (P[axis] <= hi)
        for axis, lo in rs.get('normal', {}).items():
            m &= np.abs(N[axis]) >= lo
        if 'where' in rs:
            m &= rs['where'](P, N)
        if 'mpp' in rs:
            # Only faces at the fabric's own texel density, not struts mapped into its islands.
            m &= (mpp >= rs['mpp'][0]) & (mpp <= rs['mpp'][1])
        if 'uv' in rs:
            # Only within these rectangles of the image (fractions): the fabric's own islands.
            inside = np.zeros((h, w), bool)
            for x0, y0, x1, y1 in rs['uv']:
                inside[int(y0 * h):int(np.ceil(y1 * h)), int(x0 * w):int(np.ceil(x1 * w))] = True
            m &= inside
        if not m.any():
            sys.exit('acmaterials: rib set "%s" selects no texels' % rs['name'])
        p = {a: P[a][m] for a in axes}
        # Soften edges to at least a texel and a half, so that they do not alias.
        soft = np.maximum(rs.get('tape_soft', 0.003), 1.5 * mpp[m])
        g = np.zeros((m.sum(), 3), np.float32)
        for a, k in axes.items():
            if a not in (rs['span'], rs.get('chord')):
                continue
            hi = dict(p); hi[a] = p[a] + eps
            lo = dict(p); lo[a] = p[a] - eps
            g[:, k] = (profile(hi, rs, soft) - profile(lo, rs, soft)) / (2 * eps)
        f = frames[index[m]]
        sx[m] = (g * f[:, 0]).sum(-1)
        sy[m] = (g * f[:, 1]).sum(-1)
        used |= m
    # Pad into the unused texels around them, from the nearest, as a bake dilates: so that a seam
    # inside an island, or mipmapping at its edge, does not break the ribs off.
    dist, (iy, ix) = ndimage.distance_transform_edt(~used, return_indices=True)
    pad = (count == 0) & (dist <= 8)
    sx[pad] = sx[iy[pad], ix[pad]]
    sy[pad] = sy[iy[pad], ix[pad]]
    return sx * strength, sy * strength


def encode(sx, sy):
    n = np.stack([-sx, -sy, np.ones_like(sx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n


IMAGE_EXTS = ('.png', '.jpg')       # Material_Resolve probes png, jpg and tga, in that order
JPEG_QUALITY = 90                   # diffuse and specular maps
# Normal maps, whose colour channels are the normal: no chroma subsampling. At quality 95 the decoded
# normals of the generated maps are 3 to 4.5 degrees off at the 95th percentile (1.5 to 1.9 at 98,
# 0.5 to 0.9 at 100, where a JPEG is no smaller than the PNG): grain this fine is what a JPEG drops.
JPEG_QUALITY_NORMAL = 98


def find_image(directory, base):
    for ext in IMAGE_EXTS:
        path = os.path.join(directory, base + ext)
        if os.path.exists(path):
            return path
    return None


def list_images(directory):
    return sorted(p for ext in IMAGE_EXTS for p in glob.glob(os.path.join(directory, '*' + ext)))


def stem(path):
    return os.path.splitext(os.path.basename(path))[0]


def list_normal_maps(directory):
    return [p for p in list_images(directory) if stem(p).endswith('_norm')]


def is_opaque(img):
    """No alpha channel, or one that is 255 everywhere."""
    if img.mode in ('RGBA', 'LA', 'PA'):
        return bool((np.asarray(img.getchannel('A')) == 255).all())
    return 'transparency' not in img.info


def save_jpeg(img, path):
    """Opaque texture to a JPEG, at the quality its kind takes; the PNG beside it is removed."""
    normal = stem(path).endswith('_norm')
    img = img.convert('L' if img.mode == 'L' else 'RGB')
    if normal:
        img.save(path, 'JPEG', quality=JPEG_QUALITY_NORMAL, subsampling=0, optimize=True)
    else:
        img.save(path, 'JPEG', quality=JPEG_QUALITY, optimize=True)
    png = os.path.splitext(path)[0] + '.png'
    if os.path.exists(png):
        os.remove(png)


def write_normal(n, path):
    out = np.clip(np.round((n * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)
    save_jpeg(Image.fromarray(out, 'RGB'), os.path.splitext(path)[0] + '.jpg')


def generate(diffuse_path, out_path, recipe, faces, strength, label):
    img = Image.open(diffuse_path)
    img.load()
    rgb = np.asarray(img.convert('RGB')).astype(np.float32) / 255.0
    h, w = rgb.shape[:2]
    if recipe['mask']:
        pos, nrm, mpp, count, index, frames = rasterize(faces, w, h)
        covered = count > 0
        print('  %s: %dx%d, %.1f%% of texels used' % (label, w, h, 100 * covered.mean()))
    else:
        pos = nrm = mpp = index = frames = None
        count = np.ones((h, w), np.uint8)
        covered = count > 0
        print('  %s: %dx%d, tiling' % (label, w, h))
    gx, gy = detail(rgb, recipe, strength)
    rx, ry = (ribs(pos, nrm, mpp, count, index, frames, recipe, strength)
              if recipe['ribs'] else (0.0, 0.0))
    if recipe['mask']:
        # Confine relief to used texels, faded in from their edges so UV seams stay flat.
        mask = ndimage.binary_erosion(covered, iterations=recipe.get('erode', 3))
        mask = ndimage.gaussian_filter(mask.astype(np.float32), 1.5, mode='wrap')
    else:
        mask = 1.0
    sx, sy = gx * mask + rx, gy * mask + ry
    n = encode(sx, sy)
    write_normal(n, out_path)
    return n

# ---------------------------------------------------------------------------------------------
# Images


def decode(path):
    a = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0 * 2 - 1
    return a


def resample_vectors(a, size):
    """Lanczos in float, per channel, then renormalized."""
    ch = [np.asarray(Image.fromarray(np.ascontiguousarray(a[..., c]), 'F').resize(size, Image.LANCZOS))
          for c in range(3)]
    n = np.stack(ch, axis=-1)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def cap_texture(path, limit, is_normal):
    img = Image.open(path)
    img.load()
    w, h = img.size
    if max(w, h) <= limit:
        return None
    scale = limit / max(w, h)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    if is_normal:
        n = resample_vectors(decode(path), size)
        out = Image.fromarray(np.clip(np.round((n * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8), 'RGB')
    else:
        if img.mode == 'P':
            img = img.convert('RGBA' if 'transparency' in img.info else 'RGB')
        # Pillow resamples RGBA and LA premultiplied, so a transparent texel's colour does not bleed.
        out = img.resize(size, Image.LANCZOS)
    if path.endswith('.jpg'):
        save_jpeg(out, path)
    else:
        out.save(path, optimize=True)
    return (w, h), size


def tilt(path, size=512):
    """Degrees from flat of every texel of a normal map, at `size` px."""
    n = resample_vectors(decode(path), (size, size))
    return np.degrees(np.arccos(np.clip(n[..., 2], -1, 1))).ravel()

# ---------------------------------------------------------------------------------------------
# Materials

BLOCK = re.compile(r'\{(.*?)\}', re.S)


def block_values(body):
    return {m.group(1): m.group(2).strip() for m in re.finditer(r'^[ \t]*(\w+)[ \t]+(.*)$', body, re.M)}


def set_key(body, key, value):
    line = re.compile(r'^([ \t]*)%s[ \t]+.*$' % key, re.M)
    if line.search(body):
        return line.sub(lambda m: '%s%s %s' % (m.group(1), key, value), body, count=1)
    return body.rstrip('\n') + '\n\t%s %s\n' % (key, value)


def fmt(x):
    return '%g' % round(x, 6)


def has_normal_map(vals, directory):
    if 'normalmap' in vals:
        return True
    return 'diffusemap' in vals and find_image(
        directory, os.path.basename(vals['diffusemap']) + '_norm') is not None


def normal_map_of(vals, directory):
    """The normal map's name, without its extension, which a block names or the `_norm` suffix
    implies, or None."""
    if 'normalmap' in vals:
        return os.path.basename(vals['normalmap'])
    if 'diffusemap' in vals:
        name = os.path.basename(vals['diffusemap']) + '_norm'
        if find_image(directory, name):
            return name
    return None


def needs_alpha(vals):
    surface = vals.get('surface', '').strip('"')
    return surface.startswith('alpha_test') or surface.startswith('blend')


def is_glass(vals):
    return vals.get('surface', '').strip('"') == 'blend_100'


def update_mats(directory, record, roughness):
    """Apply the roughness and hardness rules to every .mat; returns the number of blocks changed."""
    changed = 0
    for path in sorted(glob.glob(os.path.join(directory, '*.mat'))):
        name = os.path.basename(path)
        text = open(path).read()
        done = record.get('materials', {}).get(name, [])
        out, pos, i = [], 0, 0
        for m in BLOCK.finditer(text):
            body = m.group(1)
            vals = block_values(body)
            new = body
            if not is_glass(vals):
                if has_normal_map(vals, directory):
                    new = set_key(new, 'roughness', fmt(roughness.get(name[:-len('.mat')], 1.0)))
                try:
                    hardness = float(vals.get('hardness', 0))
                    specularity = vals.get('specularity')
                except ValueError:
                    sys.exit('acmaterials: %s: hardness "%s" is not a number' % (name, vals['hardness']))
                current = [fmt(hardness), specularity]
                if i < len(done) and done[i] == current:
                    pass        # a previous run wrote these
                elif hardness == 0:
                    new = set_key(set_key(new, 'hardness', '1.5'), 'specularity', '1')
                else:
                    new = set_key(new, 'hardness', fmt(hardness * 3))
            out.append(text[pos:m.start(1)] + new)
            pos = m.end(1)
            i += 1
        out.append(text[pos:])
        result = ''.join(out)
        if result != text:
            open(path, 'w').write(result)
            changed += 1
        written = []
        for m in BLOCK.finditer(result):
            vals = block_values(m.group(1))
            written.append([fmt(float(vals.get('hardness', 0))), vals.get('specularity')])
        record.setdefault('materials', {})[name] = written
    return changed

# ---------------------------------------------------------------------------------------------


def run(directory, strength, authored, max_size, regenerate=False):
    directory = os.path.abspath(directory)
    aircraft = os.path.basename(directory)
    if not os.path.isdir(directory):
        sys.exit('acmaterials: %s is not a directory' % directory)
    surfaces = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'surfaces', aircraft + '.py')
    if os.path.exists(surfaces):
        # acsurfaces.py makes its maps and .mat values, part by part; this would undo them.
        print('%s: made by acsurfaces.py from surfaces/%s.py; left alone' % (aircraft, aircraft))
        return
    sidecar = os.path.join(directory, SIDECAR)
    record = json.load(open(sidecar)) if os.path.exists(sidecar) else {}
    previous = {stem(k): v for k, v in record.get('normalmaps', {}).items()}
    previous_strengths = {stem(k): v for k, v in record.get('strengths', {}).items()}
    methods, strengths = {}, {}

    # Which textures a material needs the alpha channel of, and which materials each normal map
    # serves (for the texels that faces use).
    alpha, users = set(), {}
    for mat in sorted(glob.glob(os.path.join(directory, '*.mat'))):
        for m in BLOCK.finditer(open(mat).read()):
            vals = block_values(m.group(1))
            if 'diffusemap' in vals and needs_alpha(vals):
                alpha.add(os.path.basename(vals['diffusemap']))
            nm = normal_map_of(vals, directory)
            if nm and 'diffusemap' in vals:
                users.setdefault(nm, set()).add(vals['diffusemap'].strip('"'))

    print('%s: textures' % aircraft)
    for path in list_images(directory):
        r = cap_texture(path, max_size, stem(path).endswith('_norm'))
        if r:
            print('  %s: %dx%d -> %dx%d' % (os.path.basename(path), r[0][0], r[0][1], r[1][0], r[1][1]))

    bases = [stem(p)[:-len('_norm')] for p in list_normal_maps(directory)]
    if not authored:
        for base in sorted(RECIPES.get(aircraft, {})):
            if base not in bases and find_image(directory, base):
                bases.append(base)
    print('%s: normal maps (%s)' % (aircraft, 'authored, kept' if authored else 'strength %g' % strength))
    faces = None
    for base in sorted(set(bases)):
        name = base + '_norm'
        path = find_image(directory, name) or os.path.join(directory, name + '.png')
        if authored:
            methods[name] = 'authored'
            continue
        diffuse = find_image(directory, base)
        if diffuse is None:
            # No diffuse to draw from: strengthen what there is, in float, and say so.
            if previous.get(name) == 'amplified':
                methods[name] = 'amplified'
                print('  %s: amplified already, left' % name)
                continue
            n = decode(path)
            sx, sy = -n[..., 0] / np.maximum(n[..., 2], 1e-3), -n[..., 1] / np.maximum(n[..., 2], 1e-3)
            write_normal(encode(sx * strength, sy * strength), path)
            methods[name] = 'amplified'
            print('  %s: no diffuse map; amplified x%g in float' % (name, strength))
            continue
        if diffuse.endswith('.jpg') and os.path.exists(path) and not regenerate:
            # A JPEG's blocking is noise to the detail pass, six times amplified: a map is made from
            # the lossless diffuse map (the converter's PNG, before this script makes it a JPEG), or
            # on request.
            methods[name] = previous.get(name, 'generated')
            if name in previous_strengths:
                strengths[name] = previous_strengths[name]
            print('  %s: diffuse is a JPEG; map kept (--regenerate remakes it)' % name)
            continue
        recipe = RECIPES.get(aircraft, {}).get(base)
        if faces is None:
            objs = sorted(glob.glob(os.path.join(directory, '*.obj')))
            faces = load_objs([o for o in objs if os.path.basename(o) not in ('pilot.obj', 'crew.obj')])
        mine = Faces.concat([faces[mat] for mat in users.get(name, {'aircraft/%s/%s' % (aircraft, base)})
                             if mat in faces])
        if recipe is None:
            if aircraft in RECIPES:
                print('  %s: no recipe; default' % name)
            w, h = Image.open(diffuse).size
            if len(mine) and aircraft not in RECIPES:
                count = rasterize(mine, w, h)[3]
                recipe = DEFAULT_ATLAS if (count > 0).mean() < 0.85 else DEFAULT_TILING
            else:
                recipe = DEFAULT_TILING
            methods[name] = 'generated, default recipe'
        else:
            methods[name] = 'generated'
        if recipe['mask'] and not len(mine):
            sys.exit('acmaterials: %s: no face uses material(s) %s; add the OBJ or fix the recipe'
                     % (name, sorted(users.get(name, []))))
        factor = FACTORS.get(aircraft, 1.0) * recipe.get('factor', 1.0)
        generate(diffuse, path, recipe, mine, strength * factor, name)
        strengths[name] = strength * factor

    # JPEG for what needs no alpha channel, as Quetoo's own models mostly are.
    converted, kept = 0, []
    for path in list_images(directory):
        if not path.endswith('.png'):
            continue
        base = stem(path)
        img = Image.open(path)
        img.load()
        if not is_opaque(img):
            kept.append((base, 'alpha used'))
        elif base in alpha:
            kept.append((base, 'material is alpha tested or blended'))
        else:
            save_jpeg(img, os.path.splitext(path)[0] + '.jpg')
            converted += 1
    print('  %d texture(s) made JPEG; PNG kept: %s' % (converted, ', '.join(
        '%s (%s)' % k for k in kept) or 'none'))

    record['normalmaps'] = methods
    record['strength'] = strength
    record['strengths'] = strengths
    print('%s: materials' % aircraft)
    print('  %d .mat file(s) changed' % update_mats(directory, record, ROUGHNESS.get(aircraft, {})))
    with open(sidecar, 'w') as f:
        json.dump(record, f, indent=1, sort_keys=True)
        f.write('\n')


def report(directory):
    aircraft = os.path.basename(os.path.abspath(directory))
    maps = list_normal_maps(directory)
    t = [tilt(p) for p in maps]
    if not t:
        print('%-14s no normal maps' % aircraft)
        return
    t = np.concatenate(t)
    print('%-14s mean %5.2f  p95 %5.2f degrees (%d maps' % (aircraft, t.mean(), np.percentile(t, 95),
          len(maps)) + ', 512 px)')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('directory', nargs='+', help="an aircraft's directory")
    ap.add_argument('--strength', type=float, default=STRENGTH,
                    help='generated maps, times the first generation (default %g)' % STRENGTH)
    ap.add_argument('--authored', action='store_true',
                    help='keep its normal maps (always so for %s)' % ', '.join(sorted(AUTHORED)))
    ap.add_argument('--max-size', type=int, default=MAX_SIZE,
                    help="the longest side a texture keeps (default %d)" % MAX_SIZE)
    ap.add_argument('--regenerate', action='store_true',
                    help='remake a normal map even where its diffuse map is a JPEG (default: keep it)')
    ap.add_argument('--tilt', action='store_true',
                    help="only print the mean and 95th percentile tilt of the normal maps at 512 px")
    args = ap.parse_args()
    for d in args.directory:
        if args.tilt:
            report(d)
        else:
            run(d, args.strength, args.authored or os.path.basename(os.path.abspath(d)) in AUTHORED,
                args.max_size, args.regenerate)
