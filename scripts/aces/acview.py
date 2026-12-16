#!/usr/bin/env python3
"""A software preview of an aces aircraft as the mesh shader lights it: diffuse, normal and specular
maps sampled per pixel with mipmaps, the normal map's xy scaled by the material's roughness
(material.glsl), Blinn-Phong specular of the specular map times hardness to the power
(1 + specularity)^4, Toksvig-reduced from mips 0 and 1, as the engine lights a mesh in the open:

- the sun (light.glsl's directional lights), whose lambert and highlight take the normal map: by
  default cappy's light_sun, color 1 0.95 0.85 at intensity 0.9, from 55 degrees up;
- the ambient light, which does not: the sky cubemap's sixth mip along the vertex normal,
  (2 + sky)^2 times the worldspawn's ambient (cappy's 0.05) times the sky exposure (1 in the open),
  from target/default/sky/miramar.jpg, about 0.3 a channel;
- back faces culled, as the opaque mesh pipeline culls them (not an alpha-tested material's);
- tangents as Winding_Tangents makes them: per vertex (position, UV and normal), the sum of its
  triangles' that have area in the texture. A vertex with none has no tangent, which the shader
  cannot use; its pixels are lit by their vertex normal, or painted magenta (--mark-tangentless).

No shadows, point lights, fog or bloom. --flat draws every normal map flat, to see what the maps add;
--mask writes which pixels a material covers.

    acview.py AIRCRAFT_DIR OUT.png --eye X,Y,Z --at X,Y,Z [--sun X,Y,Z | --sun-azimuth DEG]
              [--fov DEG] [--size WxH] [--name AIRCRAFT] [--flat] [--mark-tangentless]
              [--mask MATERIAL]

Game axes: x nose, y left, z up (the OBJ is written v X Z Y). The pilot is left out unless --pilot.
The propeller and its hub are placed by the aircraft table in the quetoo checkout's bg_flight.c, read by its
src/tools/aircraftfu.py: the checkout beside quetoo-data's, or $QUETOO. --name gives the aircraft's
name for a copy of its directory under another name, to compare two versions. --sun-azimuth keeps the
sun's elevation and turns it about the aircraft: 0 ahead, 90 to the left, 180 behind.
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

PILOT_MATERIAL = 'ww1_pilot_old'
BLOCK = re.compile(r'\{(.*?)\}', re.S)

# cappy's light: its light_sun at 3313 197 1138, aimed at 3600 -300 319, and its worldspawn's ambient.
SUN = (-0.289, 0.500, 0.824)
SUN_COLOR = (1.0, 0.95, 0.85)
SUN_INTENSITY = 0.9
AMBIENT = 0.05
SKY = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'target', 'default', 'sky',
                   'miramar.jpg')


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


class Sky:
    """The sky cubemap's light by elevation, at its sixth mip: so coarse that its faces' broad bands
    are all that count: the zenith, the sky and the clouds about the horizon, and the nadir. A
    4 by 3 cross, as R_LoadImage cuts one."""

    def __init__(self, path):
        a = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255
        f = a.shape[1] // 4
        mid = a[f:2 * f]
        self.elevations = np.radians([-90.0, -22.5, 22.5, 90.0])
        self.colors = np.array([a[2 * f:, f:2 * f].reshape(-1, 3).mean(0),
                                mid[f // 2:3 * f // 4].reshape(-1, 3).mean(0),
                                mid[f // 4:f // 2].reshape(-1, 3).mean(0),
                                a[:f, f:2 * f].reshape(-1, 3).mean(0)])

    def __call__(self, n):
        e = np.arcsin(np.clip(n[:, 2], -1, 1))
        return np.stack([np.interp(e, self.elevations, self.colors[:, c]) for c in range(3)], 1)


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
    return np.array(v)[T[..., 0]], np.array(vt)[T[..., 1]], np.array(vn)[T[..., 2]], mats, T


def tangents(P, UV, N, key):
    """Winding_Tangents: per vertex (key: one id per distinct position, UV and normal of a material's
    face group), the sum of the s and t directions of its triangles that have area in the texture
    (their UVs taken as floats, t = -v), the tangent made orthogonal to the vertex normal and the
    bitangent the normal's cross with it, turned to agree with t. Per corner: tangent, bitangent, and
    whether the vertex has any."""
    uv = UV.astype(np.float32).astype(np.float64)
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    x1, x2 = uv[:, 1, 0] - uv[:, 0, 0], uv[:, 2, 0] - uv[:, 0, 0]
    y1, y2 = -(uv[:, 1, 1] - uv[:, 0, 1]), -(uv[:, 2, 1] - uv[:, 0, 1])
    det = x1 * y2 - x2 * y1
    ok = det != 0
    r = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    sdir = (e1 * y2[:, None] - e2 * y1[:, None]) * r[:, None]
    tdir = (e2 * x1[:, None] - e1 * x2[:, None]) * r[:, None]
    n = key.max() + 1
    S, T, NV = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
    have = np.zeros(n, bool)
    for j in range(3):
        np.add.at(S, key[ok, j], sdir[ok])
        np.add.at(T, key[ok, j], tdir[ok])
        have[key[ok, j]] = True
        NV[key[:, j]] = N[:, j]
    S = S - NV * (S * NV).sum(1, keepdims=True)
    S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-30)
    B = np.cross(NV, S)
    B[(B * T).sum(1) < 0] *= -1
    return S[key], B[key], have[key]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('directory')
    ap.add_argument('out')
    ap.add_argument('--eye', required=True)
    ap.add_argument('--at', required=True)
    ap.add_argument('--sun', help='toward the sun, in game axes (default: cappy\'s)')
    ap.add_argument('--sun-azimuth', type=float, help='cappy\'s sun turned to this bearing: 0 ahead, 90 left')
    ap.add_argument('--sun-color', default='%g,%g,%g' % SUN_COLOR)
    ap.add_argument('--sun-intensity', type=float, default=SUN_INTENSITY)
    ap.add_argument('--ambient', type=float, default=AMBIENT, help='the worldspawn\'s ambient')
    ap.add_argument('--exposure', type=float, default=1.0, help='the sky exposure, 0.25 to 1')
    ap.add_argument('--sky', default=SKY)
    ap.add_argument('--fov', type=float, default=40.0)
    ap.add_argument('--size', default='800x520')
    ap.add_argument('--ss', type=int, default=2)
    ap.add_argument('--name', help='the aircraft, if not the directory\'s name')
    ap.add_argument('--flat', action='store_true', help='draw every normal map flat')
    ap.add_argument('--pilot', action='store_true',
                    help='also draw the pilot, pilot.obj, which the cockpit view does not show (crew.obj, the rest of the crew, is drawn always)')
    ap.add_argument('--mark-tangentless', action='store_true', help='paint pixels with no tangent magenta')
    ap.add_argument('--mask', help='also write OUT\'s name with -mask: white where this material is drawn')
    args = ap.parse_args()
    directory = os.path.abspath(args.directory)
    name = args.name or os.path.basename(directory)
    W0, H0 = (int(x) for x in args.size.split('x'))
    W, H = W0 * args.ss, H0 * args.ss

    table = aircraftfu.parse_aircraft_table(open(os.path.join(QUETOO, 'src', 'game', 'aces', 'bg_flight.c')).read())
    craft = next(a for a in table if a.name == name)
    hubs = {m: hub for m, hub, spin in craft.propellers}
    P, UV, NN, M, K = [], [], [], [], []
    for f, path in enumerate(sorted(glob.glob(os.path.join(directory, '*.obj')))):
        base = os.path.basename(path)[:-4]
        if base == 'pilot' and not args.pilot:
            continue
        prop = next((h for m, h in hubs.items() if base == m or base == m + '-hub'), None)
        p, uv, n, mats, idx = load_obj(path, prop or (0.0, 0.0, 0.0))
        names = sorted(set(mats))
        mid = np.array([names.index(m) for m in mats])
        # The engine dedupes vertices per face group (an OBJ's material): position, UV and normal.
        rows = np.concatenate([np.full(idx.shape[:2] + (1,), f), np.repeat(mid[:, None, None], 3, 1), idx], 2)
        K.append(rows.reshape(-1, 5))
        P.append(p); UV.append(uv); NN.append(n); M.extend(mats)
    P, UV, NN = np.concatenate(P), np.concatenate(UV), np.concatenate(NN)
    M = np.array(M)
    key = np.unique(np.concatenate(K), axis=0, return_inverse=True)[1].reshape(-1, 3)
    mats = {m: Material(directory, name, m) for m in set(M) if m != PILOT_MATERIAL}
    if PILOT_MATERIAL in set(M):                    # the crew's material is the shared one in pilot/
        mats[PILOT_MATERIAL] = Material(os.path.join(os.path.dirname(directory), 'pilot'), 'pilot', PILOT_MATERIAL)
    VT, VB, VOK = tangents(P, UV, NN, key)
    tangentless = ~VOK.all(1)
    sky = Sky(args.sky)
    sun_color = np.array([float(x) for x in args.sun_color.split(',')]) * args.sun_intensity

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
    # As the opaque mesh pipeline draws: back faces culled (by their normals, which the converters
    # made the winding agree with), but for alpha-tested materials, which cull none.
    front = (NN.mean(1) * (eye - P.mean(1))).sum(1) > 0
    keep &= front | np.array([mats[m].alpha_test for m in M])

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
    # An alpha-tested face seen from behind lights as its front.
    back = (vn * view).sum(1) < 0
    vn[back] = -vn[back]
    if args.sun:
        sun = np.array([float(x) for x in args.sun.split(',')])
    else:
        sun = np.array(SUN, float)
        if args.sun_azimuth is not None:
            a, h = np.radians(args.sun_azimuth), np.hypot(sun[0], sun[1])
            sun = np.array([np.cos(a) * h, np.sin(a) * h, sun[2]])
    sun /= np.linalg.norm(sun)
    ambient = (2.0 + sky(vn)) ** 2 * args.ambient * args.exposure
    half = (sun + view)
    half /= np.linalg.norm(half, axis=1, keepdims=True)
    col = np.zeros((len(t), 3), np.float32)
    for m in np.unique(M[t]):
        mat = mats[m]
        k = M[t] == m
        lod = np.log2(np.maximum(np.maximum(du[k], dv[k]) * mat.size, 1e-6))
        alb = sample(mat.dif, u[k], v[k], lod)[:, :3]
        n0 = sample(mat.nrm, u[k], v[k], lod)
        if args.flat:
            n0 = np.tile(np.array([0.0, 0.0, 1.0], np.float32), (len(n0), 1))
        rough = np.array([mat.roughness, mat.roughness, 1.0], np.float32)
        nt = n0 * rough
        N = vn[k]
        bb = b[k][:, :, None]
        T = (bb * VT[t[k]]).sum(1)
        Bo = (bb * VB[t[k]]).sum(1)
        n = T * nt[:, :1] + Bo * nt[:, 1:2] + N * nt[:, 2:3]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        # A vertex with no tangent: the shader's normalize of nothing is not a number. Lit here by
        # the vertex normal alone, or marked.
        bad = tangentless[t[k]]
        n[bad] = N[bad]
        sp = sample(mat.spec, u[k], v[k], lod) * mat.hardness
        power = (1.0 + mat.specularity) ** 4
        # material.glsl: Toksvig from mip 0 and mip 1, whatever the pixel's own level.
        tk = []
        for level in (0, 1):
            nl = sample(mat.nrm, u[k], v[k], np.full(k.sum(), float(level))) * rough
            ln = np.clip(np.linalg.norm(nl, axis=1), 1e-3, 1)
            tk.append(1.0 / (1.0 + power * (1.0 / ln - 1.0)))
        power = power * np.minimum(tk[0], tk[1])
        if args.flat:
            power = np.full(k.sum(), (1.0 + mat.specularity) ** 4)
        ndl = np.clip((n * sun).sum(1), 0, 1)
        ndh = np.clip((n * half[k]).sum(1), 0, 1)
        lit = alb * (ambient[k] + sun_color * ndl[:, None])
        spec = sun_color * sp * (ndh ** power)[:, None] * (ndl > 0)[:, None]
        col[k] = lit + spec
        if args.mark_tangentless and mat.roughness > 0:
            col[np.nonzero(k)[0][bad]] = (1.0, 0.0, 1.0)
    img[hit] = col
    out = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    if args.ss > 1:
        out = out.resize((W0, H0), Image.LANCZOS)
    out.save(args.out)
    if args.mask:
        mask = np.zeros((H, W), np.uint8)
        mask[hit] = np.where(M[t] == args.mask, 255, 0)
        mask = Image.fromarray(mask)
        if args.ss > 1:
            mask = mask.resize((W0, H0), Image.BOX)
        mask.save(os.path.splitext(args.out)[0] + '-mask.png')
    if tangentless[t].any():
        print('acview: %.1f%% of the aircraft\'s pixels have no tangent' % (100.0 * tangentless[t].mean()))


if __name__ == '__main__':
    main()
