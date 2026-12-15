#!/usr/bin/env python3
"""Paints an aces aircraft's liveries from a recipe, and writes each one's skin file and material.

    aclivery.py LIVERIES [LIVERY ...]

A livery recipe, scripts/aces/liveries/<aircraft>.py, names the surfaces recipe whose skin it repaints
(scripts/aces/surfaces/<aircraft>.py, for its classes and parts) and, per livery, a list of steps. Each
step repaints some of the skin's texels:

- `recolour`: the texels of one paint (`from`, a colour the skin is painted in, matched by hue and
  saturation, light or dark) become another (`to`), keeping their light and dark (the paint's mottle,
  the painted ribs), so that crosses and other markings in other paints are untouched.
- `fill`: the texels become one colour outright, with the same light and dark as their paint had.
- `field`: a square field of a colour behind each dark cross the texels hold, as a cross's white
  field is painted.
- `draw`: a function of each texel's place on the model gives a colour and a coverage, for markings
  that follow the surface (a face on a cowling).

A step's texels are those of its `parts` (a pattern of the AC3D objects, as the surfaces recipe names
them), and of its `where`, a test of each texel's place and facing on the model (the OBJ's axes: x
toward the nose, y up, z toward the left wing). A texel that several faces use takes the largest's
place, as acsurfaces.py takes it.

The shipped diffuse map is repainted for the livery's own (<skin>-<livery>.jpg); the source texture,
resized smoothly to the shipped size, is repainted the same way for its specular map, each class's
base value dimmed by its grime, as acsurfaces.py makes the default's. The normal map is the
default's. Then <skin>-<livery>.mat (the default's, with its own diffuse and specular maps and the
default's normal map) and <livery>.skin, which names it in place of the default's material.
"""
import argparse, os, re, sys
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acmaterials as am
import acsurfaces as S

HERE = os.path.dirname(os.path.abspath(__file__))


def fail(msg):
    sys.exit('aclivery: ' + msg)


def luminance(rgb):
    return rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def hsv(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return hue, (mx - mn) / np.maximum(mx, 1e-6), mx


def paint_of(rgb, colour, tol):
    """The texels painted `colour`, light or dark: within `tol` degrees of its hue, at least two
    fifths of its saturation (so that white and black, a cross's, are not), and within a factor of
    three of its brightness."""
    h0, s0, v0 = hsv(np.array(colour, np.float32)[None] / 255)
    h, s, v = hsv(rgb)
    dh = np.abs((h - h0[0] + 180) % 360 - 180)
    return (dh < tol) & (s > 0.4 * s0[0]) & (v > v0[0] / 3) & (v < v0[0] * 3)


class Painter:
    """One skin's texels, their parts and their places, and the steps that repaint them."""

    def __init__(self, recipe, surfaces, directory, w, h):
        self.recipe, self.w, self.h = recipe, w, h
        faces = S.load_faces(directory)
        spec = surfaces.SKINS[recipe.SKIN]
        self.skin = S.Skin(surfaces, recipe.SKIN, w, h, faces)
        pos, nrm, mpp, count, index, _ = am.rasterize(S.skin_faces(faces, spec), w, h)
        self.P = {'x': pos[..., 0], 'y': pos[..., 1], 'z': pos[..., 2]}
        self.N = {'x': nrm[..., 0], 'y': nrm[..., 1], 'z': nrm[..., 2]}
        self.used = count > 0

    def texels(self, step):
        m = np.ones((self.h, self.w), bool)
        if step.get('parts'):
            m &= self.skin.objects(step['parts'])
        if step.get('where'):
            m &= self.used & np.asarray(step['where'](self.P, self.N), bool)
        return m

    def apply(self, rgb, steps):
        out = rgb.copy()
        for step in steps:
            m = self.texels(step)
            kind = step['op']
            if kind in ('recolour', 'fill'):
                if kind == 'recolour':
                    m &= paint_of(rgb, step['from'], step.get('tol', 25))
                ref = luminance(np.array(step.get('from', step['to']), np.float32) / 255)
                if kind == 'fill' and 'from' not in step:
                    ref = max(float(np.median(luminance(rgb)[m])), 1e-3) if m.any() else 1.0
                shade = np.clip(luminance(rgb)[m] / max(ref, 1e-3), 0.6, 1.4) ** step.get('contrast', 1.0)
                to = np.array(step['to'], np.float32) / 255
                out[m] = np.clip(to[None] * shade[:, None], 0, 1)
            elif kind == 'field':
                dark = m & (luminance(rgb) < step.get('dark', 0.18))
                lab, n = ndimage.label(ndimage.binary_closing(dark, iterations=3))
                to = np.array(step['to'], np.float32) / 255
                for sl in ndimage.find_objects(lab):
                    y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
                    if (y1 - y0) * (x1 - x0) < step.get('min_texels', 400):
                        continue
                    grow = int(max(y1 - y0, x1 - x0) * step.get('margin', 0.18))
                    cy, cx, half = (y0 + y1) // 2, (x0 + x1) // 2, max(y1 - y0, x1 - x0) // 2 + grow
                    box = np.zeros_like(m)
                    box[max(cy - half, 0):cy + half, max(cx - half, 0):cx + half] = True
                    # the cross itself and its own white border stay: only the paint about them changes
                    f = box & m & ~dark & (luminance(rgb) < step.get('light', 0.75))
                    out[f] = to
            elif kind == 'draw':
                colour, cover = step['draw'](self.P, self.N)
                k = m & self.used & (cover > 0)
                c = np.clip(np.asarray(cover, np.float32)[k], 0, 1)[:, None]
                out[k] = out[k] * (1 - c) + np.asarray(colour, np.float32)[k] * c
            else:
                fail('no step %s' % kind)
        return out


def write_mat(directory, skin, livery, aircraft):
    """The default's material, with the livery's diffuse and specular maps and the default's normal map."""
    text = open(os.path.join(directory, skin + '.mat')).read()
    body = am.BLOCK.search(text).group(1)
    name = '%s-%s' % (skin, livery)
    body = am.set_key(body, 'diffusemap', 'aircraft/%s/%s' % (aircraft, name))
    body = am.set_key(body, 'normalmap', 'aircraft/%s/%s_norm' % (aircraft, skin))
    body = am.set_key(body, 'specularmap', 'aircraft/%s/%s_spec' % (aircraft, name))
    with open(os.path.join(directory, name + '.mat'), 'w') as f:
        f.write('{' + body + '}\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('recipe')
    ap.add_argument('liveries', nargs='*')
    args = ap.parse_args()
    recipe = S.load_recipe(args.recipe)
    surfaces = S.load_recipe(os.path.join(HERE, 'surfaces', recipe.AIRCRAFT + '.py'))
    directory = os.path.normpath(S.aircraft_dir(surfaces))
    skin = recipe.SKIN
    path = am.find_image(directory, skin)
    w, h = Image.open(path).size
    shipped = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255
    spec = surfaces.SKINS[skin]
    source = S.resized(S.read_source(os.path.join(os.path.expanduser(surfaces.SOURCE), spec['source'])), (w, h))
    painter = Painter(recipe, surfaces, directory, w, h)
    for livery in args.liveries or list(recipe.LIVERIES):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,31}', livery) or livery == 'default':
            fail('%s is not a livery name' % livery)
        steps = recipe.LIVERIES[livery]
        name = '%s-%s' % (skin, livery)
        rgb = painter.apply(shipped, steps)
        am.save_jpeg(Image.fromarray(np.round(rgb * 255).astype(np.uint8), 'RGB'), os.path.join(directory, name + '.jpg'))
        src = painter.apply(source, steps)
        sp = np.zeros((h, w), np.float32)
        used = painter.skin.label >= 0
        for cls in painter.skin.names:
            m = painter.skin.mask(cls)
            if m.any():
                cs = surfaces.CLASSES[cls]
                sp[m] = (cs['spec'] * S.grime(src, m, cs.get('grime', 0.35)))[m]
        S.write_spec(np.clip(S.pad(sp, used), 0, 1), os.path.join(directory, name + '_spec.jpg'))
        write_mat(directory, skin, livery, recipe.AIRCRAFT)
        with open(os.path.join(directory, livery + '.skin'), 'w') as f:
            f.write('# %s\n%s\n' % (recipe.ABOUT[livery], 'aircraft/%s/%s,aircraft/%s/%s' % (
                recipe.AIRCRAFT, skin, recipe.AIRCRAFT, name)))
        print('%s: %s.jpg, %s_spec.jpg, %s.mat, %s.skin' % (livery, name, name, name, livery))


if __name__ == '__main__':
    main()
