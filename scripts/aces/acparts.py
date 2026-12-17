"""
Lifts each aircraft's control surfaces (elevator, ailerons, rudder) out of its airframe OBJ into OBJs of
their own, with the parts of the aircraft's aircraft.json that tell the client game how each turns, so
that the client game draws every surface as its own entity, deflected by what its pilot flies.

FlightGear animates its surfaces by name: an <animation> rotates the objects it names, and everything
beneath them in the AC3D tree, about a centre and an axis, by a factor or a table of the surface's
property. This reads those animations (expanding the names that group objects), finds each animated
object's own triangles in the aircraft's AC3D file, and finds those triangles in the shipped airframe by
position, with no help from the conversion's own state. The shipped airframe's origin is the centre of
the whole converted aircraft's bounds, which is not recorded anywhere, so the offset between the two is
found by voting: every sampled surface vertex minus every airframe vertex, and the most common
difference wins.

The faces found are lifted whole: v, vt and vn text verbatim, and their usemtl, so that the textures,
the .mat files and the shading are the airframe's own. No face is created, dropped or moved. Each
aircraft's conversion is proved before anything is written: the new airframe and its parts, read back,
hold exactly the faces the old airframe held, corner for corner and material for material, and each
part holds exactly the triangles its AC3D objects triangulate to. Nothing but *.obj and the "parts" of
aircraft.json is written, and nothing else in aircraft.json is touched (acjson.py); no texture or .mat
is touched. Run again, it reassembles the original from the airframe and its parts first, so it can be
run over a converted aircraft. That includes the wheels that acwheels.py lifts and the wings and tail
that acbreak.py lifts, which it gives back to the airframe, with the parts it writes afresh: run
acwheels.py and then acbreak.py after it. A part made afresh keeps the hit boxes of the part of its
name; those of a part that is not made again are lost, and it says so.

FlightGear's signs are those of its own flight model, which says nothing of ours, so the sign of each
surface comes from its geometry: each turns so that, at full positive deflection, the elevator's
trailing edge is up (stick aft), the right aileron's up and the left's down (stick right), and the
rudder's to the right. One animation's flip carries to the animations nested in it. A part has the
travel of its animation in degrees at full deflection. Control cables, linkages and the like that
FlightGear moves by animations of their own stay in the airframe, as do surfaces it scales.

The parts are the top-level "parts" of models/aircraft/<aircraft>/aircraft.json, an object to a part,
each nesting the parts it turns in its own "parts" (aces-sources' plans/aircraft-json.md):
  name     the part's name, and its model's: models/aircraft/<aircraft>/<name>.obj
  model    <name>.obj; omitted for a part that only turns the parts nested in it
  driver   elevator, aileron or rudder: the deflection, from -1 to 1, that turns it; or wheels, which
           acwheels.py writes, which has a radius, in metres, and no travel, and which the ground turns,
           as the aircraft rolls on it
  pivot    a point on its hinge line, in the airframe's own coordinates (x toward the nose, y toward the
           left wing, z up)
  axis     the hinge line's direction, there
  travel   pairs of the deflection and the degrees it turns by, [[-1, -15], [1, 15]], piecewise linear,
           held beyond its ends
  parts    the parts nested in it, which it turns about its own pivot as well
  fixed    true for a part that stays on when its control is shot away, and goes slack: a warping
           wing's, which is the wing itself (FIXED)

Usage: python3 scripts/aces/acparts.py WORK [name ...]
  WORK  a scratch directory; each aircraft is staged in WORK/<name>/ (its OBJs, and a copy of its
        aircraft.json with the new parts) and, once proved, its *.obj are copied into the data and
        its parts written into the data's aircraft.json. With no names, all 15.
  --stage-only   stage and prove, and write nothing to the data.
Needs numpy and Pillow (for ac2obj.py, whose AC3D reader this uses).
"""
import collections, importlib.util, math, os, re, shutil, sys, textwrap
import xml.etree.ElementTree as ET
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.dirname(os.path.dirname(HERE))
AIRCRAFT = DATA + '/target/aces/models/aircraft'
DOCS = DATA + '/target/aces/docs'
SOURCES = '/Users/jdolan/Coding/aces-sources'

spec = importlib.util.spec_from_file_location('ac2obj', HERE + '/ac2obj.py')
ac2obj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac2obj)

spec = importlib.util.spec_from_file_location('acjson', HERE + '/acjson.py')
acjson = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acjson)

# Each aircraft's FlightGear AC3D model and the XML that animates it, under SOURCES.
MODELS = {
    'albatros-b2': ('albatros-dl/x/Albatros-BII/Models/albatrosbII.ac', 'albatros-dl/x/Albatros-BII/Models/albatrosbII.xml'),
    'breguet-14': ('dl-Breguet-14/x/Breguet-14/Models/breguet14.ac', 'dl-Breguet-14/x/Breguet-14/Models/breguet14.xml'),
    'caproni-ca3': ('dl-Caproni-Ca3/x/Caproni-Ca3/Models/ca3.ac', 'dl-Caproni-Ca3/x/Caproni-Ca3/Models/ca3.xml'),
    'sopwith-camel': ('camel-dl/x/sopwithCamel/Models/camel.ac', 'camel-dl/x/sopwithCamel/Models/sopwithCamel-model-Y.xml'),
    'caudron-g3': ('caudron-g3/dl/x/Caudron-G3/Models/g3.ac', 'caudron-g3/dl/x/Caudron-G3/Models/g3.xml'),
    'caudron-g4': ('caudron-g4/dl/x/Caudron-G4/Models/g4.ac', 'caudron-g4/dl/x/Caudron-G4/Models/g4.xml'),
    'airco-dh2': ('dh2/dl/x/Airco-DH2/Models/dh2.ac', 'dh2/dl/x/Airco-DH2/Models/dh2.xml'),
    'fokker-dr1': ('aircraft/fg/Aircraft/fkdr1/Models/dr1.ac', 'aircraft/fg/Aircraft/fkdr1/Models/dr1.xml'),
    'fokker-e3': ('fokker-e3/dl/x/Fokker-Eindecker-EIII/Models/eiii.ac', 'fokker-e3/dl/x/Fokker-Eindecker-EIII/Models/eiii.xml'),
    'gotha-g5': ('gotha-g5/dl/x/Gotha-G-V/Models/GV.ac', 'gotha-g5/dl/x/Gotha-G-V/Models/GV.xml'),
    'handley-page-o400': ('hp-o400/dl/x/Handley-Page-O-400/Models/hpO400.ac', 'hp-o400/dl/x/Handley-Page-O-400/Models/hpO400.xml'),
    'nieuport-11': ('nieuport11/dl/x/Nieuport-11/Models/nieuport11.ac', 'nieuport11/dl/x/Nieuport-11/Models/nieuport11.xml'),
    'raf-se5a': ('se5a/dl/x/RAF-S-E-5/Models/se5.ac', 'se5a/dl/x/RAF-S-E-5/Models/se5.xml'),
    'spad-s7': ('aircraft/fg/Aircraft/SPAD-VII/Models/spadvii.ac', 'aircraft/fg/Aircraft/SPAD-VII/Models/spadvii.xml'),
    'ansaldo-sva5': ('sva5/dl/x/Ansaldo-SVA5/Models/sva5.ac', 'sva5/dl/x/Ansaldo-SVA5/Models/sva5.xml'),
}

# Linkages, wires and rods are left in the airframe if an animation of their own moves them.
LINKAGE = re.compile(r'cable|wire|liaison|barre|axes|link|rod|tringle', re.I)

# Objects that FlightGear animates with a surface's property and that are not surfaces: the Camel's
# rudder bar is in its cockpit, and the DH.2's elevators are a plate on its nose that its control
# linkage turns. (The cockpit's controls are a later part's.)
SKIP = {'sopwith-camel': {'rudder_bar'}, 'airco-dh2': {'elevators'}}

TOLERANCE = 4e-5                                                        # metres, between a position and its match
CELL = 1e-3


def fail(msg):
    sys.exit('acparts: ' + msg)


# ---------------------------------------------------------------------------------------------------
# FlightGear's animations

class Animation:
    def __init__(self, index, driver, objects, prop, table, center, axis):
        self.index, self.driver, self.objects, self.prop = index, driver, objects, prop
        self.table = table                                              # [(input, degrees)]
        self.center, self.axis = center, axis                           # FlightGear's frame: x aft, y right, z up


def driver_of(prop):
    """Returns which of our deflections FlightGear's property is, or None for any other."""
    p = prop.lower()
    for driver in ('elevator', 'aileron', 'rudder'):
        if driver in p:
            return driver
    return None


def read_animations(path):
    """Returns the XML's rotate animations of the elevator, ailerons and rudder, in file order."""
    root = ET.parse(path).getroot()
    groups, animations = {}, []

    def expand(names):
        out = []
        for n in names:
            out += expand(groups[n]) if n in groups else [n]
        return out

    def number(a, tag):
        t = a.findtext(tag)
        return float(t) if t is not None and t.strip() else None

    for a in root.iter('animation'):
        names = [o.text.strip() for o in a.findall('object-name') if o.text]
        kind = a.findtext('type')
        if kind is None:
            if a.findtext('name'):
                groups[a.findtext('name').strip()] = expand(names)
            continue
        if kind.strip() != 'rotate':
            continue
        prop = a.findtext('property')
        driver = driver_of(prop) if prop else None
        if not driver:
            continue
        table = sorted((float(e.findtext('ind')), float(e.findtext('dep'))) for e in a.iterfind('interpolation/entry'))
        if not table:
            factor = number(a, 'factor')
            if factor is None:
                fail('%s: an animation of %s with no factor or table' % (path, names))
            table = [(-1.0, -factor), (1.0, factor)]
        axis = a.find('axis')
        if axis is None:
            fail('%s: an animation of %s has no axis' % (path, names))
        if axis.find('x1-m') is not None:
            p1 = tuple(number(axis, k + '1-m') for k in 'xyz')
            p2 = tuple(number(axis, k + '2-m') for k in 'xyz')
            center, direction = p1, tuple(p2[k] - p1[k] for k in range(3))
        else:
            center = tuple(number(a.find('center'), k + '-m') or 0.0 for k in 'xyz') if a.find('center') is not None else None
            direction = tuple(number(axis, k) or 0.0 for k in 'xyz')
            if center is None:
                fail('%s: an animation of %s has an axis and no centre' % (path, names))
        animations.append(Animation(len(animations), driver, expand(names), prop, table, center, direction))
    return animations


def table_at(table, x):
    """Returns the table's value at x, linear between its entries and held beyond them."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return table[-1][1]


def to_game(p):
    """FlightGear's model frame (x aft, y right, z up) to the game's (x nose, y left, z up)."""
    return (-p[0], -p[1], p[2])


# ---------------------------------------------------------------------------------------------------
# AC3D

def read_model(path):
    """Returns the AC3D file's objects as (object, offset within the file), in tree order."""
    materials, world = ac2obj.read_ac(path, 'model')
    out = []

    def visit(o, offset):
        m = ac2obj.compose(offset, o)
        out.append((o, m))
        for k in o.kids:
            visit(k, m)

    visit(world, (0.0, 0.0, 0.0))
    return out


def descendants(o):
    return list(ac2obj.walk(o))


def object_triangles(o, m):
    """Returns the object's own triangles, as triples of AC3D positions: ac2obj's own triangulation."""
    world = [ac2obj.apply(m, v) for v in o.verts]
    out = []
    for flags, mat, refs in o.surfs:
        if flags & 0xF or len(refs) < 3:
            continue
        pts = [world[r[0]] for r in refs]
        n = ac2obj.newell(pts)
        if ac2obj.dot(n, n) < 1e-24:
            continue
        for a, b, c in ac2obj.triangulate(pts, ac2obj.normalize(n)):
            out.append((pts[a], pts[b], pts[c]))
    return out


def game(p):
    return ac2obj.ac_to_game(p)


# ---------------------------------------------------------------------------------------------------
# OBJ

class Obj:
    """An OBJ as the v, vt and vn text lines it holds, and its faces as (material, corners) where each
    corner is a (v, vt, vn) index into them."""
    def __init__(self):
        self.v, self.vt, self.vn, self.materials, self.faces = [], [], [], [], []


def read_obj(path):
    o = Obj()
    mat = None
    for line in open(path):
        k, _, rest = line.rstrip('\n').partition(' ')
        if k == 'v': o.v.append(rest)
        elif k == 'vt': o.vt.append(rest)
        elif k == 'vn': o.vn.append(rest)
        elif k == 'usemtl':
            mat = rest
            if mat not in o.materials:
                o.materials.append(mat)
        elif k == 'f':
            corners = tuple(tuple(int(i) - 1 for i in c.split('/')) for c in rest.split())
            if len(corners) != 3 or any(len(c) != 3 for c in corners):
                fail('%s: a face that is not a v/vt/vn triangle: %s' % (path, line.strip()))
            o.faces.append((mat, corners))
    return o


def face_key(o, face):
    mat, corners = face
    return (mat, tuple((o.v[c[0]], o.vt[c[1]], o.vn[c[2]]) for c in corners))


def write_obj(path, source, faces, comment):
    """Writes the faces, of source's text, as an OBJ, its materials in the order the faces first use
    them and each group's faces in the order they have."""
    v, vt, vn, order, groups = {}, {}, {}, [], collections.defaultdict(list)
    for mat, corners in faces:
        if mat not in groups:
            order.append(mat)
        groups[mat].append(corners)
    body = []
    for mat in order:
        body.append('usemtl ' + mat)
        for corners in groups[mat]:
            ids = []
            for a, b, c in corners:                                     # by text, so a line is written once
                ids.append('%d/%d/%d' % (v.setdefault(source.v[a], len(v) + 1), vt.setdefault(source.vt[b], len(vt) + 1),
                                         vn.setdefault(source.vn[c], len(vn) + 1)))
            body.append('f ' + ' '.join(ids))
    text = ['# ' + comment] + ['v ' + t for t in v] + ['vt ' + t for t in vt] + ['vn ' + t for t in vn] + body
    open(path, 'w').write('\n'.join(text) + '\n')


# ---------------------------------------------------------------------------------------------------
# Matching

class Grid:
    """The airframe's vertex positions, findable within TOLERANCE."""
    def __init__(self, positions):
        self.positions = positions
        self.cells = collections.defaultdict(list)
        for i, p in enumerate(positions):
            self.cells[tuple(int(math.floor(x / CELL)) for x in p)].append(i)

    def find(self, p, tolerance=TOLERANCE):
        """Returns the index of the nearest position within tolerance of p, or None."""
        c = [int(math.floor(x / CELL)) for x in p]
        best, found = tolerance, None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for i in self.cells.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        q = self.positions[i]
                        d = max(abs(q[0] - p[0]), abs(q[1] - p[1]), abs(q[2] - p[2]))
                        if d <= best:
                            best, found = d, i
        return found


def solve_offset(samples, airframe):
    """Returns the centre that the conversion subtracted from the AC3D's game coordinates: the
    translation that carries the most sample positions onto airframe positions. Every sample minus
    every airframe vertex is a candidate, binned at 0.4 mm, and of the commonest the one that carries most
    samples onto airframe vertices wins. A decimated surface keeps only some of its vertices, so a few
    samples is enough."""
    t = np.array(airframe)
    bin = 4e-4                                                          # both come of the same text, to 1e-5
    keys = np.concatenate([np.round((np.array(s) - t) / bin).astype(np.int64) for s in samples])
    keys, counts = np.unique(keys, axis=0, return_counts=True)
    votes = {tuple(k): n for k, n in zip(keys, counts)}
    top = [tuple(keys[i]) for i in np.argsort(-counts)[:100]]
    grid = Grid(airframe)

    def carried(k):
        guess = np.array(k) * bin
        return sum(1 for s in samples if grid.find(tuple(np.array(s) - guess), 6e-4) is not None)

    best = max(top, key=carried)
    guess = np.array(best) * bin
    residuals = []
    for s in samples:
        i = grid.find(tuple(np.array(s) - guess), 6e-4)
        if i is not None:
            residuals.append(np.array(s) - np.array(airframe[i]))
    if len(residuals) < 0.1 * len(samples) or len(residuals) < 3:
        fail('no translation carries the surfaces onto the airframe: the best carries %d of %d samples' % (len(residuals), len(samples)))
    centre = np.median(np.array(residuals), axis=0)
    residuals = []
    for s in samples:
        i = grid.find(tuple(np.array(s) - centre), 2e-4)
        if i is not None:
            residuals.append(np.array(s) - np.array(airframe[i]))
    return tuple(float(x) for x in np.mean(np.array(residuals), axis=0))


# ---------------------------------------------------------------------------------------------------
# Parts

# The way each surface's trailing edge must go at full positive deflection, in the game's frame.
TARGET = {'elevator': (0, 0, 1), 'rudder': (0, -1, 0), 'aileron-right': (0, 0, 1), 'aileron-left': (0, 0, -1)}


class Node:
    """One animation's turn of the AC3D objects it names, and what is beneath them."""
    def __init__(self, animation, objects):
        self.animation, self.objects = animation, objects               # objects: [(object, name of the one named)]
        self.parent, self.leaf, self.flip = None, [], None
        self.kind, self.points, self.faces = None, [], []
        self.name = None


def unit(v):
    v = np.array(v, dtype=float)
    return v / np.linalg.norm(v)


def deflection(node):
    """Returns how far the node's trailing edge, its most aft points, moves on average in the direction
    that it must go, per radian of right-handed turn about its axis, which is of either sign: the sign
    says which way FlightGear's table must be taken."""
    an = node.animation
    a, p = unit(to_game(an.axis)), np.array(to_game(an.center))
    points = np.array(node.points)

    # the trailing edge is the aft end: a hinge may be anywhere along the chord, and a balanced surface
    # has more of itself ahead of it
    x = points[:, 0]
    aft = points[x <= x.min() + 0.15 * (x.max() - x.min())]
    d = np.cross(a, aft - p)
    return float(np.mean(d @ np.array(TARGET[node.kind], dtype=float)))


def find_nodes(name):
    """Returns the nodes of the aircraft's animations, whose objects are found in its AC3D file, in
    file order, each with the objects only it moves in its leaf and its parent, the node that turns it
    as well."""
    obj_path, xml_path = (SOURCES + '/' + p for p in MODELS[name])
    objects = read_model(obj_path)
    by_name = collections.defaultdict(list)
    for o, m in objects:
        by_name[o.name.split('#')[0]].append((o, m))

    nodes = []
    for an in read_animations(xml_path):
        members, seen = [], set()
        for n in an.objects:
            if n in SKIP.get(name, ()):
                continue
            for o, m in by_name.get(n, ()):
                for d in ac2obj.walk(o):
                    if id(d) not in seen:
                        seen.add(id(d))
                        members.append((d, n))
        if members:
            nodes.append(Node(an, members))

    # an object that more than one animation moves is a linkage if its name says so, and is left
    # in the airframe; an animation that moves nothing but linkages is dropped
    moved = collections.Counter(id(o) for node in nodes for o, n in node.objects)
    kept = []
    for node in nodes:
        node.objects = [(o, n) for o, n in node.objects if moved[id(o)] == 1 or not LINKAGE.search(o.name)]
        if node.objects and not all(LINKAGE.search(n) for o, n in node.objects):
            kept.append(node)
    nodes = kept

    # each object's chain of nodes, outermost first, in file order
    chains = collections.defaultdict(list)
    for node in nodes:
        for o, n in node.objects:
            chains[id(o)].append(node)
    for node in nodes:
        for o, n in node.objects:
            chain = chains[id(o)]
            if chain[-1] is node:
                node.leaf.append(o)
                if len(chain) > 1:
                    if node.parent not in (None, chain[-2]):
                        fail('%s: %s is turned by more than one parent' % (name, node.animation.objects))
                    node.parent = chain[-2]
    return nodes, {id(o): m for o, m in objects}


def locate_nodes(name, nodes, offsets, original):
    """Finds where the nodes' objects are in the original airframe: returns the centre that the
    conversion subtracted, and sets each node's points (AC3D game coordinates), the airframe vertices
    its leaf objects are, and the original's faces that are whole within them."""
    positions = [(float(a), float(c), float(b)) for a, b, c in (t.split() for t in original.v)]    # v a b c is read as (a, c, b)
    used = sorted({c[0] for f in original.faces for c in f[1]})
    triangles = {}
    for node in nodes:
        for o, n in node.objects:
            triangles.setdefault(id(o), object_triangles(o, offsets[id(o)]))
        node.points = [game(p) for o, n in node.objects for t in triangles[id(o)] for p in t]
    pool = sorted({p for node in nodes for p in node.points})
    centre = solve_offset(pool[::max(1, len(pool) // 40)], [positions[i] for i in used])
    grid = Grid([positions[i] for i in used])

    by_vertex, by_triple = collections.defaultdict(list), collections.defaultdict(list)
    for k, (mat, corners) in enumerate(original.faces):
        by_triple[tuple(sorted(c[0] for c in corners))].append(k)
        for c in corners:
            by_vertex[c[0]].append(k)
    for node in nodes:
        ids, wanted, absent = set(), set(), 0
        for o in node.leaf:
            for t in triangles[id(o)]:
                found = [grid.find(tuple(np.array(game(p)) - centre)) for p in t]
                if None in found:
                    absent += 1
                    continue
                found = [used[i] for i in found]
                ids.update(found)
                wanted.add(tuple(sorted(found)))
        node.absent, node.wanted = absent, wanted
        node.faces = sorted({k for triple in wanted for k in by_triple.get(triple, ())})
        node.found = sum(1 for triple in wanted if triple in by_triple)
        node.exact = node.found >= 0.9 * max(1, len(wanted) + absent)
        if not node.exact:                                              # decimated, or triangulated anew
            node.faces = sorted({k for i in ids for k in by_vertex[i] if all(c[0] in ids for c in original.faces[k][1])})
    return centre


def orient(nodes):
    """Sets each node's kind and the flip that turns FlightGear's table to our drivers' directions."""
    for node in nodes:
        an = node.animation
        node.kind = an.driver
        if an.driver == 'aileron':
            node.kind = 'aileron-left' if np.mean([p[1] for p in node.points]) > 0 else 'aileron-right'
    for node in nodes:
        if node.parent:
            continue
        d = deflection(node)
        t1 = table_at(node.animation.table, 1.0)
        if abs(d) < 1e-6 or abs(t1) < 1e-6:
            fail('%s cannot be told which way to turn' % node.animation.objects)
        node.flip = 1.0 if d * t1 > 0 else -1.0
    for node in nodes:
        top = node
        while top.parent:
            top = top.parent
        node.flip = top.flip
        d = deflection(node) * table_at(node.animation.table, 1.0) * node.flip
        node.ok = d > 0


def fmt(x):
    s = '%.5f' % x
    s = s.rstrip('0').rstrip('.')
    return '0' if s in ('', '-0') else s


def name_parts(nodes, centre):
    """Merges the nodes that turn identically into parts, names them, and returns them, parents first.
    A part is a dict of its name, driver, pivot, axis, table, parent, the nodes it merges and its faces."""
    parts, by_signature = [], {}

    def signature(node):
        an = node.animation
        pivot = tuple(round(x - c, 4) + 0.0 for x, c in zip(to_game(an.center), centre))
        axis = unit(to_game(an.axis))
        sign = 1.0 if axis[np.argmax(np.abs(axis))] > 0 else -1.0       # the axis points its own way along its main component
        axis = tuple(round(float(x) * sign, 4) + 0.0 for x in axis)
        table = tuple((round(x, 4) + 0.0, round(node.flip * sign * y, 4) + 0.0) for x, y in an.table)
        return (an.driver, pivot, axis, table, signature(node.parent) if node.parent else None)

    for node in nodes:
        key = signature(node)
        if key not in by_signature:
            driver, pivot, axis, table, parent = key
            by_signature[key] = {'driver': driver, 'pivot': pivot, 'axis': axis, 'table': table, 'parentKey': parent,
                                 'nodes': [], 'faces': [], 'kind': node.kind}
            parts.append(by_signature[key])
        part = by_signature[key]
        part['nodes'].append(node)
        part['faces'] += node.faces
    counts = collections.Counter()
    for part in parts:
        base = part['driver'] if part['driver'] != 'aileron' else part['kind']
        counts[base] += 1
        part['name'] = base if counts[base] == 1 else '%s-%d' % (base, counts[base])
    for part in parts:
        part['parent'] = by_signature[part['parentKey']]['name'] if part['parentKey'] else None
    return [p for p in parts if p['faces'] or any(q['parent'] == p['name'] for q in parts)]


# the drivers whose parts are no control surface, but the aircraft itself, which the game must not
# shed when their control is shot away: the wings that the E.III warps, as it has no ailerons
FIXED = {'fokker-e3': {'aileron'}}


def num(x):
    """A number as aircraft.json is written with it: fmt's text."""
    return acjson.Number(fmt(x))


def part_list(parts, fixed=()):
    """The parts, flattened, as acjson.py has them: each with its parent's name, parents first."""
    out = []
    for p in parts:
        part = {'name': p['name']}
        if p['faces']:
            part['model'] = p['name'] + '.obj'
        part.update(driver=p['driver'], pivot=[num(x) for x in p['pivot']], axis=[num(x) for x in p['axis']],
                    travel=[[num(x), num(y)] for x, y in p['table']])
        if p['driver'] in fixed:
            part['fixed'] = True
        part['parent'] = p['parent']
        out.append(part)
    return out


def stage_json(dest, where, flat):
    """Writes WORK/<name>/aircraft.json, the data's with the parts, flattened, in place of its own (and
    says which of the data's parts held hit boxes that no part of the same name takes)."""
    if os.path.exists(acjson.aircraft_json(dest)):
        shutil.copy(acjson.aircraft_json(dest), acjson.aircraft_json(where))
    acjson.write_flat(acjson.aircraft_json(where), flat)


def install_json(dest, where):
    """Writes the staged parts into the data's aircraft.json, which keeps everything else it holds."""
    acjson.write_parts(acjson.aircraft_json(dest), acjson.read_parts(acjson.aircraft_json(where)))


def stage(name, work):
    """Splits the aircraft's surfaces out of its airframe in WORK/<name>, proves it, and returns the
    report, or None if it has no surfaces."""
    where = '%s/%s' % (work, name)
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where)
    dest = '%s/%s' % (AIRCRAFT, name)

    # the original airframe: the airframe, with the faces of any parts it was last split into
    original = read_obj('%s/%s.obj' % (dest, name))
    for model in acjson.models(acjson.read_flat(acjson.aircraft_json(dest))):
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

    nodes, offsets = find_nodes(name)
    if not nodes:
        return None
    centre = locate_nodes(name, nodes, offsets, original)
    nodes = [n for n in nodes if n.faces or n.leaf == []]
    orient(nodes)
    parts = name_parts(nodes, centre)
    if not parts:
        return None

    # a face is in one part
    owner = {}
    for p in parts:
        p['faces'] = sorted(set(p['faces']))
        for k in p['faces']:
            if k in owner:
                fail('%s: a face is in both %s and %s' % (name, owner[k], p['name']))
            owner[k] = p['name']

    comment = '%s of %s, lifted out of its airframe by scripts/aces/acparts.py'
    for p in parts:
        if p['faces']:
            write_obj('%s/%s.obj' % (where, p['name']), original, [original.faces[k] for k in p['faces']], comment % (p['name'], name))
    write_obj('%s/%s.obj' % (where, name), original, [f for k, f in enumerate(original.faces) if k not in owner],
              '%s from %s, less its control surfaces, by scripts/aces/acparts.py' % (name, os.path.basename(MODELS[name][0])))
    stage_json(dest, where, part_list(parts, FIXED.get(name, ())))

    # proof: the airframe and its parts, read back, hold the original's faces, corner for corner
    before = collections.Counter(face_key(original, f) for f in original.faces)
    after = collections.Counter()
    airframe = read_obj('%s/%s.obj' % (where, name))
    after.update(face_key(airframe, f) for f in airframe.faces)
    for p in parts:
        if p['faces']:
            part = read_obj('%s/%s.obj' % (where, p['name']))
            if len(part.faces) != len(p['faces']):
                fail('%s %s: %d faces written, %d lifted' % (name, p['name'], len(part.faces), len(p['faces'])))
            after.update(face_key(part, f) for f in part.faces)
    if before != after:
        fail('%s: the airframe and its parts are not the original airframe, face for face' % name)
    return original, nodes, parts, centre, where


def document(name, parts):
    """Records the split in the aircraft's models-<name>.txt, replacing any earlier record of it."""
    path = '%s/models-%s.txt' % (DOCS, name)
    text = open(path).read()
    marker = 'The control surfaces of '
    if marker in text:
        text = text[:text.index(marker)].rstrip('\n') + '\n'
    lines = ['%s (%d triangles)' % (p['name'], len(p['faces'])) for p in parts if p['faces']]
    prose = (marker + name + ' are lifted out of ' + name + '.obj, by scripts/aces/acparts.py, into OBJs of their own: ' +
             '; '.join(lines) + '. The parts of its aircraft.json say what turns each, from the rotate animations of ' + os.path.basename(MODELS[name][1]) +
             ' that move the surface: the hinge and the travel are FlightGear\'s, and the sign of the turn is taken from the geometry, '
             'so that the elevator\'s trailing edge goes up, the right aileron\'s goes up and the left\'s down, and the rudder\'s goes to '
             'the right, for a stick aft, a stick right and a right rudder. Each part\'s faces are the airframe\'s own, unchanged, in its '
             'coordinates and materials, and the airframe is the same less them: the script proves it, face for face, before it writes '
             'either. Surfaces FlightGear scales, and the cables and linkages that it moves by animations of their own, stay in the '
             'airframe. Run in the data\'s checkout, with Q its path:')
    text += '\n' + textwrap.fill(prose, 100) + '\n    python3 $Q/scripts/aces/acparts.py WORK ' + name + '\n'
    open(path, 'w').write(text)


def install(name, where, parts, original):
    """Copies the staged OBJs into the data, and writes the staged parts into its aircraft.json:
    nothing else."""
    dest = '%s/%s' % (AIRCRAFT, name)
    for old in acjson.models(acjson.read_flat(acjson.aircraft_json(dest))):
        os.remove('%s/%s' % (dest, old))
    for f in os.listdir(where):
        if f.endswith('.obj'):
            shutil.copy('%s/%s' % (where, f), '%s/%s' % (dest, f))
    install_json(dest, where)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit(__doc__)
    work, names = args[0], args[1:] or sorted(MODELS)
    for name in names:
        result = stage(name, work)
        if result is None:
            print('%-11s no surfaces' % name)
            continue
        original, nodes, parts, centre, where = result
        print('%-11s centre %s; %d faces; %d parts' % (name, ['%.4f' % c for c in centre], len(original.faces), len(parts)))
        for p in parts:
            wanted = len(set().union(*[n.wanted for n in p['nodes']]))
            absent = sum(n.absent for n in p['nodes'])
            found = sum(n.found for n in p['nodes'])
            print('   %-14s %-9s %5d faces, %5d AC3D triangles (%d found, %d absent)%s pivot %s axis %s table %s%s' % (
                p['name'], p['driver'], len(p['faces']), wanted, found, absent,
                '' if all(n.exact for n in p['nodes']) else ' INEXACT', p['pivot'], p['axis'], p['table'],
                ' parent ' + p['parent'] if p['parent'] else ''))
            print('      objects: %s' % ', '.join(sorted({o.name for n in p['nodes'] for o in n.leaf}))[:200])
            for n in p['nodes']:
                if not n.ok:
                    print('      WARNING: %s turns the wrong way' % n.animation.objects)
        if '--stage-only' not in sys.argv:
            install(name, where, parts, original)
            document(name, parts)


if __name__ == '__main__':
    main()
