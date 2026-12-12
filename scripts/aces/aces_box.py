#!/usr/bin/env python3
"""
Generates maps/aces-box.map for the aces game: a flat field of ground, 16 km across, inside a box
of sky 6 km high, to judge the scale of a world where a unit is a metre.

The ground is one brush whose top face tiles a photo-scanned texture at its real-world size. The
walls and the ceiling are sky. A grid of concrete towers marks the distance, and a box the size
of a Sopwith Camel stands beside the spawn point, which faces a tower. A sun lights the field.

Usage: python3 scripts/aces/aces_box.py [target/aces/maps/aces-box.map]
"""

import math
import sys

# the field is 16 km across: at 100 mph, six minutes from wall to wall. The walls stop short of
# +/- 8192 by more than the space quemap pads the head node with, so that the root volume, which
# it grows by a unit, still halves evenly into blocks
EXTENT = 8176
THICKNESS = 64

# a little above the service ceiling of a late WW1 fighter
CEILING = 6000

# the ground texture is 8192 pixels across 15 metres
GROUND_MATERIAL = 'aces/aerial_grass_rock'
GROUND_SCALE = 15.0 / 8192.0

LANDMARK_MATERIAL = 'quake2/concret1'
LANDMARK_SCALE = 1.0 / 32.0
TOWER_SPACING = 2000
TOWER_EXTENT = 6000
TOWER_SIZE = (10, 10, 50)

# a Sopwith Camel: 5.7 m long, 8.5 m in span, 2.6 m high
CAMEL_SIZE = (5.7, 8.5, 2.6)

# the spawn point faces the tower at (4000, 0) from 500 m, so that its size, and its shadow, can
# be judged at once
SPAWN = (3600, -300, 100)
SPAWN_YAW = 37

# the sun shines down at 55 degrees, across the spawn point's view of the tower
SUN_ANGLES = (55, -60)
SUN_COLOR = (1.0, 0.95, 0.85)
SUN_INTENSITY = 0.9

# quemap halves any node larger than the block size, and MAX_BSP_BLOCKS is 0x400
BLOCK_SIZES = (512, 1024, 2048, 4096, 8192, 16384)
MAX_BLOCKS = 512


def fmt(v):
    return ('%.6f' % v).rstrip('0').rstrip('.')


def face(p0, p1, p2, material, u, v, scale):
    points = ' '.join('( %s )' % ' '.join(fmt(c) for c in p) for p in (p0, p1, p2))
    axes = '[ %s 0 ] [ %s 0 ]' % (' '.join(fmt(c) for c in u), ' '.join(fmt(c) for c in v))
    return '%s %s %s 0 %s %s 0 0 0' % (points, material, axes, fmt(scale), fmt(scale))


def box(mins, maxs, materials, scale):
    """
    An axial brush. `materials` maps each face, -x -y -z +z +y +x, to a material.
    """
    (x1, y1, z1), (x2, y2, z2) = mins, maxs
    return [
        face((x1, y1, z1), (x1, y1 + 1, z1), (x1, y1, z1 + 1), materials[0], (0, 1, 0), (0, 0, -1), scale),
        face((x1, y1, z1), (x1, y1, z1 + 1), (x1 + 1, y1, z1), materials[1], (1, 0, 0), (0, 0, -1), scale),
        face((x1, y1, z1), (x1 + 1, y1, z1), (x1, y1 + 1, z1), materials[2], (1, 0, 0), (0, -1, 0), scale),
        face((x2, y2, z2), (x2, y2 + 1, z2), (x2 + 1, y2, z2), materials[3], (1, 0, 0), (0, -1, 0), scale),
        face((x2, y2, z2), (x2 + 1, y2, z2), (x2, y2, z2 + 1), materials[4], (1, 0, 0), (0, 0, -1), scale),
        face((x2, y2, z2), (x2, y2, z2 + 1), (x2, y2 + 1, z2), materials[5], (0, 1, 0), (0, 0, -1), scale),
    ]


def block_count(size, block_size):
    """
    The blocks quemap makes of a root volume of `size`: each axis is halved until it fits.
    """
    count = 1
    for extent in size:
        count *= 2 ** max(0, math.ceil(math.log2(extent / block_size)))
    return count


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'target/aces/maps/aces-box.map'

    ground = 0
    brushes = []

    caulk = 'common/caulk'
    sky = 'common/sky'

    brushes.append(box((-EXTENT, -EXTENT, ground - THICKNESS), (EXTENT, EXTENT, ground),
                       (caulk, caulk, caulk, GROUND_MATERIAL, caulk, caulk), GROUND_SCALE))

    brushes.append(box((-EXTENT, -EXTENT, CEILING), (EXTENT, EXTENT, CEILING + THICKNESS), (sky,) * 6, 1))
    brushes.append(box((-EXTENT, -EXTENT, ground), (-EXTENT + THICKNESS, EXTENT, CEILING), (sky,) * 6, 1))
    brushes.append(box((EXTENT - THICKNESS, -EXTENT, ground), (EXTENT, EXTENT, CEILING), (sky,) * 6, 1))
    brushes.append(box((-EXTENT, -EXTENT, ground), (EXTENT, -EXTENT + THICKNESS, CEILING), (sky,) * 6, 1))
    brushes.append(box((-EXTENT, EXTENT - THICKNESS, ground), (EXTENT, EXTENT, CEILING), (sky,) * 6, 1))

    landmark = (LANDMARK_MATERIAL,) * 6

    towers = range(-TOWER_EXTENT, TOWER_EXTENT + 1, TOWER_SPACING)
    for x in towers:
        for y in towers:
            if x == 0 and y == 0:
                continue
            w, d, h = TOWER_SIZE
            brushes.append(box((x - w / 2, y - d / 2, ground), (x + w / 2, y + d / 2, ground + h), landmark,
                               LANDMARK_SCALE))

    length, span, height = CAMEL_SIZE
    x, y = SPAWN[0] + 30, SPAWN[1]
    brushes.append(box((x - length / 2, y - span / 2, ground), (x + length / 2, y + span / 2, ground + height),
                       landmark, LANDMARK_SCALE))

    root = (2 * EXTENT + 2, 2 * EXTENT + 2, CEILING + THICKNESS - (ground - THICKNESS) + 2)
    block_size = next(s for s in BLOCK_SIZES if block_count(root, s) <= MAX_BLOCKS)

    lines = ['// Game: Quetoo', '// Format: Valve220', '// entity 0', '{',
             '"classname" "worldspawn"',
             '"_tb_textures" "textures/aces;textures/common;textures/quake2"',
             '"message" "Aces Box"',
             '"games" "aces"',
             '"sky" "miramar"',
             '"ambient" "0.05"',
             '"sun_angles" "%s"' % ' '.join(fmt(a) for a in SUN_ANGLES),
             '"sun_color" "%s"' % ' '.join(fmt(c) for c in SUN_COLOR),
             '"sun_intensity" "%s"' % fmt(SUN_INTENSITY),
             '"voxels" "0"',
             '"block_size" "%d"' % block_size]

    for i, brush in enumerate(brushes):
        lines += ['// brush %d' % i, '{'] + brush + ['}']
    lines.append('}')

    entity = 1
    for classname in ('info_player_start', 'info_player_deathmatch'):
        lines += ['// entity %d' % entity, '{',
                  '"classname" "%s"' % classname,
                  '"origin" "%s"' % ' '.join(fmt(c) for c in SPAWN),
                  '"angle" "%d"' % SPAWN_YAW,
                  '}']
        entity += 1

    with open(path, 'w') as f:
        f.write('\n'.join(lines) + '\n')

    print('Wrote %s: %d brushes, block_size %d (%d blocks)' %
          (path, len(brushes), block_size, block_count(root, block_size)))


if __name__ == '__main__':
    main()
