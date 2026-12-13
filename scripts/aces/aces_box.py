#!/usr/bin/env python3
"""
Generates maps/aces-box.map for the aces game: a field of rolling farmland, 16 km across, inside a
box of sky 6 km high, to judge the scale of a world where a unit is a metre.

The ground is terrain from a heightmap, built by brushfu.py in the quetoo repository: two brushes a
grid cell, whose top faces tile a photo-scanned texture at its real-world size. The walls and the
ceiling are sky. Six thousand trees of five species, in woods and on their own, mark the distance,
each standing on the terrain's surface, and a box the size of a Sopwith Camel stands beside the spawn
point, which faces a wood. A sun lights the field, and haze hides its edges.

brushfu reads the heightmap with Pillow. It is found beside this repository, in ../quetoo, or at
$BRUSHFU.

Usage: python3 scripts/aces/aces_box.py [target/aces/maps/aces-box.map [src/aces/maps/aces-box-heightmap.png]]
"""

import importlib.util
import math
import os
import random
import sys

# the field is 16 km across: at 100 mph, six minutes from wall to wall. The walls stop short of
# +/- 8192 by more than the space quemap pads the head node with, so that the root volume, which
# it grows by a unit, still halves evenly into blocks
EXTENT = 8176
THICKNESS = 64

# a little above the service ceiling of a late WW1 fighter
CEILING = 6000

# the terrain fills the box inside its walls, and its brushes reach down to the walls' feet. Each cell
# is two brushes of eight sides, five faces and three axial bevels, and MAX_BSP_BRUSH_SIDES is 0x20000:
# 88 cells across use 94% of it, and leave the rest for other brushwork
TERRAIN_SIZE = (2 * (EXTENT - THICKNESS),) * 2
TERRAIN_CELL = 184
# the heightmap's black and white, in metres: hills and valleys deep enough to fly among, under the
# spawn points
TERRAIN_HEIGHTS = (0, 800)
TERRAIN_BASE = -THICKNESS

# the ground texture is 8192 pixels across 15 metres
GROUND_MATERIAL = 'aces/aerial_grass_rock'
GROUND_SCALE = 15.0 / 8192.0

LANDMARK_MATERIAL = 'quake2/concret1'
LANDMARK_SCALE = 1.0 / 32.0

# each species grows to its own range of heights, in metres; its model is scaled from its height,
# which is read from the model itself
TREE_SPECIES = (
    ('pine', (15.0, 25.0)),
    ('pine2', (15.0, 25.0)),
    ('oak2', (15.0, 22.0)),
    ('beech', (15.0, 25.0)),
    ('broadleaf', (10.0, 16.0)),
)
TREES = 6000

# most trees stand in woods, of a few hundred metres across and of one species; the rest stand on
# their own
WOODS = 30
WOOD_RADII = (100.0, 400.0)
WOOD_SHARE = 0.7

# trees keep clear of the walls, and of the spawn point and the Camel box beside it
TREE_MARGIN = 50
SPAWN_CLEARANCE = 80
SEED = 1917

# a Sopwith Camel: 5.7 m long, 8.5 m in span, 2.6 m high
CAMEL_SIZE = (5.7, 8.5, 2.6)

# the spawn points face a wood 600 m away, so that the size of the trees, and their shadows, can be
# judged at once. They are in the air, high above the hills
SPAWN = (3600, -300)
SPAWN_HEIGHTS = (('info_player_start', 1124), ('info_player_deathmatch', 1380))
SPAWN_YAW = 37
SPAWN_WOOD_DISTANCE = 600

# the sun shines down at 55 degrees, across the spawn point's view of the wood
SUN_ANGLES = (55, -60)
SUN_COLOR = (1.0, 0.95, 0.85)
SUN_INTENSITY = 0.9

# the edges of the world vanish into haze: the fog hides everything 4096 m away, where
# cg_entityDistance stops drawing the trees, and the nearest wall is 4.6 km from the spawn points
FOG_COLOR = (0.72, 0.76, 0.82)
FOG_NEAR = 1500
FOG_FAR = 4096
FOG_HAZE = 8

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


def model_height(game, model):
    """Returns the height of an OBJ model, which stands on 0 with its Y up."""
    with open(os.path.join(game, model)) as f:
        return max(float(line.split()[2]) for line in f if line.startswith('v '))


def load_brushfu():
    """Imports brushfu.py from the quetoo repository beside this one, or from $BRUSHFU."""
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    path = os.environ.get('BRUSHFU', os.path.join(root, '..', 'quetoo', 'src', 'tools', 'brushfu.py'))
    if not os.path.isfile(path):
        sys.exit('aces_box: brushfu.py not found at %s; set BRUSHFU to its path' % path)
    spec = importlib.util.spec_from_file_location('brushfu', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else 'target/aces/maps/aces-box.map'
    heightmap = sys.argv[2] if len(sys.argv) > 2 else 'src/aces/maps/aces-box-heightmap.png'

    brushfu = load_brushfu()
    try:
        terrain = brushfu.build_terrain(brushfu.load_heightmap(heightmap), TERRAIN_SIZE, TERRAIN_CELL,
                                        TERRAIN_HEIGHTS, TERRAIN_BASE)
    except brushfu.BrushError as e:
        sys.exit('aces_box: %s' % e)

    base = terrain.base
    brushes = [brush.lines for brush in brushfu.terrain_brushes(terrain, GROUND_MATERIAL, GROUND_SCALE)]
    ground = len(brushes)

    sky = 'common/sky'

    brushes.append(box((-EXTENT, -EXTENT, CEILING), (EXTENT, EXTENT, CEILING + THICKNESS), (sky,) * 6, 1))
    brushes.append(box((-EXTENT, -EXTENT, base), (-EXTENT + THICKNESS, EXTENT, CEILING), (sky,) * 6, 1))
    brushes.append(box((EXTENT - THICKNESS, -EXTENT, base), (EXTENT, EXTENT, CEILING), (sky,) * 6, 1))
    brushes.append(box((-EXTENT, -EXTENT, base), (EXTENT, -EXTENT + THICKNESS, CEILING), (sky,) * 6, 1))
    brushes.append(box((-EXTENT, EXTENT - THICKNESS, base), (EXTENT, EXTENT, CEILING), (sky,) * 6, 1))

    landmark = (LANDMARK_MATERIAL,) * 6

    # the Camel box sinks a metre into the lowest ground under it, and stands its height above that
    length, span, height = CAMEL_SIZE
    x, y = SPAWN[0] + 30, SPAWN[1]
    corners = [(x + dx * length / 2, y + dy * span / 2) for dx in (-1, 1) for dy in (-1, 1)]
    floor = min(terrain.z(*c) for c in corners)
    brushes.append(box((x - length / 2, y - span / 2, floor - 1), (x + length / 2, y + span / 2, floor + height),
                       landmark, LANDMARK_SCALE))

    root = (2 * EXTENT + 2, 2 * EXTENT + 2, CEILING + THICKNESS - base + 2)
    block_size = next(s for s in BLOCK_SIZES if block_count(root, s) <= MAX_BLOCKS)

    lines = ['// Game: Quetoo', '// Format: Quake3 (Valve)', '// entity 0', '{',
             '"classname" "worldspawn"',
             '"_tb_textures" "textures/aces;textures/common;textures/quake2"',
             '"message" "Aces Box"',
             '"games" "aces"',
             '"sky" "miramar"',
             '"ambient" "0.05"',
             '"sun_angles" "%s"' % ' '.join(fmt(a) for a in SUN_ANGLES),
             '"sun_color" "%s"' % ' '.join(fmt(c) for c in SUN_COLOR),
             '"sun_intensity" "%s"' % fmt(SUN_INTENSITY),
             '"fog_color" "%s"' % ' '.join(fmt(c) for c in FOG_COLOR),
             '"fog_near" "%d"' % FOG_NEAR,
             '"fog_far" "%d"' % FOG_FAR,
             '"fog_haze" "%d"' % FOG_HAZE,
             '"voxels" "0"',
             '"block_size" "%d"' % block_size]

    for i, brush in enumerate(brushes):
        lines += ['// brush %d' % i, '{'] + brush + ['}']
    lines.append('}')

    rng = random.Random(SEED)

    def clear(x, y):
        inside = max(abs(x), abs(y)) <= EXTENT - THICKNESS - TREE_MARGIN
        return inside and math.hypot(x - SPAWN[0], y - SPAWN[1]) > SPAWN_CLEARANCE

    game = os.path.dirname(os.path.dirname(path))
    species = []
    for name, heights in TREE_SPECIES:
        model = 'models/mapobjects/%s/%s.obj' % (name, name)
        species.append((model, heights, model_height(game, model)))

    yaw = math.radians(SPAWN_YAW)
    woods = [(SPAWN[0] + math.cos(yaw) * SPAWN_WOOD_DISTANCE, SPAWN[1] + math.sin(yaw) * SPAWN_WOOD_DISTANCE,
              WOOD_RADII[1], rng.choice(species))]
    while len(woods) < WOODS:
        x, y = (rng.uniform(-EXTENT, EXTENT) for _ in range(2))
        if clear(x, y):
            woods.append((x, y, rng.uniform(*WOOD_RADII), rng.choice(species)))

    trees = []
    while len(trees) < TREES:
        if rng.random() < WOOD_SHARE:
            cx, cy, radius, (model, heights, height) = rng.choice(woods)
            x, y = rng.gauss(cx, radius / 2), rng.gauss(cy, radius / 2)
        else:
            model, heights, height = rng.choice(species)
            x, y = rng.uniform(-EXTENT, EXTENT), rng.uniform(-EXTENT, EXTENT)
        if clear(x, y):
            trees.append((model, x, y, rng.uniform(0, 360), rng.uniform(*heights) / height))

    entity = 1
    for model, x, y, angle, scale in trees:
        x, y = int(x), int(y)
        lines += ['// entity %d' % entity, '{',
                  '"classname" "misc_model"',
                  '"model" "%s"' % model,
                  '"origin" "%d %d %s"' % (x, y, fmt(round(terrain.z(x, y), 2))),
                  '"angles" "0 %d 0"' % angle,
                  '"scale" "%.2f"' % scale,
                  '}']
        entity += 1

    for classname, z in SPAWN_HEIGHTS:
        lines += ['// entity %d' % entity, '{',
                  '"classname" "%s"' % classname,
                  '"origin" "%s"' % ' '.join(fmt(c) for c in (*SPAWN, z)),
                  '"angle" "%d"' % SPAWN_YAW,
                  '}']
        entity += 1

    with open(path, 'w') as f:
        f.write('\n'.join(lines) + '\n')

    heights = [z for row in terrain.zs for z in row]
    print('Wrote %s: %d brushes (%d of terrain, %d x %d cells, z %d to %d), %d trees, block_size %d (%d blocks)' %
          (path, len(brushes), ground, len(terrain.xs) - 1, len(terrain.ys) - 1, min(heights), max(heights),
           len(trees), block_size, block_count(root, block_size)))


if __name__ == '__main__':
    main()
