#!/usr/bin/env python3
"""Gives an aces aircraft's wings UVs of their own, where its model lays them over a palette.

    acunwrap.py RECIPE [--dry-run]

Some models' UVs are a palette: a strip of fabric that every wing samples, upper and lower, so a
texel is many places on the model at once and no rib can be drawn in its normal map (acsurfaces.py).
This lays each wing's faces out on a texture of its own, as its planform seen from above, nose up:
columns from the left wingtip to the right, rows from the leading edge aft, at one scale for every
wing, the largest that fits.

- Its top and its underside are each a planform of their own. Where a wing has thickness, its
  faces above and below differ, and one set of texels for both would take whichever was drawn
  last. A skin drawn both ways (its inner side facing into the wing) keeps one set: faces are
  classed by place, nearer the top or the bottom, not by the way they face.
- A face that stands on edge (a leading or trailing edge, a tip) goes with the skin it is nearer,
  unrolled out from the planform by its depth below that skin, so that it keeps an area in the
  texture and a tangent. Its texels take the skin's edge colour: the palette maps it to a sliver,
  whose steps of colour, spread over the unrolled face, would be saw teeth.
- The material's other faces (struts, cables) keep the texels they sample, copied to the foot of
  the texture at `keep` of their old scale, where a recipe's REGIONS can class them.

Every image in the old layout that the recipe names (the package's texture, its upscale, the
shipped diffuse) is baked into the new one, sampling the old at each face's old UVs, and the OBJs
that use the material are rewritten with the new UVs.

The recipe (scripts/aces/surfaces/<aircraft>.py) holds UNWRAP:

    UNWRAP = dict(
        material='aircraft/<aircraft>/wings',
        size=(2048, 1024),                       # the new texture's width and height
        palette=(0.0, 0.0, 1.0, 0.3),            # where the wings' faces sample: fractions of the
                                                 # old texture, x0 y0 x1 y1, y down the image
        planforms=[('upper wing', (0.95, 1.15)), # each wing, by the heights (y, the OBJ's up) that
                   ('lower wing', (-0.4, -0.05))],  # all of a face's corners lie within
        keep=0.5,                                # the other faces' texels' scale (default 1)
        images=[(old, new), ...],                # paths: ~ expanded, else the aircraft's directory
    )

It runs once, on the converter's OBJs and the images that match them: an OBJ it has rewritten says so
in its header, and a second run refuses it. To redo it, convert the model again (copying only its
OBJs), and remake the old diffuse first. Positions are in the OBJ's own axes: x toward the nose, y
up, z toward the left wing.
"""
import argparse, glob, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acmaterials as am
import acsurfaces

MARK = '# UVs of %s unwrapped by scripts/aces/acunwrap.py: each wing\'s top and underside planforms.\n'
MARGIN = 16


def fail(msg):
    sys.exit('acunwrap: ' + msg)


class Obj:
    """An OBJ's lines, and its faces: each one's line, material and corners (v, vt, vn indices)."""

    def __init__(self, path):
        self.path = path
        self.lines = open(path).read().splitlines(True)
        self.v, self.vt, self.vt_lines, self.faces = [], [], [], []
        mat = None
        for i, line in enumerate(self.lines):
            if line.startswith('v '):
                self.v.append([float(x) for x in line.split()[1:4]])
            elif line.startswith('vt '):
                self.vt.append([float(x) for x in line.split()[1:3]])
                self.vt_lines.append(line)
            elif line.startswith('usemtl '):
                mat = line.split(None, 1)[1].strip()
            elif line.startswith('f '):
                corners = []
                for tok in line.split()[1:]:
                    parts = (tok.split('/') + ['', ''])[:3]
                    idx = [int(p) if p else 0 for p in parts]
                    if min(idx) < 0:
                        fail('%s: relative indices are not supported' % path)
                    corners.append(idx)
                self.faces.append((i, mat, corners))
        self.v = np.array(self.v, np.float64)
        self.vt = np.array(self.vt, np.float64)


def newell(P):
    """A polygon's normal, its length twice its area."""
    n = np.zeros(3)
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        n += np.cross(a, b)
    return n


def fan(n):
    return [(0, k, k + 1) for k in range(1, n - 1)]


def sample(img, u, v):
    """Bilinear samples of an image (h, w, c) at UVs (OBJ's: v up), wrapping as the GPU repeats."""
    h, w = img.shape[:2]
    x = (u % 1.0) * w - 0.5
    y = ((1.0 - v) % 1.0) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    x0, y0 = x0 % w, y0 % h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    return ((img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) +
            (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy)


def bake(img, tris_new, tris_old, size):
    """The old image sampled at the old UVs of each texel the new triangles cover (the last triangle
    to cover a texel wins), and the texels covered."""
    W, H = size
    out = np.zeros((H, W, img.shape[2]), np.float32)
    used = np.zeros((H, W), bool)
    for k in range(len(tris_new)):
        xn = tris_new[k, :, 0] * W
        yn = (1.0 - tris_new[k, :, 1]) * H
        d = (yn[1] - yn[2]) * (xn[0] - xn[2]) + (xn[2] - xn[1]) * (yn[0] - yn[2])
        if abs(d) < 1e-12:
            continue
        x0, x1 = max(int(np.floor(xn.min())) - 1, 0), min(int(np.ceil(xn.max())) + 1, W - 1)
        y0, y1 = max(int(np.floor(yn.min())) - 1, 0), min(int(np.ceil(yn.max())) + 1, H - 1)
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        w0 = ((yn[1] - yn[2]) * (gx - xn[2]) + (xn[2] - xn[1]) * (gy - yn[2])) / d
        w1 = ((yn[2] - yn[0]) * (gx - xn[2]) + (xn[0] - xn[2]) * (gy - yn[2])) / d
        w2 = 1 - w0 - w1
        span = max(np.ptp(xn), np.ptp(yn), 1.0)
        eps = -0.75 / span                       # a texel's half-diagonal past the edge: no cracks
        inside = (w0 >= eps) & (w1 >= eps) & (w2 >= eps)
        if not inside.any():
            continue
        b = np.stack([w0[inside], w1[inside], w2[inside]], 1)
        b = np.clip(b, 0, None)
        b /= b.sum(1, keepdims=True)
        uv = b @ tris_old[k]
        px, py = (gx[inside] - 0.5).astype(int), (gy[inside] - 0.5).astype(int)
        out[py, px] = sample(img, uv[:, 0], uv[:, 1])
        used[py, px] = True
    return out, used


def fill(img, used):
    """Every unused texel takes its nearest used one's value, so no filter or mip level reaches black."""
    _, (iy, ix) = ndimage.distance_transform_edt(~used, return_indices=True)
    return img[iy, ix]


def resolve(path, directory):
    """A recipe's path: ~ expanded, else in the aircraft's directory."""
    return os.path.expanduser(path) if path.startswith('~') else os.path.join(directory, path)


def read_image(path):
    """An image as floats, and its mode: RGBA only where it has an alpha that is used."""
    img = Image.open(path).convert('RGBA')
    mode = 'RGBA' if np.asarray(img)[..., 3].min() < 255 else 'RGB'
    return np.asarray(img.convert(mode)).astype(np.float32) / 255, mode


def write_image(arr, mode, path):
    out = Image.fromarray(np.clip(np.round(arr * 255), 0, 255).astype(np.uint8), mode)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path.lower().endswith('.jpg'):
        am.save_jpeg(out.convert('RGB'), path)
    else:
        out.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('recipe')
    ap.add_argument('--dry-run', action='store_true', help='lay out and report, but write nothing')
    args = ap.parse_args()
    recipe = acsurfaces.load_recipe(args.recipe)
    spec = getattr(recipe, 'UNWRAP', None)
    if not spec:
        fail('%s has no UNWRAP' % args.recipe)
    directory = os.path.normpath(acsurfaces.aircraft_dir(recipe))
    material = spec['material']
    W, H = spec['size']
    mark = MARK % material

    # Every face of the material, in every OBJ that uses it, fanned into triangles.
    objs, faces = [], []
    for path in sorted(glob.glob(os.path.join(directory, '*.obj'))):
        o = Obj(path)
        mine = [(k, f) for k, f in enumerate(o.faces) if f[1] == material]
        if not mine:
            continue
        if mark in o.lines:
            fail('%s is unwrapped already; convert it again to redo it' % os.path.basename(path))
        objs.append(o)
        for k, (line, mat, corners) in mine:
            P = o.v[[c[0] - 1 for c in corners]]
            T = o.vt[[c[1] - 1 for c in corners]] if all(c[1] for c in corners) else None
            if T is None:
                fail('%s: a face of %s has no UVs' % (os.path.basename(path), material))
            faces.append(dict(obj=o, index=k, P=P, T=T, n=newell(P)))
    if not faces:
        fail('no OBJ in %s uses %s' % (directory, material))

    # Each wing's faces: every corner within its heights, sampling the palette's strip.
    px0, py0, px1, py1 = spec['palette']
    names = [n + side for n, _ in spec['planforms'] for side in (', top', ', underside')]
    for f in faces:
        c = f['T'].mean(0)
        in_palette = px0 <= c[0] % 1.0 <= px1 and py0 <= 1.0 - (c[1] % 1.0) <= py1
        f['planform'] = None
        for name, (lo, hi) in spec['planforms']:
            if in_palette and lo <= f['P'][:, 1].min() and f['P'][:, 1].max() <= hi:
                f['planform'] = name
                break

    # Its top skin and its underside: where the wing has thickness, by which of its highest and lowest
    # faces there a face is nearer, so that a skin drawn both ways (its inner side facing into the
    # wing) keeps one set of texels; where it is one sheet, by the way the face leans. The heights are
    # taken in cells of 3 cm, at each face's corners, centre and edges' midpoints, and looked up over
    # the cells about a face's centre.
    cell = 0.03
    for name, _ in spec['planforms']:
        mine = [f for f in faces if f['planform'] == name]
        pts = []
        for f in mine:
            P = f['P']
            pts += [P, P.mean(0, keepdims=True), (P + np.roll(P, 1, axis=0)) / 2]
        pts = np.concatenate(pts)
        key = lambda p: (np.floor(p[..., 2] / cell).astype(int), np.floor(p[..., 0] / cell).astype(int))
        kz, kx = key(pts)
        z0, x0 = kz.min() - 1, kx.min() - 1
        top = np.full((kz.max() - z0 + 2, kx.max() - x0 + 2), -np.inf)
        low = np.full_like(top, np.inf)
        np.maximum.at(top, (kz - z0, kx - x0), pts[:, 1])
        np.minimum.at(low, (kz - z0, kx - x0), pts[:, 1])
        top = ndimage.maximum_filter(top, 3, mode='nearest')
        low = ndimage.minimum_filter(low, 3, mode='nearest')
        # Each column of cells' middle of the chord: which way a leading or trailing edge unrolls.
        filled = np.isfinite(top)
        cols = np.arange(top.shape[1])[None, :]
        front = np.where(filled, cols, -1).max(1)
        back = np.where(filled, cols, top.shape[1]).min(1)
        mid = ((front + back) / 2 + x0 + 0.5) * cell
        for f in mine:
            cz, cx = key(f['P'].mean(0))
            hi, lo = top[cz - z0, cx - x0], low[cz - z0, cx - x0]
            y = f['P'][:, 1].mean()
            upper = (y - lo > hi - y) if hi - lo > 0.01 else f['n'][1] >= 0
            f['planform'] = name + (', top' if upper else ', underside')
            # Each corner's depth below its skin: the height a face on edge is unrolled by.
            kz, kx = key(f['P'])
            depth = (top[kz - z0, kx - x0] - f['P'][:, 1]) if upper else (f['P'][:, 1] - low[kz - z0, kx - x0])
            f['depth'] = np.clip(depth, 0, None)
            f['ahead'] = f['P'][:, 0].mean() > mid[cz - z0]

    # The planform's coordinates of each corner: z and x seen from above, or, for a face on edge, its
    # skin unrolled: each corner moved out from the wing by its depth below the skin, forward at a
    # leading edge, aft at a trailing edge, outboard at a tip. By place alone, so that a face drawn
    # both ways takes the same texels both ways.
    for f in faces:
        if f['planform'] is None:
            continue
        P, n = f['P'], f['n'] / max(np.linalg.norm(f['n']), 1e-300)
        z, x = P[:, 2].copy(), P[:, 0].copy()
        if abs(n[1]) < 0.5:
            if abs(n[0]) >= abs(n[2]):
                x += (1.0 if f['ahead'] else -1.0) * f['depth']
            else:
                z += np.sign(P[:, 2].mean()) * f['depth']
        f['zx'] = np.stack([z, x], 1)
        f['up'] = abs(n[1])

    # The other faces' texels, measured in the largest of the old images' texels, in groups.
    ref_w, ref_h = max((Image.open(resolve(src, directory)).size for src, _ in spec['images']),
                       key=lambda s: s[0] * s[1])
    keep = spec.get('keep', 1.0)
    rest = [f for f in faces if f['planform'] is None]
    mask = np.zeros((ref_h, ref_w), bool)
    for f in rest:
        T = f['T']
        cx, cy = (T[:, 0] % 1.0) * ref_w, (1.0 - T[:, 1] % 1.0) * ref_h
        mask[max(int(cy.min()) - 2, 0):min(int(np.ceil(cy.max())) + 2, ref_h),
             max(int(cx.min()) - 2, 0):min(int(np.ceil(cx.max())) + 2, ref_w)] = True
    lab, n = ndimage.label(ndimage.binary_dilation(mask, iterations=4))
    boxes = [(sl[1].start, sl[0].start, sl[1].stop, sl[0].stop) for sl in ndimage.find_objects(lab)]
    shelf_h = max([int(np.ceil((b[3] - b[1]) * keep)) for b in boxes] + [0])

    # The layout: the planforms stacked at one scale, the largest at which the widest fills the width
    # and all of them, and the other faces' texels on a shelf below them, fill the height.
    bounds = {}
    for name in names:
        zx = np.concatenate([f['zx'] for f in faces if f['planform'] == name] or [np.zeros((0, 2))])
        if not len(zx):
            fail('no face of %s lies in %s' % (material, name))
        bounds[name] = (zx[:, 0].min(), zx[:, 0].max(), zx[:, 1].min(), zx[:, 1].max())
    rows_free = H - shelf_h - MARGIN * (len(names) + 2) - len(names)
    scale = min((W - 2 * MARGIN) / max(b[1] - b[0] for b in bounds.values()),
                rows_free / sum(b[3] - b[2] for b in bounds.values()))
    rects, y = {}, MARGIN
    for name in names:
        z0, z1, x0, x1 = bounds[name]
        h = int(np.ceil((x1 - x0) * scale))
        rects[name] = (MARGIN, y, MARGIN + int(np.ceil((z1 - z0) * scale)), y + h)
        y += h + MARGIN
    # The shelf sits at the foot of the texture, so that where the other faces' texels go (a recipe's
    # REGIONS class them) does not move with the planforms' scale.
    shelf = H - MARGIN - shelf_h
    if y > shelf:
        fail('the layout needs %d rows; the texture has %d' % (y + shelf_h + MARGIN, H))
    groups, x = [], MARGIN
    for (gx0, gy0, gx1, gy1) in boxes:
        w, h = int(np.ceil((gx1 - gx0) * keep)), int(np.ceil((gy1 - gy0) * keep))
        if x + w > W - MARGIN:
            fail('the other faces\' texels do not fit beside one another in %d texels' % W)
        groups.append(((gx0, gy0, gx1, gy1), (x, shelf, x + w, shelf + h)))
        x += w + MARGIN

    # The new UVs: each planform's corners by its bounds; each other face by its group's offset.
    for f in faces:
        if f['planform']:
            z0, z1, x0, x1 = bounds[f['planform']]
            rx0, ry0 = rects[f['planform']][:2]
            col = rx0 + (z1 - f['zx'][:, 0]) * scale
            row = ry0 + (x1 - f['zx'][:, 1]) * scale
        else:
            T = f['T']
            cx, cy = (T[:, 0] % 1.0) * ref_w, (1.0 - T[:, 1] % 1.0) * ref_h
            c = np.array([cx.mean(), cy.mean()])
            for (gx0, gy0, gx1, gy1), (nx0, ny0, _, _) in groups:
                if gx0 <= c[0] <= gx1 and gy0 <= c[1] <= gy1:
                    col, row = (cx - gx0) * keep + nx0, (cy - gy0) * keep + ny0
                    break
            else:
                fail('a face of %s falls in no group' % material)
        f['new'] = np.stack([col / W, 1.0 - row / H], 1)

    # Every face keeps an area in the texture, or it would take no tangent.
    def uv_area(t, w, h):
        return abs((t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])) * w * h

    flat = {'planform': 0, 'kept': 0, 'kept, flat before': 0}
    for f in faces:
        for a, b, c in fan(len(f['new'])):
            area = np.linalg.norm(np.cross(f['P'][b] - f['P'][a], f['P'][c] - f['P'][a]))
            if area <= 1e-10 or uv_area(f['new'][[a, b, c]], W, H) >= 1e-6:
                continue
            if f['planform']:
                flat['planform'] += 1
            elif uv_area(f['T'][[a, b, c]], ref_w, ref_h) < 1e-6:
                flat['kept, flat before'] += 1
            else:
                flat['kept'] += 1

    print('%s: %d faces in %d OBJs; a %dx%d texture, %.0f texels a metre' % (
        material, len(faces), len(objs), W, H, scale))
    for name in names:
        k = [f for f in faces if f['planform'] == name]
        print('  %-22s %6d faces, texels %s' % (name, len(k), rects[name]))
    for (old, new) in groups:
        k = sum(1 for f in rest if old[0] <= (f['T'][:, 0] % 1.0).mean() * ref_w <= old[2]
                and old[1] <= (1.0 - f['T'][:, 1] % 1.0).mean() * ref_h <= old[3])
        print('  %-22s %6d faces, texels %s from %s' % ('kept', k, new, old))
    print('  triangles with no area in the texture: %s' % ', '.join('%s %d' % kv for kv in flat.items()))
    if flat['planform'] or flat['kept']:
        fail('the layout leaves triangles that had an area with none')
    if args.dry_run:
        return

    # The images, baked from the faces that lie flat in their planforms. A palette maps a face on edge
    # to a sliver of the old texture, which, spread over the face's unrolled texels, would draw the
    # sliver's colour steps as saw teeth: its texels take the colour of the skin's edge beside them,
    # as all unused texels take their nearest used one's.
    tris_new, tris_old = [], []
    for f in faces:
        if not f['planform'] or f['up'] < 0.5:
            continue
        for a, b, c in fan(len(f['new'])):
            tris_new.append(f['new'][[a, b, c]])
            tris_old.append(f['T'][[a, b, c]])
    tris_new, tris_old = np.array(tris_new), np.array(tris_old)
    for src, dst in spec['images']:
        img, mode = read_image(resolve(src, directory))
        out, used = bake(img, tris_new, tris_old, (W, H))
        h0, w0 = img.shape[:2]
        for (gx0, gy0, gx1, gy1), (nx0, ny0, nx1, ny1) in groups:
            yy, xx = np.mgrid[ny0:ny1, nx0:nx1]
            u = ((xx + 0.5 - nx0) / keep + gx0) / ref_w
            v = 1.0 - ((yy + 0.5 - ny0) / keep + gy0) / ref_h
            out[yy, xx] = sample(img, u.ravel(), v.ravel()).reshape(yy.shape + (img.shape[2],))
            used[ny0:ny1, nx0:nx1] = True
        write_image(fill(out, used), mode, resolve(dst, directory))
        print('  %s (%dx%d) -> %s (%dx%d)' % (src, w0, h0, dst, W, H))

    # The OBJs: the material's faces take the new UVs; UVs no face uses any more are dropped.
    for o in objs:
        new_vt = {}
        rows = []
        mine = {f['index']: f for f in faces if f['obj'] is o}
        others = sorted({c[1] for k, (_, mat, corners) in enumerate(o.faces) if k not in mine for c in corners
                         if c[1]})
        remap = {old: i + 1 for i, old in enumerate(others)}
        base = len(others)
        out_faces = {}
        for k, (line, mat, corners) in enumerate(o.faces):
            if k in mine:
                toks = []
                for c, uv in zip(corners, mine[k]['new']):
                    key = (round(float(uv[0]), 6), round(float(uv[1]), 6))
                    if key not in new_vt:
                        new_vt[key] = base + len(new_vt) + 1
                        rows.append(key)
                    toks.append('%d/%d/%s' % (c[0], new_vt[key], c[2] if c[2] else ''))
                out_faces[line] = 'f ' + ' '.join(t.rstrip('/') for t in toks) + '\n'
            else:
                toks = []
                for c in corners:
                    t = str(c[0])
                    if c[1] or c[2]:
                        t += '/' + (str(remap[c[1]]) if c[1] else '')
                    if c[2]:
                        t += '/' + str(c[2])
                    toks.append(t)
                out_faces[line] = 'f ' + ' '.join(toks) + '\n'
        vt_lines = [o.vt_lines[i - 1] for i in others] + ['vt %.6f %.6f\n' % r for r in rows]
        out, vt_done = [], False
        for i, line in enumerate(o.lines):
            if i == 0 and line.startswith('#'):
                out.append(line)
                out.append(mark)
                continue
            if line.startswith('vt '):
                if not vt_done:
                    out.extend(vt_lines)
                    vt_done = True
                continue
            out.append(out_faces.get(i, line))
        if not o.lines[0].startswith('#'):
            out.insert(0, mark)
        with open(o.path, 'w') as fh:
            fh.writelines(out)
        print('  %s: %d UVs kept, %d new' % (os.path.basename(o.path), len(others), len(rows)))


if __name__ == '__main__':
    main()
