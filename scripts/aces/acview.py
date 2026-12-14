#!/usr/bin/env python3
"""A software preview of an aces aircraft as the mesh shader lights it, in broad strokes: diffuse,
normal and specular maps sampled per pixel with mipmaps, the normal map scaled by the material's
roughness, Blinn-Phong specular of the specular map times hardness to the power (1 + specularity)^4,
Toksvig-reduced as material.glsl reduces it, under one sun and an ambient sky. No shadows.

    acview.py AIRCRAFT_DIR OUT.png --eye X,Y,Z --at X,Y,Z [--sun X,Y,Z] [--fov DEG] [--size WxH]
              [--name AIRCRAFT]

It is for comparing maps and material values without the game; the game's own lighting, shadows and
sky differ. Game axes: x nose, y left, z up (the OBJ is written v X Z Y). The pilot is left out. The
propeller and its hub are placed by the aircraft table in the quetoo checkout's bg_flight.c, read by
its src/tools/aircraftfu.py: the checkout beside quetoo-data's, or $QUETOO. --name gives the
aircraft's name for a copy of its directory under another name, to compare two versions.
"""
import argparse, glob, os, re, sys
import numpy as np
from PIL import Image

QUETOO = os.environ.get('QUETOO') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..',
                                                   '..', 'quetoo')
if not os.path.exists(os.path.join(QUETOO, 'src', 'tools', 'aircraftfu.py')):
    sys.exit('acview: no quetoo checkout at %s; set QUETOO' % os.path.abspath(QUETOO))
sys.path.insert(0, os.path.join(QUETOO, 'src', 'tools'))
import aircraftfu

BLOCK = re.compile(r'\{(.*?)\}', re.S)


def mat_values(path):
    body = BLOCK.search(open(path).read()).group(1)
    return {m.group(1): m.group(2).strip().strip('"') for m in re.finditer(r'^[ \t]*(\w+)[ \t]+(.*)$', body, re.M)}


def find(directory, base):
    for ext in ('.png', '.jpg', '.tga'):
        p = os.path.join(directory, base + ext)
        if os.path.exists(p):
            return p
    return None


def pyramid(a):
    """Mip levels by 2x2 box: vectors averaged, not renormalized, as the GPU's are."""
    levels = [a]
    while min(levels[-1].shape[:2]) > 1:
        x = levels[-1]
        h, w = x.shape[0] // 2 * 2, x.shape[1] // 2 * 2
        x = x[:h, :w]
        levels.append(0.25 * (x[0::2, 0::2] + x[1::2, 0::2] + x[0::2, 1::2] + x[1::2, 1::2]))
    return levels


def bilinear(img, u, v):
    h, w = img.shape[:2]
    x = (u % 1.0) * w - 0.5
    y = (v % 1.0) * h - 0.5
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    x0 %= w
    y0 %= h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    return ((img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) +
            (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy)


def sample(levels, u, v, lod):
    """Trilinear: bilinear in the two levels about the lod, blended."""
    lod = np.clip(lod, 0, len(levels) - 1)
    l0 = np.floor(lod).astype(int)
    f = (lod - l0)[:, None]
    out = np.zeros((len(u), levels[0].shape[2]), np.float32)
    for l in np.unique(l0):
        k = l0 == l
        a = bilinear(levels[l], u[k], v[k])
        b = bilinear(levels[min(l + 1, len(levels) - 1)], u[k], v[k])
        out[k] = a * (1 - f[k]) + b * f[k]
    return out


class Material:
    def __init__(self, directory, aircraft, name):
        vals = mat_values(os.path.join(directory, name + '.mat'))
        self.name = name
        base = os.path.basename(vals['diffusemap'])
        owner = vals['diffusemap'].split('/')[-2]
        if owner != aircraft:
            sys.exit('acview: %s.mat takes its texture from %s, not %s' % (name, owner, aircraft))
        tdir = directory
        dif = np.asarray(Image.open(find(tdir, base)).convert('RGBA')).astype(np.float32) / 255
        h, w = dif.shape[:2]
        self.size = max(w, h)
        nm = vals.get('normalmap')
        npath = find(tdir, os.path.basename(nm)) if nm else find(tdir, base + '_norm')
        if npath:
            n = np.asarray(Image.open(npath).convert('RGB').resize((w, h), Image.BILINEAR)).astype(np.float32) / 127.5 - 1
        else:
            n = np.zeros((h, w, 3), np.float32)
            n[..., 2] = 1
        sm = vals.get('specularmap')
        spath = find(tdir, os.path.basename(sm)) if sm else find(tdir, base + '_spec')
        if spath:
            s = np.asarray(Image.open(spath).convert('RGB').resize((w, h), Image.BILINEAR)).astype(np.float32) / 255
        else:
            s = np.repeat(dif[..., :3].mean(-1, keepdims=True), 3, axis=2)    # R_CreateSpecularmap
        self.dif, self.nrm, self.spec = pyramid(dif), pyramid(n), pyramid(s)
        self.roughness = float(vals.get('roughness', 1))
        self.hardness = float(vals.get('hardness', 1))
        self.specularity = float(vals.get('specularity', 1))
        surface = vals.get('surface', '')
        self.alpha_test = 'alpha_test' in surface
        self.blend = surface.startswith('blend')


def load_obj(path, offset=(0.0, 0.0, 0.0)):
    v, vt, vn, rows, mats, cur = [], [], [], [], [], None
    for line in open(path):
        if line.startswith('v '):
            a, b, c = (float(x) for x in line.split()[1:4])
            v.append((a + offset[0], c + offset[1], b + offset[2]))
        elif line.startswith('vt '):
            vt.append(tuple(float(x) for x in line.split()[1:3]))
        elif line.startswith('vn '):
            a, b, c = (float(x) for x in line.split()[1:4])
            vn.append((a, c, b))
        elif line.startswith('usemtl '):
            cur = line.split()[1].rsplit('/', 1)[-1]
        elif line.startswith('f '):
            idx = [tuple(int(x) - 1 for x in c.split('/')) for c in line.split()[1:]]
            for i in range(1, len(idx) - 1):
                rows.append((idx[0], idx[i], idx[i + 1]))
                mats.append(cur)
    T = np.array(rows)
    return np.array(v)[T[..., 0]], np.array(vt)[T[..., 1]], np.array(vn)[T[..., 2]], mats


def tangents(P, UV, N):
    """Per face, as Quetoo builds them: along +s and +t (t = -v, down the image)."""
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    x1, x2 = UV[:, 1, 0] - UV[:, 0, 0], UV[:, 2, 0] - UV[:, 0, 0]
    y1, y2 = -(UV[:, 1, 1] - UV[:, 0, 1]), -(UV[:, 2, 1] - UV[:, 0, 1])
    det = x1 * y2 - x2 * y1
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    sdir = (e1 * y2[:, None] - e2 * y1[:, None]) / det[:, None]
    tdir = (e2 * x1[:, None] - e1 * x2[:, None]) / det[:, None]
    return sdir, tdir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('directory')
    ap.add_argument('out')
    ap.add_argument('--eye', required=True)
    ap.add_argument('--at', required=True)
    ap.add_argument('--sun', default='0.4,-0.5,0.75')
    ap.add_argument('--fov', type=float, default=40.0)
    ap.add_argument('--size', default='800x520')
    ap.add_argument('--ss', type=int, default=2)
    ap.add_argument('--ambient', type=float, default=0.35)
    ap.add_argument('--name', help='the aircraft, if not the directory\'s name')
    args = ap.parse_args()
    directory = os.path.abspath(args.directory)
    name = args.name or os.path.basename(directory)
    W0, H0 = (int(x) for x in args.size.split('x'))
    W, H = W0 * args.ss, H0 * args.ss

    table = aircraftfu.parse_aircraft_table(open(os.path.join(QUETOO, 'src', 'game', 'aces', 'bg_flight.c')).read())
    craft = next(a for a in table if a.name == name)
    hubs = {m: hub for m, hub, spin in craft.propellers}
    P, UV, NN, M = [], [], [], []
    for path in sorted(glob.glob(os.path.join(directory, '*.obj'))):
        base = os.path.basename(path)[:-4]
        if base == 'pilot':
            continue
        prop = next((h for m, h in hubs.items() if base == m or base == m + '-hub'), None)
        p, uv, n, mats = load_obj(path, prop or (0.0, 0.0, 0.0))
        P.append(p); UV.append(uv); NN.append(n); M.extend(mats)
    P, UV, NN = np.concatenate(P), np.concatenate(UV), np.concatenate(NN)
    M = np.array(M)
    mats = {m: Material(directory, name, m) for m in set(M)}
    sdir, tdir = tangents(P, UV, NN)

    eye = np.array([float(x) for x in args.eye.split(',')])
    at = np.array([float(x) for x in args.at.split(',')])
    fwd = (at - eye) / np.linalg.norm(at - eye)
    left = np.cross(np.array([0, 0, 1.0]), fwd)
    left /= np.linalg.norm(left)
    up = np.cross(fwd, left)
    q = P - eye
    zc, xc, yc = q @ fwd, -(q @ left), q @ up
    f = W / 2 / np.tan(np.radians(args.fov) / 2)
    near = 0.02
    keep = np.all(zc > near, axis=1)
    sx = xc / np.maximum(zc, near) * f + W / 2
    sy = -yc / np.maximum(zc, near) * f + H / 2
    keep &= (sx.max(1) >= 0) & (sx.min(1) < W) & (sy.max(1) >= 0) & (sy.min(1) < H)
    keep &= np.array([not mats[m].blend for m in M])

    zb = np.full((H, W), np.inf, np.float32)
    tri = np.full((H, W), -1, np.int32)
    bary = np.zeros((H, W, 3), np.float32)
    for k in np.nonzero(keep)[0]:
        x, y, z = sx[k], sy[k], zc[k]
        x0, x1 = max(int(np.floor(x.min())), 0), min(int(np.ceil(x.max())), W - 1)
        y0, y1 = max(int(np.floor(y.min())), 0), min(int(np.ceil(y.max())), H - 1)
        if x0 > x1 or y0 > y1:
            continue
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
        w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not inside.any():
            continue
        iz = w0 / z[0] + w1 / z[1] + w2 / z[2]
        depth = 1 / iz
        ys, xs = np.nonzero(inside)
        dz = depth[inside]
        yy, xx = ys + y0, xs + x0
        ok = dz < zb[yy, xx]
        if mats[M[k]].alpha_test:
            b = np.stack([w0[inside] / z[0], w1[inside] / z[1], w2[inside] / z[2]], -1) * dz[:, None]
            u = (b[:, :, None] * UV[k][None]).sum(1)
            a = bilinear(mats[M[k]].dif[0], u[:, 0], 1 - u[:, 1])[:, 3]
            ok &= a >= 0.5
        yy, xx = yy[ok], xx[ok]
        zb[yy, xx] = dz[ok]
        tri[yy, xx] = k
        bary[yy, xx, 0] = (w0[inside] / z[0] * dz)[ok]
        bary[yy, xx, 1] = (w1[inside] / z[1] * dz)[ok]
        bary[yy, xx, 2] = (w2[inside] / z[2] * dz)[ok]

    img = np.empty((H, W, 3), np.float32)
    img[:] = (0.55, 0.68, 0.85)
    hit = tri >= 0
    t = tri[hit]
    b = bary[hit]
    uv = (b[:, :, None] * UV[t]).sum(1)
    u, v = uv[:, 0], 1 - uv[:, 1]
    # Texture footprint per pixel, from neighbours on the same triangle.
    U = np.full((H, W), np.nan, np.float32); U[hit] = u
    V = np.full((H, W), np.nan, np.float32); V[hit] = v
    du = np.fmax(np.abs(np.diff(U, axis=1, append=np.nan)), np.abs(np.diff(U, axis=0, append=np.nan)))
    dv = np.fmax(np.abs(np.diff(V, axis=1, append=np.nan)), np.abs(np.diff(V, axis=0, append=np.nan)))
    du = np.where(np.isfinite(du) & (du < 0.05), du, 0)[hit]
    dv = np.where(np.isfinite(dv) & (dv < 0.05), dv, 0)[hit]
    vn = (b[:, :, None] * NN[t]).sum(1)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    pos = (b[:, :, None] * P[t]).sum(1)
    view = eye - pos
    view /= np.linalg.norm(view, axis=1, keepdims=True)
    # Faces drawn from behind (two-sided surfaces written once, interiors) light as their front.
    back = (vn * view).sum(1) < 0
    vn[back] = -vn[back]
    sun = np.array([float(x) for x in args.sun.split(',')])
    sun /= np.linalg.norm(sun)
    half = (sun + view)
    half /= np.linalg.norm(half, axis=1, keepdims=True)
    col = np.zeros((len(t), 3), np.float32)
    for m in np.unique(M[t]):
        mat = mats[m]
        k = M[t] == m
        lod = np.log2(np.maximum(np.maximum(du[k], dv[k]) * mat.size, 1e-6))
        alb = sample(mat.dif, u[k], v[k], lod)[:, :3]
        n0 = sample(mat.nrm, u[k], v[k], lod)
        rough = np.array([mat.roughness, mat.roughness, 1.0], np.float32)
        nt = n0 * rough
        T = sdir[t[k]]
        B = tdir[t[k]]
        N = vn[k]
        T = T - N * (T * N).sum(1, keepdims=True)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        Bo = np.cross(N, T)
        Bo[(Bo * B).sum(1) < 0] *= -1
        n = T * nt[:, :1] + Bo * nt[:, 1:2] + N * nt[:, 2:3]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        sp = sample(mat.spec, u[k], v[k], lod) * mat.hardness
        power = (1.0 + mat.specularity) ** 4
        # material.glsl: Toksvig from mip 0 and mip 1, whatever the pixel's own level.
        tk = []
        for level in (0, 1):
            nl = sample(mat.nrm, u[k], v[k], np.full(k.sum(), float(level))) * rough
            ln = np.clip(np.linalg.norm(nl, axis=1), 1e-3, 1)
            tk.append(1.0 / (1.0 + power * (1.0 / ln - 1.0)))
        power = power * np.minimum(tk[0], tk[1])
        ndl = np.clip((n * sun).sum(1), 0, 1)
        ndh = np.clip((n * half[k]).sum(1), 0, 1)
        lit = alb * (args.ambient + ndl[:, None])
        spec = sp * (ndh ** power)[:, None] * (ndl > 0)[:, None]
        col[k] = lit + spec
    img[hit] = col
    out = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    if args.ss > 1:
        out = out.resize((W0, H0), Image.LANCZOS)
    out.save(args.out)


if __name__ == '__main__':
    main()
