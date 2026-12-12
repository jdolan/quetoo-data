"""
Extracts meshes from a Blender 2.4x to 2.7x .blend as a triangulated OBJ with UVs and normals, in
the convention of Blender's own exporter: Y-up, (x, z, -y), with UVs as they are. The model's base
is moved to 0. Blender itself is not needed: the .blend is read with blender-asset-tracer.

Usage: pip install blender-asset-tracer
       python3 scripts/aces/blend2obj.py <file.blend> <mesh> <out.obj> <material>
       python3 scripts/aces/blend2obj.py <file.blend> layer:<n> <out.obj> <material>

The first form writes one mesh as it is stored, ignoring the transform of any object that uses it.
The second writes every mesh object on Blender layer n, each placed by its object transform. Both
read polygons (Blender 2.63 and later) or, in older files, tessellated faces.

For example, the aces tree is the finished mesh in laubbaum.blend:
       python3 scripts/aces/blend2obj.py laubbaum.blend Circle.019 \
           target/aces/models/mapobjects/tree/tree.obj mapobjects/tree/skin
and the aces oak is its LOD0 trunk and branches, on layer 1 of quercus_A_packed_v1.blend:
       python3 scripts/aces/blend2obj.py quercus_A_packed_v1.blend layer:1 \
           target/aces/models/mapobjects/oak/oak.obj mapobjects/oak/skin
"""
import pathlib, struct, sys
import blender_asset_tracer.blendfile as bf

CD_MTFACE, CD_MLOOPUV = 5, 16
FORMATS = {b'char': 'B', b'uchar': 'B', b'short': 'h', b'ushort': 'H', b'int': 'i', b'uint': 'I',
           b'float': 'f'}

blend, which, out, material = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
f = bf.open_cached(pathlib.Path(blend))
endian = '<' if f.header.is_little_endian else '>'
pointer = 'I' if f.header.pointer_size == 4 else 'Q'


def unpack(block, struct_name, count, *fields):
    """Unpacks the named fields of count structs in block. Older files lay structs out differently
    and may use 4-byte pointers, so the layout comes from the file's own DNA."""
    s = f.struct(struct_name)
    layout = []
    for name in fields:
        field, offset = s.field_from_path(f.header.pointer_size, name)
        fmt = pointer if field.name.is_pointer else FORMATS[field.dna_type.dna_type_id]
        if field.name.array_size > 1:
            fmt = '%d%s' % (field.name.array_size, fmt)
        layout.append((offset, endian + fmt))
    raw = block.raw_data()
    return [[struct.unpack_from(fmt, raw, i * s.size + offset) for offset, fmt in layout]
            for i in range(count)]


def uv_layer(me, data, kind, count):
    """Returns the data block of the mesh's first UV layer of kind."""
    layers = me.get_pointer((data, b'layers'))
    for (kind_,), (address,) in unpack(layers, b'CustomDataLayer', me[data, b'totlayer'], b'type', b'data'):
        if kind_ == kind:
            return f.dereference_pointer(address)
    sys.exit('%s: %s has no UV layer' % (blend, me[b'id', b'name'][2:].decode()))


def read_mesh(me):
    """Returns the mesh's vertices as (co, no), its loops as (vertex, uv), and its polygons as
    (first loop, number of loops, material slot)."""
    verts = [(co, tuple(n / 32767 for n in no))
             for co, no in unpack(me.get_pointer(b'mvert'), b'MVert', me[b'totvert'], b'co', b'no')]
    if me.has_field(b'totpoly') and me[b'totpoly']:
        polys = [(start, total, slot) for (start,), (total,), (slot,) in unpack(
            me.get_pointer(b'mpoly'), b'MPoly', me[b'totpoly'], b'loopstart', b'totloop', b'mat_nr')]
        loops = [v for (v,), in unpack(me.get_pointer(b'mloop'), b'MLoop', me[b'totloop'], b'v')]
        uvs = [uv for uv, in unpack(uv_layer(me, b'ldata', CD_MLOOPUV, len(loops)), b'MLoopUV', len(loops), b'uv')]
        return verts, list(zip(loops, uvs)), polys
    faces = unpack(me.get_pointer(b'mface'), b'MFace', me[b'totface'], b'v1', b'v2', b'v3', b'v4', b'mat_nr')
    tfaces = unpack(uv_layer(me, b'fdata', CD_MTFACE, len(faces)), b'MTFace', len(faces), b'uv')
    loops, polys = [], []
    for ((v1,), (v2,), (v3,), (v4,), (slot,)), (uv,) in zip(faces, tfaces):
        corners = (v1, v2, v3, v4) if v4 else (v1, v2, v3)                # v4 is 0 in a triangle
        polys.append((len(loops), len(corners), slot))
        loops += [(v, uv[2 * k:2 * k + 2]) for k, v in enumerate(corners)]
    return verts, loops, polys


def material_names(me, polys):
    """Returns the names of the Blender materials the polygons use."""
    slots = struct.unpack_from(endian + pointer * me[b'totcol'], me.get_pointer(b'mat').raw_data()) if me[b'totcol'] else ()
    names = [f.dereference_pointer(a)[b'id', b'name'][2:] if a else b'none' for a in slots]
    return {names[slot] if slot < len(names) else b'none' for _, _, slot in polys}


def transform(m, verts, loops, polys):
    """Places the mesh by the column-major object matrix m. Normals take its inverse transpose,
    and a mirroring matrix reverses each polygon's winding."""
    a = [[m[c * 4 + r] for c in range(3)] for r in range(3)]
    cof = [[a[(r + 1) % 3][(c + 1) % 3] * a[(r + 2) % 3][(c + 2) % 3]
            - a[(r + 1) % 3][(c + 2) % 3] * a[(r + 2) % 3][(c + 1) % 3] for c in range(3)] for r in range(3)]
    det = sum(a[0][c] * cof[0][c] for c in range(3))
    placed = []
    for co, no in verts:
        n = [sum(cof[r][c] * no[c] for c in range(3)) * (1 if det > 0 else -1) for r in range(3)]
        length = sum(x * x for x in n) ** .5 or 1
        placed.append((tuple(sum(a[r][c] * co[c] for c in range(3)) + m[12 + r] for r in range(3)),
                       tuple(x / length for x in n)))
    if det < 0:
        mirrored, starts = [], []
        for start, total, slot in polys:
            starts.append((len(mirrored), total, slot))
            mirrored += [loops[start]] + loops[start + 1:start + total][::-1]
        loops, polys = mirrored, starts
    return placed, loops, polys


if which.startswith('layer:'):
    bit = 1 << (int(which[len('layer:'):]) - 1)
    objects = [ob for ob in f.find_blocks_from_code(b'OB') if ob[b'lay'] & bit]
    meshes = [(ob.get_pointer(b'data'), ob[b'obmat']) for ob in objects
              if ob.get_pointer(b'data') is not None and ob.get_pointer(b'data').code == b'ME']
else:
    meshes = [(me, None) for me in f.find_blocks_from_code(b'ME') if me[b'id', b'name'] == b'ME' + which.encode()][:1]
if not meshes:
    sys.exit('%s: no mesh matches %s' % (blend, which))

verts, loops, polys, names = [], [], [], set()
for me, m in meshes:
    v, l, p = read_mesh(me)
    names |= material_names(me, p)
    if m:
        v, l, p = transform(m, v, l, p)
    polys += [(start + len(loops), total, slot) for start, total, slot in p]
    loops += [(vert + len(verts), uv) for vert, uv in l]
    verts += v
if len(names) > 1:
    sys.exit('%s: %s uses %d materials (%s), and this writes one' % (
        blend, which, len(names), ', '.join(sorted(n.decode() for n in names))))

zs = [co[2] for co, no in verts]
lines = ['# %s from %s' % (which, pathlib.Path(blend).name)]
for (x, y, z), no in verts:
    lines.append('v %.5f %.5f %.5f' % (x, z - min(zs), -y))            # as Blender's exporter: (x, z, -y), base at 0
for co, (nx, ny, nz) in verts:
    lines.append('vn %.5f %.5f %.5f' % (nx, nz, 0 - ny))               # 0 - ny writes no -0.00000
for vert, (u, v) in loops:
    lines.append('vt %.5f %.5f' % (u, v))
lines.append('usemtl %s' % material)
for loopstart, totloop, slot in polys:
    idx = list(range(loopstart, loopstart + totloop))
    for k in range(1, totloop - 1):                                     # fan triangulation
        tri = (idx[0], idx[k], idx[k + 1])
        lines.append('f ' + ' '.join('%d/%d/%d' % (loops[l][0] + 1, l + 1, loops[l][0] + 1) for l in tri))
open(out, 'w').write('\n'.join(lines) + '\n')
print('wrote', out, len(verts), 'verts', sum(p[1] - 2 for p in polys), 'triangles')
