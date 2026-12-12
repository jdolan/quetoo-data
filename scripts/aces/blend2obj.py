"""
Extracts one mesh from a Blender 2.6x .blend as a triangulated OBJ with UVs and normals, in
the convention of Blender's own exporter: Y-up, (x, z, -y), with UVs as they are. The mesh's base
is moved to 0. Blender itself is not needed: the .blend is read with blender-asset-tracer.

Usage: pip install blender-asset-tracer
       python3 scripts/aces/blend2obj.py <file.blend> <mesh> <out.obj> <material>

For example, the aces tree is the finished mesh in laubbaum.blend:
       python3 scripts/aces/blend2obj.py laubbaum.blend Circle.019 \
           target/aces/models/mapobjects/tree/tree.obj mapobjects/tree/skin
"""
import pathlib, struct, sys
import blender_asset_tracer.blendfile as bf

CD_MLOOPUV = 16

blend, mesh_name, out, material = sys.argv[1], sys.argv[2].encode(), sys.argv[3], sys.argv[4]
f = bf.open_cached(pathlib.Path(blend))
me = [m for m in f.find_blocks_from_code(b'ME') if m[b'id', b'name'] == b'ME' + mesh_name][0]

mvert = me.get_pointer(b'mvert'); mpoly = me.get_pointer(b'mpoly'); mloop = me.get_pointer(b'mloop')
verts = [struct.unpack_from('<3f3h', mvert.raw_data(), i * 20) for i in range(mvert.count)]
polys = [struct.unpack_from('<iih', mpoly.raw_data(), i * 12) for i in range(mpoly.count)]
loops = [struct.unpack_from('<II', mloop.raw_data(), i * 8)[0] for i in range(mloop.count)]

layers = me.get_pointer((b'ldata', b'layers'))
uvs = None
for i in range(me[b'ldata', b'totlayer']):
    raw = layers.raw_data()[i * 104:(i + 1) * 104]
    kind = struct.unpack_from('<i', raw, 0)[0]
    addr = struct.unpack_from('<Q', raw, 96)[0]
    if kind == CD_MLOOPUV and uvs is None:
        blk = f.dereference_pointer(addr)
        uvs = [struct.unpack_from('<2f', blk.raw_data(), j * 12) for j in range(len(loops))]
assert uvs, 'no UV layer'

zs = [v[2] for v in verts]
lines = ['# %s from %s' % (mesh_name.decode(), pathlib.Path(blend).name)]
for x, y, z, nx, ny, nz in verts:
    lines.append('v %.5f %.5f %.5f' % (x, z - min(zs), -y))     # as Blender's exporter: (x, z, -y), base at 0
for x, y, z, nx, ny, nz in verts:
    lines.append('vn %.5f %.5f %.5f' % (nx / 32767, nz / 32767, -ny / 32767))
for u, v in uvs:
    lines.append('vt %.5f %.5f' % (u, v))
lines.append('usemtl %s' % material)
for loopstart, totloop, mat in polys:
    idx = list(range(loopstart, loopstart + totloop))
    for k in range(1, totloop - 1):                               # fan triangulation
        tri = (idx[0], idx[k], idx[k + 1])
        lines.append('f ' + ' '.join('%d/%d/%d' % (loops[l] + 1, l + 1, loops[l] + 1) for l in tri))
open(out, 'w').write('\n'.join(lines) + '\n')
print('wrote', out, len(verts), 'verts', sum(p[1] - 2 for p in polys), 'triangles')
