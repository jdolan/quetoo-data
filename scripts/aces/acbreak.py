"""
Lifts each aircraft's wings and tail out of its airframe OBJ into OBJs of their own, with a part for
each in its aircraft.json, so that the client game can draw an aircraft that has broken up as the pieces
that separated and the aircraft that is left, and can scatter a crashed aircraft's wings and tail as
pieces.

A structure is found by where it lies, in the airframe's own coordinates (x toward the nose, y toward
the left wing, z up), not by name, so that one rule serves FlightGear's models, X-Plane's and the
rest:

  tail         every face aft of TAIL: a plane across the fuselage just ahead of the tailplane's leading
               edge. The tailplane and fin, the rear fuselage between, the tail skid, and a twin-boom
               aircraft's booms aft of it, with their bracing.
  wing-left    every other face whose centre is more than CUT metres to the left of the centre line: the
               left wing, or all of the left wings of a biplane or a triplane, their interplane struts
               and wires, the guns and the engine nacelles that they carry
  wing-right   the same, to the right
  (airframe)   what is left: the fuselage, its cabane and centre section over it, the engine, the
               undercarriage and the cockpit

A face is placed by the centre of its triangle, so no face is cut or moved; a wing's root, and the tail's
cut, follow the airframe's own triangles. CUT is just beyond the half-width of the fuselage, so that the
fuselage's own skin stays on it; where a wing has a root stub inside that width, the stub stays too. A
mesh that spans the centre line, as a biplane's upper wing does, is divided at it: its centre section
over the fuselage stays and its two sides go. CUT and TAIL are found from the airframe's meshes, from
the fuselage's width and the aft-most flat surface that spans the centre line, and are listed below
where they are not.

The faces found are lifted whole: v, vt and vn text verbatim, and their usemtl, so that the textures,
the .mat files and the shading are the airframe's own. No face is created, dropped or moved. Each
aircraft's conversion is proved before anything is written: the new airframe and its parts, read back,
hold exactly the faces the old airframe held, corner for corner and material for material, and every
face of a part lies where its part says. Nothing but *.obj, the "parts" of aircraft.json and the
aircraft's models-<name>.txt is written, and nothing else in aircraft.json is touched (acjson.py); no
texture or .mat is touched. Run again, it reassembles the original from the airframe and its parts
first, so it can be run over a converted aircraft. Run it LAST, after acparts.py, acwheels.py, xp2obj.py
and fbx2obj.py, which write the parts afresh and give the wings and the tail back to the airframe they
read.

The wheels are lifted by acwheels.py as one part to an axle; where an axle's tyres lie to both sides,
as a bomber's do, under its engines, the wheels' faces are divided by the same rule into parts of their
own, wheels-left and wheels-right, which have the axle's pivot, axis and radius, so that each rolls as
before and each can go with its wing.

aircraft.json's "parts" gets a part for each structure that is found, ahead of every other, at the top
level, as a structure nests in no part; a structure made again keeps the hit boxes of the part of its
name:
  name     wing-left, wing-right or tail, and its model's name: models/aircraft/<aircraft>/<name>.obj
  model    the part's OBJ
  break    left, right or tail: which structure it is. The part has no driver, hinge or travel: it is
           drawn in place, with the airframe, until the structure separates, when it falls as a piece
  pivot    the part's centre of mass, in the airframe's coordinates, taken as its triangles' area-weighted
           centre, which it tumbles about
  rest     the distance, in metres, from the pivot down to the part's lowest point, as the aircraft
           level: how high the pivot is when it lies flat on the ground
  radius   the distance, in metres, from the pivot to the part's farthest point
and each control surface, and each wheel part, that lies within a structure is nested in it, in its
"parts", so that it goes with it: the ailerons with their wing, the elevator and rudder with the tail.

Usage: python3 scripts/aces/acbreak.py WORK [name ...]
  WORK  a scratch directory; each aircraft is staged in WORK/<name>/ (its OBJs, and a copy of its
        aircraft.json with the new parts) and, once proved, its *.obj are copied into the data, its
        parts written into the data's aircraft.json, and its models-<name>.txt written. With no names,
        every model: every directory with its airframe, <name>/<name>.obj. An aircraft that shares
        another's model (fokker-d7f) is that model.
  --stage-only   stage and prove, and write nothing to the data.
  --plot         write WORK/<name>/break.png, the top and side views, coloured by part.
Needs numpy and Pillow.
"""
import collections, importlib.util, os, re, shutil, sys, textwrap
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(os.path.dirname(HERE))
AIRCRAFT = DATA + '/target/aces/models/aircraft'
DOCS = DATA + '/target/aces/docs'

spec = importlib.util.spec_from_file_location('acwheels', HERE + '/acwheels.py')
acwheels = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acwheels)
read_obj, write_obj, face_key, fmt, fail = acwheels.read_obj, acwheels.write_obj, acwheels.face_key, acwheels.fmt, acwheels.fail
positions, meshes_of = acwheels.positions, acwheels.meshes_of
acparts, acjson, num = acwheels.acparts, acwheels.acjson, acwheels.num

# The most parts an aircraft may have, which the client game's CG_MAX_PARTS says.
MAX_PARTS = 24

# How far, in metres, a face's centre must lie to a side of the centre line, beyond the fuselage's
# half-width, to be a wing's.
MARGIN = 0.02

# Where the found planes are wrong. CUT is the distance of the wings' plane from the centre line and TAIL
# the x of the tail's plane, in metres. Found from the airframe: the fuselage is the mesh with the most faces among
# those as long as half the aircraft, and the tail's plane the leading edge of the aft-most flat
# surface that spans the centre line.
CUT = {'airco-dh2': 0.4, 'ansaldo-sva5': 0.55, 'caproni-ca3': 0.72, 'caudron-g3': 0.5, 'caudron-g4': 0.5}
TAIL = {'airco-dh2': -1.99, 'albatros-b2': -2.0, 'ansaldo-sva5': -1.8, 'caproni-ca3': -3.57, 'caudron-g3': -2.21,
        'caudron-g4': -2.24, 'fokker-dr1': -0.75, 'fokker-e3': -1.8, 'handley-page-o400': -6.95, 'siemens-schuckert-d4': -1.2}

# A wheel goes with a wing only if it is farther than this from the centre line, in metres: the gear of a
# single-engined aircraft is on its fuselage, and a bomber's, under its engines, is on its wings.
WHEELS = 1.5

STRUCTURES = ('wing-left', 'wing-right', 'tail')
KINDS = {'wing-left': 'left', 'wing-right': 'right', 'tail': 'tail'}
CONTROLS = ('elevator', 'aileron', 'rudder')
PIECE = re.compile(r'^(wheels(?:-\d+)?)-(left|right|tail)$')
NOTE = '; less its wings and tail, by scripts/aces/acbreak.py'

# ---------------------------------------------------------------------------------------------------
# Parts: aircraft.json's, flattened (acjson.py), each a dict of its keys and its parent's name


def put(part, key, value):
    """Returns the part with the key set."""
    return dict(part, **{key: value})


# ---------------------------------------------------------------------------------------------------
# OBJ

def absorb(into, lifted):
    """Appends the faces of another OBJ to this one, by text."""
    tables = [{t: i for i, t in enumerate(lines)} for lines in (into.v, into.vt, into.vn)]

    def index(k, text):
        lines = (into.v, into.vt, into.vn)[k]
        if text not in tables[k]:
            tables[k][text] = len(lines)
            lines.append(text)
        return tables[k][text]

    for mat, corners in lifted.faces:
        into.faces.append((mat, tuple((index(0, lifted.v[a]), index(1, lifted.vt[b]), index(2, lifted.vn[c])) for a, b, c in corners)))
        if mat not in into.materials:
            into.materials.append(mat)


def centres(obj):
    """Returns the centre of each face's triangle, and its area, in the game's frame."""
    p = positions(obj)
    if not obj.faces:
        return np.zeros((0, 3)), np.zeros(0)
    idx = np.array([[c[0] for c in corners] for mat, corners in obj.faces])
    a, b, c = p[idx[:, 0]], p[idx[:, 1]], p[idx[:, 2]]
    return (a + b + c) / 3.0, 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


def samples(obj):
    """Returns seven points on each face's triangle, for the plots, and the face each is of."""
    p = positions(obj)
    if not obj.faces:
        return np.zeros((0, 3)), np.zeros(0, dtype=int)
    idx = np.array([[c[0] for c in corners] for mat, corners in obj.faces])
    a, b, c = p[idx[:, 0]], p[idx[:, 1]], p[idx[:, 2]]
    m = (a + b + c) / 3.0
    pts = [m] + [m + 0.8 * (x - m) for x in (a, b, c)] + [m + 0.8 * ((x + y) / 2 - m) for x, y in ((a, b), (b, c), (c, a))]
    return np.vstack(pts), np.tile(np.arange(len(obj.faces)), 7)


def points_of(obj, faces):
    p = positions(obj)
    used = sorted({c[0] for mat, corners in faces for c in corners})
    return p[used]


def kind_of(point, cut, tail):
    """Returns which structure a point is of: tail, left, right or None."""
    if point[0] < tail:
        return 'tail'
    if point[1] > cut:
        return 'left'
    if point[1] < -cut:
        return 'right'
    return None


def classify(obj, cut, tail):
    """Returns the structure of each face, by the centre of its triangle."""
    c, _ = centres(obj)
    kinds = np.full(len(obj.faces), '', dtype=object)
    kinds[c[:, 1] < -cut] = 'right'
    kinds[c[:, 1] > cut] = 'left'
    kinds[c[:, 0] < tail] = 'tail'
    return kinds


# ---------------------------------------------------------------------------------------------------
# Finding the planes

def find_planes(name, obj):
    """Returns CUT and TAIL for the airframe, from its meshes."""
    meshes = meshes_of(obj)
    allp = np.vstack([m.points for m in meshes])
    lo, hi = allp.min(0), allp.max(0)
    length = hi[0] - lo[0]

    longs = [m for m in meshes if m.hi[0] - m.lo[0] >= 0.45 * length]
    fuselage = max(longs, key=lambda m: len(m.faces))
    width = max(abs(fuselage.lo[1]), abs(fuselage.hi[1]))
    cut = round(width + MARGIN, 2)

    tail = None
    candidates = [m for m in meshes if len(m.faces) >= 8 and m.hi[1] - m.lo[1] > 1.0 and
                  m.hi[2] - m.lo[2] < 0.3 * (m.hi[1] - m.lo[1]) and m.lo[1] < 0.3 and m.hi[1] > -0.3 and
                  0.5 * (m.lo[0] + m.hi[0]) < lo[0] + 0.5 * length]
    if candidates:
        tail = round(min(candidates, key=lambda m: m.lo[0]).hi[0], 2)
    return CUT.get(name, cut), TAIL.get(name, tail)


# ---------------------------------------------------------------------------------------------------
# Staging

def reassemble(name):
    """Returns the airframe with its structures' faces given back, the parts of aircraft.json, flattened,
    less the structures' and the wheels' pieces', and each axle's wheels OBJ with its pieces given back."""
    dest = '%s/%s' % (AIRCRAFT, name)
    original = read_obj('%s/%s.obj' % (dest, name))
    flat = acjson.read_flat(acjson.aircraft_json(dest))

    kept, wheels, pieces = [], {}, collections.defaultdict(list)
    for b in flat:
        part = b['name']
        if b.get('break') is not None:
            absorb(original, read_obj('%s/%s' % (dest, b['model'])))
        elif b.get('driver') == 'wheels' and PIECE.match(part):
            pieces[PIECE.match(part).group(1)].append(b)
        else:
            kept.append(b)

    structures = set(STRUCTURES)
    out = []
    for b in kept:
        if b['parent'] in structures or PIECE.match(b['parent'] or ''):
            b = put(b, 'parent', None)
        out.append(b)
        if b.get('driver') == 'wheels' and b.get('model'):
            wheels[b['name']] = (b, read_obj('%s/%s' % (dest, b['model'])))
    for base, group in pieces.items():
        if base not in wheels:
            b = put(put(put(group[0], 'parent', None), 'name', base), 'model', base + '.obj')
            b.pop('hitBoxes', None)
            wheels[base] = (b, read_obj('%s/%s' % (dest, group[0]['model'])))
            wheels[base][1].faces = []
            out.append(b)
        for g in group:
            absorb(wheels[base][1], read_obj('%s/%s' % (dest, g['model'])))
    return original, out, wheels


def summary(obj, faces):
    """Returns a part's centre of mass, its rest height and its radius."""
    sub = collections.namedtuple('Sub', 'v vt vn faces')(obj.v, obj.vt, obj.vn, faces)
    c, area = centres(sub)
    pivot = (c * area[:, None]).sum(0) / area.sum()
    pts = points_of(obj, faces)
    return pivot, pivot[2] - pts[:, 2].min(), np.linalg.norm(pts - pivot, axis=1).max()


def stage(name, work):
    """Splits the aircraft's wings and tail out of its airframe in WORK/<name>, proves it, and returns the
    report."""
    where = '%s/%s' % (work, name)
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where)
    dest = '%s/%s' % (AIRCRAFT, name)

    original, blocks, wheels = reassemble(name)
    cut, tail = find_planes(name, original)
    if tail is None:
        tail = -1.8
        print('acbreak: %s: no tailplane found; give TAIL' % name)
    kinds = classify(original, cut, tail)
    counts = collections.Counter(kinds)

    header = [l.rstrip('\n') for l in open('%s/%s.obj' % (dest, name)) if l.startswith('#')]
    header[0] = header[0].replace(NOTE, '') + NOTE

    made, body = [], []
    parts = {}                                                          # kind -> (faces, summary)
    for kind in ('left', 'right', 'tail'):
        faces = [f for f, k in zip(original.faces, kinds) if k == kind]
        if faces:
            parts[kind] = faces
    for k, f in zip(kinds, original.faces):
        if not k:
            body.append(f)

    new_blocks = []
    models = {}
    for kind, part in (('left', 'wing-left'), ('right', 'wing-right'), ('tail', 'tail')):
        if kind not in parts:
            continue
        pivot, rest, radius = summary(original, parts[kind])
        new_blocks.append({'name': part, 'model': part + '.obj', 'break': kind, 'pivot': [num(x) for x in pivot],
                           'rest': num(rest), 'radius': num(radius), 'parent': None})
        write_obj('%s/%s.obj' % (where, part), original, parts[kind],
                  '%s of %s, lifted out of its airframe by scripts/aces/acbreak.py' % (part, name))
        models[part] = parts[kind]

    # control surfaces and wheels go with the structure they lie in
    structure_of = {}
    for b in blocks:
        part, model = b['name'], b.get('model')
        if b.get('driver') == 'wheels':
            continue
        if model:
            sub = read_obj('%s/%s' % (dest, model))
            ks = collections.Counter(classify(sub, cut, tail))
            ks.pop('', None)
            kind = ks.most_common(1)[0][0] if ks else None
        else:
            kind = kind_of([float(x) for x in b['pivot']], cut, tail)
        structure_of[part] = kind

    wheel_blocks = []
    wheel_models = {}
    for base, (b, obj) in wheels.items():
        ks = classify(obj, max(cut, WHEELS), tail)
        sides = {}
        for kind in ('left', 'right', 'tail'):
            faces = [f for f, k in zip(obj.faces, ks) if k == kind]
            if faces:
                sides[kind] = faces
        rest = [f for f, k in zip(obj.faces, ks) if not k]
        if rest:
            write_obj('%s/%s.obj' % (where, base), obj, rest, '%s of %s, lifted out of its airframe by scripts/aces/acwheels.py' % (base, name))
            wheel_blocks.append(b)
            wheel_models[base] = rest
        for kind, faces in sides.items():
            piece = '%s-%s' % (base, kind)
            pb = put(put(b, 'name', piece), 'model', piece + '.obj')
            pb.pop('hitBoxes', None)
            pb = put(pb, 'parent', {'left': 'wing-left', 'right': 'wing-right', 'tail': 'tail'}[kind])
            write_obj('%s/%s.obj' % (where, piece), obj, faces, '%s of %s, divided from %s by scripts/aces/acbreak.py' % (piece, name, base))
            wheel_blocks.append(pb)
            wheel_models[piece] = faces
        if not rest:
            # the base has no faces left; its block goes, its pieces carry the axle's own
            pass

    # parents: each chain's root goes with its structure
    by_name = {b['name']: b for b in blocks}
    out_blocks = []
    root_of = {}
    for b in blocks:
        part = b['name']
        if b.get('driver') == 'wheels':
            continue
        r = b
        while r['parent']:
            r = by_name[r['parent']]
        root_of[part] = r['name']
    for b in blocks:
        part = b['name']
        if b.get('driver') == 'wheels':
            continue
        if b['parent'] is None and structure_of.get(part):
            names = {'left': 'wing-left', 'right': 'wing-right', 'tail': 'tail'}
            if names[structure_of[part]] in models:
                b = put(b, 'parent', names[structure_of[part]])
        out_blocks.append(b)

    # the airframe
    write_obj('%s/%s.obj' % (where, name), original, body, header[0][2:])
    text = open('%s/%s.obj' % (where, name)).read().split('\n', 1)[1]
    open('%s/%s.obj' % (where, name), 'w').write('\n'.join(header) + '\n' + text)

    final = new_blocks + out_blocks + wheel_blocks
    if len(final) > MAX_PARTS:
        fail('%s: %d parts, more than %d' % (name, len(final), MAX_PARTS))
    acparts.stage_json(dest, where, final)

    # proof: the airframe and the parts, read back, hold the original's faces, corner for corner
    before = collections.Counter(face_key(original, f) for f in original.faces)
    after = collections.Counter()
    airframe = read_obj('%s/%s.obj' % (where, name))
    after.update(face_key(airframe, f) for f in airframe.faces)
    c, _ = centres(airframe)
    if len(c) and ((np.abs(c[:, 1]) > cut).any() or (c[:, 0] < tail).any()):
        fail('%s: the airframe has a face in a structure' % name)
    for part, faces in models.items():
        lifted = read_obj('%s/%s.obj' % (where, part))
        if len(lifted.faces) != len(faces):
            fail('%s %s: %d faces written, %d lifted' % (name, part, len(lifted.faces), len(faces)))
        after.update(face_key(lifted, f) for f in lifted.faces)
        c, _ = centres(lifted)
        want = {'wing-left': c[:, 1] > cut, 'wing-right': c[:, 1] < -cut, 'tail': c[:, 0] < tail}[part]
        if not want.all():
            fail('%s %s: a face is not where its part says' % (name, part))
    wheel_before = collections.Counter()
    wheel_after = collections.Counter()
    for base, (b, obj) in wheels.items():
        wheel_before.update(face_key(obj, f) for f in obj.faces)
    for part, faces in wheel_models.items():
        lifted = read_obj('%s/%s.obj' % (where, part))
        wheel_after.update(face_key(lifted, f) for f in lifted.faces)
    if before != after:
        fail('%s: the airframe and its structures are not the original airframe, face for face' % name)
    if wheel_before != wheel_after:
        fail('%s: the wheels and their pieces are not the original wheels, face for face' % name)
    return dict(name=name, where=where, cut=cut, tail=tail, counts=counts, models=models, blocks=final,
                wheel_models=wheel_models, original=original, kinds=kinds, wheels=wheels, structure_of=structure_of,
                body=len(body))


def document(report):
    name = report['name']
    path = '%s/models-%s.txt' % (DOCS, name)
    text = open(path).read()
    marker = 'The wings and tail of '
    if marker in text:
        text = text[:text.index(marker)].rstrip('\n') + '\n'
    lines = ['%s (%d triangles)' % (p, len(f)) for p, f in report['models'].items()]
    prose = (marker + name + ' are lifted out of ' + name + '.obj, by scripts/aces/acbreak.py, into OBJs of their own: ' +
             '; '.join(lines) + '. They are found by where they lie: the tail is every face aft of x = %s m, the wings every other face '
             'more than %s m to a side of the centre line, so that the fuselage, its centre section and cabane, the engine and the '
             'undercarriage stay in the airframe. A wing carries its interplane struts, wires, guns and engine nacelles. The parts of its '
             'aircraft.json give each a pivot, at its centre of mass, which it tumbles about when it separates, and the control surfaces '
             'and wheels that lie within it are nested in it, so that they go with it. Each part\'s faces are the airframe\'s own, '
             'unchanged, in its coordinates and materials, and the airframe is the same less them: the script proves it, face for face, '
             'before it writes either. Run in the data\'s checkout, with Q its path, after acparts.py and acwheels.py:'
             % (fmt(report['tail']), fmt(report['cut'])))
    text += '\n' + textwrap.fill(prose, 100) + '\n    python3 $Q/scripts/aces/acbreak.py WORK ' + name + '\n'
    open(path, 'w').write(text)


def install(report):
    dest = '%s/%s' % (AIRCRAFT, report['name'])
    for b in acjson.read_flat(acjson.aircraft_json(dest)):
        if b.get('break') is not None or (b.get('driver') == 'wheels' and PIECE.match(b['name'])):
            if os.path.exists('%s/%s' % (dest, b['model'])):
                os.remove('%s/%s' % (dest, b['model']))
    for f in os.listdir(report['where']):
        if f.endswith('.obj'):
            shutil.copy('%s/%s' % (report['where'], f), '%s/%s' % (dest, f))
    acparts.install_json(dest, report['where'])
    # a wheels OBJ whose faces all went to pieces is not written, and its old file goes too: no part
    # names it, and acwheels.py reassembles the wheels from their pieces
    flat = acjson.read_flat(acjson.aircraft_json(dest))
    names = {b['name'] for b in flat}
    for b in flat:
        m = PIECE.match(b['name'])
        if b.get('driver') == 'wheels' and m and m.group(1) not in names:
            stale = '%s/%s.obj' % (dest, m.group(1))
            if os.path.exists(stale):
                os.remove(stale)
    document(report)


# ---------------------------------------------------------------------------------------------------
# Plots

COLOURS = {'': (150, 150, 150), 'left': (220, 60, 60), 'right': (60, 180, 80), 'tail': (70, 110, 230),
           'control': (240, 200, 40), 'wheels': (240, 130, 20)}


def plot(report, size=900):
    from PIL import Image, ImageDraw
    original, kinds = report['original'], report['kinds']
    dest = '%s/%s' % (AIRCRAFT, report['name'])
    c, owner = samples(original)
    layers = [(c, kinds[owner])]
    for b in report['blocks']:
        if b.get('driver') in CONTROLS and b.get('model'):
            sub = read_obj('%s/%s' % (dest, b['model']))
            sc, _ = samples(sub)
            layers.append((sc, np.full(len(sc), 'control', dtype=object)))
    for part, faces in report['wheel_models'].items():
        pass
    for base, (b, obj) in report['wheels'].items():
        wc, _ = samples(obj)
        layers.append((wc, np.full(len(wc), 'wheels', dtype=object)))
    allc = np.vstack([l[0] for l in layers])
    lo, hi = allc.min(0), allc.max(0)
    span = max(hi[0] - lo[0] + (hi[2] - lo[2]) + 1.0, hi[1] - lo[1]) + 1.0
    scale = size / max(hi[1] - lo[1] + 1.0, hi[0] - lo[0] + 1.0)
    w, hgt = int((hi[1] - lo[1] + 1.0) * scale), int((hi[0] - lo[0] + 1.0) * scale)
    sw, sh = int((hi[0] - lo[0] + 1.0) * scale), int((hi[2] - lo[2] + 1.0) * scale)
    img = Image.new('RGB', (w + sw + 20, max(hgt, sh) + 20), (255, 255, 255))
    arr = np.array(img)
    order = ['', 'control', 'wheels', 'left', 'right', 'tail']
    for kind in order:
        colour = COLOURS[kind]
        for pts, ks in layers:
            sel = pts[ks == kind]
            if not len(sel):
                continue
            # top view: nose up, left wing to the left; side view: nose to the right
            px = ((hi[1] + 0.5 - sel[:, 1]) * scale).astype(int)
            py = ((hi[0] + 0.5 - sel[:, 0]) * scale).astype(int)
            for dx in (0, 1):
                for dy in (0, 1):
                    arr[np.clip(py + dy, 0, arr.shape[0] - 1), np.clip(px + dx, 0, arr.shape[1] - 1)] = colour
            sx = w + 20 + ((sel[:, 0] - lo[0] + 0.5) * scale).astype(int)
            sy = ((hi[2] + 0.5 - sel[:, 2]) * scale).astype(int)
            for dx in (0, 1):
                for dy in (0, 1):
                    arr[np.clip(sy + dy, 0, arr.shape[0] - 1), np.clip(sx + dx, 0, arr.shape[1] - 1)] = colour
    img = Image.fromarray(arr)
    d = ImageDraw.Draw(img)
    # the planes: y = +-cut, x = tail
    for y in (report['cut'], -report['cut']):
        px = int((hi[1] + 0.5 - y) * scale)
        d.line([(px, 0), (px, hgt)], fill=(0, 0, 0))
    py = int((hi[0] + 0.5 - report['tail']) * scale)
    d.line([(0, py), (w, py)], fill=(0, 0, 0))
    sx = w + 20 + int((report['tail'] - lo[0] + 0.5) * scale)
    d.line([(sx, 0), (sx, sh)], fill=(0, 0, 0))
    d.text((5, 5), '%s cut %.2f tail %.2f' % (report['name'], report['cut'], report['tail']), fill=(0, 0, 0))
    img.save(report['where'] + '/break.png')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    work = args[0]
    names = acjson.model_names(args[1:], AIRCRAFT)
    print('%-22s %5s %6s %8s %8s %8s %8s  %s' % ('aircraft', 'cut', 'tail', 'airframe', 'left', 'right', 'tail', 'children'))
    for name in names:
        report = stage(name, work)
        k = report['counts']
        children = []
        for b in report['blocks']:
            if b['parent'] in STRUCTURES or PIECE.match(b['parent'] or ''):
                children.append('%s>%s' % (b['name'], b['parent']))
        print('%-22s %5.2f %6.2f %8d %8d %8d %8d  %s' % (name, report['cut'], report['tail'], report['body'], k['left'], k['right'], k['tail'],
                                                         ' '.join(children)))
        if '--plot' in sys.argv:
            plot(report)
        if '--stage-only' not in sys.argv:
            install(report)


if __name__ == '__main__':
    main()
