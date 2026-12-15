#!/usr/bin/env python3
"""Paints an aces aircraft's liveries from a recipe, and writes each one's skin file and material.

    aclivery.py LIVERIES [LIVERY ...]

A livery recipe, scripts/aces/liveries/<aircraft>.py, gives per livery the skins it repaints (each
a texture of the aircraft, and the material of that name) and, per skin, a list of steps. The
aircraft's surfaces recipe, scripts/aces/surfaces/<aircraft>.py, gives a skin's parts and classes;
where it has none (the D.VII's), steps name places only and the default's specular map is kept.
Each step repaints some of the skin's texels:

- `recolour`: the texels of one paint (`from`, a colour the skin is painted in, matched by hue and
  saturation, light or dark) become another (`to`), keeping their light and dark (the paint's mottle,
  the painted ribs), so that crosses and other markings in other paints are untouched.
- `fill`: the texels become one colour outright, with the same light and dark as their paint had.
- `field`: a square field of a colour behind each dark cross the texels hold, as a cross's white
  field is painted.
- `draw`: a function of each texel's place on the model gives a colour and a coverage, for markings
  that follow the surface (a face on a cowling).
- `text`: a rectangle of the skin painted over and written across, for a name a palette paints in a
  swatch of its own (the Triplane's).
- `roundel`: each black cross the step's texels hold painted out and a disc of `colours` (outer to inner,
  in rings of equal width) painted in its place, as large as the cross (`scale` of its width, 0.6), for a
  nation's marking other than the cross.
- `patch`: the texels painted over with clean paint from `offset` texels away, which keeps the weave and grain.
- `disc`: concentric discs of `colours` about `at` (x, y, radius in texels), crisp, for a wheel cover.
- `inpaint`: the texels filled in from their edges inward with a colour boundary carried through (OpenCV; the tools venv has it), the paint's grain laid back on.
- `erase`: the texels painted out with what lies about them, for a marking the livery does not have, with the paint's grain laid back over it with `grain`.

A white, grey or black `from` is matched by brightness among unsaturated texels. A step's `texels`
is a test of each texel's place in the skin (column, row), for a marking the model's UVs place.

A step's texels are those of its `parts` (a pattern of the AC3D objects, as the surfaces recipe names
them), less those of its `not_parts`, and those of its `where`, a test of each texel's place and facing on
the model (the OBJ's axes: x toward the nose, y up, z toward the left wing). A step with neither `parts`
nor `where` takes the skin's unused texels too, the padding that mipmaps reach. `but_crosses` leaves out
the skin's black crosses: black shapes that lie along two orthogonal arms, upright or turned, with their corners
empty. `but_black` leaves out every large black or grey shape instead, a cross's pieces on other panels too. Both
keep `cross_margin` texels about them (2) so that a white border stays, and `halo` takes only the texels
within that margin that are not black, to paint a border. A texel that several faces use takes the largest's place, as
acsurfaces.py takes it.

The shipped diffuse map is repainted for the livery's own (<skin>-<livery>.jpg); the source texture,
resized smoothly to the shipped size, is repainted the same way for its specular map, each class's
base value dimmed by its grime, as acsurfaces.py makes the default's. The normal map is the
default's. Then <skin>-<livery>.mat (the default's, with its own diffuse and specular maps and the
default's normal map) for each skin, and <livery>.skin, which names them in place of the default's.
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
    if s0[0] < 0.15:
        # White, grey or black has no hue: the texels as unsaturated, and about as bright.
        return (s < 0.2) & (np.abs(v - v0[0]) < 0.25)
    dh = np.abs((h - h0[0] + 180) % 360 - 180)
    return (dh < tol) & (s > 0.4 * s0[0]) & (v > v0[0] / 3) & (v < v0[0] * 3)


def is_cross(ys, xs):
    """Whether a shape's texels are a cross, upright or turned: at some angle, all but a few lie
    within two orthogonal arms through its middle, a fifth of its size wide each side, and none in
    its corners, and it is about as long as it is wide."""
    y, x = ys - ys.mean(), xs - xs.mean()
    for a in np.radians(np.arange(0, 90, 5)):
        u, v = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        lu, lv = np.abs(u).max(), np.abs(v).max()
        if not 0.6 < lu / max(lv, 1e-6) < 1.7:
            continue
        L = max(lu, lv)
        arms = (np.abs(u) < 0.22 * L) | (np.abs(v) < 0.22 * L)
        corners = (np.abs(u) > 0.45 * L) & (np.abs(v) > 0.45 * L)
        if arms.mean() > 0.9 and corners.mean() < 0.03:
            return True
    return False


def crosses(rgb, used, dark=0.25, margin=2):
    """The texels of the black crosses a skin is painted with: black shapes (dark and grey, not a dark
    colour), apart from one another (4-connected), that are crosses (is_cross), as a checker's square,
    a stripe or a panel's outline is not. With a texel about them, so that their edges stay."""
    h_, s_, v_ = hsv(rgb)
    d = used & (luminance(rgb) < dark) & (s_ < 0.35)
    lab, n = ndimage.label(d)
    keep = np.zeros(n + 1, bool)
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = np.nonzero(lab[sl] == k)
        if len(ys) >= 300:
            keep[k] = is_cross(ys.astype(float), xs.astype(float))
    return ndimage.binary_dilation(keep[lab], iterations=margin)


def blacks(rgb, used, dark=0.3, margin=2, size=250):
    """The texels of every large black or grey shape of a skin, whole or in part (a cross cut by a seam into
    pieces on two panels), with `margin` texels about them."""
    h_, s_, v_ = hsv(rgb)
    d = used & (luminance(rgb) < dark) & (s_ < 0.15)
    lab, n = ndimage.label(d)
    keep = np.bincount(lab.ravel(), minlength=n + 1) >= size
    keep[0] = False
    return ndimage.binary_dilation(keep[lab], iterations=margin)


def paint_text(rgb, step):
    """A rectangle of the skin (texels at the shipped size) painted over with its ground (`ground`,
    or the rectangle's own median), and `text` written across it in `font`, no larger than fits (or than `cap` texels a capital): in
    small capitals with `smallcaps`, each word's first letter a full capital and the rest four fifths
    of one, as the Triplane's names are painted."""
    from PIL import ImageDraw, ImageFont
    x0, y0, x1, y1 = step['rect']
    out = rgb.copy()
    ground = np.array(step['ground'], np.float32) / 255 if 'ground' in step else \
        np.median(rgb[y0:y1, x0:x1].reshape(-1, 3), 0)
    out[y0:y1, x0:x1] = ground
    w, h = x1 - x0, y1 - y0
    for size in range(h * 4, 4, -1):
        big = ImageFont.truetype(step['font'], size)
        small = ImageFont.truetype(step['font'], int(size * 0.8)) if step.get('smallcaps') else big
        pieces, x = [], 0
        for i, ch in enumerate(step['text']):
            first = i == 0 or not step['text'][i - 1].isalpha()
            f = big if first or not step.get('smallcaps') else small
            c = ch.upper() if step.get('smallcaps') else ch
            pieces.append((x, c, f))
            x += f.getlength(c)
        top = big.getbbox('B')
        if x <= w * step.get('fill', 0.95) and top[3] - top[1] <= step.get('cap', h * 0.8):
            break
    canvas = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(canvas)
    ox = (w - x) / 2
    base = (h + (top[3] - top[1])) / 2                          # the capitals' baseline, centred
    for px, c, f in pieces:
        d.text((ox + px, base), c, font=f, fill=255, anchor='ls')
    a = np.asarray(canvas, np.float32)[..., None] / 255
    colour = np.array(step.get('colour', (240, 238, 230)), np.float32) / 255
    out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - a) + colour * a
    return out


class Painter:
    """One skin's texels, their parts and their places, and the steps that repaint them. Without a
    surfaces recipe for the skin, its steps name places, not parts."""

    def __init__(self, aircraft, surfaces, skin, directory, w, h):
        self.w, self.h = w, h
        faces = S.load_faces(directory)
        material = 'aircraft/%s/%s' % (aircraft, skin)
        if surfaces and skin in surfaces.SKINS:
            self.skin = S.Skin(surfaces, skin, w, h, faces)
            f = S.skin_faces(faces, surfaces.SKINS[skin])
        else:
            self.skin = None
            f = faces[material]
        pos, nrm, mpp, count, index, _ = am.rasterize(f, w, h)
        self.P = {'x': pos[..., 0], 'y': pos[..., 1], 'z': pos[..., 2]}
        self.N = {'x': nrm[..., 0], 'y': nrm[..., 1], 'z': nrm[..., 2]}
        self.used = count > 0

    def texels(self, step):
        m = np.ones((self.h, self.w), bool)
        if step.get('parts'):
            if self.skin is None:
                fail('a step names parts of a skin that no surfaces recipe has')
            m &= self.skin.objects(step['parts'])
        if step.get('not_parts'):
            if self.skin is None:
                fail('a step names parts of a skin that no surfaces recipe has')
            m &= ~self.skin.objects(step['not_parts'])
        if step.get('where'):
            m &= self.used & np.asarray(step['where'](self.P, self.N), bool)
        if step.get('texels'):
            Y, X = np.mgrid[0:self.h, 0:self.w]
            m &= np.asarray(step['texels'](X, Y), bool)
        return m

    def apply(self, rgb, steps):
        out = rgb.copy()
        for step in steps:
            m = self.texels(step)
            if step.get('but_crosses'):
                m &= ~crosses(rgb, self.used, margin=step.get('cross_margin', 2))
            if step.get('but_black'):
                m &= ~blacks(rgb, self.used, margin=step.get('cross_margin', 2))
            if step.get('halo'):
                # the texels of a black shape's border, within a margin of it
                inner = blacks(rgb, self.used, margin=0)
                m &= blacks(rgb, self.used, margin=step.get('cross_margin', 2)) & ~inner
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
            elif kind == 'roundel':
                found = m & crosses(rgb, self.used)
                _, (iy, ix) = ndimage.distance_transform_edt(found, return_indices=True)
                soft = np.stack([ndimage.uniform_filter(out[iy, ix][..., c], step.get('soften', 9))
                                 for c in range(3)], -1)
                out[found] = soft[found]
                lab, n = ndimage.label(found)
                Y, X = np.mgrid[0:self.h, 0:self.w]
                cols = [np.array(c, np.float32) / 255 for c in step['colours']]
                for sl in ndimage.find_objects(lab):
                    cy, cx = (sl[0].start + sl[0].stop) / 2, (sl[1].start + sl[1].stop) / 2
                    size = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start)
                    r = size * step.get('scale', 0.6)
                    box = (slice(max(int(cy - r) - 2, 0), int(cy + r) + 3), slice(max(int(cx - r) - 2, 0), int(cx + r) + 3))
                    d = np.hypot(Y[box] - cy, X[box] - cx) / r
                    for k in range(len(cols) - 1, -1, -1):
                        # the ring k, from the outside, is where d lies between k/n and 1 (k = 0 is the outermost)
                        inside = d < 1.0 - k / len(cols)
                        out[box][inside] = cols[k]
            elif kind == 'erase':
                # What lies about the texels, carried in from the nearest of them and softened, as a
                # marking painted out with the paint around it.
                _, (iy, ix) = ndimage.distance_transform_edt(m, return_indices=True)
                fill = out[iy, ix]
                soft = np.stack([ndimage.uniform_filter(fill[..., c], step.get('soften', 9)) for c in range(3)], -1)
                out[m] = soft[m]
                if step.get('grain'):
                    # the grain of the paint about it, laid back on what was smoothed
                    ring = ndimage.binary_dilation(m, iterations=24) & ~ndimage.binary_dilation(m, iterations=4)
                    fine = np.stack([out[..., c] - ndimage.uniform_filter(out[..., c], 5) for c in range(3)], -1)
                    sigma = fine[ring].std(0)
                    rng = np.random.default_rng(1)
                    out[m] = np.clip(out[m] + rng.normal(0, 1, (int(m.sum()), 3)) * sigma, 0, 1)
            elif kind == 'disc':
                # Concentric discs of `colours` (outer to inner, in rings of equal width) about `at` (x, y, radius) in texels,
                # drawn crisp, for a disc in a skin's own layout (a wheel cover's).
                cx, cy, r = step['at']
                Y, X = np.mgrid[0:self.h, 0:self.w]
                d = np.hypot(X - cx, Y - cy)
                n = len(step['colours'])
                for k, col in enumerate(step['colours']):
                    rk = r * (1 - k / n)
                    a = np.clip(rk - d + 0.5, 0, 1)[..., None] * m[..., None]
                    out = out * (1 - a) + (np.array(col, np.float32) / 255) * a
            elif kind == 'inpaint':
                # The texels filled in from their edges inward (OpenCV's Navier-Stokes inpainting), which carries a
                # colour boundary through them, as `erase`'s nearest-colour fill cannot; the grain of the paint
                # about them is laid back on it, as `erase` does with `grain`.
                import cv2
                big = ndimage.binary_dilation(m, iterations=step.get('grow', 2))
                img8 = np.round(out * 255).astype(np.uint8)
                filled = cv2.inpaint(img8, big.astype(np.uint8) * 255, step.get('radius', 9), cv2.INPAINT_NS)
                filled = filled.astype(np.float32) / 255
                filled = np.stack([ndimage.gaussian_filter(filled[..., c], step.get('soften', 1.5)) for c in range(3)], -1)
                rng = np.random.default_rng(1)
                ring = ndimage.binary_dilation(big, iterations=24) & ~ndimage.binary_dilation(big, iterations=4)
                fine = np.stack([out[..., c] - ndimage.uniform_filter(out[..., c], 5) for c in range(3)], -1)
                sigma = fine[ring].std(0)
                a = ndimage.gaussian_filter(big.astype(np.float32), 1.5)[..., None]
                new = filled + (rng.normal(0, 1, filled.shape).astype(np.float32) * sigma if step.get('grain', True) else 0)
                out = np.clip(np.where(big[..., None], new, out * (1 - a) + new * a), 0, 1)
            elif kind == 'patch':
                # The texels painted over with clean paint from `offset` (dx, dy) texels away, so that the weave
                # and grain stay; a texel whose source is itself painted out or dark is smoothed from its surroundings.
                dx, dy = step['offset']
                Y, X = np.mgrid[0:self.h, 0:self.w]
                sy, sx = np.clip(Y + dy, 0, self.h - 1), np.clip(X + dx, 0, self.w - 1)
                src = out[sy, sx]
                bad = ndimage.binary_dilation(m | (luminance(out) < step.get('dark', 0.35)), iterations=3)[sy, sx]
                _, (iy, ix) = ndimage.distance_transform_edt(m, return_indices=True)
                soft = np.stack([ndimage.uniform_filter(out[iy, ix][..., c], step.get('soften', 15)) for c in range(3)], -1)
                fill = np.where(bad[..., None], soft, src)
                a = ndimage.gaussian_filter(m.astype(np.float32), step.get('feather', 3))[..., None]
                a = np.where(m[..., None], np.maximum(a, 0.0), a)
                out = np.where(m[..., None], fill, out * (1 - a) + fill * a)
            elif kind == 'text':
                out = paint_text(out, step)
            elif kind == 'draw':
                colour, cover = step['draw'](self.P, self.N)
                k = m & self.used & (cover > 0)
                c = np.clip(np.asarray(cover, np.float32)[k], 0, 1)[:, None]
                out[k] = out[k] * (1 - c) + np.asarray(colour, np.float32)[k] * c
            else:
                fail('no step %s' % kind)
        return out


def write_mat(directory, skin, livery, aircraft, spec_map):
    """The default's material, with the livery's diffuse and specular maps and the default's normal map."""
    text = open(os.path.join(directory, skin + '.mat')).read()
    body = am.BLOCK.search(text).group(1)
    name = '%s-%s' % (skin, livery)
    body = am.set_key(body, 'diffusemap', 'aircraft/%s/%s' % (aircraft, name))
    body = am.set_key(body, 'normalmap', 'aircraft/%s/%s_norm' % (aircraft, skin))
    body = am.set_key(body, 'specularmap', 'aircraft/%s/%s' % (aircraft, spec_map))
    with open(os.path.join(directory, name + '.mat'), 'w') as f:
        f.write('{' + body + '}\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('recipe')
    ap.add_argument('liveries', nargs='*')
    args = ap.parse_args()
    recipe = S.load_recipe(args.recipe)
    path = os.path.join(HERE, 'surfaces', recipe.AIRCRAFT + '.py')
    surfaces = S.load_recipe(path) if os.path.exists(path) else None
    directory = os.path.normpath(os.path.join(HERE, '..', '..', 'target', 'aces', 'models', 'aircraft',
                                              recipe.AIRCRAFT))
    painters, images = {}, {}
    for livery in args.liveries or list(recipe.LIVERIES):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,31}', livery) or livery == 'default':
            fail('%s is not a livery name' % livery)
        lines = []
        for skin, steps in recipe.LIVERIES[livery].items():
            path = am.find_image(directory, skin)
            if skin not in painters:
                w, h = Image.open(path).size
                shipped = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255
                source = None
                if surfaces and skin in surfaces.SKINS:
                    src = os.path.join(os.path.expanduser(surfaces.SOURCE), surfaces.SKINS[skin]['source'])
                    source = S.resized(S.read_source(src), (w, h))
                painters[skin] = Painter(recipe.AIRCRAFT, surfaces, skin, directory, w, h)
                images[skin] = (shipped, source)
            painter, (shipped, source) = painters[skin], images[skin]
            h, w = shipped.shape[:2]
            name = '%s-%s' % (skin, livery)
            rgb = painter.apply(shipped, steps)
            am.save_jpeg(Image.fromarray(np.round(rgb * 255).astype(np.uint8), 'RGB'),
                         os.path.join(directory, name + '.jpg'))
            if source is not None:
                # The surfaces recipe's classes, dimmed by the repainted source's grime.
                src = painter.apply(source, steps)
                sp = np.zeros((h, w), np.float32)
                used = painter.skin.label >= 0
                for cls in painter.skin.names:
                    m = painter.skin.mask(cls)
                    if m.any():
                        cs = surfaces.CLASSES[cls]
                        sp[m] = (cs['spec'] * S.grime(src, m, cs.get('grime', 0.35)))[m]
                S.write_spec(np.clip(S.pad(sp, used), 0, 1), os.path.join(directory, name + '_spec.jpg'))
                spec_map = name + '_spec'
            else:
                spec_map = skin + '_spec'         # no recipe to remake it from: the default's
            write_mat(directory, skin, livery, recipe.AIRCRAFT, spec_map)
            lines.append('aircraft/%s/%s,aircraft/%s/%s' % (recipe.AIRCRAFT, skin, recipe.AIRCRAFT, name))
            print('%s: %s.jpg, %s.mat' % (livery, name, name))
        with open(os.path.join(directory, livery + '.skin'), 'w') as f:
            f.write('# %s\n%s\n' % (recipe.ABOUT[livery], '\n'.join(lines)))


if __name__ == '__main__':
    main()
