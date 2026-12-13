"""
Converts an X-Plane aircraft's OBJ8 meshes to triangulated OBJs in Quetoo's convention, as ac2obj.py
does for FlightGear's AC3D: the airframe as <name>.obj, the propeller's blades as propeller.obj and
its spinner as propeller-hub.obj, every face a triangle with v/vt/vn, and each texture as a PNG with a
.mat beside it. And, as acparts.py does for the FlightGear models, it lifts the control surfaces out
of the airframe into OBJs of their own, with the parts.cfg that tells the client game how each turns.
It needs numpy and Pillow.

X-Plane's frame has x to the right, y up and z aft, in metres. Quetoo's game axes are x toward the
nose, y toward the left wing and z up, and its OBJ loader reads `v a b c` as (a, c, b), so a game
point (X, Y, Z) is written `v X Z Y`, as ac2obj.py writes it: a rotation to the game's frame, and a
mirror in the file, so that each face's winding is reversed to stay counter-clockwise, seen from
outside, in the file's own coordinates.

The aircraft's meshes (fuso, ali, STAB, a cockpit and so on) share the aircraft's frame, so they are
read as they are. A mesh is drawn as its TRIS commands say, in the pose it is modelled in, which is the
pose every animation's dataref at neutral gives, so the ANIM commands are read for what they turn and
not applied: a mesh that no part lifts is written as modelled. Each triangle's winding is taken from
its vertex normals, which are the author's lighting, and a triangle of an ATTR_no_cull run is written
once if it belongs to a closed solid, and once facing each way if not, because Quetoo culls back
faces. Triangles whose vertices have no area are left out. A triangle under ATTR_cockpit takes the
texture of the panel (--panel), as X-Plane draws it, and the others their file's TEXTURE.

The control surfaces are the lifted files' rotate animations of the elevator (hstab...elv), the
rudder (FC_hdng) and the ailerons (ail), each an ANIM_trans to the hinge, an ANIM_rotate or
ANIM_rotate_begin of an axis by a table of the dataref, and an ANIM_trans back. The triangles under a
surface's rotation, which are all it turns, are the surface's. A rotation nested inside a surface's
that is neither a surface nor large (the rudder's control horns, which turn on the rudder) is a part
nested in it. Rotations of the controls' linkages, which are small and not nested in a surface, and of
everything else, stay as they were modelled. The deflection from -1 to 1 that drives a part is its
dataref's range scaled by DRIVERS' full-scale value for it (the aircraft's own travel is in its flight
model, which is not read), and the part's table is the animation's turn over that range. The table is
taken about the modelled pose, whatever the animation gives there, so that a part at rest is as
modelled.

X-Plane's signs say nothing of ours, so, as in acparts.py, the sign of each top surface's table comes
from its geometry: each turns so that, at full positive deflection, the elevator's trailing edge is
up (stick aft), the right aileron's up and the left's down (stick right), and the rudder's to the
right. A table's flip reverses the driver, so that a nested part's animation, turned by the same
dataref, keeps its relation to the surface's. The airframe and its parts are proved, before the script
finishes, to hold exactly the faces of the whole conversion, face for face, as the OBJs it wrote read
back.

The airframe's origin is the centre of the whole aircraft's bounding box, propeller included. The
propeller's two files have the hub at their origin, and the hub's position in the airframe's
coordinates is printed.

Usage: python3 scripts/aces/xp2obj.py SRC OUT NAME [options]
  SRC                  the aircraft's directory; --object's paths are relative to it
  --object FILE[=MATERIAL]   an OBJ8 mesh of the airframe; its material is MATERIAL (default its
                       TEXTURE's stem, lower case). Repeatable.
  --surface-datarefs   take the control surfaces to turn by the surface datarefs (wing/elevator1_deg and so on)
                       and not the yoke's: see DRIVERS
  --lift FILE          lift the control surfaces out of this object. Repeatable.
  --propeller FILE     the propeller's mesh: its widest rotating group is the blades and any other the
                       spinner
  --panel PNG          the texture ATTR_cockpit triangles take, as the material `panel`
  --glass-object FILE=MATERIAL   an OBJ8 mesh that is glass of a texture of its own (the Pfalz's
                       glass_out.obj): a material MATERIAL, blended at the texture's own alpha, with a
                       copy of the texture cropped to the texels its faces cover. Written once, facing
                       as authored. Repeatable.
  --hub-from FILE      the triangles of this --object that a propeller rotation turns (the Pfalz's
                       spinner, which is in its airframe's mesh) are the propeller's spinner, in
                       propeller-hub.obj with the blades' hub at its origin, and not the airframe's
  --glass MATERIAL     the triangles of this material that lie on texels the alpha test would cut away
                       (alpha from 8 to 127 of 255, in the file's own texture) are glass: a material of its own, MATERIAL_glass,
                       blended at the texture's own alpha, with a copy of the texture cropped to
                       them, since a material costs four layers at its texture's size in video
                       memory. Glass is written once, facing as authored, because Quetoo draws a
                       blended face from both sides. Repeatable.
  --texture MATERIAL=PNG   use this PNG, say an upscaled one, for the material in place of the
                       file's TEXTURE. Repeatable.
  --pilot-at X,Y,Z     where the pilot's mesh is placed in X-Plane's frame (x right, y up, z aft, metres),
                       which the aircraft's .acf says in feet, when the pilot is not an object of the
                       airframe's own mesh
  --pilot FILE         the author's pilot mesh, which seats the shared figure: with --figure, the
                       figure's pilot.obj, in another aircraft's frame, and --figure-origin X,Y,Z, the
                       seat that figure is moved from there, pilot.obj is written with the figure's
                       head where the author's pilot's head is, by the centroid of the topmost 0.15 m
  --offset FILE=X,Y,Z  where the aircraft's .acf places this --object, in X-Plane's frame (x right, y up,
                       z aft) in metres, which the .acf gives in feet: the Albatros D.Va's is several
                       objects, each placed from the aircraft's origin. Its hinges move with it.
                       Repeatable. An object with none is at the origin.
  --lift-together      lift the --lift objects in one pass, so that a surface in one object (the
                       Albatros's elevator, in its fuselage) has followers in another (its ribs, in the
                       engine's object), and the two ailerons, which are in a wing each, are found
                       together
  --surface-triangles N   the fewest triangles that a surface has (default 200: the Albatros's rudder
                       has 142)
  --hinge-tolerance M  how far, in metres, a follower's hinge may be from its surface's (default 0.001:
                       the Albatros's elevator ribs hinge 0.08 m from its elevator's)
  --travel SURFACE=DEG   the surface's full deflection, in degrees, for a driver named elevator,
                       rudder or aileron: the aircraft's own, in its .acf, where it has been read
  --atlas NAME=WxH     a material NAME, W by H px, made of the textures --pack puts in it
  --pack MATERIAL=NAME:X,Y,SIZE   the texture of MATERIAL, taken to SIZE px square by Lanczos, in the
                       atlas NAME at X,Y from its top left; MATERIAL's faces are NAME's, with their UVs
                       moved to its cell (a UV a little beyond 0 or 1 is held at the edge, and counted)
  --normal MATERIAL=PNG   the material's normal map, written as MATERIAL_norm.png, which the material
                       resolves by its suffix: the author's OpenGL map, in RGB at the diffuse map's
                       size by bicubic interpolation and renormalized, without its alpha
  --alias MATERIAL=OTHER   MATERIAL has no texture of its own, but OTHER's: its .mat is a copy of
                       OTHER's, so that its faces can be told apart by name (an internal face) while
                       the texture is loaded once
"""
import argparse, collections, importlib.util, math, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('ac2obj', HERE + '/ac2obj.py')
ac2obj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac2obj)

# The datarefs that drive each surface, as the deflection of -1 to 1 times the full scale: by default
# the SPAD's, whose aileron animations turn by a dataref in degrees of deflection, whose elevator's
# animation spans 30 and whose rudder's is the yoke's heading, -1 to 1, and, with --surface-datarefs, those of the Pfalz's, which turn
# by the surface's own deflection in degrees, which its animations span from -30 to 30 degrees for as
# many, and the elevator's ribs, which turn at its hinge, by the yoke (FC_ptch, from -1 to 1 for 15
# degrees), so that the two agree at 15 degrees. A yoke's rotation also turns the cockpit's control
# stick and pedals, so the Pfalz's rudder is not the yoke's (FC_hdng), and a rotation of FC_ptch is
# lifted only if it stands on the hinge of a surface, as a follower of it.
DRIVERS = [
    ('elevator', re.compile(r'hstab\d*_elv\d*def$'), 25.0, False),
    ('rudder', re.compile(r'joystick/FC_hdng$'), 1.0, False),
    ('aileron', re.compile(r'_ail\d*def$'), 15.0, False),
]
SURFACE_DRIVERS = [
    ('elevator', re.compile(r'wing/elevator\d*_deg\[\d+\]$'), 15.0, False),
    ('rudder', re.compile(r'(wing/rudder\d*_deg\[\d+\]|controls/vstab\d*_rud\d*def)$'), 25.0, False),
    ('aileron', re.compile(r'wing/aileron\d*_deg\[\d+\]$'), 15.0, False),
    ('elevator', re.compile(r'joystick/FC_ptch$'), 1.0, True),
]
SURFACE_TRIANGLES = 200
HINGE_TOLERANCE = 1e-3
PACK_MARGIN = 0.1
TARGET = {'elevator': (0, 0, 1), 'rudder': (0, -1, 0), 'aileron-right': (0, 0, 1), 'aileron-left': (0, 0, -1)}
WELD = 1e-5


def fail(msg):
    sys.exit('xp2obj: ' + msg)


def to_game(p):
    """X-Plane's frame (x right, y up, z aft) to the game's (x nose, y left, z up). A rotation."""
    return (-p[2], -p[0], p[1])


def unit(v):
    v = np.array(v, dtype=float)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------------------------------------------
# OBJ8

class Op:
    """An ANIM_trans or ANIM_rotate of a scope, in file order."""
    def __init__(self, kind, line, **kw):
        self.kind, self.line = kind, line
        self.__dict__.update(kw)


class Draw:
    """A TRIS command: its triangles, as indices of the VTs, and what stands over them."""
    def __init__(self, tris, cull, cockpit, ops, offset):
        self.tris, self.cull, self.cockpit, self.ops, self.offset = tris, cull, cockpit, ops, offset


class Obj8:
    def __init__(self, path, offset=(0.0, 0.0, 0.0)):
        self.path, self.texture, self.offset = path, None, np.array(offset, dtype=float)
        self.vt, self.draws, self.skipped = [], [], collections.Counter()
        idx = []
        cull, cockpit = True, False
        stack = [[]]                                                    # each scope's ops so far
        for n, line in enumerate(open(path), 1):
            t = line.split()
            if not t:
                continue
            k = t[0]
            if k == 'TEXTURE':
                self.texture = line.split(None, 1)[1].strip()
            elif k == 'VT':
                self.vt.append([float(x) for x in t[1:9]])
            elif k == 'IDX10':
                idx += [int(x) for x in t[1:]]
            elif k == 'IDX':
                idx.append(int(t[1]))
            elif k == 'ATTR_cull':
                cull = True
            elif k == 'ATTR_no_cull':
                cull = False
            elif k == 'ATTR_cockpit':
                cockpit = True
            elif k == 'ATTR_no_cockpit':
                cockpit = False
            elif k == 'ATTR_reset':
                cull, cockpit = True, False
            elif k == 'ANIM_begin':
                stack.append([])
            elif k == 'ANIM_end':
                stack.pop()
            elif k == 'ANIM_trans':
                f = [float(x) for x in t[1:9]]
                static = t[9] == 'none' and f[:3] == f[3:6]
                stack[-1].append(Op('trans', n, at=f[:3], static=static, dataref=t[9]))
            elif k == 'ANIM_rotate':
                f = [float(x) for x in t[1:8]]
                stack[-1].append(Op('rotate', n, axis=f[:3], keys=[(f[5], f[3]), (f[6], f[4])], extrapolate=True, dataref=t[8]))
            elif k == 'ANIM_rotate_begin':
                stack[-1].append(Op('rotate', n, axis=[float(x) for x in t[1:4]], keys=[], extrapolate=False, dataref=t[4]))
            elif k == 'ANIM_rotate_key':
                stack[-1][-1].keys.append((float(t[1]), float(t[2])))
            elif k in ('ANIM_rotate_end', 'ANIM_hide', 'ANIM_show'):
                pass
            elif k.startswith('ANIM_'):
                self.skipped[k] += 1
            elif k == 'TRIS':
                offset, count = int(t[1]), int(t[2])
                ops = [op for scope in stack for op in scope]
                self.draws.append(Draw((offset, count), cull, cockpit, ops, self.offset))
        if stack != [[]]:
            fail('%s: ANIM_begin and ANIM_end do not pair' % path)
        self.vt = np.array(self.vt)
        self.vt[:, :3] += self.offset
        idx = np.array(idx)
        for d in self.draws:
            offset, count = d.tris
            if offset + count > len(idx) or count % 3:
                fail('%s: a TRIS %d %d beyond its %d indices, or not of triangles' % (path, offset, count, len(idx)))
            d.tris = idx[offset:offset + count].reshape(-1, 3)
        if not self.texture:
            fail('%s has no TEXTURE' % path)


def table_at(keys, v, extrapolate):
    """Returns the angle of a rotation's keys at the dataref's value: linear between them, beyond the
    ends of a two-point rotate as far as the line goes, and held beyond a longer table's."""
    if extrapolate:
        (v1, r1), (v2, r2) = keys
        return r1 + (r2 - r1) * (v - v1) / (v2 - v1)
    if v <= keys[0][0]:
        return keys[0][1]
    for (v0, r0), (v1, r1) in zip(keys, keys[1:]):
        if v <= v1:
            return r0 + (r1 - r0) * (v - v0) / (v1 - v0)
    return keys[-1][1]


def hinge(ops, i):
    """Returns the hinge a rotate stands in, the ANIM_trans before it and its reverse after: the point."""
    if i == 0 or i + 1 >= len(ops) or ops[i - 1].kind != 'trans' or ops[i + 1].kind != 'trans' \
            or not ops[i - 1].static or not ops[i + 1].static \
            or any(abs(a + b) > 1e-5 for a, b in zip(ops[i - 1].at, ops[i + 1].at)):
        fail('line %d: a rotate that is not between an ANIM_trans to its hinge and the same back' % ops[i].line)
    return tuple(ops[i - 1].at)


# ---------------------------------------------------------------------------------------------------
# Triangles

class Tri:
    """A triangle in game coordinates, wound counter-clockwise from outside in the game's own frame."""
    def __init__(self, ps, uvs, ns, material, two_sided):
        self.ps, self.uvs, self.ns, self.material, self.two_sided = ps, uvs, ns, material, two_sided
        self.part = None


def components_closed(tris):
    """Returns, for each triangle, whether its welded neighbours form a closed solid: every edge of the
    group is met once by its reverse."""
    ids, faces = {}, []
    for t in tris:
        faces.append([ids.setdefault(tuple(np.round(np.array(p) / WELD).astype(np.int64)), len(ids)) for p in t.ps])
    edges = collections.Counter()
    for f in faces:
        for k in range(3):
            edges[(f[k], f[(k + 1) % 3])] += 1
    parent = list(range(len(ids)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for f in faces:
        for k in range(3):
            parent[find(f[k])] = find(f[(k + 1) % 3])
    open_roots = set()
    for (a, b), n in edges.items():
        if n != 1 or edges.get((b, a), 0) != 1:
            open_roots.add(find(a))
    return [find(f[0]) not in open_roots for f in faces]


def triangles(obj, material_of, stats):
    """Returns the object's triangles, each with the draw it came from, in file order."""
    out = []
    for d in obj.draws:
        material = material_of(obj, d)
        for tri in d.tris:
            v = obj.vt[tri]
            ps = [to_game(p) for p in v[:, :3]]
            ns = [to_game(unit(n)) for n in v[:, 3:6]]
            uvs = [tuple(uv) for uv in v[:, 6:8]]
            g = np.cross(np.subtract(ps[1], ps[0]), np.subtract(ps[2], ps[0]))
            if np.linalg.norm(g) < 1e-9:
                stats['triangles without area left out'] += 1
                continue
            # the author's winding is clockwise to his normals; ours is counter-clockwise to them
            if np.dot(g, np.sum(ns, axis=0)) < 0:
                stats['triangles wound against their normals, turned over'] += 1
                ps, uvs, ns = [ps[0], ps[2], ps[1]], [uvs[0], uvs[2], uvs[1]], [ns[0], ns[2], ns[1]]
            out.append((Tri(ps, uvs, ns, material, not d.cull), d))
    return out


# ---------------------------------------------------------------------------------------------------
# Control surfaces

class Art:
    """A rotation that turns triangles: a hinge, an axis and a table of a dataref."""
    def __init__(self, op, pivot):
        self.op = op
        self.axis = to_game(unit(op.axis))
        self.centre = to_game(pivot)
        self.driver, self.full, self.follower = None, None, False
        for name, pattern, full, follower in DRIVERS:
            if pattern.search(op.dataref):
                self.driver, self.full, self.follower = name, full, follower
        self.tris = []
        self.name, self.parent, self.flip = None, None, None

    def angle(self, v):
        return table_at(self.op.keys, v, self.op.extrapolate)

    @property
    def sign(self):
        """The axis points its own way along its main component, so the table is taken about that."""
        return 1.0 if self.axis[int(np.argmax(np.abs(self.axis)))] > 0 else -1.0


def deflection(art, points, kind):
    """How far the part's trailing edge, its most aft points, moves on average in the direction it must
    go, per radian of right-handed turn about the art's axis."""
    a, p = np.array(art.axis), np.array(art.centre)
    pts = np.array(points)
    x = pts[:, 0]
    aft = pts[x <= x.min() + 0.15 * (x.max() - x.min())]
    return float(np.mean(np.cross(a, aft - p) @ np.array(TARGET[kind], dtype=float)))


def extent(art):
    """The diagonal of the part's bounds, which tells a surface from the hinge pieces standing on its hinge."""
    pts = np.array([p for t in art.tris for p in t.ps])
    return float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)))


def mean_y(art):
    return np.mean([p[1] for t in art.tris for p in t.ps])


def lift(obj, pairs, stats):
    """Lifts the surfaces of one object's triangles: sets each lifted triangle's part to the name of the
    innermost lifted rotation that turns it, and returns the parts, parents first, as dicts of the
    name, driver, pivot, axis, table and parent."""
    arts, chains = {}, []
    for tri, d in pairs:
        chain = []
        for i, op in enumerate(d.ops):
            if op.kind == 'rotate':
                art = arts.setdefault(id(op), Art(op, tuple(np.add(hinge(d.ops, i), d.offset))))
                art.tris.append(tri)
                chain.append(art)
        # a nonzero net of the static translations would be a mesh placed away from where it is modelled
        net = np.sum([op.at for op in d.ops if op.kind == 'trans' and op.static] or [(0, 0, 0)], axis=0)
        if np.linalg.norm(net) > 1e-4:
            fail('%s: a triangle under static translations that do not cancel, by %s' % (obj.path, net))
        chains.append(chain)

    # the surfaces: a rotation of a driver's dataref that turns many triangles, and, of the ailerons',
    # about the span, since the cables and struts of the same dataref turn about the chord or the height
    candidates = sorted((a for a in arts.values() if a.driver and not a.follower and len(a.tris) >= SURFACE_TRIANGLES and
                         (a.driver != 'aileron' or abs(a.axis[1]) > 0.9)), key=lambda a: -extent(a))

    def on_hinge(a, b):
        return a.driver == b.driver and np.linalg.norm(np.subtract(a.centre, b.centre)) < HINGE_TOLERANCE \
            and abs(np.dot(a.axis, b.axis)) > 0.999

    # a surface's own rotations that stand on one hinge are one surface (the Pfalz's rudder is two), and
    # so are the followers, a rotation of a follower's dataref on the hinge of a surface of its driver:
    # the rest follow the largest (by its bounds)
    surfaces, followers = [], {}
    for a in candidates:
        top = next((s_ for s_ in surfaces if on_hinge(s_, a)), None)
        if top:
            followers[id(a)] = top
        else:
            surfaces.append(a)
    for a in arts.values():
        if a.follower:
            top = next((s_ for s_ in surfaces if on_hinge(s_, a)), None)
            if top:
                followers[id(a)] = top
    lifted = {id(a) for a in surfaces} | set(followers)
    for chain in chains:                                                # what a surface turns is nested in it
        outer = next((a for a in chain if id(a) in lifted), None)
        if outer is not None:
            lifted.update(id(a) for a in chain[chain.index(outer) + 1:])
            for a in chain[chain.index(outer) + 1:]:
                if a.parent is None:
                    before = [x for x in chain[:chain.index(a)] if id(x) in lifted]
                    a.parent = before[-1]
    order = sorted((a for a in arts.values() if id(a) in lifted), key=lambda a: a.op.line)
    for a in order:
        if a.driver is None:
            fail('%s: a rotation of %s is nested in a surface and has no driver' % (obj.path, a.op.dataref))

    names = set()
    for a in order:
        if a.parent is None and id(a) not in followers:
            kind = a.driver if a.driver != 'aileron' else 'aileron-' + ('left' if mean_y(a) > 0 else 'right')
            if kind in names:
                fail('%s: two %s surfaces' % (obj.path, kind))
            names.add(kind)
            a.name = kind
            d = deflection(a, [p for t in a.tris for p in t.ps], kind)
            up = a.angle(a.full) - a.angle(0.0)
            if abs(d) < 1e-6 or abs(up) < 1e-6:
                fail('%s: %s cannot be told which way to turn' % (obj.path, kind))
            a.flip = 1.0 if d * up > 0 else -1.0
            a.kind = kind
    count = collections.Counter()
    for a in order:
        if id(a) in followers:
            top = followers[id(a)]
            count[top.name] += 1
            a.name = '%s-%d' % (top.name, count[top.name] + 1)
            # turned the way its surface is turned, at full deflection, whichever way its own animation goes
            mine = a.sign * (a.angle(a.full) - a.angle(0.0)) * np.dot(a.sign * np.array(a.axis), top.sign * np.array(top.axis))
            theirs = top.sign * (top.angle(top.flip * top.full) - top.angle(0.0))
            a.flip = 1.0 if mine * theirs > 0 else -1.0
            if a.flip < 0:
                stats['followers turned against their own animation'] += 1
    for a in order:
        if a.parent is not None and id(a) not in followers:
            top = a
            while top.parent:
                top = top.parent
            a.flip = top.flip
            a.name = '%s-link-%s' % (top.name, 'left' if mean_y(a) > 0 else 'right')

    parts = []
    for a in order:
        deltas = {-1.0, 1.0}
        if not a.op.extrapolate:
            deltas |= {round(a.flip * v / a.full, 6) for v, r in a.op.keys if abs(v / a.full) <= 1}
        table = [(d, a.sign * (a.angle(a.flip * d * a.full) - a.angle(0.0))) for d in sorted(deltas)]
        if a.parent is None and id(a) not in followers:                 # proved: the trailing edge goes where it must
            d = deflection(a, [p for t in a.tris for p in t.ps], a.kind)
            if d * a.sign * table[-1][1] <= 0:
                fail('%s turns the wrong way' % a.name)
        stats['triangles turned by %s' % a.name] = len(a.tris)
        parts.append({'name': a.name, 'driver': a.driver, 'pivot': a.centre, 'axis': tuple(a.sign * x for x in a.axis),
                      'table': table, 'parent': a.parent.name if a.parent else None, 'tris': []})

    by_name = {p['name']: p for p in parts}
    for (tri, d), chain in zip(pairs, chains):
        inner = [a for a in chain if id(a) in lifted]
        if inner:
            tri.part = inner[-1].name
            by_name[tri.part]['tris'].append(tri)
    return parts


# ---------------------------------------------------------------------------------------------------
# Output

def fmt(x):
    s = ('%.5f' % x).rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def cfg_text(parts, centre):
    blocks = []
    for p in parts:
        lines = ['"part" "%s"' % p['name']]
        if p['tris']:
            lines.append('"model" "%s.obj"' % p['name'])
        pivot = [a - c for a, c in zip(p['pivot'], centre)]
        lines += ['"driver" "%s"' % p['driver'],
                  '"pivot" "%s"' % ' '.join(fmt(round(x, 4)) for x in pivot),
                  '"axis" "%s"' % ' '.join(fmt(round(x, 4)) for x in p['axis']),
                  '"table" "%s"' % ' '.join('%s %s' % (fmt(round(x, 4)), fmt(round(y, 4))) for x, y in p['table'])]
        if p['parent']:
            lines.append('"parent" "%s"' % p['parent'])
        blocks.append('{\n' + '\n'.join(lines) + '\n}\n')
    return ''.join(blocks)


def corner_text(t, k, centre, name):
    """A triangle's k-th corner as the three lines it writes, in the file's frame."""
    p, uv, n = t.ps[k], t.uvs[k], t.ns[k]
    q = [p[i] - centre[i] for i in range(3)]
    text = ('%.5f %.5f %.5f' % (q[0], q[2], q[1]), '%.5f %.5f' % uv, '%.5f %.5f %.5f' % (n[0], n[2], n[1]))
    return tuple(c.replace('-0.00000', '0.00000') for c in text)


def wound(t):
    """The triangle's corners in the file's order: mirrored, so reversed."""
    return [0, 2, 1]


def write_obj(path, groups, comment, centre, material_name):
    """Writes the triangles, grouped by material, as an OBJ; returns its faces as keys."""
    v, vt, vn, body, keys = {}, {}, {}, [], []
    for material in sorted(groups):
        body.append('usemtl ' + material_name(material))
        for t in groups[material]:
            corners = [corner_text(t, k, centre, None) for k in wound(t)]
            ids = []
            for a, b, c in corners:
                ids.append('%d/%d/%d' % (v.setdefault(a, len(v) + 1), vt.setdefault(b, len(vt) + 1), vn.setdefault(c, len(vn) + 1)))
            body.append('f ' + ' '.join(ids))
            keys.append((material_name(material), tuple(corners)))
    text = ['# ' + comment] + ['v ' + k for k in v] + ['vt ' + k for k in vt] + ['vn ' + k for k in vn] + body
    open(path, 'w').write('\n'.join(text) + '\n')
    return keys


def read_faces(path):
    """The OBJ's faces as keys, by the text of each corner's v, vt and vn."""
    v, vt, vn, keys, mat = [], [], [], [], None
    for line in open(path):
        k, _, rest = line.rstrip('\n').partition(' ')
        if k == 'v': v.append(rest)
        elif k == 'vt': vt.append(rest)
        elif k == 'vn': vn.append(rest)
        elif k == 'usemtl': mat = rest
        elif k == 'f':
            c = [tuple(int(i) - 1 for i in x.split('/')) for x in rest.split()]
            if len(c) != 3 or any(len(x) != 3 for x in c):
                fail('%s: a face that is not a v/vt/vn triangle' % path)
            keys.append((mat, tuple((v[a], vt[b], vn[d]) for a, b, d in c)))
    return keys


def head(points):
    """Returns the centroid of the topmost 0.15 m of the points, which are the head's."""
    pts = np.array(points)
    return pts[pts[:, 2] > pts[:, 2].max() - 0.15].mean(axis=0)


def seat_pilot(pilot, figure_path, figure_origin, centre, out, name, at):
    """Writes the shared pilot figure, moved so that its head is where the author's pilot's is."""
    ours, lines = [], open(figure_path).read().split('\n')
    for line in lines:
        if line.startswith('v '):
            a, b, c = (float(x) for x in line.split()[1:4])
            ours.append((a, c, b))                                      # v a b c is (a, c, b)
    local = np.array(ours) - np.array(figure_origin)
    theirs = [to_game(np.array(p) + at) for p in pilot.vt[:, :3]]
    seat = head([np.array(p) - np.array(centre) for p in theirs]) - head(local)
    moved = iter(local + seat)
    text = []
    for line in lines:
        if line.startswith('v '):
            q = next(moved)
            line = 'v %.5f %.5f %.5f' % (q[0], q[2], q[1])
        elif line.startswith('# '):
            line = '# the ww1_pilot_old figure seated in %s, by scripts/aces/xp2obj.py' % name
        text.append(line)
    open(out, 'w').write('\n'.join(text))
    print('pilot seat (game x y z, in the airframe): %.3f %.3f %.3f' % tuple(seat))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('name')
    ap.add_argument('--object', action='append', default=[])
    ap.add_argument('--lift', action='append', default=[])
    ap.add_argument('--propeller')
    ap.add_argument('--panel')
    ap.add_argument('--glass', action='append', default=[])
    ap.add_argument('--texture', action='append', default=[])
    ap.add_argument('--pilot')
    ap.add_argument('--surface-datarefs', action='store_true')
    ap.add_argument('--pilot-at', default='0,0,0')
    ap.add_argument('--hub-from', action='append', default=[])
    ap.add_argument('--glass-object', action='append', default=[])
    ap.add_argument('--figure')
    ap.add_argument('--figure-origin')
    ap.add_argument('--offset', action='append', default=[])
    ap.add_argument('--lift-together', action='store_true')
    ap.add_argument('--surface-triangles', type=int)
    ap.add_argument('--hinge-tolerance', type=float)
    ap.add_argument('--travel', action='append', default=[])
    ap.add_argument('--atlas', action='append', default=[])
    ap.add_argument('--pack', action='append', default=[])
    ap.add_argument('--normal', action='append', default=[])
    ap.add_argument('--alias', action='append', default=[])
    args = ap.parse_args()
    global SURFACE_TRIANGLES, HINGE_TOLERANCE
    if args.surface_datarefs:
        DRIVERS[:] = SURFACE_DRIVERS
    if args.surface_triangles:
        SURFACE_TRIANGLES = args.surface_triangles
    if args.hinge_tolerance:
        HINGE_TOLERANCE = args.hinge_tolerance
    for spec_ in args.travel:
        name_, _, deg = spec_.partition('=')
        if name_ not in {d[0] for d in DRIVERS}:
            fail('--travel: no driver named %s' % name_)
        DRIVERS[:] = [(n, pat, float(deg) if n == name_ else full, f) for n, pat, full, f in DRIVERS]
    offsets = {}
    for spec_ in args.offset:
        path, _, xyz = spec_.partition('=')
        offsets[path] = [float(x) for x in xyz.split(',')]

    stats = collections.Counter()
    textures = {}                                                       # material: source PNG
    over = dict(t.split('=', 1) for t in args.texture)

    def stem(obj):
        return os.path.splitext(obj.texture)[0].lower()

    def material_of(obj, d):
        return 'panel' if d.cockpit else MATERIALS[obj.path]

    MATERIALS, loaded = {}, []
    for spec_ in args.object:
        path, _, mat = spec_.partition('=')
        obj = Obj8(os.path.join(args.src, path), offsets.get(path, (0.0, 0.0, 0.0)))
        MATERIALS[obj.path] = mat or stem(obj)
        textures.setdefault(MATERIALS[obj.path], os.path.join(os.path.dirname(obj.path), obj.texture))
        loaded.append((path, obj))
    if args.panel:
        textures['panel'] = args.panel

    every, parts, spinner, together = [], [], [], []
    for path, obj in loaded:
        tris = triangles(obj, material_of, stats)
        # a no_cull triangle of a closed solid is written once, any other facing each way
        for (t, d), closed in zip(tris, components_closed([t for t, d in tris])):
            if t.two_sided and closed:
                t.two_sided = False
                stats['triangles of closed two-sided solids written once'] += 1
        if path in args.hub_from:
            spun = [(t, d) for t, d in tris if any(op.kind == 'rotate' and 'prop_rotation' in op.dataref for op in d.ops)]
            if not spun:
                fail('%s: no triangle that a propeller rotation turns' % path)
            spinner += [t for t, d in spun]
            tris = [(t, d) for t, d in tris if not any(t is u for u, e in spun)]
            stats['triangles of the spinner, of ' + os.path.basename(path)] = len(spun)
        if path in args.lift:
            if args.lift_together:
                together += tris
            else:
                parts += lift(obj, tris, stats)
        every += [t for t, d in tris]
    if together:
        parts += lift(argparse.Namespace(path=', '.join(args.lift)), together, stats)
    if args.lift and not parts:
        fail('no surfaces found in %s' % args.lift)

    crops = {}
    for spec_ in args.glass_object:
        path, _, m = spec_.partition('=')
        obj = Obj8(os.path.join(args.src, path))
        textures[m] = os.path.join(os.path.dirname(obj.path), obj.texture)
        panes = [t for t, d in triangles(obj, lambda o, d: m + '_glass', stats)]
        us, vs = [uv[0] for t in panes for uv in t.uvs], [uv[1] for t in panes for uv in t.uvs]
        if min(us) < 0 or max(us) > 1 or min(vs) < 0 or max(vs) > 1:
            fail('%s: glass whose UVs wrap' % path)
        u0, u1 = max(0, math.floor(min(us) * 1024 - 4) / 1024), min(1, math.ceil(max(us) * 1024 + 4) / 1024)
        v0, v1 = max(0, math.floor(min(vs) * 1024 - 4) / 1024), min(1, math.ceil(max(vs) * 1024 + 4) / 1024)
        crops[m + '_glass'] = (m, (u0, v0, u1, v1))
        for t in panes:
            t.two_sided = False
            t.uvs = [((u - u0) / (u1 - u0), (v - v0) / (v1 - v0)) for u, v in t.uvs]
        every += panes
        stats['triangles of glass, of ' + os.path.basename(path)] = len(panes)
    for m in args.glass:
        alpha = np.array(ac2obj.load_texture(textures[m]).getchannel('A'))        # the author's, not an upscale's
        h, w = alpha.shape
        panes = []
        for t in every:
            u, v = (sum(uv[k] for uv in t.uvs) / 3 for k in (0, 1))
            if t.material == m and 0 <= u < 1 and 0 <= v < 1 and 8 <= alpha[min(h - 1, int((1 - v) * h)), int(u * w)] < 128:
                panes.append(t)
        if not panes:
            continue
        us, vs = [uv[0] for t in panes for uv in t.uvs], [uv[1] for t in panes for uv in t.uvs]
        if min(us) < 0 or max(us) > 1 or min(vs) < 0 or max(vs) > 1:
            fail('%s: glass whose UVs wrap' % m)
        # a margin of 4 texels of 1024, on a grid that every texture size here is a multiple of
        u0, u1 = max(0, math.floor(min(us) * 1024 - 4) / 1024), min(1, math.ceil(max(us) * 1024 + 4) / 1024)
        v0, v1 = max(0, math.floor(min(vs) * 1024 - 4) / 1024), min(1, math.ceil(max(vs) * 1024 + 4) / 1024)
        crops[m + '_glass'] = (m, (u0, v0, u1, v1))
        for t in panes:
            t.material, t.two_sided = m + '_glass', False
            t.uvs = [((u - u0) / (u1 - u0), (v - v0) / (v1 - v0)) for u, v in t.uvs]
        stats['triangles of glass of ' + m] = len(panes)

    # atlases: the packed materials' textures side by side in one square, their faces' UVs moved to their cells
    atlases = {}
    for spec_ in args.atlas:
        name_, _, size = spec_.partition('=')
        atlases[name_] = tuple(int(c) for c in size.split('x'))
    packs = {}
    for spec_ in args.pack:
        m, _, rest = spec_.partition('=')
        name_, _, cell = rest.partition(':')
        x, y, size = (int(c) for c in cell.split(','))
        if name_ not in atlases or x < 0 or y < 0 or x + size > atlases[name_][0] or y + size > atlases[name_][1]:
            fail('--pack %s: not inside an atlas' % spec_)
        packs[m] = (name_, x, y, size)
    for t in every:
        if t.material in packs:
            name_, x, y, size = packs[t.material]
            width, height = atlases[name_]
            if any(not (-PACK_MARGIN <= u <= 1 + PACK_MARGIN and -PACK_MARGIN <= v <= 1 + PACK_MARGIN) for u, v in t.uvs):
                fail('%s: packed faces whose UVs wrap' % t.material)
            if any(not (0 <= u <= 1 and 0 <= v <= 1) for u, v in t.uvs):
                stats['packed faces with a UV a little beyond its texture, clamped to its edge: ' + t.material] += 1
                t.uvs = [(min(1.0, max(0.0, u)), min(1.0, max(0.0, v))) for u, v in t.uvs]
            t.uvs = [((x + u * size) / width, 1 - (y + (1 - v) * size) / height) for u, v in t.uvs]
            t.material = name_
    normals = dict(spec_.split('=', 1) for spec_ in args.normal)

    # the propeller
    blades, hub, pivot = [], [], None
    if args.propeller:
        obj = Obj8(os.path.join(args.src, args.propeller))
        MATERIALS[obj.path] = 'propeller'
        textures['propeller'] = os.path.join(os.path.dirname(obj.path), obj.texture)
        tris = triangles(obj, material_of, stats)
        for (t, d), closed in zip(tris, components_closed([t for t, d in tris])):
            t.two_sided = t.two_sided and not closed
        groups, pivots = collections.defaultdict(list), []
        for t, d in tris:
            rot = [i for i, op in enumerate(d.ops) if op.kind == 'rotate' and 'prop_rotation' in op.dataref]
            if not rot:
                fail('%s: a triangle that no propeller rotation turns' % obj.path)
            groups[id(d.ops[rot[-1]])].append(t)
            pivots.append(to_game(hinge(d.ops, rot[-1])))
        widest = sorted(groups.values(), key=lambda g: -(max(p[1] for t in g for p in t.ps) - min(p[1] for t in g for p in t.ps)))
        blades, hub = widest[0], [t for g in widest[1:] for t in g]
        pivot = tuple(np.mean(pivots, axis=0))
        stats['propeller blades'], stats['propeller spinner'] = len(blades), len(hub)
    hub = hub + spinner
    if spinner and not blades:
        fail('--hub-from needs the --propeller, whose hub is the origin')

    # the frame: the centre of the aircraft's bounds, propeller included
    pts = [p for t in every + blades + hub for p in t.ps]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    centre = tuple((lo[k] + hi[k]) / 2 for k in range(3))

    os.makedirs(args.out, exist_ok=True)
    name_of = lambda m: 'aircraft/%s/%s' % (args.name, m)
    source = ', '.join(os.path.basename(p) for p, o in loaded)

    # the whole conversion, as faces, before anything is lifted
    whole = collections.Counter()
    for t in every:
        for double in ([False, True] if t.two_sided else [False]):
            u = t if not double else Tri([t.ps[0], t.ps[2], t.ps[1]], [t.uvs[0], t.uvs[2], t.uvs[1]],
                                         [tuple(-x for x in t.ns[c]) for c in (0, 2, 1)], t.material, False)
            whole[(name_of(t.material), tuple(corner_text(u, k, centre, None) for k in wound(u)))] += 1

    def facing(ts):
        """The triangles, each two-sided one also facing the other way."""
        out = []
        for t in ts:
            out.append(t)
            if t.two_sided:
                out.append(Tri([t.ps[0], t.ps[2], t.ps[1]], [t.uvs[0], t.uvs[2], t.uvs[1]],
                               [tuple(-x for x in t.ns[c]) for c in (0, 2, 1)], t.material, False))
        return out

    def by_material(ts):
        g = collections.defaultdict(list)
        for t in facing(ts):
            g[t.material].append(t)
        return g

    written = collections.Counter()
    airframe = [t for t in every if t.part is None]
    k = write_obj('%s/%s.obj' % (args.out, args.name), by_material(airframe),
                  '%s from %s by scripts/aces/xp2obj.py, less its control surfaces' % (args.name, source), centre, name_of)
    written.update(k)
    report = [('%s.obj' % args.name, sum(by_material(airframe)[m].__len__() for m in by_material(airframe)))]
    for p in parts:
        n = write_obj('%s/%s.obj' % (args.out, p['name']), by_material(p['tris']),
                      '%s of %s, lifted out of its airframe by scripts/aces/xp2obj.py' % (p['name'], args.name), centre, name_of)
        written.update(n)
        report.append(('%s.obj' % p['name'], len(n)))
    open(args.out + '/parts.cfg', 'w').write(cfg_text(parts, centre))
    if written != whole:
        fail('the airframe and its parts are not the whole conversion, face for face: %d faces written, %d converted' % (sum(written.values()), sum(whole.values())))
    # read back from the files, so that the proof is of what was written
    back = collections.Counter()
    for f in ['%s.obj' % args.name] + ['%s.obj' % p['name'] for p in parts]:
        back.update(read_faces('%s/%s' % (args.out, f)))
    if back != whole:
        fail('the files read back are not the whole conversion')
    print('proved: the airframe and its %d parts, read back, are the %d faces of the whole conversion' % (len(parts), sum(whole.values())))

    if blades:
        origin = pivot
        for ts, fname, what in ((blades, 'propeller.obj', 'blades'), (hub, 'propeller-hub.obj', 'spinner')):
            if not ts:
                continue
            g = by_material(ts)
            write_obj('%s/%s' % (args.out, fname), g, 'propeller %s of %s from %s by scripts/aces/xp2obj.py, its hub at the origin' % (
                what, args.name, os.path.basename(args.propeller)), origin, name_of)
            report.append((fname, sum(len(v) for v in g.values())))
        print('propeller hub in %s.obj (game x y z): %.3f %.3f %.3f' % (args.name, *(origin[k] - centre[k] for k in range(3))))

    if args.pilot:
        if not args.figure or not args.figure_origin:
            fail('--pilot takes --figure and --figure-origin')
        seat_pilot(Obj8(os.path.join(args.src, args.pilot)), args.figure, [float(x) for x in args.figure_origin.split(',')],
                   centre, args.out + '/pilot.obj', args.name, np.array([float(x) for x in args.pilot_at.split(',')]))

    # the textures and their .mat
    used = collections.defaultdict(list)
    for t in every + blades + hub:
        used[t.material] += [t.uvs]
    aliased = {spec_.split('=')[0] for spec_ in args.alias}
    for material in sorted(used):
        if material in aliased:
            continue
        if material in crops:
            base, (u0, v0, u1, v1) = crops[material]
            src = over.get(base) or textures[base]
            image = ac2obj.load_texture(src)
            w, h = image.size
            image = image.crop((round(u0 * w), round((1 - v1) * h), round(u1 * w), round((1 - v0) * h)))
            image.save('%s/%s.png' % (args.out, material))
            open('%s/%s.mat' % (args.out, material), 'w').write(ac2obj.GLASS_MAT % name_of(material))
            print('wrote %s.png %dx%d: glass cropped from %s, blended' % (material, image.size[0], image.size[1], os.path.basename(src)))
            continue
        if material in atlases:
            image = ac2obj.Image.new('RGBA', atlases[material], (0, 0, 0, 0))
            for m, (name_, x, y, size) in sorted(packs.items()):
                if name_ == material:
                    cell = ac2obj.load_texture(over.get(m) or textures[m])
                    image.paste(cell.resize((size, size), ac2obj.Image.LANCZOS) if cell.size != (size, size) else cell, (x, y))
            src = 'the packed textures'
        else:
            src = over.get(material) or textures[material]
            image = ac2obj.load_texture(src)
        covered, clear = ac2obj.clear_coverage(image, used[material])
        alpha = clear > 0.01 * covered
        (image if alpha else image.convert('RGB')).save('%s/%s.png' % (args.out, material))
        open('%s/%s.mat' % (args.out, material), 'w').write(ac2obj.MAT % (
            name_of(material), '\tsurface "alpha_test"\n\talpha_test 0.5\n' if alpha else ''))
        print('wrote %s.png %dx%d from %s: %d texels covered, %d clear%s' % (
            material, image.size[0], image.size[1], os.path.basename(src), covered, clear, ', so alpha_test' if alpha else ''))
        if material in normals:
            # the author's OpenGL normal map, as the _norm map the material resolves by suffix, taken to the
            # diffuse map's size by bicubic interpolation (not by a network, which would bend its vectors) and
            # renormalized; its alpha, X-Plane's specular, is dropped
            n = ac2obj.Image.open(normals[material]).convert('RGB')
            if n.size != image.size:
                n = n.resize(image.size, ac2obj.Image.BICUBIC)
            v = np.asarray(n, dtype=np.float64) / 127.5 - 1
            v /= np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6)
            ac2obj.Image.fromarray(np.rint((v + 1) * 127.5).astype(np.uint8)).save('%s/%s_norm.png' % (args.out, material))
            print('wrote %s_norm.png %dx%d from %s' % (material, image.size[0], image.size[1], os.path.basename(normals[material])))
    # a material that shares another's texture, so that its faces can be told apart by their material
    for spec_ in args.alias:
        material, _, other = spec_.partition('=')
        if material not in used or other not in used:
            fail('--alias %s: both materials must be used' % spec_)
        open('%s/%s.mat' % (args.out, material), 'w').write(open('%s/%s.mat' % (args.out, other)).read())
        print('wrote %s.mat: the texture of %s' % (material, other))
    for n, c in report:
        print('wrote %s: %d triangles' % (n, c))
    for kname, n in sorted(stats.items()):
        print('%s: %d' % (kname, n))
    for obj_, o in loaded:
        for kname, n in sorted(o.skipped.items()):
            print('%s: %s x%d, not read' % (os.path.basename(obj_), kname, n))
    print('bounds (game x y z) min %s max %s, size %s' % (
        ' '.join('%.3f' % (x - centre[i]) for i, x in enumerate(lo)), ' '.join('%.3f' % (x - centre[i]) for i, x in enumerate(hi)),
        ' '.join('%.3f' % (hi[i] - lo[i]) for i in range(3))))
    print('centre (game x y z, in the objects\' frame): %s' % ' '.join('%.5f' % c for c in centre))


if __name__ == '__main__':
    main()
