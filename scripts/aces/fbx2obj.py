"""
Converts the Fokker D.VII, a CGTrader FBX with PBR textures, to the files aces expects of an
aircraft: the airframe as fokker-d7.obj, the propeller as propeller.obj and its spinner as
propeller-hub.obj, the control surfaces as parts of their own with their parts in aircraft.json, the
shared pilot as pilot.obj, a .mat with its textures for each material, and a model.cfg. It keeps ac2obj.py's OBJ
conventions (see there), which it shares with the FlightGear aircraft.

Assimp's `assimp dump` (with -tri) writes the FBX as XML: each node's matrix and, in the node's own
space, its meshes. This composes the matrices down the node tree, so that every triangle is in the
scene's space, and turns that space into the game's: x toward the nose, y toward the left wing and
z up, in metres, about the centre of the bounds of everything converted. The FBX is in centimetres,
y up, nose toward +z, and its +x is the left wing, so this is a rotation of the axes, not a
mirror, and a triangle's winding is kept (the OBJ is written as ac2obj.py's are, `v X Z Y`, which
mirrors, so each face's order is reversed). Nothing is decimated, merged or left out.

The model has no control surfaces to lift: its elevator, rudder and ailerons are each a mesh of its
own, fitted into the trailing edge of the wing or fin they hinge on. So they are lifted whole, and
their hinge lines are measured from the mesh (the elevator's and the rudder's from their hinge
fittings, the ailerons' by a line through the leading edge of each aileron's straight span), in the
direction rules of acparts.py: stick aft raises the elevator's trailing edge, stick right raises the
right aileron's and lowers the left's, and the right pedal swings the rudder's trailing edge to the
right. Every file is read back and proved to hold, with the others, each triangle converted, corner
for corner and material for material.

The parts are written afresh, as acparts.py writes them, into the "parts" of OUT/aircraft.json, and
nothing else in it is touched (acjson.py): the wheels and the wings and tail, which acwheels.py and
acbreak.py lift, are in the airframe again, so run those after it. A part made again keeps the hit
boxes of the part of its name.

A material's PBR maps become Quetoo's: the BaseColor, with the ambient occlusion baked in and
darkened where the surface is metal, is the diffusemap; the OpenGL normal map is the normalmap;
and the specularmap is the roughness, inverted, as the intensity of the sheen, tinted by the
BaseColor where the surface is metal. The renderer takes its gloss from the normalmap's variance,
and reads a height only for the world's surfaces, so the Height maps and the Roughness itself
are not carried. Maps above --size are resized to it.

The pilot is the figure of pilots.py, which ac2obj.py converts, seated at --seat.

Usage: python3 scripts/aces/fbx2obj.py FBX TEXTURES OUT [options]
  FBX        FokkerDVII_multiobject.fbx
  TEXTURES   the extracted Fokker_DVII_Textures.rar, which holds Base_Blue_Checker/MetalRough/
  OUT        target/aces/models/aircraft/fokker-d7
  --work DIR      a scratch directory for assimp's XML and the figure
  --size N        the largest texture, in pixels (default 2048)
  --no-parts      keep the control surfaces in the airframe, and take the parts out of aircraft.json
Needs assimp, numpy and Pillow.
"""
import argparse, collections, importlib.util, os, re, shutil, subprocess, sys
import numpy as np
import xml.etree.ElementTree as ET
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))

spec = importlib.util.spec_from_file_location('acjson', HERE + '/acjson.py')
acjson = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acjson)
NAME = 'fokker-d7'
CENTIMETRES = 0.01
SOURCES = '/Users/jdolan/Coding/aces-sources'
FIGURE = SOURCES + '/aircraft/fg/Aircraft/SPAD-VII/Models/Pilot/ww1_pilot_old.ac'
FIGURE_DROP = r'^ww1_pilot_old(#[0-9]+)?/(manche|lunettesTr)$'
SHARED = 'aircraft/pilot/ww1_pilot_old'

# The FBX's materials: the name of ours, and its maps' directory and prefix under TEXTURES.
LIVERY = 'Base_Blue_Checker/MetalRough'
MATERIALS = {
    'Hull_Mat': ('hull', 'Hull', 'Hull_Mat'),
    'Wings_Mat': ('wings', 'Wings', 'Wings_Mat'),
    'Cockpit_mat': ('cockpit', 'Cockpit', 'Cockpit_mat'),
    'Engine_mat': ('engine', 'Engine', 'Engine_mat'),
    'Gun_mat': ('gun', 'Gun', 'Gun_mat'),
    'Floaters_mat': ('floaters', 'Floaters', 'Floaters_mat'),
    'Glass': ('glass', None, None),
}
AMBIENT = 0.7           # how much of the ambient occlusion is baked into the diffusemap
METAL_DARKEN = 0.5      # how much a metal's diffusemap is darkened: its colour is in the specularmap

# The nodes that are not the airframe: the propeller, and what spins with it.
PROPELLER = ('Propeller_hp.001',)
SPINNER = ('Propeller_Front_hp.001', 'Propeller_bolts_hp.001')

# The control surfaces, each a mesh of the FBX.
ELEVATOR, RUDDER, AILERONS = 'SideRead_fin_lp', 'Rear_Fin_hp.001', 'TopSide_fin_lp'
RUDDER_HINGE = 'RearFin_holders_hp.001'
TRAVEL = {'elevator': 15, 'rudder': 15, 'aileron': 15}

# Where the pilot sits, in the airframe's coordinates, and the eye, which is not seen from outside.
# The seat puts the figure's eyes at the eye, as every other aircraft's are: its head 5 cm above it.
SEAT = (0.62, 0.0, 0.135)
EYE = (0.5, 0.0, 1.0)

# The windscreen's pane is textured by the FBX as the cockpit's, opaque. It is glass: blended.
GLASS = ('Glass_hp.001',)
GLASS_COLOUR, GLASS_ALPHA = (220, 235, 240), 0.3

Tri = collections.namedtuple('Tri', 'node material p n uv')


def fail(msg):
    sys.exit('fbx2obj: ' + msg)


# ---------------------------------------------------------------------------------------------------
# The FBX

def dump(fbx, work):
    """Writes the scene as XML with `assimp dump`, and returns its path."""
    out = os.path.join(work, os.path.splitext(os.path.basename(fbx))[0] + '.assxml')
    subprocess.run(['assimp', 'dump', fbx, out, '-tri'], check=True, capture_output=True)
    return out


def read_floats(element, columns):
    return np.array(element.text.split(), float).reshape(-1, columns)


def read_scene(path):
    """Returns the scene's triangles, in the scene's space, as a list of (node, material, P, N, UV)
    with P and N of shape (k, 3, 3) and UV of shape (k, 3, 2)."""
    scene = ET.parse(path).getroot().find('Scene')
    if scene is None:
        fail('%s has no Scene' % path)

    materials = []
    for material in scene.find('MaterialList'):
        names = [p.text.strip().strip('"') for p in material.iter('MatProperty') if p.attrib['key'] == '?mat.name']
        materials.append(names[0])

    meshes = []
    for mesh in scene.find('MeshList'):
        faces = mesh.find('FaceList')
        if any(f.attrib['num'] != '3' for f in faces):
            fail('a mesh has a face that is not a triangle')
        corners = np.array(' '.join(f.text for f in faces).split(), int).reshape(-1, 3)
        for tag in ('Positions', 'Normals', 'TextureCoords'):
            if mesh.find(tag) is None:
                fail('a mesh has no ' + tag)
        positions = read_floats(mesh.find('Positions'), 3)
        normals = read_floats(mesh.find('Normals'), 3)
        uvs = read_floats(mesh.find('TextureCoords'), 2)
        meshes.append((int(mesh.attrib['material_index']), positions[corners], normals[corners], uvs[corners]))

    nodes = []

    def walk(node, above):
        matrix = above @ np.array(node.find('Matrix4').text.split(), float).reshape(4, 4)
        refs = node.find('MeshRefs')
        name = node.attrib['name']
        for i in (int(r) for r in refs.text.split()) if refs is not None else ():
            material, p, n, uv = meshes[i]
            if np.linalg.det(matrix[:3, :3]) < 0:
                fail('node %s mirrors its mesh' % name)
            q = np.concatenate([p, np.ones(p.shape[:2] + (1,))], axis=2) @ matrix.T
            m = n @ np.linalg.inv(matrix[:3, :3])
            m /= np.linalg.norm(m, axis=2, keepdims=True)
            nodes.append((name, materials[material], q[:, :, :3], m, uv))
        children = node.find('NodeList')
        for child in children.findall('Node') if children is not None else ():
            walk(child, matrix)

    walk(scene.find('Node'), np.eye(4))
    return nodes


def to_game(nodes):
    """The scene's space as the game's, about the centre of its bounds. Returns the Tris."""
    low = np.min([p.reshape(-1, 3).min(axis=0) for _, _, p, _, _ in nodes], axis=0)
    high = np.max([p.reshape(-1, 3).max(axis=0) for _, _, p, _, _ in nodes], axis=0)
    centre = (low + high) / 2

    def game(v):
        return np.stack([v[..., 2], v[..., 0], v[..., 1]], axis=-1)

    tris = []
    for name, material, p, n, uv in nodes:
        q = game(p - centre) * CENTIMETRES
        m = game(n)
        for k in range(len(q)):
            tris.append(Tri(name, 'Glass' if name in GLASS else material, q[k], m[k], uv[k]))
    return tris


# ---------------------------------------------------------------------------------------------------
# Hinges

def points(tris):
    return np.array([t.p for t in tris]).reshape(-1, 3)


def hinge_surfaces(tris):
    """Splits the control surfaces from the tris: returns {part: tris} and each part's cfg block
    fields, and the rest, from the measured hinge lines."""
    by_node = collections.defaultdict(list)
    for t in tris:
        by_node[t.node].append(t)
    for node in (ELEVATOR, RUDDER, AILERONS, RUDDER_HINGE):
        if not by_node[node]:
            fail('the FBX has no node %s' % node)

    ailerons = by_node[AILERONS]
    left = [t for t in ailerons if t.p[:, 1].mean() > 0]
    right = [t for t in ailerons if t.p[:, 1].mean() < 0]
    if len(left) + len(right) != len(ailerons) or any(t.p[:, 1].min() < 0 < t.p[:, 1].max() for t in ailerons):
        fail('the ailerons are not two meshes, one to each side of the centre line')

    parts = {'aileron-left': left, 'aileron-right': right, 'elevator': by_node[ELEVATOR], 'rudder': by_node[RUDDER]}
    cfg = []

    # An aileron's hinge is the line through the leading edge of its straight span: the foremost x of
    # its points, in bands of its span, from the inboard end to before the wingtip bow.
    for name, side in (('aileron-left', 1), ('aileron-right', -1)):
        p = points(parts[name])
        span = np.abs(p[:, 1])
        inboard, outboard = span.min() + 0.05, 3.9
        bands = np.arange(inboard, outboard, 0.1)
        ys, xs = [], []
        for y0 in bands:
            band = p[(span >= y0) & (span < y0 + 0.1)]
            if len(band):
                ys.append(side * (y0 + 0.05))
                xs.append(band[:, 0].max())
        slope, offset = np.polyfit(ys, xs, 1)
        y = side * (inboard + outboard) / 2
        zs = p[(span >= inboard) & (span < outboard)][:, 2]
        pivot = (slope * y + offset, y, float(np.median(zs)))
        axis = np.array([slope, 1.0, 0.0])
        # A positive turn about +y raises the trailing edge. Stick right (+1) raises the right
        # aileron's and lowers the left's.
        sign = 1 if side < 0 else -1
        cfg.append((name, 'aileron', pivot, axis / np.linalg.norm(axis),
                    [(-1, -sign * TRAVEL['aileron']), (1, sign * TRAVEL['aileron'])]))

    # The elevator's hinge is along y at the foremost x of its hinge fittings and its own
    # thickness's middle; the rudder's is vertical, along its hinge fittings' middle.
    e = points(parts['elevator'])
    front = e[e[:, 0] > e[:, 0].max() - 0.06]
    cfg.append(('elevator', 'elevator', (float(front[:, 0].mean()), 0.0, float(np.median(front[:, 2]))),
                np.array([0.0, 1.0, 0.0]), [(-1, -TRAVEL['elevator']), (1, TRAVEL['elevator'])]))
    h = points(by_node[RUDDER_HINGE])
    cfg.append(('rudder', 'rudder', (float((h[:, 0].min() + h[:, 0].max()) / 2), 0.0, float((h[:, 2].min() + h[:, 2].max()) / 2)),
                np.array([0.0, 0.0, 1.0]), [(-1, -TRAVEL['rudder']), (1, TRAVEL['rudder'])]))
    return parts, cfg


def fmt(x):
    s = '%.4f' % x
    s = s.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def part_list(cfg):
    """The parts, flattened, as acjson.py has them."""
    num = lambda x: acjson.Number(fmt(x))
    return [{'name': name, 'model': name + '.obj', 'driver': driver, 'pivot': [num(x) for x in pivot],
             'axis': [num(x) for x in axis], 'travel': [[num(d), num(a)] for d, a in table], 'parent': None}
            for name, driver, pivot, axis, table in cfg]


# ---------------------------------------------------------------------------------------------------
# OBJ

def corner_key(t, k):
    return tuple(np.round(np.concatenate([t.p[k], t.uv[k], t.n[k]]) * 1e4).astype(int))


def tri_key(t, shift=(0, 0, 0)):
    """A triangle's identity: its material and its corners, in any order, to 1e-4."""
    s = np.array(shift)
    return (t.material, tuple(sorted(tuple(np.round(np.concatenate([t.p[k] + s, t.uv[k], t.n[k]]) * 1e4).astype(int)) for k in range(3))))


def write_obj(path, tris, origin, comment):
    """Writes tris as ac2obj.py does, each material's faces under one usemtl: `v X Z Y`, faces reversed
    to stay counter-clockwise in the file's own mirrored coordinates, with the origin subtracted."""
    v, vt, vn, faces = {}, {}, {}, []
    by_material = collections.defaultdict(list)
    for t in tris:
        by_material[MATERIALS[t.material][0]].append(t)
    for material in sorted(by_material):
        faces.append('usemtl aircraft/%s/%s' % (NAME, material))
        for t in by_material[material]:
            corner = []
            for k in (0, 2, 1):
                p, n = t.p[k] - origin, t.n[k]
                a = v.setdefault('%.5f %.5f %.5f' % (p[0], p[2], p[1]), len(v) + 1)
                b = vt.setdefault('%.5f %.5f' % tuple(t.uv[k]), len(vt) + 1)
                c = vn.setdefault('%.5f %.5f %.5f' % (n[0], n[2], n[1]), len(vn) + 1)
                corner.append('%d/%d/%d' % (a, b, c))
            faces.append('f ' + ' '.join(corner))
    text = ['# ' + comment] + ['v ' + k for k in v] + ['vt ' + k for k in vt] + ['vn ' + k for k in vn] + faces
    open(path, 'w').write('\n'.join(s.replace('-0.00000', '0.00000') for s in text) + '\n')
    print('wrote %s: %d triangles (%s)' % (path, len(tris), ', '.join('%s %d' % (m, len(t)) for m, t in sorted(by_material.items()))))


def read_obj(path, origin=(0, 0, 0)):
    """Returns an OBJ's triangles as Tris (material named by the FBX's), in the game's frame, moved by origin."""
    v, vt, vn, tris, material = [], [], [], [], None
    names = {m[0]: k for k, m in MATERIALS.items()}
    for line in open(path):
        key, _, rest = line.rstrip('\n').partition(' ')
        if key == 'v':
            x, z, y = (float(a) for a in rest.split())
            v.append(np.array([x, y, z]) + origin)
        elif key == 'vt':
            vt.append(np.array([float(a) for a in rest.split()]))
        elif key == 'vn':
            x, z, y = (float(a) for a in rest.split())
            vn.append(np.array([x, y, z]))
        elif key == 'usemtl':
            material = names[rest.split('/')[-1]]
        elif key == 'f':
            c = [tuple(int(i) - 1 for i in s.split('/')) for s in rest.split()]
            c = [c[0], c[2], c[1]]
            tris.append(Tri('', material, np.array([v[a] for a, _, _ in c]), np.array([vn[b] for _, _, b in c]),
                            np.array([vt[b] for _, b, _ in c])))
    return tris


def prove(everything, files):
    """Fails unless the files, read back, hold exactly the triangles of everything, each material's
    and corner's, to 1e-4 (a propeller's, moved back by its hub, to within a rounding of the file's)."""
    want = collections.Counter(tri_key(t) for t in everything)
    have = collections.Counter()
    for path, origin in files:
        have.update(tri_key(t) for t in read_obj(path, origin))
    missing, extra = want - have, have - want
    if missing or extra:
        # A coordinate sitting on a rounding boundary is written a unit off; pair those leftovers.
        loose = []
        for k in list(missing.elements()):
            hit = next((e for e in extra.elements() if k[0] == e[0] and all(
                any(max(abs(x - y) for x, y in zip(p, q)) <= 2 for q in e[1]) for p in k[1])), None)
            if hit is None:
                loose.append(k)
            else:
                extra[hit] -= 1
                if extra[hit] <= 0:
                    del extra[hit]
        if loose or +extra:
            fail('the files do not hold what was converted: %d triangles missing, %d extra' % (len(loose), sum((+extra).values())))
    print('proved: %d files hold all %d triangles converted, corner for corner and material for material, none twice' % (len(files), len(everything)))


# ---------------------------------------------------------------------------------------------------
# Textures

def load_map(path, size, mode):
    image = Image.open(path)
    if image.size[0] > size:
        image = image.resize((size, size), Image.LANCZOS)
    return np.asarray(image.convert(mode), np.float32) / 255.0


def write_png(path, array):
    Image.fromarray(np.clip(array * 255.0 + 0.5, 0, 255).astype(np.uint8)).save(path, optimize=True)


def textures(source, out, used, size):
    for fbx_name in sorted(used):
        name, directory, prefix = MATERIALS[fbx_name]
        if fbx_name == 'Glass':
            # As ac2obj.py writes glass: a pane of one colour, its alpha the pane's, blended, with a glint.
            Image.new('RGBA', (16, 16), GLASS_COLOUR + (round(GLASS_ALPHA * 255),)).save('%s/%s.png' % (out, name))
            open('%s/%s.mat' % (out, name), 'w').write(
                '{\n\tdiffusemap aircraft/%s/%s\n\troughness 0\n\thardness 3.0\n\tspecularity 6.0\n\tsurface "blend_100"\n}\n' % (NAME, name))
            print('wrote %s: a blended pane' % name)
            continue
        base = '%s/%s/%s/%s_' % (source, LIVERY, directory, prefix)
        colour = load_map(base + 'BaseColor.png', size, 'RGB')
        occlusion = load_map(base + 'AmbientOcclusion.png', size, 'L')[..., None]
        metal = load_map(base + 'Metallic.png', size, 'L')[..., None]
        rough = load_map(base + 'Roughness.png', size, 'L')[..., None]
        diffuse = colour * (1 - AMBIENT * (1 - occlusion)) * (1 - METAL_DARKEN * metal)
        specular = (1 - rough) * ((1 - metal) * 0.5 + metal * colour)
        write_png('%s/%s.png' % (out, name), diffuse)
        write_png('%s/%s_spec.png' % (out, name), specular)
        write_png('%s/%s_norm.png' % (out, name), load_map(base + 'Normal_OpenGL.png', size, 'RGB'))
        open('%s/%s.mat' % (out, name), 'w').write(
            '{\n\tdiffusemap aircraft/%s/%s\n\troughness 1\n\thardness 1\n\tspecularity 1\n}\n' % (NAME, name))
        print('wrote %s: %dx%d, with its normalmap and specularmap' % (name, *Image.open('%s/%s.png' % (out, name)).size))


# ---------------------------------------------------------------------------------------------------
# The pilot

MARKER = """AC3Db
MATERIAL "marker" rgb 1 1 1  amb 1 1 1  emis 0 0 0  spec 0 0 0  shi 0  trans 0
OBJECT world
kids 1
OBJECT poly
name "marker"
numvert 6
-100 0 0
100 0 0
0 -100 0
0 100 0
0 0 -100
0 0 100
numsurf 2
SURF 0x20
mat 0
refs 3
0 0 0
1 0 0
2 0 0
SURF 0x20
mat 0
refs 3
3 0 0
4 0 0
5 0 0
kids 0
"""


def seat_pilot(work, out, seat):
    """Writes the shared figure, seated at `seat`, as pilot.obj. ac2obj.py centres its output on the
    bounds of what it converts, so the figure is converted with a marker whose bounds are centred on
    the figure's own origin, the seat: the figure comes out in the seat's coordinates."""
    where = os.path.join(work, 'figure')
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where)
    open(where + '/marker.ac', 'w').write(MARKER)
    subprocess.run([sys.executable, '-I', HERE + '/ac2obj.py', where + '/marker.ac', where, 'figure', '--add',
                    FIGURE + '@0,0,0', '--drop', FIGURE_DROP], check=True, capture_output=True)
    v, vt, vn, faces, material = [], [], [], [], None
    for line in open(where + '/figure.obj'):
        key, _, rest = line.rstrip('\n').partition(' ')
        if key == 'v': v.append([float(a) for a in rest.split()])
        elif key == 'vt': vt.append(rest)
        elif key == 'vn': vn.append(rest)
        elif key == 'usemtl': material = rest
        elif key == 'f' and material.endswith('/ww1_pilot_old'):
            faces.append([tuple(int(i) - 1 for i in c.split('/')) for c in rest.split()])
    if not faces:
        fail('the figure has no faces')
    moved = np.array([seat[0], seat[2], seat[1]])                         # v X Z Y
    maps, lists = ({}, {}, {}), ([], [], [])
    lines = []
    for f in faces:
        corner = []
        for c in f:
            idx = []
            for k, source in enumerate((v, vt, vn)):
                if c[k] not in maps[k]:
                    maps[k][c[k]] = len(lists[k])
                    lists[k].append(' '.join('%.5f' % (x + m) for x, m in zip(source[c[k]], moved)) if k == 0 else source[c[k]])
                idx.append(maps[k][c[k]] + 1)
            corner.append('%d/%d/%d' % tuple(idx))
        lines.append('f ' + ' '.join(corner))
    text = ['# the ww1_pilot_old figure seated in %s, by scripts/aces/fbx2obj.py' % NAME] + ['v ' + x for x in lists[0]] + \
           ['vt ' + x for x in lists[1]] + ['vn ' + x for x in lists[2]] + ['usemtl ' + SHARED] + lines
    open(out + '/pilot.obj', 'w').write('\n'.join(t.replace('-0.00000', '0.00000') for t in text) + '\n')
    print('wrote %s/pilot.obj: %d triangles' % (out, len(faces)))


# ---------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('fbx')
    ap.add_argument('textures')
    ap.add_argument('out')
    ap.add_argument('--work', default='/tmp/fbx2obj')
    ap.add_argument('--size', type=int, default=2048)
    ap.add_argument('--no-parts', action='store_true')
    args = ap.parse_args()

    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.out, exist_ok=True)
    tris = to_game(read_scene(dump(args.fbx, args.work)))
    unknown = {t.material for t in tris} - set(MATERIALS)
    if unknown:
        fail('materials %s have no maps' % sorted(unknown))
    print('read %d triangles in %d nodes, %d materials' % (len(tris), len({t.node for t in tris}), len({t.material for t in tris})))

    blades = [t for t in tris if t.node in PROPELLER]
    if not blades:
        fail('the FBX has no propeller')
    low, high = points(blades).min(axis=0), points(blades).max(axis=0)
    hub = np.round((low + high) / 2, 5)
    hub[1] = 0.0

    parts, cfg = ({}, [])
    if not args.no_parts:
        parts, cfg = hinge_surfaces(tris)
    lifted = {id(t) for ts in parts.values() for t in ts}
    spun = [t for t in tris if t.node in SPINNER]
    airframe = [t for t in tris if t.node not in PROPELLER + SPINNER and id(t) not in lifted]

    files = []
    out = args.out
    source = os.path.basename(args.fbx)

    def emit(file, ts, origin, what):
        write_obj('%s/%s' % (out, file), ts, origin, '%s of %s by scripts/aces/fbx2obj.py%s' % (
            what, source, ', its hub at the origin' if np.any(origin) else ''))
        files.append(('%s/%s' % (out, file), origin))

    emit(NAME + '.obj', airframe, np.zeros(3), NAME + (', less its control surfaces' if parts else ''))
    for name, ts in parts.items():
        emit(name + '.obj', ts, np.zeros(3), name)
    emit('propeller.obj', blades, hub, 'the propeller')
    emit('propeller-hub.obj', spun, hub, "the propeller's spinner and bolts")
    prove(tris, files)
    print('propeller hub in %s.obj (game x y z): %.3f %.3f %.3f' % (NAME, *hub))

    acjson.write_flat(acjson.aircraft_json(out), part_list(cfg))
    open(out + '/model.cfg', 'w').write('{\n"type" "eye"\n"origin" "%s"\n}\n' % ' '.join(fmt(x) for x in EYE))

    textures(args.textures, out, {t.material for t in tris}, args.size)
    seat_pilot(args.work, out, SEAT)
    low, high = points(tris).min(axis=0), points(tris).max(axis=0)
    print('bounds (game x y z) min %.3f %.3f %.3f max %.3f %.3f %.3f' % (*low, *high))


if __name__ == '__main__':
    main()
