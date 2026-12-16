#!/usr/bin/env python3
"""Converts FlightGear's airport windsock to aces' models/mapobjects/windsock/, a part to an OBJ, so that
the client game can turn each, and paints it anew: a sock of canvas dyed in red-orange and white stripes,
weathered and a little dirty, on an iron hoop, atop a creosoted wooden pole.

    windsock.py [--source DIR] [--out DIR] [--size PIXELS]

The source is Erik Hofman's 2016 rebuild of FlightGear's windsock, windsock.ac in SOURCE (see its
SOURCE.txt). Its parts are base_pole and pivot_pole, the pole and the spar above it; frame, the hoop and
the cage that holds the sock's mouth open; and the sock, in six segments named for the wind speeds that
fill them, 2.5kt at the mouth to 15kt at the tail. Every polygon of them is kept, and nothing is
decimated. Its texture, the ICAO red and white stripe, is not used, but the stripe is painted anew.

Units are metres, and the parts are written in the windsock's own axes, the game's: the origin is the
foot of the pole, on the ground, +z up, and the sock streams along +x, straight out, as it does in a
wind of 15 knots or more. AC3D's frame is y up, with the sock along -z: a point (x, y, z) there is
(-z, -x, y) here, about the pole's axis, which is a rotation and turns no face inside out. The OBJ is
written v X Z Y, as the engine reads it, each face counterclockwise in the file's own axes (as
acview.py and balloon.py have it).

  pole.obj     the pole, which stands still: base_pole, and pivot_pole, the spar above it. base_pole's
               top, which AC3D leaves open, is capped.
  frame.obj    the hoop, the cage and the fork that carry the sock's mouth, which turn about the pole
               with the wind. AC3D draws them as lines, which the engine cannot: each is a tube of iron
               here, 3 cm thick for the rings and the fork and 2.2 cm for the cage's struts, with two
               collars about the spar that the fork's ends turn on. A line has no thickness, and the
               cage's lie just inside the sock, so the tubes behind the mouth are drawn in toward its
               axis, by a centimetre or less, to stay inside the sock's flat faces.
  sock0.obj    the sock's mouth, 2.5kt, which the cage holds open, and which turns with the frame.
  sock1-5.obj  5kt, 7.5kt, 10kt, 12.5kt and 15kt, each of which the client game bends down about its
               hinge, at the top of the ring it shares with the segment before it, as the wind fails.

The sock is open, and seen from inside through its mouth, so each of its faces is written facing both
ways; the rest face outward. Normals are smooth across the sock, the tubes and the pole's sides, and
sharp at the pole's caps. The hinges are printed: the client game holds them as CG_WINDSOCK_HINGES in
src/cgame/aces/cg_parts.h, in the quetoo repository, and so must agree with them.

Each part takes UVs of its own. The sock's are its surface unrolled: u along it, 0 at the mouth and 1 at
the tail, and v around it, by arc length, 0.5 along its top and its seam along its bottom, so that its
canvas keeps one density of texels. The pole's are cylindrical, u around it and v down it, from the
spar's top to the pole's foot, so that the texture is the whole pole, the spar the top of it. The
tubes' are u around and v along them, every 50 cm.

Three materials, painted here from noise, with no outside image:
  canvas  SIZE by SIZE / 2: canvas dyed in five bands, red-orange at the mouth and the tail and white
          between, as ICAO's windsocks are, which is far easier to find from the air than a WWI
          aerodrome's more usual plain canvas. Its panels are sewn at the hinges and along its bottom,
          bound with leather and laced to the hoop at its mouth and hemmed at its tail, bleached on
          top, grubby beneath and toward the tail, and patched; with a normal map of its weave, seams,
          stitching and creases.
  pole    512 by 2048: creosoted timber, near black and weathering to grey-brown, its grain, its
          checks and its knots, an iron band where the spar enters the pole, and earth splashed up
          its foot; with a normal map.
  iron    256 by 256: iron painted black, chipped to rust.

Needs numpy and Pillow; it reads windsock.ac with ac2obj.py, beside it.
"""
import argparse, collections, importlib.util, math, os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(DATA, 'target', 'aces', 'models', 'mapobjects', 'windsock')
SOURCE = os.path.expanduser('~/Coding/aces-sources/windsock')
MATERIAL = 'mapobjects/windsock'

spec = importlib.util.spec_from_file_location('ac2obj', os.path.join(HERE, 'ac2obj.py'))
ac2obj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac2obj)

# the sock's segments, from the mouth to the tail, by their names in windsock.ac
SEGMENTS = ('2.5kt', '5kt', '7.5kt', '10kt', '12.5kt', '15kt')

# the pole's sides are smooth, but its caps are not
POLE_CREASE = 45.

# the tubes the frame's lines become: their radii, in metres, and their sides; and the collars about the
# spar that the fork's ends turn on, their outer radius and height
RING_RADIUS = .015
STRUT_RADIUS = .011
FORK_RADIUS = .015
STRUT_POINTS = 8
CAGE_CLEARANCE = .003
TUBE_SIDES = 8
COLLAR_RADIUS = .095
COLLAR_HEIGHT = .07
COLLAR_SIDES = 16

# the length of a tube that one repeat of the iron covers, and the height of the pole the texture covers
TUBE_REPEAT = .5

LINEN = np.array([.74, .70, .60])
BLEACHED = np.array([.83, .81, .75])
WHITE = np.array([.86, .85, .80])
DYE = np.array([.85, .25, .08])
FADED = np.array([.92, .48, .32])
STRIPES = 5
GRIME = np.array([.42, .38, .31])
THREAD = np.array([.55, .52, .45])
LEATHER = np.array([.30, .21, .13])
ROPE = np.array([.52, .45, .33])
CREOSOTE = np.array([.15, .105, .07])
WEATHERED = np.array([.33, .29, .24])
EARTH = np.array([.27, .22, .16])
IRON = np.array([.085, .085, .08])
RUST = np.array([.36, .19, .09])


def fail(msg):
    sys.exit('windsock: ' + msg)


# ---------------------------------------------------------------------------------------------------
# Geometry, in the windsock's axes

def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def placed(world):
    """Each object by name: the object, and its vertices placed in the file's frame by its loc and its
    parents'."""
    out = {}

    def visit(o, offset):
        m = ac2obj.compose(offset, o)
        out[o.name] = (o, [ac2obj.apply(m, v) for v in o.verts])
        for kid in o.kids:
            visit(kid, m)

    visit(world, (0., 0., 0.))
    return out


class Frame:
    """AC3D's frame (x, y up, z) to the windsock's (-z, -x, y), about the pole's axis."""

    def __init__(self, axis_x, axis_z):
        self.x, self.z = axis_x, axis_z

    def __call__(self, p):
        return (-(p[2] - self.z), -(p[0] - self.x), p[1])


def polygons(obj, verts, frame):
    """The object's polygons, in the windsock's axes, as (points, smooth, two-sided). Lines are left for
    tubes()."""
    out = []
    for flags, mat, refs in obj.surfs:
        if flags & 0xF:
            continue
        pts = [frame(verts[r[0]]) for r in refs]
        out.append((pts, bool(flags & 0x10), bool(flags & 0x20)))
    return out


def lines(obj, verts, frame):
    """The object's lines, in the windsock's axes, as (points, closed)."""
    return [([frame(verts[r[0]]) for r in refs], (flags & 0xF) == 1) for flags, mat, refs in obj.surfs if flags & 0xF]


def triangles(pts):
    """A polygon's triangles, counterclockwise about its normal, as AC3D winds its front."""
    normal = ac2obj.newell(pts)
    if ac2obj.dot(normal, normal) < 1e-24:
        return []
    return [(pts[a], pts[b], pts[c]) for a, b, c in ac2obj.triangulate(pts, ac2obj.normalize(normal))]


def unwrap(angles):
    """Angles of a triangle's corners, in radians, made continuous across the seam at +/-pi: a corner on
    the seam takes the side of the others, and a triangle across it is carried past pi."""
    angles = list(angles)
    off = [a for a in angles if abs(abs(a) - math.pi) > 1e-4]
    side = 1. if not off or sum(off) >= 0 else -1.
    angles = [side * math.pi if abs(abs(a) - math.pi) <= 1e-4 else a for a in angles]
    if max(angles) - min(angles) > math.pi:
        angles = [a + 2 * math.pi if a < 0 else a for a in angles]
    return angles


class Sock:
    """The sock's shape, from its rings: where its axis runs, and its radius along it."""

    def __init__(self, parts):
        rings = collections.defaultdict(list)
        for name in SEGMENTS:
            for pts, smooth, two in parts[name]:
                for p in pts:
                    rings[round(p[0], 3)].append(p)
        self.xs = sorted(rings)
        self.height = float(np.mean([p[2] for x in self.xs for p in rings[x]]))
        self.radii = [max(math.hypot(p[1], p[2] - self.height) for p in rings[x]) for x in self.xs]
        self.tops = [max(p[2] for p in rings[x]) for x in self.xs]
        self.mouth, self.tail = self.xs[0], self.xs[-1]
        self.circumference = 2 * math.pi * self.radii[0]
        self.sides = len({(round(p[1], 3), round(p[2], 3)) for p in rings[self.mouth]})

    def radius(self, x):
        return np.interp(x, self.xs, self.radii)

    def inside(self, points, radius):
        """The points of a tube of the radius, behind the sock's mouth, drawn in toward its axis as far as
        keeps the tube inside the sock's flat faces, which lie within its rings' radius by the cosine
        of half a side. FlightGear draws the cage as lines, which have no thickness."""
        out = []
        for p in points:
            r = math.hypot(p[1], p[2] - self.height)
            if p[0] > self.mouth + 1e-3 and r > 0:
                limit = float(self.radius(p[0])) * math.cos(math.pi / self.sides) - radius - CAGE_CLEARANCE
                if r > limit:
                    k = limit / r
                    p = (p[0], p[1] * k, self.height + (p[2] - self.height) * k)
            out.append(p)
        return out

    def uvs(self, tri):
        """The corners' UVs: u along the sock, from the mouth, and v around it, by arc length from its
        top at the mouth's scale, so that v spans 0 to 1 there and less toward the tail."""
        phi = unwrap(math.atan2(p[1], p[2] - self.height) for p in tri)
        out = []
        for p, a in zip(tri, phi):
            r = math.hypot(p[1], p[2] - self.height)
            out.append(((p[0] - self.mouth) / (self.tail - self.mouth), .5 + r * a / self.circumference))
        return out


class Pole:
    """The pole's UVs: u around it, and v down it, from the spar's top to the pole's foot."""

    def __init__(self, top, foot):
        self.top, self.foot = top, foot

    def uvs(self, tri):
        """The corners' UVs. A cap's middle, on the axis, takes the angle of the corners beside it."""
        angles = [math.atan2(p[1], p[0]) if math.hypot(p[0], p[1]) > 1e-4 else None for p in tri]
        known = [a for a in angles if a is not None]
        angles = unwrap(a if a is not None else known[0] for a in angles)
        us = [a / (2 * math.pi) for a in angles]
        if min(us) < 0:
            us = [u + 1. for u in us]
        return [(u, 1. - (self.top - p[2]) / (self.top - self.foot)) for p, u in zip(tri, us)]


def finish(tris, uvs, smooth, two_sided, crease, stats):
    """Triangles with normals, as ac2obj.py finishes them, from triangles and their corners' UVs."""
    return ac2obj.finish([(list(t), list(uv)) for t, uv in zip(tris, uvs)], smooth, two_sided, crease, stats)


def tube(points, radius, closed, sides=TUBE_SIDES):
    """A tube along a polyline, mitred at its corners, capped at its ends if it is open, as triangles
    (positions, uvs, normals) facing outward."""
    P = [np.array(p, float) for p in points]
    if closed and np.linalg.norm(P[0] - P[-1]) < 1e-6:
        P = P[:-1]
    n = len(P)
    segs = [unit(P[(i + 1) % n] - P[i]) for i in range(n if closed else n - 1)]
    tangents, scales = [], []
    for i in range(n):
        if closed:
            a, b = segs[i - 1], segs[i]
        else:
            a, b = segs[max(i - 1, 0)], segs[min(i, n - 2)]
        t = unit(a + b)
        tangents.append(t)
        scales.append(1. / max(float(np.dot(t, b)), .5))
    # a normal carried along the tube, turned as little as it can be from each section to the next
    t0 = tangents[0]
    seed = np.array([0., 0., 1.]) if abs(t0[2]) < .9 else np.array([1., 0., 0.])
    normals = [unit(seed - t0 * np.dot(seed, t0))]
    for t in tangents[1:]:
        normals.append(unit(normals[-1] - t * np.dot(normals[-1], t)))
    lengths = [0.]
    for i in range(1, n + (1 if closed else 0)):
        lengths.append(lengths[-1] + float(np.linalg.norm(P[i % n] - P[i - 1])))
    rings = []
    for i in range(n + (1 if closed else 0)):
        k = i % n
        N, T = normals[k], tangents[k]
        if closed and i == n:
            N = normals[0]
        B = np.cross(T, N)
        ring = []
        for j in range(sides + 1):
            a = 2 * math.pi * j / sides
            d = math.cos(a) * N + math.sin(a) * B
            ring.append((tuple(P[k] + radius * scales[k] * d), (j / sides, lengths[i] / TUBE_REPEAT), tuple(d)))
        rings.append(ring)
    out = []
    for i in range(len(rings) - 1):
        for j in range(sides):
            a, b, c, d = rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]
            for tri in ((a, b, c), (a, c, d)):
                out.append(oriented(tri))
    if not closed:
        for ring, sign in ((rings[0], -1.), (rings[-1], 1.)):
            centre = np.mean([np.array(p) for p, uv, nm in ring[:-1]], axis=0)
            normal = tuple(sign * tangents[0 if sign < 0 else -1])
            for j in range(sides):
                p0, p1 = ring[j][0], ring[j + 1][0]
                tri = ((tuple(centre), (.5, 0.), normal), (p0, (j / sides, 0.), normal), (p1, ((j + 1) / sides, 0.), normal))
                out.append(oriented(tri))
    return out


def oriented(tri):
    """A triangle of (position, uv, normal) corners, wound counterclockwise about its corners' normals."""
    (pa, ua, na), (pb, ub, nb), (pc, uc, nc) = tri
    cross = np.cross(np.subtract(pb, pa), np.subtract(pc, pa))
    if np.dot(cross, np.add(np.add(na, nb), nc)) < 0:
        (pb, ub, nb), (pc, uc, nc) = (pc, uc, nc), (pb, ub, nb)
    return [pa, pb, pc], [ua, ub, uc], [na, nb, nc]


def collar(z, inner):
    """A collar about the spar at the height z: an iron ring that the fork turns on, as triangles."""
    out = []
    z0, z1 = z - COLLAR_HEIGHT / 2, z + COLLAR_HEIGHT / 2
    for j in range(COLLAR_SIDES):
        a0, a1 = 2 * math.pi * j / COLLAR_SIDES, 2 * math.pi * (j + 1) / COLLAR_SIDES
        d0, d1 = (math.cos(a0), math.sin(a0), 0.), (math.cos(a1), math.sin(a1), 0.)
        o0 = (COLLAR_RADIUS * d0[0], COLLAR_RADIUS * d0[1])
        o1 = (COLLAR_RADIUS * d1[0], COLLAR_RADIUS * d1[1])
        i0 = (inner * d0[0], inner * d0[1])
        i1 = (inner * d1[0], inner * d1[1])
        u0, u1 = j / COLLAR_SIDES, (j + 1) / COLLAR_SIDES
        side = [((o0[0], o0[1], z0), (u0, 0.), d0), ((o1[0], o1[1], z0), (u1, 0.), d1),
                ((o1[0], o1[1], z1), (u1, .14), d1), ((o0[0], o0[1], z1), (u0, .14), d0)]
        out += [oriented((side[0], side[1], side[2])), oriented((side[0], side[2], side[3]))]
        for zz, up in ((z1, 1.), (z0, -1.)):
            n = (0., 0., up)
            ring = [((o0[0], o0[1], zz), (u0, .2), n), ((o1[0], o1[1], zz), (u1, .2), n),
                    ((i1[0], i1[1], zz), (u1, .25), n), ((i0[0], i0[1], zz), (u0, .25), n)]
            out += [oriented((ring[0], ring[1], ring[2])), oriented((ring[0], ring[2], ring[3]))]
    return out


def cap(top_ring):
    """A flat cap over an open ring of points at its top, facing up, as triangles (positions only)."""
    centre = tuple(np.mean(np.array(top_ring), axis=0))
    ring = sorted(top_ring, key=lambda p: math.atan2(p[1] - centre[1], p[0] - centre[0]))
    return [(centre, ring[k], ring[(k + 1) % len(ring)]) for k in range(len(ring))]


# ---------------------------------------------------------------------------------------------------
# OBJ

def write_obj(path, comment, groups):
    """Writes the groups, {material: [(positions, uvs, normals)]} in the windsock's axes, as v X Z Y: the
    write mirrors, so each face's winding is reversed to stay counterclockwise in the file's axes."""
    v, vt, vn, faces = {}, {}, {}, []
    for material in sorted(groups):
        faces.append('usemtl %s/%s' % (MATERIAL, material))
        for ps, uvs, ns in groups[material]:
            corner = []
            for k in (0, 2, 1):
                p, uv, n = ps[k], uvs[k], unit(ns[k])
                a = v.setdefault('%.5f %.5f %.5f' % (p[0], p[2], p[1]), len(v) + 1)
                b = vt.setdefault('%.5f %.5f' % (uv[0], uv[1]), len(vt) + 1)
                c = vn.setdefault('%.5f %.5f %.5f' % (n[0], n[2], n[1]), len(vn) + 1)
                corner.append('%d/%d/%d' % (a, b, c))
            faces.append('f ' + ' '.join(corner))
    text = ['# ' + line for line in comment] + ['v ' + k for k in v] + ['vt ' + k for k in vt] + \
           ['vn ' + k for k in vn] + faces
    with open(path, 'w') as f:
        f.write('\n'.join(t.replace('-0.00000', '0.00000') for t in text) + '\n')
    return sum(len(t) for t in groups.values())


def check_obj(path):
    """Reads the OBJ back as the engine does, and proves it: every corner has its position, UV and
    normal, and every face is wound counterclockwise about its normals in the file's axes. Returns the
    bounds in the file's axes (y up) and the count of triangles."""
    v, vt, vn, tris = [], [], [], 0
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for line in open(path):
        t = line.split()
        if not t:
            continue
        if t[0] == 'v':
            p = tuple(float(x) for x in t[1:4])
            v.append(p)
            lo = [min(lo[k], p[k]) for k in range(3)]
            hi = [max(hi[k], p[k]) for k in range(3)]
        elif t[0] == 'vt':
            vt.append(tuple(float(x) for x in t[1:3]))
        elif t[0] == 'vn':
            vn.append(tuple(float(x) for x in t[1:4]))
        elif t[0] == 'f':
            idx = [tuple(int(x) for x in c.split('/')) for c in t[1:]]
            if len(idx) != 3 or any(len(i) != 3 or 0 in i for i in idx):
                fail('%s: a face is not a triangle of v/vt/vn' % path)
            a, b, c = (np.array(v[i[0] - 1]) for i in idx)
            n = sum(np.array(vn[i[2] - 1]) for i in idx)
            if np.dot(np.cross(b - a, c - a), n) <= 0:
                fail('%s: a face is wound against its normals' % path)
            tris += 1
    return lo, hi, tris


# ---------------------------------------------------------------------------------------------------
# Textures

def fft_noise(rng, h, w, scale_y, scale_x):
    """Noise that tiles both ways, of features about scale_y by scale_x pixels, in 0 to 1."""
    white = rng.standard_normal((h, w))
    fy = np.fft.fftfreq(h)[:, None] * scale_y
    fx = np.fft.fftfreq(w)[None, :] * scale_x
    out = np.real(np.fft.ifft2(np.fft.fft2(white) * np.exp(-(fx * fx + fy * fy) * 4.)))
    out -= out.min()
    return out / max(out.max(), 1e-9)


def fractal(rng, h, w, scale_y, scale_x, octaves=4):
    out, amp, total = np.zeros((h, w)), 1., 0.
    for o in range(octaves):
        out += amp * fft_noise(rng, h, w, scale_y / 2 ** o, scale_x / 2 ** o)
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


def save_normals(height, strength_x, strength_y, path):
    """A tangent-space normal map of the height, as balloon.py makes the envelope's: x along u, and y
    along v, which runs up the image as the rows run down it."""
    dx = np.gradient(height, axis=1) * strength_x
    dy = np.gradient(height, axis=0) * strength_y
    n = np.stack([-dx, dy, np.ones_like(height)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((np.clip(n * .5 + .5, 0, 1) * 255 + .5).astype(np.uint8), 'RGB').save(path, quality=92)


def stitches(along, across, pitch, width):
    """A row of stitches: along and across a seam, in pixels, every pitch pixels, width pixels across."""
    dash = ((along % pitch) / pitch) < .6
    return dash * smooth(width, width * .3, np.abs(across))


def canvas_texture(sock, size, out):
    """The sock's canvas, in its unrolled UVs: u along it, v around it, the top at the middle row."""
    rng = np.random.default_rng(1916)
    w, h = size, size // 2
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    U, V = (x + .5) / w, (y + .5) / h
    X = sock.mouth + U * (sock.tail - sock.mouth)                 # metres along the sock
    S = (.5 - V) * sock.circumference                             # metres around it from the top
    R = sock.radius(X)
    # the angle around from the top: beyond the fan's edges, where only a face across the seam reaches,
    # it carries on around, past the seam
    phi = (S / R + math.pi) % (2 * math.pi) - math.pi
    top = np.cos(phi)                                             # 1 on top, -1 beneath
    ppm_x, ppm_s = w / (sock.tail - sock.mouth), h / sock.circumference

    mottle = fractal(rng, h, w, h / 3, w / 5, 5)
    blotch = fractal(rng, h, w, h / 6, w / 10, 3)
    streak = fractal(rng, h, w, h / 40, w / 3, 3)                 # long, along the sock
    grain = fft_noise(rng, h, w, 2.5, 2.5)
    weave = (np.sin(x * 2 * np.pi / 3.) * np.sin(y * 2 * np.pi / 3.)) * .5 + .5
    warp = fft_noise(rng, h, w, 1.5, 60.)                         # threads of the warp, uneven
    weft = fft_noise(rng, h, w, 60., 1.5)

    # dyed in STRIPES bands, red-orange and white, red-orange at the mouth and the tail, the stripe that
    # ICAO's windsocks and FlightGear's wear, so that it is seen from the air: the mouth's segment and the
    # tail's are each a band, and the length between them is divided evenly among the rest, which makes
    # them all much of a length; each band's edge is a pixel wide
    first = (sock.hinge_xs[0] - sock.mouth) / (sock.tail - sock.mouth)
    last = (sock.hinge_xs[-1] - sock.mouth) / (sock.tail - sock.mouth)
    edges = [first + (last - first) * i / (STRIPES - 2) for i in range(STRIPES - 1)]
    edge = np.min([np.abs(U - e) for e in edges], axis=0) * w
    k = np.sum([U >= e for e in edges], axis=0)
    dyed = np.clip(.5 + np.where(k % 2 == 0, edge, -edge), 0, 1)

    rgb = mix(np.ones((h, w, 3)) * WHITE, np.ones((h, w, 3)) * DYE, dyed)
    rgb *= (.88 + .24 * mottle)[..., None]
    rgb *= (.95 + .08 * grain + .03 * weave)[..., None]
    rgb *= (.97 + .03 * warp + .03 * weft)[..., None]
    height = .12 * weave + .1 * grain + .08 * warp + .08 * weft

    # each panel, between the seams, a bolt of its own, a little apart in shade: the seams are at the
    # hinges, where the segments meet, so that the canvas folds where it is sewn
    seams = list(sock.hinge_xs)
    edges = [sock.mouth] + seams + [sock.tail]
    for k in range(len(edges) - 1):
        inside = (X >= edges[k]) & (X < edges[k + 1])
        tone = rng.uniform(.95, 1.04)
        warm = rng.uniform(-.015, .015)
        rgb[inside] *= np.array([tone + warm, tone, tone - warm])

    # the sun bleaches its top, and the grime of the field, oil and exhaust gather beneath and toward the
    # tail, which the wind whips through the dust, and rain runs along it in streaks
    # (the dye fades only so far, and stays red-orange)
    bleached = mix(np.ones((h, w, 3)) * BLEACHED, np.ones((h, w, 3)) * FADED, dyed)
    rgb = mix(rgb, bleached * (.95 + .1 * mottle[..., None]), (.45 - .2 * dyed) * smooth(.2, .9, top))
    dirt = .45 * smooth(.1, -.9, top) + .4 * smooth(.25, 1., U) ** 1.3
    dirt *= .5 + .7 * blotch
    rgb = mix(rgb, GRIME * (.85 + .3 * mottle[..., None]), np.clip(dirt, 0, .8))
    rgb *= (1 - .14 * smooth(.55, .9, streak) * smooth(.4, -.6, top))[..., None]

    # stains, of oil, mud and rain, ragged, with the darker tide mark that a stain dries to at its edge
    ragged = fractal(rng, h, w, 24., 24., 4) - .5
    for _ in range(7):
        cx = rng.uniform(sock.mouth + .1, sock.tail)
        cs = rng.uniform(-1., 1.) * math.pi * float(sock.radius(cx))
        r = rng.uniform(.04, .1)
        d = np.hypot((X - cx) / r, (S - cs) / (r * rng.uniform(.6, 1.6))) + 1.6 * ragged
        stain = smooth(1., .5, d)
        tide = smooth(.1, 0., np.abs(d - .95)) * (.5 + ragged + .5)
        rgb = mix(rgb, rgb * np.array([.88, .85, .79]), .5 * stain)
        rgb = mix(rgb, rgb * np.array([.78, .73, .66]), .3 * np.clip(tide, 0, 1))

    # specks of mud thrown up by the wheels and the propellers, beneath and toward the tail
    specks = fft_noise(rng, h, w, 1.6, 1.6)
    specked = smooth(.78, .86, specks) * (.25 + .75 * smooth(.3, -.8, top)) * (.4 + .6 * U)
    rgb = mix(rgb, GRIME * .7, .7 * specked)

    # the seams: a fold of canvas where two panels are sewn, its edge a ridge and a shadow, and two rows
    # of stitches; and the seam along the bottom, where the cone is closed
    for x0 in seams:
        d = (X - x0) * ppm_x
        fold = smooth(9., 3., np.abs(d))
        shadow = smooth(3., .5, np.abs(d + 1.5))
        rgb = mix(rgb, np.minimum(rgb * 1.06 + .01, 1), .6 * fold)
        rgb = mix(rgb, rgb * .55, .7 * shadow)
        sew = stitches(S * ppm_s, d - 5., 9., 1.3) + stitches(S * ppm_s + 4., d + 5., 9., 1.3)
        rgb = mix(rgb, THREAD, .75 * np.clip(sew, 0, 1))
        height += 1.2 * fold - 1.0 * shadow - .6 * np.clip(sew, 0, 1)
    bottom = (math.pi - np.abs(phi)) * R * ppm_s                   # pixels from the bottom seam
    fold = smooth(8., 2., bottom)
    shadow = smooth(2.5, .3, bottom)
    rgb = mix(rgb, rgb * .9, .5 * fold)
    rgb = mix(rgb, rgb * .55, .6 * shadow)
    sew = stitches(X * ppm_x, bottom - 4.5, 9., 1.3)
    rgb = mix(rgb, THREAD * .85, .7 * np.clip(sew, 0, 1))
    height += .9 * fold - .9 * shadow - .5 * np.clip(sew, 0, 1)

    # patches, where it was mended: another canvas, cleaner, sewn on all four sides
    for _ in range(3):
        cx = rng.uniform(sock.mouth + .4, sock.tail - .3)
        cs = rng.uniform(-.8, .8) * math.pi * float(sock.radius(cx))
        hx, hs = rng.uniform(.05, .11), rng.uniform(.04, .09)
        dx, ds = np.abs(X - cx) - hx, np.abs(S - cs) - hs
        inside = (dx < 0) & (ds < 0)
        edge = np.minimum(-dx * ppm_x, -ds * ppm_s)
        patch = inside * smooth(0., 1.5, edge)
        rgb = mix(rgb, np.minimum(rgb * np.array([1.12, 1.1, 1.06]), 1), .85 * patch)
        sew = inside * (np.abs(edge - 4.) < 1.) * ((((X * ppm_x) + (S * ppm_s)) % 8.) < 5.)
        rgb = mix(rgb, THREAD, .7 * sew)
        height += .5 * patch - .5 * sew

    # creases, where the canvas folds as it hangs, along the sock, deeper toward the tail
    crease = np.sin(phi * 7. + 6. * fft_noise(rng, h, w, h / 8, w / 4)) * (.3 + .7 * U)
    height += .5 * crease
    rgb *= (1 + .015 * crease)[..., None]

    # the mouth: bound in leather, stitched, with eyelets every 15 cm around it, and laced to the hoop
    binding = (X - sock.mouth) * ppm_x
    band = 0.06 * ppm_x
    bound = smooth(band, band - 2., binding)
    leather = LEATHER * (.8 + .4 * mottle[..., None]) * (.9 + .15 * grain[..., None])
    rgb = mix(rgb, leather, bound)
    sew = stitches(S * ppm_s, binding - (band - 5.), 8., 1.2) + stitches(S * ppm_s, binding - 5., 8., 1.2)
    rgb = mix(rgb, np.array([.42, .36, .26]), .7 * np.clip(sew, 0, 1) * bound)
    height += 1.2 * bound - .5 * np.clip(sew, 0, 1)
    pitch = .15
    s_mod = (S % pitch) - pitch / 2
    eyelet = np.hypot((X - (sock.mouth + .03)) * ppm_x, s_mod * ppm_s)
    ring = smooth(2., .5, np.abs(eyelet - 6.))
    hole = smooth(4.5, 3., eyelet)
    rgb = mix(rgb, np.array([.38, .33, .22]), .9 * ring)
    rgb = mix(rgb, np.array([.05, .04, .03]), hole)
    height += 1.5 * ring - 1.5 * hole
    # the lacing: rope from each eyelet over the binding's edge to the hoop, slanting, and twisted
    eye_px = .03 * ppm_x
    slant = .04 * ppm_s / eye_px
    lace = (np.abs(s_mod * ppm_s - (eye_px - binding) * slant) < 2.5) & (binding < eye_px)
    twist = .75 + .25 * np.sin((binding + s_mod * ppm_s) * 1.4)
    rgb = mix(rgb, ROPE * twist[..., None], .9 * lace)
    height += 1.4 * lace

    # the tail: hemmed, the hem's edge worn and frayed, and grubbier still
    hem = (sock.tail - X) * ppm_x
    folded = smooth(.03 * ppm_x, .03 * ppm_x - 2., hem)
    fray = smooth(5., 0., hem) * (.5 + .5 * fft_noise(rng, h, w, 2., 6.))
    rgb = mix(rgb, rgb * .82, folded * .6)
    rgb = mix(rgb, GRIME * .8, .6 * fray)
    sew = stitches(S * ppm_s, hem - .015 * ppm_x, 8., 1.2)
    rgb = mix(rgb, THREAD * .8, .6 * np.clip(sew, 0, 1))
    height += .8 * folded - .5 * np.clip(sew, 0, 1)

    save(rgb, os.path.join(out, 'canvas.png'))
    save_normals(height, .9, .9, os.path.join(out, 'canvas_norm.jpg'))


def pole_texture(pole, out, w=512, h=2048):
    """The pole and its spar, in their cylindrical UVs: u around, v down from the spar's top."""
    rng = np.random.default_rng(1915)
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    V = (y + .5) / h
    Z = pole.top - V * (pole.top - pole.foot)                     # metres up the pole
    ppm = h / (pole.top - pole.foot)

    grain = fft_noise(rng, h, w, h / 3, 3.)                       # long streaks of the grain
    fibre = fft_noise(rng, h, w, h / 12, 1.2)
    mottle = fractal(rng, h, w, h / 10, w / 3, 4)
    pores = fft_noise(rng, h, w, 2., 2.)

    rgb = np.ones((h, w, 3)) * CREOSOTE
    rgb *= (.75 + .45 * grain + .15 * fibre)[..., None]
    rgb *= (.92 + .12 * pores)[..., None]
    height = .8 * grain + .5 * fibre + .2 * pores

    # the creosote weathers: grey-brown where the sun and rain have had at it, in streaks down the grain,
    # more toward the top
    weather = smooth(.45, .85, mottle * .7 + grain * .3) * (.45 + .55 * smooth(0., 6., Z))
    rgb = mix(rgb, WEATHERED * (.85 + .3 * fibre[..., None]), .65 * weather)

    # checks: the cracks that open along the grain as timber dries, dark and sunken
    for _ in range(26):
        cx = rng.uniform(0, w)
        z0 = rng.uniform(pole.foot + .2, pole.top - .3)
        length = rng.uniform(.25, 1.6) * ppm
        y0 = (pole.top - z0) / (pole.top - pole.foot) * h
        width = rng.uniform(.8, 2.)
        along = (y - y0) / length
        inside = (along > 0) & (along < 1)
        wobble = cx + 2.5 * np.sin(along * rng.uniform(3, 6) + rng.uniform(0, 6)) + 2. * (fibre - .5)
        dx = np.abs(((x - wobble + w / 2) % w) - w / 2)
        taper = np.sin(np.pi * np.clip(along, 0, 1)) ** .5
        crack = inside * smooth(width * taper + .5, width * taper * .3, dx)
        rgb = mix(rgb, rgb * .25, .9 * crack)
        height -= 2.5 * crack

    # knots, sawn off where branches were, dark and ringed
    for _ in range(9):
        cx, cz = rng.uniform(0, w), rng.uniform(.4, 5.6)
        cy = (pole.top - cz) / (pole.top - pole.foot) * h
        rx, ry = rng.uniform(5, 11), rng.uniform(8, 18)
        dx = ((x - cx + w / 2) % w) - w / 2
        d = np.hypot(dx / rx, (y - cy) / ry)
        knot = smooth(1., .6, d)
        rings = smooth(2.2, 1., d) * (.5 + .5 * np.sin(d * 9.))
        rgb = mix(rgb, rgb * .45, .8 * knot)
        rgb = mix(rgb, rgb * .7, .4 * rings * (1 - knot))
        height += .8 * rings - 1.2 * knot

    # the iron band where the spar enters the pole, and its bolt heads
    band_lo, band_hi = 4.03, 4.15
    band = smooth(band_lo - .004, band_lo + .004, Z) * smooth(band_hi + .004, band_hi - .004, Z)
    iron = IRON * (.9 + .2 * pores[..., None]) + RUST * .25 * smooth(.6, .9, mottle)[..., None]
    rgb = mix(rgb, iron, band)
    height += 2. * band
    for k in range(4):
        bx = (k + .5) * w / 4
        d = np.hypot(((x - bx + w / 2) % w) - w / 2, (Z - (band_lo + band_hi) / 2) * ppm)
        bolt = smooth(5., 3.5, d)
        rgb = mix(rgb, IRON * 1.6, bolt * band)
        height += 1.5 * bolt * band

    # the earth the rain splashes up its foot, and the damp that rots it there
    foot = smooth(.6, 0., Z) * (.6 + .5 * mottle)
    rgb = mix(rgb, EARTH * (.8 + .4 * pores[..., None]), np.clip(foot, 0, .9))

    save(rgb, os.path.join(out, 'pole.png'))
    save_normals(height / 4., 1.2, 1.2, os.path.join(out, 'pole_norm.jpg'))


def iron_texture(out, size=256):
    """The frame's iron, painted black, chipped and rusting, in tiles."""
    rng = np.random.default_rng(1914)
    h = w = size
    mottle = fractal(rng, h, w, h / 3, w / 3, 4)
    pores = fft_noise(rng, h, w, 2., 2.)
    chips = fft_noise(rng, h, w, h / 18, w / 18)
    rgb = np.ones((h, w, 3)) * IRON * (.85 + .3 * mottle[..., None]) * (.95 + .1 * pores[..., None])
    rust = smooth(.68, .8, chips * .7 + mottle * .3)
    rgb = mix(rgb, RUST * (.8 + .4 * pores[..., None]), .85 * rust)
    save(rgb, os.path.join(out, 'iron.png'))


MATERIALS = {
    'canvas': '{\n\tdiffusemap %s/canvas\n\tnormalmap %s/canvas_norm\n\troughness 1\n\thardness 0\n\tspecularity 0.1\n}\n',
    'pole': '{\n\tdiffusemap %s/pole\n\tnormalmap %s/pole_norm\n\troughness 1\n\thardness 0.5\n\tspecularity 0.25\n}\n',
    'iron': '{\n\tdiffusemap %s/iron\n\troughness 0\n\thardness 1\n\tspecularity 0.6\n}\n',
}


# ---------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('--source', default=SOURCE)
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--size', type=int, default=2048)
    args = ap.parse_args()
    if args.size > 2048 or args.size < 256 or args.size & (args.size - 1):
        fail('the canvas is a power of two from 256 to 2048 wide')

    materials, world = ac2obj.read_ac(os.path.join(args.source, 'windsock.ac'), 'windsock')
    objects = placed(world)
    for name in ('base_pole', 'pivot_pole', 'frame') + SEGMENTS:
        if name not in objects:
            fail('windsock.ac has no %s' % name)

    # the pole's axis is the spar's: the middle of its vertices, across
    spar = objects['pivot_pole'][1]
    frame = Frame(sum(p[0] for p in spar) / len(spar), sum(p[2] for p in spar) / len(spar))
    parts = {name: polygons(o, verts, frame) for name, (o, verts) in objects.items() if o.surfs}
    stats = collections.Counter()

    # the sock, and its hinges: the top of each ring that two of its segments share
    sock = Sock(parts)
    starts = [min(p[0] for pts, s, t in parts[name] for p in pts) for name in SEGMENTS]
    sock.hinge_xs = starts[1:]
    hinges = []
    for x0 in sock.hinge_xs:
        k = min(range(len(sock.xs)), key=lambda i: abs(sock.xs[i] - x0))
        hinges.append((sock.xs[k], sock.tops[k]))

    os.makedirs(args.out, exist_ok=True)
    report = []

    def emit(name, groups, comment):
        path = os.path.join(args.out, name + '.obj')
        write_obj(path, comment, groups)
        lo, hi, tris = check_obj(path)
        report.append('%s: %d triangles, OBJ x %.3f to %.3f, y (up) %.3f to %.3f, z %.3f to %.3f' % (
            name + '.obj', tris, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
        return lo, hi

    header = ['%s, from FlightGear\'s airport windsock (windsock.ac, Erik Hofman, 2016), by scripts/aces/windsock.py.',
              'Metres; the origin is the foot of the pole, on the ground; the sock streams along +x, and turns about the pole.']

    # the pole: its sides smooth and its caps sharp, base_pole capped on top
    pole = Pole(max(p[2] for pts, s, t in parts['pivot_pole'] for p in pts),
                min(p[2] for pts, s, t in parts['base_pole'] for p in pts))
    pole_tris = []
    for name in ('base_pole', 'pivot_pole'):
        tris = [t for pts, smooth_, two in parts[name] for t in triangles(pts)]
        zs = [p[2] for t in tris for p in t]
        if name == 'base_pole':
            top = {tuple(round(c, 6) for c in p) for t in tris for p in t if abs(p[2] - max(zs)) < 1e-4}
            tris += cap(sorted(top))
        out = finish(tris, [pole.uvs(t) for t in tris], True, False, POLE_CREASE, stats)
        # each face faces away from the part's middle, on its axis: its sides outward, its caps up or down
        centre = np.array([0., 0., (min(zs) + max(zs)) / 2])
        for ps, uvs, ns in out:
            if np.dot(np.mean(ns, axis=0), np.mean(ps, axis=0) - centre) <= 0:
                fail('a face of %s faces inward' % name)
        stats['%s triangles' % name] += len(out)
        pole_tris += out
    emit('pole', {'pole': pole_tris}, [header[0] % 'The pole, which stands still', header[1]])

    # the frame: each of its lines a tube of iron, and the collars that the fork turns on
    frame_tris = []
    o, verts = objects['frame']
    rings = struts = forks = 0
    fork_ends = []
    for pts, closed in lines(o, verts, frame):
        if closed:
            frame_tris += tube(sock.inside(pts, RING_RADIUS), RING_RADIUS, True)
            rings += 1
        elif len(pts) == 2:
            a, b = np.array(pts[0]), np.array(pts[1])
            along = [tuple(a + (b - a) * k / STRUT_POINTS) for k in range(STRUT_POINTS + 1)]
            frame_tris += tube(sock.inside(along, STRUT_RADIUS), STRUT_RADIUS, False)
            struts += 1
        else:
            frame_tris += tube(pts, FORK_RADIUS, False)
            forks += 1
            fork_ends += [p for p in pts if math.hypot(p[0], p[1]) < .12]
    spar_radius = max(math.hypot(p[0], p[1]) for pts, s, t in parts['pivot_pole'] for p in pts)
    heights = sorted({round(p[2], 2) for p in fork_ends})
    for z in heights:
        frame_tris += collar(z, spar_radius)
    if any(polygons(o, verts, frame)):
        fail('the frame has polygons, which this does not expect')
    emit('frame', {'iron': frame_tris}, [header[0] % 'The hoop, its cage and its fork, which turn with the wind', header[1]])

    # the sock's segments, each written facing both ways, with its canvas unrolled
    for k, name in enumerate(SEGMENTS):
        tris = [t for pts, smooth_, two in parts[name] for t in triangles(pts)]
        out = finish(tris, [sock.uvs(t) for t in tris], True, True, 90., stats)
        emit('sock%d' % k, {'canvas': out}, [
            header[0] % ('The sock\'s segment %d of 6, %s, from the mouth' % (k, name)), header[1]])

    canvas_texture(sock, args.size, args.out)
    pole_texture(pole, args.out)
    iron_texture(args.out)
    for name, text in MATERIALS.items():
        with open(os.path.join(args.out, name + '.mat'), 'w') as f:
            f.write(text % (MATERIAL, MATERIAL) if text.count('%s') == 2 else text % MATERIAL)

    for line in report:
        print(line)
    print('frame: %d rings, %d struts and %d fork arms as tubes, and %d collars at %s' % (
        rings, struts, forks, len(heights), ', '.join('%.2f' % z for z in heights)))
    print('sock: its axis %.4f up, from x %.4f (the mouth, radius %.4f) to %.4f (the tail, radius %.4f)' % (
        sock.height, sock.mouth, sock.radii[0], sock.tail, sock.radii[-1]))
    print('hinges (x, z), for CG_WINDSOCK_HINGES:')
    for k, (x0, z0) in enumerate(hinges):
        print('  joint %d, %s to %s: %.4f %.4f' % (k + 1, SEGMENTS[k], SEGMENTS[k + 1], x0, z0))
    for k, n in sorted(stats.items()):
        print('%s: %d' % (k, n))


if __name__ == '__main__':
    main()
