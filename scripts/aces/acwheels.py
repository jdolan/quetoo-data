"""
Lifts each aircraft's main wheels out of its airframe OBJ into an OBJ of their own, wheels.obj, with a
part in its aircraft.json that tells the client game how they roll, so that the client game draws them
as an entity of their own, turned about the axle by the distance the aircraft rolls over the ground.

The wheels are found by their shape, not by name, so that one rule serves FlightGear's models and
X-Plane's, which have no names. A tyre is a mesh of its own that is a flat disc: round, thinner than it
is wide, with its axle along y and its lowest point at the airframe's own, where an aircraft's main
wheels are. Its wheel is then everything else that is a mesh of its own and lies within the tyre's
cylinder, a little beyond its two faces: the wheel cover's discs, the spokes, the hub and the hub's
cap. What is not within it, the axle between the wheels, its fairing, the legs and the struts and their
fittings, stays in the airframe, as does a tail skid, which does not roll. Tyres that share a centre and
a radius are one axle's, though there be more than a pair, as the bombers' wheels are, in pairs on
either side; wheels that do not are another axle, which has a part of its own. A tail wheel would be
found the same way, but none of the aircraft has one. Where a model joins the wheels' spokes to the
axle in one mesh, FACES names the material whose faces within a wheel's cylinder are the wheel's.

The faces found are lifted whole: v, vt and vn text verbatim, and their usemtl, so that the textures,
the .mat files and the shading are the airframe's own. No face is created, dropped or moved. Each
aircraft's conversion is proved before anything is written: the new airframe and its wheels, read back,
hold exactly the faces the old airframe held, corner for corner and material for material, and every
face of the wheels lies within its axle's cylinder. Nothing but *.obj, the "parts" of aircraft.json
and the aircraft's models-<name>.txt is written, and nothing else in aircraft.json is touched
(acjson.py); no texture or .mat is touched. Run again, it reassembles the original from the airframe and
its wheels first, so it can be run over a converted aircraft. Run it after acparts.py, xp2obj.py or
fbx2obj.py, which write the parts afresh, and which give the wheels back to the airframe they read, and
before acbreak.py, which divides a bomber's wheels between its wings: run that again after it, as the
wheels it writes nest in no part.

The parts it writes are aircraft.json's, as acparts.py's are, with the driver wheels, which has no
travel, at the top level, after the parts that are not the wheels; a part made again keeps the hit
boxes of the part of its name:
  name     wheels, and wheels-2 for another axle: the model's name, as models/aircraft/<name>/<name>.obj
  model    <name>.obj
  driver   wheels
  pivot    a point on the axle's centre line, in the airframe's own coordinates (x toward the nose, y
           toward the left wing, z up)
  axis     the axle's direction, there, which points toward the left wing: the wheels roll forward as
           they turn right-handed about it
  radius   the tyre's radius, in metres, which the distance rolled is divided by to turn them

Usage: python3 scripts/aces/acwheels.py WORK [name ...]
  WORK  a scratch directory; each aircraft is staged in WORK/<name>/ (its OBJs, and a copy of its
        aircraft.json with the new parts) and, once proved, its *.obj are copied into the data and
        its parts written into the data's aircraft.json. With no names, every model: every
        directory with its airframe, <name>/<name>.obj. An aircraft that shares another's model
        (fokker-d7f) is that model.
  --stage-only   stage and prove, and write nothing to the data.
Needs numpy.
"""
import collections, importlib.util, os, re, shutil, sys, textwrap
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(os.path.dirname(HERE))
AIRCRAFT = DATA + '/target/aces/models/aircraft'
DOCS = DATA + '/target/aces/docs'

spec = importlib.util.spec_from_file_location('acparts', HERE + '/acparts.py')
acparts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acparts)
read_obj, write_obj, face_key, fmt, fail = acparts.read_obj, acparts.write_obj, acparts.face_key, acparts.fmt, acparts.fail
acjson, num = acparts.acjson, acparts.num

# A tyre's shape: its thickness, at most, as a fraction of its diameter; how far from round it may be, as
# a fraction of its diameter; the radii that a wheel may have, in metres; and how far above the airframe's
# lowest point the tyre's own may be, in metres.
THICKNESS = 0.5
ROUNDNESS = 0.08
RADII = (0.2, 0.6)
HEIGHT = 0.2

# Two tyres are on one axle if their centres and radii are within SAME_AXLE metres. A disc that is not,
# but whose centre is within SAME_CENTRE of an axle's, is on that axle: a cover, not a tyre.
SAME_AXLE = 0.01
SAME_CENTRE = 0.03

# A tyre whose thickness is more than this many degrees from y is canted, and turns about its own axle.
TILT = 0.5

# What is within a tyre's cylinder: how far beyond its radius, as a fraction of it, and how far beyond its
# inner and its outer face, in metres, a mesh may reach, which some aircraft's covers and hubs need more of.
REACH = 0.03
DEFAULT_INSIDE = 0.05
DEFAULT_OUTSIDE = 0.05
INSIDE = {'fokker-dr1': 0.07, 'sopwith-triplane': 0.08}
OUTSIDE = {'fokker-dr1': 0.07, 'sopwith-triplane': 0.08}

# The materials, by aircraft, whose faces are the wheels' own wherever they lie within a wheel's cylinder,
# even in a mesh that is more than the wheel, as the triplane's, in which one mesh holds both wheels'
# spokes and the axle between them.
FACES = {'sopwith-triplane': {'gear'}}


# ---------------------------------------------------------------------------------------------------
# The airframe, as meshes

class Mesh:
    """A set of faces that share vertex positions, which is a mesh of its own: a tyre, a hub, a strut."""
    def __init__(self, faces, points):
        self.faces, self.points = faces, points
        self.lo, self.hi = points.min(axis=0), points.max(axis=0)


def positions(obj):
    """Returns the OBJ's vertex positions, in the game's frame: v a b c is the game's (a, c, b)."""
    return np.array([(float(a), float(c), float(b)) for a, b, c in (t.split() for t in obj.v)])


def meshes_of(obj):
    """Returns the OBJ's faces as the meshes that share vertex positions, which is by text."""
    group, parent, ids = {}, [], []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for t in obj.v:
        ids.append(group.setdefault(t, len(group)))
        if ids[-1] == len(parent):
            parent.append(ids[-1])
    for mat, corners in obj.faces:
        a = find(ids[corners[0][0]])
        for c in corners[1:]:
            b = find(ids[c[0]])
            if a != b:
                parent[b] = a

    faces = collections.defaultdict(list)
    for k, (mat, corners) in enumerate(obj.faces):
        faces[find(ids[corners[0][0]])].append(k)
    p = positions(obj)
    out = []
    for ks in faces.values():
        used = sorted({c[0] for k in ks for c in obj.faces[k][1]})
        out.append(Mesh(ks, p[used]))
    return out


# ---------------------------------------------------------------------------------------------------
# Wheels

class Axle:
    """The wheels of one axle: the line they turn about, a point on it and its direction, which points toward
    the left wing; their tyres' radius; which meshes are their tyres; and their faces."""
    def __init__(self, tyres, pivot, axis):
        self.tyres, self.faces = tyres, []
        self.pivot, self.axis = np.array(pivot), np.array(axis)
        self.radius = max(float(self.radial(t.points).max()) for t in tyres)

    def along(self, points):
        """Returns each point's distance along the axle from the pivot."""
        return (points - self.pivot) @ self.axis

    def radial(self, points):
        """Returns each point's distance from the axle."""
        d = points - self.pivot
        return np.linalg.norm(d - np.outer(d @ self.axis, self.axis), axis=1)


def is_tyre(mesh, floor):
    """Returns whether the mesh is a flat round disc, with its axle along y, down at the airframe's floor."""
    d = mesh.hi - mesh.lo
    diameter = max(d[0], d[2])
    if not RADII[0] <= diameter / 2 <= RADII[1] or d[1] > THICKNESS * diameter or abs(d[0] - d[2]) > ROUNDNESS * diameter:
        return False
    return mesh.lo[2] <= floor + HEIGHT


def tyre_axis(mesh):
    """Returns the direction of the tyre's thickness, which is its axle's, toward the left wing."""
    centred = mesh.points - mesh.points.mean(axis=0)
    values, vectors = np.linalg.eigh(centred.T @ centred)
    axis = vectors[:, 0]
    return axis if axis[1] > 0 else -axis


def find_axles(meshes):
    """Returns the aircraft's axles of wheels, the main axle first: the tyres on one centre and radius,
    which must be on both sides, and be level. A tyre that is canted, as a splayed undercarriage's are,
    turns about its own line, and has an axle of its own."""
    floor = min(m.lo[2] for m in meshes)
    groups = []
    for t in sorted((m for m in meshes if is_tyre(m, floor)), key=lambda m: -(m.hi[0] - m.lo[0])):
        c = ((t.lo[0] + t.hi[0]) / 2, (t.lo[2] + t.hi[2]) / 2)
        r = max(t.hi[0] - t.lo[0], t.hi[2] - t.lo[2]) / 2
        for g in groups:
            if abs(g['c'][0] - c[0]) < SAME_AXLE and abs(g['c'][1] - c[1]) < SAME_AXLE and abs(g['r'] - r) < SAME_AXLE:
                g['tyres'].append(t)
                break
            if abs(g['c'][0] - c[0]) < SAME_CENTRE and abs(g['c'][1] - c[1]) < SAME_CENTRE:
                break                                                   # a cover, or a hub, on the same axle
        else:
            groups.append({'c': c, 'r': r, 'tyres': [t]})

    axles = []
    for g in groups:
        tyres = g['tyres']
        if not (any(t.lo[1] + t.hi[1] > 0 for t in tyres) and any(t.lo[1] + t.hi[1] < 0 for t in tyres)):
            continue
        tilts = [float(np.degrees(np.arccos(min(1.0, tyre_axis(t)[1])))) for t in tyres]
        if max(tilts) <= TILT:
            cx = float(np.mean([(t.lo[0] + t.hi[0]) / 2 for t in tyres]))
            cz = float(np.mean([(t.lo[2] + t.hi[2]) / 2 for t in tyres]))
            axles.append(Axle(tyres, (cx, 0.0, cz), (0.0, 1.0, 0.0)))
        else:
            for t in tyres:
                axis = np.round(tyre_axis(t), 4)
                axles.append(Axle([t], np.round(t.points.mean(axis=0), 4), axis / np.linalg.norm(axis)))
    return sorted(axles, key=lambda a: (-len(a.tyres), -a.radius, a.pivot[0], -a.pivot[1]))


def tilt(axle):
    """Returns the greatest angle, in degrees, between the axle and a tyre's thickness."""
    return max(float(np.degrees(np.arccos(min(1.0, abs(tyre_axis(t) @ axle.axis))))) for t in axle.tyres)


def window(name, axle, tyre):
    """Returns the side of the tyre's wheel, 1 for the left and -1 for the right, and its reach along the axle:
    the tyre's two faces and a little beyond, more on the outer side than the inner, which the legs are on."""
    along = axle.along(tyre.points)
    side = 1.0 if (tyre.lo[1] + tyre.hi[1]) > 0 else -1.0
    inside, outside = INSIDE.get(name, DEFAULT_INSIDE), OUTSIDE.get(name, DEFAULT_OUTSIDE)
    lo, hi = float(along.min()), float(along.max())
    return (lo - inside, hi + outside) if side > 0 else (lo - outside, hi + inside)


def within(axle, points, reach):
    """Returns whether every point is within the wheel's cylinder: its radius, and its reach along the axle."""
    along = axle.along(points)
    return bool(axle.radial(points).max() <= axle.radius * (1.0 + REACH) and along.min() >= reach[0] and along.max() <= reach[1])


def wheel_faces(name, obj, axle, meshes):
    """Returns the faces of the axle's wheels: every mesh within a tyre's cylinder and, from the meshes
    that reach beyond it, the faces of the materials FACES gives that are within one."""
    p = positions(obj)
    windows = [window(name, axle, t) for t in axle.tyres]
    faces = set()
    for m in meshes:
        if any(within(axle, m.points, w) for w in windows):
            faces.update(m.faces)
        elif name in FACES:
            for k in m.faces:
                mat, corners = obj.faces[k]
                if mat.split('/')[-1] in FACES[name] and any(within(axle, p[[c[0] for c in corners]], w) for w in windows):
                    faces.add(k)
    return sorted(faces)


# ---------------------------------------------------------------------------------------------------
# Parts

def wheel_part(part, axle):
    """The axle's wheels, a part of aircraft.json, flattened, at the top level."""
    return {'name': part, 'model': part + '.obj', 'driver': 'wheels', 'pivot': [num(x) for x in axle.pivot],
            'axis': [num(x) for x in axle.axis], 'radius': num(axle.radius), 'parent': None}


def wheel_models(flat):
    """Returns the model of each of the parts, flattened, that is of the wheels driver: each axle's own
    wheels before the pieces that acbreak.py divides them into (wheels-left, nested in its wing), as
    acbreak.py gives them, so that the wheels are reassembled in the order they were lifted."""
    wheels = [p for p in flat if p.get('driver') == 'wheels' and p.get('model')]
    axle = lambda p: re.sub(r'-(left|right|tail)$', '', p['name'])
    axles = []
    for p in wheels:
        if axle(p) not in axles:
            axles.append(axle(p))
    return [p['model'] for a in axles for p in sorted((p for p in wheels if axle(p) == a), key=lambda p: p['name'] != a)]


def without_wheels(flat):
    """The parts, flattened, less the wheels: a part nested in one goes to the wheels' parent."""
    up = {p['name']: p['parent'] for p in flat if p.get('driver') == 'wheels'}
    out = []
    for p in flat:
        if p['name'] in up:
            continue
        parent = p['parent']
        while parent in up:
            parent = up[parent]
        out.append(dict(p, parent=parent))
    return out


# ---------------------------------------------------------------------------------------------------
# Staging

NOTE = '; less its wheels, by scripts/aces/acwheels.py'


def stage(name, work):
    """Splits the aircraft's wheels out of its airframe in WORK/<name>, proves it, and returns the report, or
    None if it has no wheels."""
    where = '%s/%s' % (work, name)
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where)
    dest = '%s/%s' % (AIRCRAFT, name)

    # the original airframe: the airframe, with the faces of any wheels it was last split into
    original = read_obj('%s/%s.obj' % (dest, name))
    flat = acjson.read_flat(acjson.aircraft_json(dest))
    for model in wheel_models(flat):
        lifted = read_obj('%s/%s' % (dest, model))
        tables = [{t: i for i, t in enumerate(lines)} for lines in (original.v, original.vt, original.vn)]

        def index(k, text):
            lines = (original.v, original.vt, original.vn)[k]
            if text not in tables[k]:
                tables[k][text] = len(lines)
                lines.append(text)
            return tables[k][text]

        for mat, corners in lifted.faces:
            original.faces.append((mat, tuple((index(0, lifted.v[a]), index(1, lifted.vt[b]), index(2, lifted.vn[c])) for a, b, c in corners)))
            if mat not in original.materials:
                original.materials.append(mat)

    meshes = meshes_of(original)
    axles = find_axles(meshes)
    if not axles:
        return None

    owner = {}
    names = []
    for i, axle in enumerate(axles):
        part = 'wheels' if i == 0 else 'wheels-%d' % (i + 1)
        names.append(part)
        axle.faces = wheel_faces(name, original, axle, meshes)
        if not axle.faces:
            fail('%s: %s has no faces' % (name, part))
        for k in axle.faces:
            if k in owner:
                fail('%s: a face is in both %s and %s' % (name, owner[k], part))
            owner[k] = part
        if tilt(axle) > TILT:
            fail('%s: %s has tyres whose axle is %.1f degrees from its own' % (name, part, tilt(axle)))

    header = [l.rstrip('\n') for l in open('%s/%s.obj' % (dest, name)) if l.startswith('#')]
    header[0] = header[0].replace(NOTE, '') + NOTE
    comment = '%s of %s, lifted out of its airframe by scripts/aces/acwheels.py'
    for part, axle in zip(names, axles):
        write_obj('%s/%s.obj' % (where, part), original, [original.faces[k] for k in axle.faces], comment % (part, name))
    write_obj('%s/%s.obj' % (where, name), original, [f for k, f in enumerate(original.faces) if k not in owner], header[0][2:])
    text = open('%s/%s.obj' % (where, name)).read().split('\n', 1)[1]
    open('%s/%s.obj' % (where, name), 'w').write('\n'.join(header) + '\n' + text)
    acparts.stage_json(dest, where, without_wheels(flat) + [wheel_part(p, a) for p, a in zip(names, axles)])

    # proof: the airframe and its wheels, read back, hold the original's faces, corner for corner
    before = collections.Counter(face_key(original, f) for f in original.faces)
    after = collections.Counter()
    airframe = read_obj('%s/%s.obj' % (where, name))
    after.update(face_key(airframe, f) for f in airframe.faces)
    for part, axle in zip(names, axles):
        lifted = read_obj('%s/%s.obj' % (where, part))
        if len(lifted.faces) != len(axle.faces):
            fail('%s %s: %d faces written, %d lifted' % (name, part, len(lifted.faces), len(axle.faces)))
        after.update(face_key(lifted, f) for f in lifted.faces)
        points = np.array([(float(a), float(c), float(b)) for a, b, c in (t.split() for t in lifted.v)])
        if axle.radial(points).max() > axle.radius * (1.0 + REACH) + 1e-6:
            fail('%s %s: a face is outside its axle\'s cylinder' % (name, part))
    if before != after:
        fail('%s: the airframe and its wheels are not the original airframe, face for face' % name)
    return original, axles, names, where


def document(name, axles, names):
    """Records the split in the aircraft's models-<name>.txt, replacing any earlier record of it."""
    path = '%s/models-%s.txt' % (DOCS, name)
    text = open(path).read()
    marker = 'The wheels of '
    if marker in text:
        text = text[:text.index(marker)].rstrip('\n') + '\n'
    lines = ['%s (%d triangles, radius %s m)' % (p, len(a.faces), fmt(a.radius)) for p, a in zip(names, axles)]
    prose = (marker + name + ' are lifted out of ' + name + '.obj, by scripts/aces/acwheels.py, into OBJs of their own: ' +
             '; '.join(lines) + '. They are the tyres, which are found as the meshes that are flat round discs with their axle along y, '
             'down at the airframe\'s lowest point, and what lies within each tyre\'s own cylinder: the spokes, the covers and the hub. '
             'The axle between the wheels, its fairing, the legs and the struts stay in the airframe. The parts of its aircraft.json say '
             'where each axle is (its pivot and axis, in the airframe\'s coordinates) and the radius of its tyres, which the client '
             'game divides the distance that the aircraft rolls by to turn them. Each part\'s faces are the airframe\'s own, '
             'unchanged, in its coordinates and materials, and the airframe is the same less them: the script proves it, face for '
             'face, before it writes either. Run in the data\'s checkout, with Q its path, after acparts.py:')
    text += '\n' + textwrap.fill(prose, 100) + '\n    python3 $Q/scripts/aces/acwheels.py WORK ' + name + '\n'
    open(path, 'w').write(text)


def install(name, where, names):
    """Copies the staged OBJs into the data, and writes the staged parts into its aircraft.json:
    nothing else."""
    dest = '%s/%s' % (AIRCRAFT, name)
    for old in wheel_models(acjson.read_flat(acjson.aircraft_json(dest))):
        os.remove('%s/%s' % (dest, old))
    for f in os.listdir(where):
        if f.endswith('.obj'):
            shutil.copy('%s/%s' % (where, f), '%s/%s' % (dest, f))
    acparts.install_json(dest, where)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    work = args[0]
    names = acjson.model_names(args[1:], AIRCRAFT)
    print('%-20s %-8s %7s %8s  %-22s %s' % ('aircraft', 'part', 'faces', 'radius', 'pivot', 'axis'))
    for name in names:
        result = stage(name, work)
        if result is None:
            print('%-20s no wheels' % name)
            continue
        original, axles, parts, where = result
        for part, axle in zip(parts, axles):
            print('%-20s %-8s %7d %8s  %-22s %s  (%d tyres, tilt %.2f deg)' % (
                name, part, len(axle.faces), fmt(axle.radius), ' '.join(fmt(x) for x in axle.pivot),
                ' '.join(fmt(x) for x in axle.axis), len(axle.tyres), tilt(axle)))
        if '--stage-only' not in sys.argv:
            install(name, where, parts)
            document(name, axles, parts)


if __name__ == '__main__':
    main()
