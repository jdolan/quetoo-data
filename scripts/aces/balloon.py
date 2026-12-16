#!/usr/bin/env python3
"""Makes the kite balloon and the observer's parachute, models/mapobjects/balloon/: a Caquot type,
the sausage-shaped balloon with three air-filled fins at its tail that held the war's observers over
the lines, from nothing but arithmetic and noise, so that it carries no one's work.

    balloon.py [--out DIR] [--size PIXELS]

Units are metres, and the balloon is drawn as the game axes have it: +x its nose, which the wind
turns it into, +y its left, +z up. The origin is the middle of the envelope, which hangs 1 km up on
its tether, and the game turns the balloon about it.

- The envelope is 28 m long and 9 m across at its fullest, 38% of the way back from its blunt nose,
  and tapers to a rounded tail. It is a surface of revolution, smooth.
- Three fins, 120 degrees apart, one under the tail and one to either side of its top, are inflated
  lobes, 13 m long, that stand 3.8 m from the envelope.
- A scoop of fabric beneath the tail, whose mouth faces forward, fills the ballonet with air.
- The basket hangs 9 m below the middle of the envelope on eight cables, which run to eight rope
  patches on its belly. It is wicker, open at the top, with sandbags on its rim, and a ring beneath it,
  where the tether is made fast. The tether's end is TETHER (below), which the client game draws the
  cable from.
- The parachute is a canopy of twelve gores, its shrouds and a small figure beneath, 10 m tall. Its
  origin is at the figure's feet.

The fabric is painted in buff and grey, from noise: its gores, their seams, taped, and the crosswise
seams where a gore is made of lengths, weathered darker toward the belly, with rope patches where the
suspension is sewn on, and a normal map of the weave and the seams. The basket is wicker and rope.
Every material is matte.

The Entente's balloons wear the British roundel on each flank of the envelope, and the Central Powers' the
Iron Cross, 5.4 m across, at the envelope's fullest: envelope_team1 and envelope_team2 are the envelope with
them painted on, and team1.skin and team2.skin, which the client game dresses a balloon in by the side it
belongs to, replace the one with the other. A balloon of neither wears the plain envelope.

Writes balloon.obj, parachute.obj, and each material's .mat and .png (and the envelope's normal
map, a JPEG), and prints the triangle counts. SIZE is the envelope's width and height in pixels (2048 by
default). The OBJ is written v X Z Y, as the engine reads them (see acview.py).
"""
import argparse, math, os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, '..', '..', 'target', 'aces', 'models', 'mapobjects', 'balloon'))
MATERIAL = 'mapobjects/balloon'

# The envelope: its length and greatest radius, where its profile is fullest, in metres.
LENGTH = 28.
RADIUS = 4.5
NOSE = LENGTH / 2

# The profile's exponents: r(u) = R sin(pi u^A)^B, for u from 0 at the nose to 1 at the tail, which is
# fullest where u^A = 1/2.
PROFILE_A = math.log(.5) / math.log(.38)
PROFILE_B = .6

# The fins: where they begin on the envelope, and end, their radial reach beyond it and their width.
FIN_FROM = -2.
FIN_TO = -15.2
FIN_REACH = 3.8
FIN_WIDTH = 1.25
FIN_ANGLES = (180., 60., -60.)

# The basket's size at its rim, the depth it hangs at (its rim), and its height, in metres. The ring the
# tether is made fast to hangs below it.
BASKET = (1.7, 1.15)
BASKET_FOOT = (1.35, .85)
BASKET_TOP = -9.
BASKET_HEIGHT = 1.1
TETHER = -11.4

# Where the cables are sewn to the belly: along it, in metres, and the angle either side of its bottom.
PATCH_X = (6., 2., -2., -6.)
PATCH_ANGLE = 38.

FABRIC = np.array([.64, .61, .53])
SEAM = np.array([.30, .28, .24])
ROPE = np.array([.34, .28, .20])
WICKER = np.array([.55, .38, .20])


def swap(p):
    """A point in the game's axes in the OBJ's, which the engine reads as x, z, y."""
    return (p[0], p[2], p[1])


class Mesh:
    """Triangles by material, with positions, texture coordinates and normals in the game's axes."""

    def __init__(self):
        self.v, self.vt, self.vn = [], [], []
        self.faces = {}

    def vertex(self, p, uv, n):
        self.v.append(p)
        self.vt.append(uv)
        self.vn.append(n)
        return len(self.v) - 1

    def triangle(self, material, a, b, c):
        """A triangle, wound as the engine front-faces it: counterclockwise in the OBJ's own axes."""
        pa, pb, pc = (np.array(swap(self.v[i])) for i in (a, b, c))
        n = np.array(swap(self.vn[a])) + np.array(swap(self.vn[b])) + np.array(swap(self.vn[c]))
        cross = np.cross(pb - pa, pc - pa)
        if np.linalg.norm(cross) < 1e-9:
            return
        if np.dot(cross, n) < 0:
            b, c = c, b
        self.faces.setdefault(material, []).append((a, b, c))

    def surface(self, material, points, uvs, normals):
        """A grid of vertices, rows by columns, joined into quads."""
        rows, cols = points.shape[:2]
        index = np.zeros((rows, cols), int)
        for i in range(rows):
            for j in range(cols):
                index[i, j] = self.vertex(tuple(points[i, j]), tuple(uvs[i, j]), tuple(normals[i, j]))
        for i in range(rows - 1):
            for j in range(cols - 1):
                a, b, c, d = index[i, j], index[i, j + 1], index[i + 1, j + 1], index[i + 1, j]
                self.triangle(material, a, b, c)
                self.triangle(material, a, c, d)

    def triangles(self):
        return sum(len(f) for f in self.faces.values())

    def write(self, path, header):
        with open(path, 'w') as f:
            for line in header:
                f.write('# %s\n' % line)
            for p in self.v:
                f.write('v %.5f %.5f %.5f\n' % swap(p))
            for t in self.vt:
                f.write('vt %.5f %.5f\n' % (t[0], t[1]))
            for n in self.vn:
                f.write('vn %.5f %.5f %.5f\n' % swap(n))
            for material, faces in self.faces.items():
                f.write('usemtl %s/%s\n' % (MATERIAL, material))
                for a, b, c in faces:
                    f.write('f %d/%d/%d %d/%d/%d %d/%d/%d\n' % (a + 1, a + 1, a + 1, b + 1, b + 1, b + 1, c + 1, c + 1, c + 1))


def unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n < 1e-9, 1., n)


def grid_normals(points, center):
    """Vertex normals of a grid, from the cross of its rows' and columns' differences, facing away
    from where `center(i)` is for each row; a vertex with no area to it faces away from the center."""
    rows, cols = points.shape[:2]
    di = np.gradient(points, axis=0)
    dj = np.gradient(points, axis=1)
    n = np.cross(di, dj)
    out = points - center[:, None, :]
    length = np.linalg.norm(n, axis=-1, keepdims=True)
    n = np.where(length < 1e-6, out, n)
    n = unit(n)
    flip = (n * out).sum(-1, keepdims=True) < 0
    return np.where(flip, -n, n)


def profile(x):
    """The envelope's radius at x."""
    u = np.clip((NOSE - x) / LENGTH, 0., 1.)
    peak = (math.sin(math.pi * .5) ** PROFILE_B)
    return RADIUS * np.sin(np.pi * u ** PROFILE_A) ** PROFILE_B / peak


def stations(n):
    """n + 1 stations from nose to tail, closer together at the ends, where the surface turns."""
    t = np.linspace(0., 1., n + 1)
    return (1. - np.cos(np.pi * t)) / 2


def envelope(mesh, rings=44, around=36):
    u = stations(rings)
    x = NOSE - LENGTH * u
    r = profile(x)
    phi = np.linspace(0., 2 * np.pi, around + 1)
    pts = np.zeros((rings + 1, around + 1, 3))
    pts[:, :, 0] = x[:, None]
    pts[:, :, 1] = r[:, None] * np.sin(phi)[None, :]
    pts[:, :, 2] = r[:, None] * np.cos(phi)[None, :]
    uv = np.zeros((rings + 1, around + 1, 2))
    uv[:, :, 0] = (phi / (2 * np.pi))[None, :]
    uv[:, :, 1] = 1. - u[:, None]
    center = np.zeros((rings + 1, 3))
    center[:, 0] = x
    n = grid_normals(pts, center)
    # the poles, where the rows meet, face along the axis
    n[0] = (1., 0., 0.)
    n[-1] = (-1., 0., 0.)
    mesh.surface('envelope', pts, uv, n)


def fins(mesh, steps=16, around=14):
    s = np.linspace(0., 1., steps + 1)
    s = (1. - np.cos(np.pi * s)) / 2
    x = FIN_FROM + (FIN_TO - FIN_FROM) * s
    reach = profile(x) + FIN_REACH * np.sin(np.pi * s) ** .6
    width = FIN_WIDTH * np.sin(np.pi * s ** .65) ** .55
    alpha = np.linspace(0., 2 * np.pi, around + 1)
    for angle in FIN_ANGLES:
        theta = math.radians(angle)
        d = np.array([0., math.sin(theta), math.cos(theta)])
        t = np.array([0., math.cos(theta), -math.sin(theta)])
        pts = np.zeros((steps + 1, around + 1, 3))
        for i in range(steps + 1):
            rc, ar = reach[i] / 2, reach[i] / 2
            for j, a in enumerate(alpha):
                pts[i, j] = np.array([x[i], 0., 0.]) + d * (rc + ar * math.cos(a)) + t * (width[i] * math.sin(a))
        uv = np.zeros((steps + 1, around + 1, 2))
        uv[:, :, 0] = (alpha / (2 * np.pi) * .5 + .25)[None, :]
        uv[:, :, 1] = (1. - (.58 + .42 * s))[:, None]
        center = np.zeros((steps + 1, 3))
        for i in range(steps + 1):
            center[i] = np.array([x[i], 0., 0.]) + d * reach[i] / 2
        n = grid_normals(pts, center)
        n[0] = unit(pts[0] - center[0])
        n[-1] = unit(np.array([-1., 0., 0.]))
        mesh.surface('envelope', pts, uv, n)


def frustum(mesh, material, a, b, ra, rb, sides, uv0, uv1, cap=False):
    """A tube from a to b, of radius ra at a and rb at b, its texture coordinates running uv0 to uv1."""
    a, b = np.array(a, float), np.array(b, float)
    axis = unit(b - a)
    helper = np.array([0., 0., 1.]) if abs(axis[2]) < .9 else np.array([1., 0., 0.])
    e1 = unit(np.cross(axis, helper))
    e2 = np.cross(axis, e1)
    pts = np.zeros((2, sides + 1, 3))
    uvs = np.zeros((2, sides + 1, 2))
    n = np.zeros((2, sides + 1, 3))
    for k, (p, r, uv) in enumerate(((a, ra, uv0), (b, rb, uv1))):
        for j in range(sides + 1):
            ang = 2 * math.pi * j / sides
            radial = e1 * math.cos(ang) + e2 * math.sin(ang)
            pts[k, j] = p + radial * r
            n[k, j] = radial
            uvs[k, j] = (uv[0], uv[1] + (j / sides) * .02)
    mesh.surface(material, pts, uvs, n)


def surface_point(x, phi):
    r = float(profile(np.array(x)))
    return np.array([x, r * math.sin(math.radians(phi)), r * math.cos(math.radians(phi))])


def patches():
    """The rope patches' centres on the envelope's belly, as (x, angle from the top)."""
    out = []
    for x in PATCH_X:
        for side in (-1, 1):
            out.append((x, 180. + side * PATCH_ANGLE))
    return out


def scoop(mesh):
    """The air scoop under the tail, whose mouth faces forward."""
    x = -9.4
    base = surface_point(x, 180.) + np.array([0., 0., .12])
    mouth = base + np.array([2.7, 0., -1.9])
    n = 14
    pts = np.zeros((2, n + 1, 3))
    uvs = np.zeros((2, n + 1, 2))
    nor = np.zeros((2, n + 1, 3))
    axis = unit(mouth - base)
    e1 = np.array([0., 1., 0.])
    e2 = np.cross(axis, e1)
    for k, (p, r) in enumerate(((base, .32), (mouth, .72))):
        for j in range(n + 1):
            a = 2 * math.pi * j / n
            radial = e1 * math.cos(a) + e2 * math.sin(a)
            pts[k, j] = p + radial * r
            nor[k, j] = radial
            uvs[k, j] = (.30 + .4 * j / n, .12 + .05 * k)
    mesh.surface('envelope', pts, uvs, nor)


def box(mesh, material, lo, hi, uv, outward=True):
    """An axis-aligned box, six faces, each of the texture rectangle uv = (u0, v0, u1, v1)."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    faces = [
        ((hi[0], lo[1], lo[2]), (hi[0], hi[1], lo[2]), (hi[0], hi[1], hi[2]), (hi[0], lo[1], hi[2]), (1, 0, 0)),
        ((lo[0], hi[1], lo[2]), (lo[0], lo[1], lo[2]), (lo[0], lo[1], hi[2]), (lo[0], hi[1], hi[2]), (-1, 0, 0)),
        ((hi[0], hi[1], lo[2]), (lo[0], hi[1], lo[2]), (lo[0], hi[1], hi[2]), (hi[0], hi[1], hi[2]), (0, 1, 0)),
        ((lo[0], lo[1], lo[2]), (hi[0], lo[1], lo[2]), (hi[0], lo[1], hi[2]), (lo[0], lo[1], hi[2]), (0, -1, 0)),
        ((lo[0], lo[1], hi[2]), (hi[0], lo[1], hi[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2]), (0, 0, 1)),
        ((lo[0], hi[1], lo[2]), (hi[0], hi[1], lo[2]), (hi[0], lo[1], lo[2]), (lo[0], lo[1], lo[2]), (0, 0, -1)),
    ]
    u0, v0, u1, v1 = uv
    for p0, p1, p2, p3, nrm in faces:
        nrm = tuple(float(c) * (1 if outward else -1) for c in nrm)
        corners = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
        idx = [mesh.vertex(tuple(float(c) for c in p), corner, nrm) for p, corner in zip((p0, p1, p2, p3), corners)]
        mesh.triangle(material, idx[0], idx[1], idx[2])
        mesh.triangle(material, idx[0], idx[2], idx[3])


def tapered(mesh, material, top, foot, z0, z1, uv, inside=False):
    """The four sides of a basket, a frustum of a box from the rim's size at z1 to the foot's at z0."""
    corners = []
    for (sx, sy) in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        corners.append(((sx * foot[0] / 2, sy * foot[1] / 2, z0), (sx * top[0] / 2, sy * top[1] / 2, z1)))
    u0, v0, u1, v1 = uv
    for k in range(4):
        (b0, t0), (b1, t1) = corners[k], corners[(k + 1) % 4]
        edge = np.array(t1) - np.array(t0)
        up = np.array(t0) - np.array(b0)
        n = unit(np.cross(edge, up))
        if inside:
            n = -n
        mid = (np.array(b0) + np.array(t0) + np.array(b1) + np.array(t1)) / 4
        if np.dot(n, mid[:2].tolist() + [0.]) < 0 and not inside:
            n = -n
        if inside and np.dot(n, mid[:2].tolist() + [0.]) > 0:
            n = -n
        idx = [mesh.vertex(tuple(float(c) for c in p), c, tuple(float(x) for x in n))
               for p, c in zip((b0, b1, t1, t0), ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))]
        mesh.triangle(material, idx[0], idx[1], idx[2])
        mesh.triangle(material, idx[0], idx[2], idx[3])


def basket(mesh):
    z1 = BASKET_TOP
    z0 = z1 - BASKET_HEIGHT
    wall = .06
    tapered(mesh, 'basket', BASKET, BASKET_FOOT, z0, z1, (.02, .02, .48, .98))
    inner = (BASKET[0] - 2 * wall, BASKET[1] - 2 * wall)
    inner_foot = (BASKET_FOOT[0] - 2 * wall, BASKET_FOOT[1] - 2 * wall)
    tapered(mesh, 'basket', inner, inner_foot, z0 + wall, z1, (.02, .02, .48, .98), inside=True)
    # the floor, and its underside
    box(mesh, 'basket', (-inner_foot[0] / 2, -inner_foot[1] / 2, z0), (inner_foot[0] / 2, inner_foot[1] / 2, z0 + wall), (.02, .02, .48, .98))
    # the rim, a padded leather cap over the walls' edges, in rope's brown
    rim = .1
    for sx in (-1, 1):
        box(mesh, 'basket', (sx * (BASKET[0] / 2 - rim / 2) - rim / 2, -BASKET[1] / 2, z1 - .02),
            (sx * (BASKET[0] / 2 - rim / 2) + rim / 2, BASKET[1] / 2, z1 + .06), (.52, .02, .72, .98))
    for sy in (-1, 1):
        box(mesh, 'basket', (-BASKET[0] / 2, sy * (BASKET[1] / 2 - rim / 2) - rim / 2, z1 - .02),
            (BASKET[0] / 2, sy * (BASKET[1] / 2 - rim / 2) + rim / 2, z1 + .06), (.52, .02, .72, .98))
    # sandbags hung along its sides, ballast the observer lets go
    for sy in (-1, 1):
        for x in (-.5, .5):
            y = sy * (BASKET[1] / 2 + .12)
            box(mesh, 'basket', (x - .17, y - .09, z1 - .55), (x + .17, y + .09, z1 - .2), (.88, .02, .99, .98))
    # the instrument board, and a map table across the observer's front
    box(mesh, 'basket', (BASKET[0] / 2 - .35, -.4, z1 - .1), (BASKET[0] / 2 - .1, .4, z1 + .3), (.52, .02, .72, .98))


def cables(mesh):
    """The suspension, eight cables from the belly's rope patches to the rim's corners, the four bridle
    lines under the basket, to the ring the tether is made fast to, and the ring."""
    z1 = BASKET_TOP + .06
    corners = [(BASKET[0] / 2 * sx, BASKET[1] / 2 * sy) for sx in (1, -1) for sy in (1, -1)]
    for cx, cy in corners:
        for x in PATCH_X:
            if (cx > 0) != (x > 0):
                continue
            side = 1 if cy > 0 else -1
            # phi counts from the top toward the left, so the belly's left, +y, is at 180 - angle
            anchor = surface_point(x, 180. - side * PATCH_ANGLE)
            frustum(mesh, 'basket', anchor - np.array([0., 0., .05]), (cx, cy, z1), .03, .03, 4, (.8, 0.), (.8, 1.))
    bottom = BASKET_TOP - BASKET_HEIGHT
    for cx, cy in corners:
        frustum(mesh, 'basket', (cx * BASKET_FOOT[0] / BASKET[0], cy * BASKET_FOOT[1] / BASKET[1], bottom), (0., 0., TETHER + .08), .025, .04, 4, (.8, 0.), (.8, 1.))
    # the ring, a small octagon of rope
    n = 10
    ring = []
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        ring.append(((.22 * math.cos(a0), .22 * math.sin(a0), TETHER), (.22 * math.cos(a1), .22 * math.sin(a1), TETHER)))
    for p0, p1 in ring:
        frustum(mesh, 'basket', p0, p1, .045, .045, 4, (.8, 0.), (.8, 1.))


def balloon(args):
    mesh = Mesh()
    envelope(mesh)
    fins(mesh)
    scoop(mesh)
    basket(mesh)
    cables(mesh)
    mesh.write(os.path.join(args.out, 'balloon.obj'), [
        'balloon.obj: a Caquot kite balloon, made for aces by scripts/aces/balloon.py, from nothing but arithmetic.',
        'Metres, +x the nose; the origin is the middle of the envelope, which is 28 m by 9 m; the basket hangs 9 m below it.',
    ])
    return mesh


# ---- the parachute ----

def parachute(args):
    mesh = Mesh()
    radius, height = 3.6, 2.9
    top = 10.
    rim_z = top - height
    gores = 12
    rings = 8
    phi = np.linspace(0., 2 * np.pi, gores * 2 + 1)
    pts = np.zeros((rings + 1, len(phi), 3))
    uvs = np.zeros((rings + 1, len(phi), 2))
    for i in range(rings + 1):
        t = i / rings
        a = t * math.pi / 2 * .93
        r = radius * math.sin(a)
        z = rim_z + height * math.cos(a) - (1 - math.cos(.93 * math.pi / 2)) * height * t
        for j, p in enumerate(phi):
            pts[i, j] = (r * math.cos(p), r * math.sin(p), z + .0)
            uvs[i, j] = (j / (len(phi) - 1), 1. - t)
    center = np.zeros((rings + 1, 3))
    center[:, 2] = rim_z - 1.
    n = grid_normals(pts, center)
    n[0] = (0., 0., 1.)
    mesh.surface('parachute', pts, uvs, n)
    # and its inside, so that it is seen from below
    mesh.surface('parachute', pts, uvs, -n)
    # the figure hangs from the shrouds, 6 m below the rim; it stands on z = 0
    harness = 1.9
    for k in range(12):
        a = 2 * math.pi * k / 12
        rim = np.array([radius * .96 * math.cos(a), radius * .96 * math.sin(a), rim_z + .02])
        frustum(mesh, 'parachute', rim, (0., 0., harness + .3), .012, .012, 4, (.9, 0.), (.9, 1.))
    # the figure: legs, a body, arms up to the lines, and a head
    box(mesh, 'parachute', (-.12, -.22, .0), (.12, -.04, .9), (.92, .02, .98, .5))
    box(mesh, 'parachute', (-.12, .04, .0), (.12, .22, .9), (.92, .02, .98, .5))
    box(mesh, 'parachute', (-.17, -.26, .85), (.17, .26, 1.6), (.92, .02, .98, .5))
    box(mesh, 'parachute', (-.05, -.31, 1.3), (.05, -.26, 1.9), (.92, .02, .98, .5))
    box(mesh, 'parachute', (-.05, .26, 1.3), (.05, .31, 1.9), (.92, .02, .98, .5))
    box(mesh, 'parachute', (-.11, -.11, 1.62), (.11, .11, 1.86), (.92, .52, .98, .98))
    mesh.write(os.path.join(args.out, 'parachute.obj'), [
        'parachute.obj: an observer under a parachute, made for aces by scripts/aces/balloon.py.',
        'Metres, 10 m tall; the origin is at the figure\'s feet.',
    ])
    return mesh


# ---- textures ----

def noise(rng, h, w, cells_y, cells_x):
    small = rng.random((cells_y, cells_x)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8), 'L').resize((w, h), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255


def fractal(rng, h, w, cells_y, cells_x, octaves=4):
    out, amp, total = np.zeros((h, w), np.float32), 1., 0.
    for o in range(octaves):
        out += amp * noise(rng, h, w, cells_y * 2 ** o, cells_x * 2 ** o)
        total += amp
        amp *= .5
    return out / total


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a * (1 - t[..., None]) + b * t[..., None]


def save(rgb, path):
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + .5).astype(np.uint8), 'RGB').save(path, optimize=True)


# The marks, as the sides carried them on the flanks of their balloons: where along the envelope, in
# metres from the middle, and how wide, in metres.
MARK_X = 2.
MARK_DIAMETER = 5.4


def roundel_alpha(u, v):
    """The British roundel at (u, v) in -1..1: its blue, white and red rings, as the RFC painted them."""
    r = np.hypot(u, v)
    return np.where(r > 1., -1, np.where(r > .66, 0, np.where(r > .33, 1, 2)))


def cross_alpha(u, v):
    """The Iron Cross, a cross pattee, in black with a white border: 0 outside, 1 its border, 2 its black."""
    def inside(grow, reach):
        a, b = .22 + grow, .52 + grow
        x, y = np.abs(u), np.abs(v)
        arm = np.minimum((x <= reach) & (y <= a + (b - a) * x / reach), (y <= reach) & (x <= a + (b - a) * y / reach))
        horiz = (x <= reach) & (y <= a + (b - a) * x / reach)
        vert = (y <= reach) & (x <= a + (b - a) * y / reach)
        return horiz | vert
    return np.where(inside(0., .88), 2, np.where(inside(.1, 1.), 1, 0))


def paint_mark(rgb, grain, livery, size, ss=3):
    """Paints the livery's mark on both flanks of the envelope, supersampled for a clean edge."""
    h = w = size
    # pixels per metre across the flank, where the envelope is fullest there, and along it
    circumference = 2 * math.pi * float(profile(np.array(MARK_X)))
    per_m_u = w / circumference
    per_m_v = h / LENGTH
    half_u, half_v = MARK_DIAMETER / 2 * per_m_u, MARK_DIAMETER / 2 * per_m_v
    v0 = (NOSE - MARK_X) / LENGTH * h
    colours = {
        'team1': [None, np.array([.93, .92, .88]), np.array([.62, .08, .08])],
        'team2': [None, np.array([.90, .89, .84]), np.array([.07, .07, .07])],
    }
    rings = {'team1': np.array([.08, .18, .5]), 'team2': None}
    for cu in (.25, .75):
        x0, x1 = int(cu * w - half_u) - 2, int(cu * w + half_u) + 2
        y0, y1 = int(v0 - half_v) - 2, int(v0 + half_v) + 2
        ys, xs = np.mgrid[y0 * ss:y1 * ss, x0 * ss:x1 * ss].astype(np.float32)
        u = ((xs + .5) / ss - cu * w) / half_u
        v = ((ys + .5) / ss - v0) / half_v
        if livery == 'team1':
            band = roundel_alpha(u, v)
            colour = np.zeros(band.shape + (3,), np.float32)
            colour[band == 0] = rings['team1']
            colour[band == 1] = colours['team1'][1]
            colour[band == 2] = colours['team1'][2]
            cover = (band >= 0).astype(np.float32)
        else:
            band = cross_alpha(u, v)
            colour = np.zeros(band.shape + (3,), np.float32)
            colour[band == 1] = colours['team2'][1]
            colour[band == 2] = colours['team2'][2]
            cover = (band > 0).astype(np.float32)
        n = y1 - y0
        m = x1 - x0
        colour = colour.reshape(n, ss, m, ss, 3).mean(axis=(1, 3))
        cover = cover.reshape(n, ss, m, ss).mean(axis=(1, 3))
        region = rgb[y0:y1, x0:x1]
        paint = colour * (.9 + .1 * grain[y0:y1, x0:x1, None])
        # a cover of a fraction is an edge: the colour is the mean of what is painted, so un-premultiply
        paint = paint / np.maximum(cover[..., None], 1e-3)
        rgb[y0:y1, x0:x1] = region * (1 - cover[..., None]) + np.minimum(paint, 1.) * cover[..., None]


def envelope_texture(size, out, livery=None):
    """The fabric, and the height of its weave and seams, for its normal map. With a livery, `team1` or
    `team2`, the envelope as that side's balloons wore it, and written beside it, as envelope_<livery>.png."""
    rng = np.random.default_rng(1918)
    h = w = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    U, V = (x + .5) / w, (y + .5) / h   # V is 0 at the nose and 1 at the tail

    mottle = fractal(rng, h, w, 4, 4, 5)
    streak = fractal(rng, h, w, 2, 96, 3)
    grain = noise(rng, h, w, h // 3, w // 3)
    weave = (np.sin(x * 2 * np.pi / 4) * np.sin(y * 2 * np.pi / 4)) * .5 + .5

    gores = 24
    gore = np.floor(U * gores).astype(int)
    across = (U * gores) % 1.            # 0..1 across a gore
    per_gore = rng.uniform(-.045, .045, gores)
    tone = per_gore[gore % gores]

    rgb = np.ones((h, w, 3), np.float32) * FABRIC
    rgb *= (1 + tone)[..., None]
    rgb *= (.85 + .3 * mottle)[..., None]
    rgb *= (.93 + .14 * streak)[..., None]
    rgb *= (.96 + .05 * grain + .025 * weave)[..., None]

    # the belly, in the shade of the rest and dirtier, the top bleached by the sun
    belly = 1 - np.abs(U - .5) * 2        # 1 at the bottom, 0 at the top
    rgb *= (1 - .17 * smooth(.2, 1., belly))[..., None]
    rgb = mix(rgb, rgb * np.array([1.08, 1.07, 1.04]), smooth(.6, 1., 1 - belly) * .7)
    # soot and oil weep from the tail and nose
    rgb *= (1 - .12 * smooth(.88, 1., V))[..., None]

    height = weave * .15 + grain * .08

    # a gore's own seam, taped: a dark line, between lighter strips of tape either side of it
    seam_px = 1.0 / gores * w
    d = np.minimum(across, 1 - across) * seam_px          # distance from the seam, in pixels
    tape = smooth(7., 4., d)
    line = smooth(1.8, .6, d)
    rgb = mix(rgb, np.minimum(rgb * 1.1 + .02, 1), tape * .7)
    rgb = mix(rgb, SEAM * (.9 + .2 * grain[..., None]), line * .8)
    height += tape * .5 - line * .8

    # the lengths a gore is made of are joined across it, at a spacing of its own
    for g in range(gores):
        offset = rng.uniform(0, .1)
        for k in range(8):
            v0 = offset + k * .13
            if v0 > 1:
                break
            band = (gore == g)
            dy = np.abs(V - v0) * h
            join = smooth(5., 3., dy) * band
            hard = smooth(1.5, .5, dy) * band
            rgb = mix(rgb, np.minimum(rgb * 1.08 + .02, 1), join * .5)
            rgb = mix(rgb, SEAM * .95, hard * .7)
            height += join * .4 - hard * .6

    # the rope patches the suspension is sewn to, on the belly: dark, stitched about, and tabbed
    for (px, angle) in patches():
        pv = (NOSE - px) / LENGTH
        pu = (angle % 360.) / 360.
        du, dv = (U - pu) * w, (V - pv) * h
        half_u, half_v = .02 * w, .024 * h
        inside = (np.abs(du) < half_u) & (np.abs(dv) < half_v)
        edge = np.minimum(half_u - np.abs(du), half_v - np.abs(dv))
        patch = smooth(0., 2., edge) * inside
        stitch = (np.abs(edge - 7.) < 1.2) & inside & (((du + dv) % 12) < 7)
        base = ROPE * (.85 + .3 * grain[..., None])
        rgb = mix(rgb, base, patch * .93)
        rgb = mix(rgb, np.array([.62, .57, .46]), stitch * .8)
        # a tab sewn to the patch, running to the cable
        height += patch * .35 - stitch * .3

    # smooth, brighter where light grazes: the pressure that holds the envelope round
    rgb = np.clip(rgb, 0., 1.)
    if livery:
        paint_mark(rgb, grain, livery, size)
        save(np.clip(rgb, 0., 1.), os.path.join(out, 'envelope_%s.png' % livery))
        return
    save(rgb, os.path.join(out, 'envelope.png'))

    # the normal map: the height's slope, in tangent space
    height = np.asarray(Image.fromarray((np.clip(height, 0, 2) / 2 * 255).astype(np.uint8)).filter(__import__('PIL.ImageFilter', fromlist=['x']).GaussianBlur(.6)), np.float32) / 255 * 2
    dx = np.gradient(height, axis=1)
    dy_ = np.gradient(height, axis=0)
    nrm = np.stack([-dx * 3.5, dy_ * 3.5, np.ones_like(height)], -1)
    nrm = nrm / np.linalg.norm(nrm, axis=-1, keepdims=True)
    Image.fromarray((np.clip(nrm * .5 + .5, 0, 1) * 255 + .5).astype(np.uint8), 'RGB').save(os.path.join(out, 'envelope_norm.jpg'), quality=92)


def basket_texture(out, size=512):
    rng = np.random.default_rng(1917)
    h = w = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    U, V = (x + .5) / w, (y + .5) / h
    grain = noise(rng, h, w, h // 2, w // 2)
    mottle = fractal(rng, h, w, 6, 6, 3)
    rgb = np.ones((h, w, 3), np.float32) * np.array([.4, .3, .2])

    # wicker, on the left: a basket weave of withies, over and under, across 0 to .5
    cell = 16
    wx, wy = x / cell, y / cell
    check = ((np.floor(wx) + np.floor(wy)) % 2) > 0
    along = np.where(check, (wx % 1), (wy % 1))
    rod = np.sin(np.pi * along) ** .6
    wick = WICKER * (.55 + .5 * rod[..., None]) * (.82 + .3 * mottle[..., None]) * (.93 + .12 * grain[..., None])
    left = U < .5
    rgb = np.where(left[..., None], wick, rgb)

    # the rim's leather, .5 to .75
    leather = np.array([.30, .20, .12]) * (.85 + .3 * mottle[..., None]) * (.95 + .08 * grain[..., None])
    mid = (U >= .5) & (U < .75)
    rgb = np.where(mid[..., None], leather, rgb)

    # sandbags' canvas, .75 to 1: a coarse weave, stitched at the mouth, and rope, a laid strand, at .8
    canvas = np.array([.52, .46, .34]) * (.86 + .16 * grain[..., None]) * (.9 + .15 * mottle[..., None])
    canvas = canvas * (.94 + .06 * (np.sin(x * .8) * np.sin(y * .8))[..., None])
    right = U >= .85
    rgb = np.where(right[..., None], canvas, rgb)
    rope = (U >= .75) & (U < .85)
    strand = .6 + .4 * np.sin((y / 7 + x / 3) * 1.0)
    cord = np.array([.33, .26, .17]) * strand[..., None] * (.9 + .15 * grain[..., None])
    rgb = np.where(rope[..., None], cord, rgb)
    save(rgb, os.path.join(out, 'basket.png'))


def parachute_texture(out, size=256):
    rng = np.random.default_rng(1914)
    h = w = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    U, V = (x + .5) / w, (y + .5) / h
    grain = noise(rng, h, w, h // 2, w // 2)
    silk = np.array([.86, .83, .74])
    gore = np.floor(U * 12).astype(int)
    tone = np.where(gore % 2 == 0, 1., .88)
    rgb = np.ones((h, w, 3), np.float32) * silk * tone[..., None] * (.94 + .1 * grain[..., None])
    across = (U * 12) % 1.
    seam = np.minimum(across, 1 - across) * w / 12 < 1.3
    rgb = np.where(seam[..., None], rgb * .7, rgb)
    # the figure's cloth, on the right: khaki
    cloth = np.array([.34, .31, .20]) * (.85 + .25 * grain[..., None])
    rgb = np.where((U > .9)[..., None], cloth, rgb)
    # the head's strip, flesh and helmet, the lower of U > .9 in V
    flesh = np.array([.62, .45, .35])
    rgb = np.where(((U > .9) & (V > .5))[..., None], np.where((V > .75)[..., None], flesh, np.array([.20, .16, .10])), rgb)
    save(rgb, os.path.join(out, 'parachute.png'))


# The sides' liveries, which the game selects by a balloon's class: a skin for each that dresses the
# envelope in its own texture, which carries the mark on both flanks.
LIVERIES = {
    'team1': "The Entente's: the British roundel, blue, white and red, on each flank.",
    'team2': "The Central Powers': the Iron Cross, a black cross pattee with a white border, on each flank.",
}

MATERIALS = {
    'envelope': '{\n\tdiffusemap mapobjects/balloon/envelope\n\tnormalmap mapobjects/balloon/envelope_norm\n\troughness 0.6\n\thardness 0\n\tspecularity 0.163265\n}\n',
    'envelope_team1': '{\n\tdiffusemap mapobjects/balloon/envelope_team1\n\tnormalmap mapobjects/balloon/envelope_norm\n\troughness 0.6\n\thardness 0\n\tspecularity 0.163265\n}\n',
    'envelope_team2': '{\n\tdiffusemap mapobjects/balloon/envelope_team2\n\tnormalmap mapobjects/balloon/envelope_norm\n\troughness 0.6\n\thardness 0\n\tspecularity 0.163265\n}\n',
    'basket': '{\n\tdiffusemap mapobjects/balloon/basket\n\troughness 0\n\thardness 0\n\tspecularity 0.163265\n}\n',
    'parachute': '{\n\tdiffusemap mapobjects/balloon/parachute\n\troughness 0\n\thardness 0\n\tspecularity 0.163265\n}\n',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--out', default=OUT)
    parser.add_argument('--size', type=int, default=2048)
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)

    b, p = balloon(args), parachute(args)
    envelope_texture(args.size, args.out)
    for livery in LIVERIES:
        envelope_texture(args.size, args.out, livery)
        with open(os.path.join(args.out, livery + '.skin'), 'w') as f:
            f.write('# %s\n%s/envelope,%s/envelope_%s\n' % (LIVERIES[livery], MATERIAL, MATERIAL, livery))
    basket_texture(args.out)
    parachute_texture(args.out)
    for name, text in MATERIALS.items():
        with open(os.path.join(args.out, name + '.mat'), 'w') as f:
            f.write(text)
    print('balloon.obj: %d vertices, %d triangles' % (len(b.v), b.triangles()))
    print('parachute.obj: %d vertices, %d triangles' % (len(p.v), p.triangles()))


if __name__ == '__main__':
    main()
