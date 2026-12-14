"""
Converts an AC3D model (.ac), the format of FlightGear's aircraft, to triangulated OBJs in Quetoo's
convention: the airframe as <name>.obj and the propeller as propeller.obj, every face a triangle with
v/vt/vn, and each texture as a PNG with a .mat beside it. It needs Pillow, and pymeshlab to decimate.

FlightGear's AC3D has x aft, y up and z toward the left wing. Quetoo's game axes are x toward the nose,
y toward the left wing and z up, and its OBJ loader reads `v a b c` as (a, c, b), so a game point
(X, Y, Z) is written `v X Z Y`. That write mirrors AC3D's space, so each face's winding is reversed to
stay counter-clockwise, seen from outside, in the file's own coordinates, as Blender writes OBJ.

Objects nest, and each is placed by its loc relative to its parent; a rotated object (a rot other than
the identity) is refused, because no model here has one to check its row order. AC3D's hidden flag
is the editor's, and FlightGear draws hidden objects, so they are kept. Surfaces flagged smooth take
normals averaged within the object's crease angle, the others their face's. Two-sided surfaces are
written once facing each way, because Quetoo culls back faces, unless they close a volume, which is
turned outward and written once. Lines are left out. Surfaces of an object with no texture take
their material's colour from a generated palette.png. FlightGear multiplies a texture by its surface's
material colour, so a texture under a coloured material (a channel below 0.8) is written again,
multiplied by that colour, as <texture>_<rrggbb>.png.

Surfaces of a transparent material (trans of 0.1 or more) are glass: windscreens, windows and the
dials' glass. A material less transparent than that is taken as opaque, as a slip of its author's.
Glass takes materials of its own, alpha blended (surface "blend_100") with a glint and no alpha_test,
and is written once: Quetoo draws blended faces from both sides, so a pane written facing each way
would be blended twice. It faces as authored, or outward if it closes a volume, since lighting reads
its normal. Textured glass takes a copy of its texture, tinted as above, whose alpha is (1 - trans)
times the texture's own, as <texture>[_<rrggbb>]_glass.png, cropped to the texels its faces use,
with a margin of a few, and its UVs moved to match, unless they wrap: a window takes a patch of a
livery, and a material costs four layers at its texture's size in video memory. Untextured glass
takes a 16x16 PNG of its material's colour, of alpha 1 - trans, as glass_<rrggbb>.png. FlightGear
models often carry each pane twice, once for its HDR renderer (HDRvitres beside vitres); --drop the
alternates, or the pane is drawn twice in one place.

The airframe's origin is the centre of the whole aircraft's bounding box, propeller included.
propeller.obj's origin is the propeller hub, and the hub's position in the airframe's coordinates is
printed. A texture's .mat takes alpha_test only if the faces that use it cover clear texels.

Usage: python3 scripts/aces/ac2obj.py <model.ac> <out dir> <name> [options]
  --list               print the object tree, with each object's path and triangles, and exit
  --add FILE.ac@X,Y,Z  also read FILE.ac, placed by a sub-model's <offsets>: x-m aft, y-m right and
                       z-m up, in metres. Repeatable; a file added again has paths named file#2, file#3
                       and so on. The main model's own <offsets> move the sub-models with it, so they
                       are not given.
  --drop REGEX         leave out objects whose path (file/parent/.../name) matches. Repeatable. A
                       name repeated among siblings is numbered in the path from its second: name#2.
  --propeller REGEX    write the objects whose path matches to propeller.obj
  --hub=X,Y,Z          the hub, as the spin animation's <center>, in FlightGear metres as --add;
                       by default, the centre of the propeller's bounds
  --one-sided REGEX    write the matching objects' two-sided surfaces once, facing as authored.
                       Repeatable.
  --decimate REGEX=F   reduce the triangles of each matching object, and everything beneath it, to
                       the fraction F, by quadric edge collapse that keeps UVs. Needs pymeshlab.
                       Repeatable. A rule matching an object beneath another's match decimates it
                       apart; where two match one object, a --decimate wins, then the first given.
  --decimate-open REGEX=F   as --decimate, but the collapse may move open edges too, which small parts
                       made of many open pieces need to shrink at all
  --scale S            multiply all positions (default 1)

For example, the Fokker Dr.I's airframe and propeller, run in FGAddon's Aircraft/fkdr1/Models:
       python3 scripts/aces/ac2obj.py dr1.ac target/aces/models/aircraft/fokker-dr1 fokker-dr1 \
           --add propulsion.ac@0,0,0 --propeller '^propulsion/propeller$' --hub=-0.88,0,-0.40 \
           --drop '^propulsion/(engine|propeller_disk|engine_disk)$' --decimate '^dr1/wings$=0.3'
The command for each aircraft converted is in its target/aces/docs/models-<name>.txt.
"""
import argparse, collections, math, os, re, struct, sys
from PIL import Image, ImageDraw, ImageStat

PALETTE_BLOCK, PALETTE_COLUMNS = 16, 8
TINTED = 0.8
MAT = """{
	diffusemap %s
	roughness 0
	hardness 0
	specularity 0.163265
%s}
"""
GLASS_MAT = """{
	diffusemap %s
	roughness 0
	hardness 3.0
	specularity 6.0
	surface "blend_100"
}
"""
GLASS_SIZE, GLASS_MARGIN, GLASS_TRANS = 16, 2, 0.1


def fail(msg):
    sys.exit('ac2obj: ' + msg)


def vector(text, what):
    try:
        x, y, z = (float(a) for a in text.split(','))
    except ValueError:
        fail('%s must be X,Y,Z, not %r' % (what, text))
    return x, y, z


def offset_to_ac(x, y, z):
    """FlightGear's model frame (x aft, y right, z up) to its AC3D frame (x aft, y up, z left)."""
    return x, z, -y


def ac_to_game(p):
    """AC3D (x aft, y up, z left) to game (x nose, y left, z up). A rotation, not a mirror."""
    return -p[0], p[2], p[1]


# ---------------------------------------------------------------------------------------------------
# AC3D

class Object:
    def __init__(self, kind, parent):
        self.kind, self.parent, self.name = kind, parent, ''
        self.texture, self.texrep, self.texoff = None, (1.0, 1.0), (0.0, 0.0)
        self.loc, self.crease = (0.0, 0.0, 0.0), 61.0
        self.verts, self.surfs, self.kids = [], [], []

    @property
    def path(self):
        return self.name if self.parent is None else self.parent.path + '/' + self.name


def read_ac(path, root_name):
    """Returns the AC3D file's materials as (name, rgb, trans) and its world object, named root_name."""
    lines = open(path, encoding='latin-1').read().split('\n')
    if not lines[0].startswith('AC3D'):
        fail('%s is not AC3D' % path)
    i, materials = 1, []
    while lines[i].startswith('MATERIAL'):
        t = lines[i].split()
        k = t.index('rgb')
        rgb = tuple(float(x) for x in t[k + 1:k + 4])
        trans = float(t[t.index('trans') + 1]) if 'trans' in t else 0.0
        materials.append((t[1].strip('"'), rgb, trans))
        i += 1

    def read_object(i, parent):
        t = lines[i].split()
        if t[0] != 'OBJECT':
            fail('%s line %d: expected OBJECT, read %r' % (path, i + 1, lines[i]))
        o = Object(t[1], parent)
        i += 1
        while True:
            t = lines[i].split(None, 1)
            key, rest = (t[0], t[1] if len(t) > 1 else '') if t else ('', '')
            if key == 'name':
                o.name = rest.strip().strip('"')
            elif key == 'data':
                n, got = int(rest), 0
                i += 1
                while got < n:
                    got += len(lines[i]) + 1
                    i += 1
                continue
            elif key == 'texture':
                if o.texture is not None:
                    fail('%s: %s has more than one texture' % (path, o.name))
                o.texture = rest.strip().strip('"')
            elif key == 'texrep':
                o.texrep = tuple(float(x) for x in rest.split()[:2])
            elif key == 'texoff':
                o.texoff = tuple(float(x) for x in rest.split()[:2])
            elif key == 'loc':
                o.loc = tuple(float(x) for x in rest.split()[:3])
            elif key == 'rot':
                if tuple(float(x) for x in rest.split()[:9]) != (1, 0, 0, 0, 1, 0, 0, 0, 1):
                    fail('%s line %d: %s is rotated, which this does not convert' % (path, i + 1, o.name))
            elif key == 'crease':
                o.crease = float(rest)
            elif key == 'subdiv':
                print('  warning: %s asks for subdivision %s, which is not applied' % (o.name, rest))
            elif key == 'numvert':
                n = int(rest)
                o.verts = [tuple(float(x) for x in lines[i + 1 + k].split()[:3]) for k in range(n)]
                i += n
            elif key == 'numsurf':
                i += 1
                for _ in range(int(rest)):
                    flags, mat = int(lines[i].split()[1], 0), 0
                    i += 1
                    while not lines[i].startswith('refs'):
                        if lines[i].startswith('mat'):
                            mat = int(lines[i].split()[1])
                        i += 1
                    refs = []
                    for k in range(int(lines[i].split()[1])):
                        r = lines[i + 1 + k].split()
                        refs.append((int(r[0]), float(r[1]), float(r[2])))
                    i += 1 + len(refs)
                    o.surfs.append((flags, mat, refs))
                continue
            elif key == 'kids':
                i += 1
                seen = collections.Counter()
                for _ in range(int(rest)):
                    kid, i = read_object(i, o)
                    seen[kid.name] += 1
                    if seen[kid.name] > 1:                              # siblings of one name: cylinder#2
                        kid.name = '%s#%d' % (kid.name, seen[kid.name])
                    o.kids.append(kid)
                return o, i
            elif key and key not in ('url', 'locked', 'folded', 'hidden', 'shader'):
                print('  warning: %s line %d: ignored %r' % (path, i + 1, lines[i]))
            i += 1

    world, _ = read_object(i, None)
    world.name = root_name
    return materials, world


def walk(o):
    yield o
    for k in o.kids:
        yield from walk(k)


def compose(parent, o):
    """Returns the object's offset within its file: its loc added to its parent's."""
    return tuple(parent[k] + o.loc[k] for k in range(3))


def apply(offset, p):
    return tuple(p[k] + offset[k] for k in range(3))


# ---------------------------------------------------------------------------------------------------
# Geometry

def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def normalize(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-20 else (0.0, 0.0, 0.0)


def newell(points):
    n = [0.0, 0.0, 0.0]
    for k, p in enumerate(points):
        q = points[(k + 1) % len(points)]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return tuple(n)


def triangulate(points, normal):
    """Ear-clips a polygon, counter-clockwise about normal, into corner index triples."""
    if len(points) == 3:
        return [(0, 1, 2)]
    axis = max(range(3), key=lambda k: abs(normal[k]))
    u, v = [k for k in range(3) if k != axis]
    if normal[axis] < 0:
        u, v = v, u
    p2 = [(p[u], p[v]) for p in points]
    idx = list(range(len(points)))
    tris = []

    def area(a, b, c):
        return (p2[b][0] - p2[a][0]) * (p2[c][1] - p2[a][1]) - (p2[c][0] - p2[a][0]) * (p2[b][1] - p2[a][1])

    def inside(p, a, b, c):
        return area(a, b, p) >= 0 and area(b, c, p) >= 0 and area(c, a, p) >= 0

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if area(a, b, c) <= 0:
                continue
            if any(inside(p, a, b, c) for p in idx if p not in (a, b, c) and p2[p] not in (p2[a], p2[b], p2[c])):
                continue
            tris.append((a, b, c))
            idx.pop(k)
            break
        else:
            break
    if len(idx) > 3:                                                    # degenerate: fan the rest
        tris += [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
    elif len(idx) == 3:
        tris.append(tuple(idx))
    return tris


# ---------------------------------------------------------------------------------------------------
# Textures

def read_sgi(path):
    """Reads an SGI image, including the two-channel ones Pillow refuses, as RGBA."""
    data = open(path, 'rb').read()
    magic, storage, bpc, _, xs, ys, zs = struct.unpack('>hBBHHHH', data[:12])
    if magic != 474 or bpc != 1:
        fail('%s: unsupported SGI image' % path)
    channels = []
    if storage:
        starts = struct.unpack('>%dI' % (ys * zs), data[512:512 + 4 * ys * zs])
        for c in range(zs):
            rows = []
            for y in range(ys):
                o, row = starts[c * ys + y], bytearray()
                while True:
                    n = data[o]
                    o += 1
                    if not n & 0x7f:
                        break
                    if n & 0x80:
                        row += data[o:o + (n & 0x7f)]
                        o += n & 0x7f
                    else:
                        row += bytes([data[o]]) * n
                        o += 1
                rows.append(bytes(row[:xs]))
            channels.append(b''.join(reversed(rows)))
    else:
        for c in range(zs):
            plane = data[512 + c * xs * ys:512 + (c + 1) * xs * ys]
            channels.append(b''.join(reversed([plane[y * xs:(y + 1) * xs] for y in range(ys)])))
    bands = [Image.frombytes('L', (xs, ys), ch) for ch in channels]
    if zs == 1:
        return Image.merge('RGBA', (bands[0],) * 3 + (Image.new('L', (xs, ys), 255),))
    if zs == 2:
        return Image.merge('RGBA', (bands[0],) * 3 + (bands[1],))
    if zs == 3:
        return Image.merge('RGBA', bands + [Image.new('L', (xs, ys), 255)])
    return Image.merge('RGBA', bands[:4])


def load_texture(path):
    try:
        return Image.open(path).convert('RGBA')
    except (OSError, ValueError):
        if path.lower().endswith(('.rgb', '.rgba', '.sgi', '.bw', '.int', '.inta')):
            return read_sgi(path)
        raise


def coverage(image, tris):
    """Returns a mask of the texels the triangles' UVs cover."""
    w, h = image.size
    mask = Image.new('L', (w, h), 0)
    draw = ImageDraw.Draw(mask)
    for uvs in tris:
        du, dv = math.floor(min(u for u, v in uvs)), math.floor(min(v for u, v in uvs))
        draw.polygon([((u - du) * w, (1 - (v - dv)) * h) for u, v in uvs], fill=255)
    return mask


def clear_coverage(image, tris):
    """Returns the texels the triangles' UVs cover, and how many of those are clear (alpha < 0.5)."""
    w, h = image.size
    mask = coverage(image, tris)
    clear = image.getchannel('A').point(lambda a: 255 if a < 128 else 0)
    covered = mask.histogram()[255]
    both = Image.composite(clear, Image.new('L', (w, h), 0), mask).histogram()[255]
    return covered, both


# ---------------------------------------------------------------------------------------------------
# Triangles: (positions, uvs) in AC3D's frame, grouped by object and by (texture, colour, smooth, two-sided)

def weld(tris):
    """Returns the triangles' corners as indices of their distinct positions."""
    index = {}
    faces = []
    for ps, uvs in tris:
        faces.append([index.setdefault(tuple(round(x, 6) for x in p), len(index)) for p in ps])
    return faces, len(index)


def decimate(tris, fraction, open_):
    """Reduces triangles to about fraction of their number by pymeshlab's quadric edge collapse, which
    keeps the UVs' seams, and keeps the mesh's boundary unless open_. Each collapse keeps one of its
    edge's vertices, and so its UV, rather than placing a new one, which smears the texture. MeshLab
    takes UVs with a texture only from a file, so the triangles pass through a temporary OBJ."""
    import pymeshlab, tempfile
    faces, n = weld(tris)
    verts = [None] * n
    for (ps, uvs), face in zip(tris, faces):
        for p, i in zip(ps, face):
            verts[i] = p
    with tempfile.TemporaryDirectory() as tmp:
        Image.new('RGB', (1, 1)).save(os.path.join(tmp, 't.png'))
        open(os.path.join(tmp, 't.mtl'), 'w').write('newmtl t\nmap_Kd t.png\n')
        lines = ['mtllib t.mtl', 'usemtl t'] + ['v %r %r %r' % tuple(p) for p in verts]
        lines += ['vt %r %r' % uv for ps, uvs in tris for uv in uvs]
        lines += ['f %d/%d %d/%d %d/%d' % (face[0] + 1, 3 * k + 1, face[1] + 1, 3 * k + 2, face[2] + 1, 3 * k + 3)
                  for k, face in enumerate(faces)]
        open(os.path.join(tmp, 'm.obj'), 'w').write('\n'.join(lines) + '\n')
        ms = pymeshlab.MeshSet()
        ms.load_new_mesh(os.path.join(tmp, 'm.obj'))
    ms.meshing_decimation_quadric_edge_collapse_with_texture(
        targetfacenum=max(2, round(len(tris) * fraction)), qualitythr=0.3, preserveboundary=not open_,
        boundaryweight=2.0, optimalplacement=False, preservenormal=True, planarquadric=True)
    m = ms.current_mesh()
    v, w = m.vertex_matrix(), m.wedge_tex_coord_matrix()
    return [([tuple(float(x) for x in v[i]) for i in face], [tuple(float(x) for x in w[3 * k + c]) for c in range(3)])
            for k, face in enumerate(m.face_matrix())]


def finish(tris, smooth, two_sided, crease, stats, double=True):
    """Returns the triangles as (positions, uvs, normals). Smooth triangles average, at each position,
    the normals of those around it within the crease angle. A two-sided group that is closed is
    turned outward and written once; any other is written once facing each way if double, or once
    as authored if not."""
    faces, n = weld(tris)
    normals = []
    for ps, uvs in tris:
        normals.append(normalize(cross(sub(ps[1], ps[0]), sub(ps[2], ps[0]))))
    if two_sided:
        edges = collections.Counter((f[k], f[(k + 1) % 3]) for f in faces for k in range(3))
        if all(edges[(b, a)] == count == 1 for (a, b), count in edges.items()):
            volume = sum(dot(ps[0], cross(ps[1], ps[2])) for ps, uvs in tris)
            if volume < 0:
                tris = [([ps[0], ps[2], ps[1]], [uvs[0], uvs[2], uvs[1]]) for ps, uvs in tris]
                faces = [[f[0], f[2], f[1]] for f in faces]
                normals = [tuple(-x for x in nm) for nm in normals]
                stats['triangles of closed two-sided objects turned outward'] += len(tris)
            stats['triangles of closed two-sided objects written once'] += len(tris)
            two_sided = False
    around = collections.defaultdict(list)
    for k, f in enumerate(faces):
        for i in f:
            around[i].append(k)
    cos_crease = math.cos(math.radians(crease)) - 1e-6
    out = []
    for k, ((ps, uvs), f) in enumerate(zip(tris, faces)):
        if smooth:
            ns = []
            for i in f:
                s = [0.0, 0.0, 0.0]
                for j in around[i]:
                    if dot(normals[j], normals[k]) >= cos_crease:
                        s = [s[a] + normals[j][a] for a in range(3)]
                ns.append(normalize(s) if dot(s, s) > 1e-12 else normals[k])
        else:
            ns = [normals[k]] * 3
        out.append((ps, uvs, ns))
        if two_sided and double:
            out.append(([ps[0], ps[2], ps[1]], [uvs[0], uvs[2], uvs[1]], [tuple(-x for x in ns[c]) for c in (0, 2, 1)]))
            stats['two-sided triangles written twice'] += 1
    return out


# ---------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('model')
    ap.add_argument('out', nargs='?')
    ap.add_argument('name', nargs='?')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--add', action='append', default=[])
    ap.add_argument('--drop', action='append', default=[])
    ap.add_argument('--propeller')
    ap.add_argument('--hub')
    ap.add_argument('--one-sided', action='append', default=[])
    ap.add_argument('--decimate', action='append', default=[])
    ap.add_argument('--decimate-open', action='append', default=[])
    ap.add_argument('--scale', type=float, default=1.0)
    args = ap.parse_args()
    if not args.list and not (args.out and args.name):
        ap.error('give an out dir and a name, or --list')

    # Read the main model and its sub-models, each placed in the main model's AC3D frame.
    sources = [(args.model, (0.0, 0.0, 0.0))]
    for add in args.add:
        file, _, at = add.partition('@')
        sources.append((file, offset_to_ac(*vector(at or '0,0,0', '--add'))))
    files, stems = [], set()
    for file, at in sources:
        stem = os.path.splitext(os.path.basename(file))[0]
        k, base = 2, stem
        while stem in stems:                                            # the same model, added again
            stem, k = '%s#%d' % (base, k), k + 1
        stems.add(stem)
        materials, world = read_ac(file, stem)
        files.append((file, at, materials, world))

    def triangles_in(o):
        return sum(len(r) - 2 for x in walk(o) for f, mat, r in x.surfs if not f & 0xF)

    if args.list:
        for file, at, materials, world in files:
            for o in walk(world):
                n = sum(len(r) - 2 for f, m, r in o.surfs if not f & 0xF)
                two = sum(len(r) - 2 for f, m, r in o.surfs if not f & 0xF and f & 0x20)
                print('%-64s %6d tris %5d two-sided  %s' % (o.path, n, two, o.texture or '-'))
        return

    drops = [re.compile(r) for r in args.drop]
    one_sided = [re.compile(r) for r in args.one_sided]
    propeller = re.compile(args.propeller) if args.propeller else None
    decimations = []
    for d, open_ in [(d, False) for d in args.decimate] + [(d, True) for d in args.decimate_open]:
        r, _, f = d.rpartition('=')
        decimations.append((re.compile(r), (float(f), open_)))

    # Triangulate, decimate and finish every object into parts: (object path, propeller?, texture or
    # None, colour or None, glass alpha or None, [(positions, uvs, normals)]).
    parts, dropped, stats = [], {}, collections.Counter()
    for file, at, materials, world in files:
        base = os.path.dirname(file)

        def triangulate_object(o, m, groups):
            """Adds the object's surfaces, as triangles, to groups keyed by (texture, colour, smooth,
            two-sided, glass). The colour is the material's (name, rgb): the whole colour of an
            untextured surface, the tint of a textured one, or None for a texture under a white
            material. Glass is the alpha of a transparent material's surfaces, 1 - trans, or None for
            a material less than GLASS_TRANS transparent."""
            world_v = [apply(m, v) for v in o.verts]
            tex = os.path.normpath(os.path.join(base, o.texture)) if o.texture else None
            once = any(r.search(o.path) for r in one_sided)
            for flags, mat, refs in o.surfs:
                if flags & 0xF:
                    stats['line surfaces left out'] += 1
                    continue
                name, rgb, trans = materials[mat]
                pts = [world_v[r[0]] for r in refs]
                n = newell(pts) if len(refs) >= 3 else (0, 0, 0)
                if dot(n, n) < 1e-24:
                    stats['degenerate surfaces left out'] += 1
                    continue
                uvs = [(r[1] * o.texrep[0] + o.texoff[0], r[2] * o.texrep[1] + o.texoff[1]) for r in refs]
                tint = (name, rgb) if not tex or min(rgb) < TINTED else None
                glass = round(1 - trans, 6) if trans >= GLASS_TRANS else None
                if 0 < trans < GLASS_TRANS:
                    stats['surfaces of a material less than %g transparent written opaque' % GLASS_TRANS] += 1
                key = (tex, tint, bool(flags & 0x10), glass is not None or (bool(flags & 0x20) and not once), glass)
                for a, b, c in triangulate(pts, normalize(n)):
                    groups[key].append(([pts[a], pts[b], pts[c]], [uvs[a], uvs[b], uvs[c]]))

        def visit(o, parent_offset):
            """Adds the object to parts, then its children. An object to decimate is merged with
            everything beneath it first, so that the collapse can spend its budget across them."""
            m = compose(parent_offset, o)
            if any(d.search(o.path) for d in drops):
                dropped[o.path] = triangles_in(o)
                return
            fraction = next((f for r, f in decimations if r.search(o.path)), None)
            groups = collections.defaultdict(list)
            if fraction is None:
                triangulate_object(o, m, groups)
                crease = o.crease
            else:
                creases, parent_of = [], {}

                def gather(x, mx):
                    if any(d.search(x.path) for d in drops):
                        dropped[x.path] = triangles_in(x)
                        return
                    if x is not o and any(r.search(x.path) for r, f in decimations):
                        visit(x, parent_of[x])                      # decimated by its own rule
                        return
                    triangulate_object(x, mx, groups)
                    if x.surfs:
                        creases.append(x.crease)
                    for kid in x.kids:
                        parent_of[kid] = mx
                        gather(kid, compose(mx, kid))

                gather(o, m)
                crease = min(creases, default=o.crease)
            is_prop = bool(propeller and propeller.search(o.path))
            for (t, tint, smooth, two, glass), tris in groups.items():
                if fraction is not None:
                    before = len(tris)
                    tris = decimate(tris, *fraction)
                    stats['triangles removed by decimation'] += before - len(tris)
                    print('  decimated %s (%s) from %d to %d triangles' % (
                        o.path, os.path.basename(t) if t else 'palette', before, len(tris)))
                out = finish(tris, smooth, two, crease, stats, double=glass is None)
                if glass is not None:
                    stats['triangles of glass written'] += len(out)
                elif t is None:
                    stats['untextured triangles coloured from the palette'] += len(out)
                elif tint:
                    stats['triangles of tinted textures'] += len(out)
                parts.append((o.path, is_prop, t, tint, glass, out))
            if fraction is None:
                for kid in o.kids:
                    visit(kid, m)

        visit(world, at)

    if propeller and not any(p[1] for p in parts):
        fail('no object matches --propeller %s' % args.propeller)

    # Game coordinates, scaled; the airframe's origin is the centre of the whole aircraft's bounds.
    def game(p):
        return tuple(x * args.scale for x in ac_to_game(p))

    every = [game(p) for part in parts for ps, uvs, ns in part[5] for p in ps]
    lo = [min(p[k] for p in every) for k in range(3)]
    hi = [max(p[k] for p in every) for k in range(3)]
    centre = tuple((lo[k] + hi[k]) / 2 for k in range(3))
    prop_points = [game(p) for part in parts if part[1] for ps, uvs, ns in part[5] for p in ps]
    if args.hub:
        hub = game(offset_to_ac(*vector(args.hub, '--hub')))
    elif prop_points:
        hub = tuple((min(p[k] for p in prop_points) + max(p[k] for p in prop_points)) / 2 for k in range(3))
    else:
        hub = None

    # The textures, each tinted copy, each glass copy, and the palette of the untextured parts' colours.
    def colour(rgb):
        return tuple(max(0, min(255, round(x * 255))) for x in rgb)

    def texture_key(tex, tint, glass):
        """A part's key in textures: (texture, tint), glass by its colour and alpha, the palette None."""
        if glass is not None:
            return tex, tint and colour(tint[1]), glass
        return (tex, tint) if tex else None

    os.makedirs(args.out, exist_ok=True)
    sources, textures, names = {}, {}, {}
    glasses, textured_glass = set(), {}
    for path, is_prop, tex, tint, glass, tris in parts:
        if tex and tex not in sources:
            if not os.path.exists(tex):
                fail('%s: no texture %s' % (path, tex))
            sources[tex] = load_texture(tex)
        key = texture_key(tex, tint, glass)
        if key is None or key in textures:
            continue
        if tex:
            name = os.path.splitext(os.path.basename(tex))[0].lower()
            image = sources[tex]
            if tint:
                name += '_%02x%02x%02x' % colour(tint[1])
                r, g, b, a = image.split()
                tinted = [band.point(lambda x, c=c: round(x * c)) for band, c in zip((r, g, b), tint[1])]
                image = Image.merge('RGBA', tinted + [a])
            if glass is not None:
                name += '_glass'
                image = image.copy()
                image.putalpha(image.getchannel('A').point(lambda a: round(a * glass)))
        else:
            name = 'glass_%02x%02x%02x' % colour(tint[1])
            image = Image.new('RGBA', (GLASS_SIZE, GLASS_SIZE), colour(tint[1]) + (round(255 * glass),))
        if name == 'palette' or names.get(name, key) != key:
            fail('two textures would be named %s: %s and %s' % (name, names[name], key))
        names[name] = key
        textures[key] = (name, image)
        if glass is not None:
            glasses.add(name)
            if tex:
                textured_glass[name] = key

    colours = []
    for path, is_prop, tex, tint, glass, tris in parts:
        if not tex and glass is None and colour(tint[1]) not in colours:
            colours.append(colour(tint[1]))
    palette_uv = {}
    if colours:
        rows = math.ceil(len(colours) / PALETTE_COLUMNS)
        width, height = PALETTE_COLUMNS * PALETTE_BLOCK, 1 << max(0, (rows * PALETTE_BLOCK - 1).bit_length())
        palette = Image.new('RGB', (width, height), colours[0])
        for k, c in enumerate(colours):
            x, y = (k % PALETTE_COLUMNS) * PALETTE_BLOCK, (k // PALETTE_COLUMNS) * PALETTE_BLOCK
            palette.paste(c, (x, y, x + PALETTE_BLOCK, y + PALETTE_BLOCK))
            palette_uv[c] = ((x + PALETTE_BLOCK / 2) / width, 1 - (y + PALETTE_BLOCK / 2) / height)
        textures[None] = ('palette', palette.convert('RGBA'))

    # Each output's triangles by material, in game coordinates, wound for the OBJ's mirroring write.
    outputs = {False: collections.defaultdict(list), True: collections.defaultdict(list)}
    for path, is_prop, tex, tint, glass, tris in parts:
        origin = hub if is_prop else centre
        material = textures[texture_key(tex, tint, glass)][0]
        uv = None if tex else (0.5, 0.5) if glass is not None else palette_uv[colour(tint[1])]
        for ps, uvs, ns in tris:
            gp = [tuple(g - o for g, o in zip(game(p), origin)) for p in ps]
            gn = [ac_to_game(n) for n in ns]
            uvs = [uv] * 3 if uv else uvs
            outputs[is_prop][material].append(([gp[0], gp[2], gp[1]], [uvs[0], uvs[2], uvs[1]], [gn[0], gn[2], gn[1]]))

    # Each textured glass's copy cropped to the texels its faces use, unless its UVs wrap.
    for material, key in sorted(textured_glass.items()):
        uvs = [uv for groups in outputs.values() for ps, tri, ns in groups.get(material, []) for uv in tri]
        us, vs = [u for u, v in uvs], [v for u, v in uvs]
        if min(us) < 0 or max(us) > 1 or min(vs) < 0 or max(vs) > 1:
            print('%s: its UVs wrap, so it is not cropped' % material)
            continue
        image = textures[key][1]
        w, h = image.size
        x0, x1 = max(0, math.floor(min(us) * w) - GLASS_MARGIN), min(w, math.ceil(max(us) * w) + GLASS_MARGIN)
        y0, y1 = max(0, math.floor((1 - max(vs)) * h) - GLASS_MARGIN), min(h, math.ceil((1 - min(vs)) * h) + GLASS_MARGIN)
        textures[key] = (material, image.crop((x0, y0, x1, y1)))
        for groups in outputs.values():
            if material in groups:
                groups[material] = [(ps, [((u * w - x0) / (x1 - x0), 1 - ((1 - v) * h - y0) / (y1 - y0)) for u, v in tri], ns)
                                    for ps, tri, ns in groups[material]]
        print('cropped %s from %dx%d to its %dx%d at %d,%d' % (material, w, h, x1 - x0, y1 - y0, x0, y0))

    def write(path, groups, comment):
        v, vt, vn, faces = {}, {}, {}, []
        for material in sorted(groups):
            faces.append('usemtl aircraft/%s/%s' % (args.name, material))
            for ps, uvs, ns in groups[material]:
                corner = []
                for p, uv, n in zip(ps, uvs, ns):
                    a = v.setdefault('%.5f %.5f %.5f' % (p[0], p[2], p[1]), len(v) + 1)     # v X Z Y
                    b = vt.setdefault('%.5f %.5f' % uv, len(vt) + 1)
                    c = vn.setdefault('%.5f %.5f %.5f' % (n[0], n[2], n[1]), len(vn) + 1)
                    corner.append('%d/%d/%d' % (a, b, c))
                faces.append('f ' + ' '.join(corner))
        text = ['# ' + comment] + ['v ' + k for k in v] + ['vt ' + k for k in vt] + ['vn ' + k for k in vn] + faces
        open(path, 'w').write('\n'.join(t.replace('-0.00000', '0.00000') for t in text) + '\n')
        print('wrote %s: %d triangles (%s)' % (path, sum(len(t) for t in groups.values()),
                                               ', '.join('%s %d' % (m, len(t)) for m, t in sorted(groups.items()))))

    source = ', '.join(os.path.basename(f) for f, *_ in files)
    write(os.path.join(args.out, args.name + '.obj'), outputs[False],
          '%s from %s by scripts/aces/ac2obj.py' % (args.name, source))
    if outputs[True]:
        write(os.path.join(args.out, 'propeller.obj'), outputs[True],
              'propeller of %s from %s by scripts/aces/ac2obj.py, its hub at the origin' % (args.name, source))

    # The textures as PNG, each with a .mat: glass blended, any other alpha tested only where the faces
    # cover clear texels.
    by_material = collections.defaultdict(list)
    for groups in outputs.values():
        for material, tris in groups.items():
            by_material[material] += [uvs for ps, uvs, ns in tris]
    for material in sorted(by_material):
        image = next(im for n, im in textures.values() if n == material)
        if material in glasses:
            image.save(os.path.join(args.out, material + '.png'))
            open(os.path.join(args.out, material + '.mat'), 'w').write(GLASS_MAT % ('aircraft/%s/%s' % (args.name, material)))
            mask = coverage(image, by_material[material])
            lo_a, hi_a = ImageStat.Stat(image.getchannel('A'), mask if mask.getbbox() else None).extrema[0]
            print('wrote %s.png %dx%d: glass, blended, of alpha %.3f to %.3f where its faces cover it' % (
                material, image.size[0], image.size[1], lo_a / 255, hi_a / 255))
            continue
        covered, clear = clear_coverage(image, by_material[material])
        alpha = clear > 0.01 * covered
        (image if alpha else image.convert('RGB')).save(os.path.join(args.out, material + '.png'))
        open(os.path.join(args.out, material + '.mat'), 'w').write(MAT % (
            'aircraft/%s/%s' % (args.name, material), '\tsurface "alpha_test"\n\talpha_test 0.5\n' if alpha else ''))
        print('wrote %s.png %dx%d: its faces cover %d texels, %d of them clear%s' % (
            material, image.size[0], image.size[1], covered, clear, ', so alpha_test' if alpha else ''))

    for path, n in sorted(dropped.items()):
        print('dropped %s: %d triangles' % (path, n))
    for k, n in sorted(stats.items()):
        print('%s: %d' % (k, n))
    print('bounds (game x y z) min %s max %s, size %s' % (
        ' '.join('%.3f' % x for x in lo), ' '.join('%.3f' % x for x in hi),
        ' '.join('%.3f' % (hi[k] - lo[k]) for k in range(3))))
    if hub:
        print('propeller hub in %s.obj (game x y z): %.3f %.3f %.3f' % (args.name, *(hub[k] - centre[k] for k in range(3))))


if __name__ == '__main__':
    main()
