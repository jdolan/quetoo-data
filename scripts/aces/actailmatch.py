#!/usr/bin/env python3
"""Lines up a tailplane's ribs with its elevator's, across the hinge, by moving the tailplane's UVs.

Some of the aces aircraft's authors laid a tailplane and its elevator over the same texels, a few
centimetres apart: at one texel the elevator is at one station along the span and the tailplane at
another, as much as 7 cm. The relief (acsurfaces.py) puts one rib there, so on the part whose station
it is not the rib stands off its neighbour's across the hinge, and the painted rib lines do the same.

For each island of texels that both use, the elevator's span coordinate and the tailplane's are fitted
as planes of the texel (they are linear in it), and each tailplane vertex of the island's faces is
moved along the texture's u so that the texel it samples is at the station that the elevator's has.
The elevator, which has texels of its own beyond the overlap, is not moved, and no vertex, face or
material of either part is added, dropped or moved in space: only vt lines are appended, and the
tailplane's faces made to use them. Run again, it finds nothing to move.

Usage: python3 actailmatch.py AIRCRAFT [--dry-run]
  The tailplane is the `tail` OBJ's faces of the material named by TAIL below, aft of x = XMAX.
Needs numpy and scipy.
"""
import argparse, os, sys
import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acmaterials as am

DATA = os.path.dirname(os.path.dirname(HERE))
AIRCRAFT = DATA + '/target/aces/models/aircraft'
SIZE = 2048
XMAX = -1.6                     # the tailplane lies aft of this, in the airframe's x
MARGIN = 14                     # texels about an island that a tailplane vertex may lie in


def faces_of(path, material, rule):
    f = am.load_objs([path])[material]
    n = f.N / np.maximum(np.linalg.norm(f.N, axis=1), 1e-12)[:, None]
    k = rule(f, n)
    return am.Faces(f.P[k], f.N[k], f.T[k])


def fit(pos, mask):
    ys, xs = np.nonzero(mask)
    A = np.stack([xs, ys, np.ones_like(xs)], axis=1).astype(float)
    return np.linalg.lstsq(A, pos[..., 2][mask], rcond=None)[0]


def match(aircraft, material, dry=False):
    d = '%s/%s/' % (AIRCRAFT, aircraft)
    lift = lambda f, n: np.abs(n[:, 1]) > 0.25
    tail = faces_of(d + 'tail.obj', material, lambda f, n: lift(f, n) & (f.P[..., 0].mean(1) < XMAX))
    elev = faces_of(d + 'elevator.obj', material, lift)
    pt, _, _, ct, _, _ = am.rasterize(tail, SIZE, SIZE)
    pe, _, _, ce, _, _ = am.rasterize(elev, SIZE, SIZE)
    both = (ct > 0) & (ce > 0)
    lab, n = ndimage.label(both, structure=np.ones((3, 3)))
    islands = []
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() < 500:
            continue
        ys, xs = np.nonzero(m)
        islands.append((xs.min(), xs.max(), ys.min(), ys.max(), fit(pt, m), fit(pe, m),
                        np.abs(pt[..., 2][m] - pe[..., 2][m]).max()))
    for x0, x1, y0, y1, ft, fe, worst in islands:
        print('island x %d-%d y %d-%d: up to %.1f cm apart' % (x0, x1, y0, y1, worst * 100))

    def moved(x, y):
        """The u, in texels, at which the elevator's station is the tailplane's at (x, y)."""
        for x0, x1, y0, y1, ft, fe, _ in islands:
            if x0 - MARGIN <= x <= x1 + MARGIN and y0 - MARGIN <= y <= y1 + MARGIN:
                z = ft[0] * x + ft[1] * y + ft[2]
                return (z - fe[1] * y - fe[2]) / fe[0]
        return None

    path = d + 'tail.obj'
    lines = open(path).read().split('\n')
    vt = [i for i, l in enumerate(lines) if l.startswith('vt ')]
    coords = [tuple(map(float, lines[i].split()[1:3])) for i in vt]
    out_vt = []
    remap = {}
    material_now = None
    changed = 0
    for i, l in enumerate(lines):
        if l.startswith('usemtl '):
            material_now = l.split()[1].strip()
        if not l.startswith('f ') or material_now != material:
            continue
        toks = l.split()[1:]
        parts = [t.split('/') for t in toks]
        pos_x = []
        uv = []
        for p in parts:
            uv.append(coords[int(p[1]) - 1])
        # Only the tailplane's own faces: those whose vertices all lie in an island's margin.
        new = [moved(u * SIZE, (1 - v) * SIZE) for u, v in uv]
        if any(x is None for x in new):
            continue
        for p, (u, v), x in zip(parts, uv, new):
            if abs(x - u * SIZE) < 0.05:
                continue
            key = (int(p[1]), round(x, 3))
            if key not in remap:
                remap[key] = len(coords) + len(out_vt) + 1
                out_vt.append('vt %.6f %.6f' % (x / SIZE, v))
            p[1] = str(remap[key])
            changed += 1
        lines[i] = 'f ' + ' '.join('/'.join(p) for p in parts)
    print('%d corners moved, %d vt lines added' % (changed, len(out_vt)))
    if dry or not out_vt:
        return
    lines[vt[-1] + 1:vt[-1] + 1] = out_vt
    open(path, 'w').write('\n'.join(lines))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('aircraft')
    ap.add_argument('--material', default=None)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    match(a.aircraft, a.material or 'aircraft/%s/ali' % a.aircraft, a.dry_run)


if __name__ == '__main__':
    main()
