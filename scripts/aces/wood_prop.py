"""
Builds a laminated wooden two-blade propeller with its hub, as an X-Plane OBJ8 mesh and its texture,
for xp2obj.py's --propeller to convert as it converts a package's own.

The Albatros D.Va package draws its propeller from Plane-Maker's blade settings, not a mesh, so there is
none to convert. This is ours: an original mesh, not taken from any package, of a German two-blade
propeller of the period, a tapered blade whose chord is widest at two thirds of the radius, whose section
is a thin cambered airfoil, and which twists to a constant geometric pitch. It turns clockwise seen from
the cockpit, as the Mercedes engines' propellers did, so each blade's face is on its aft side and its back
(the cambered side) toward the nose. The blades are one group that turns about the hub and the hub boss
is another, as the Pfalz's prop.obj has them, both by prop_rotation_angle_deg.

The mesh is in X-Plane's frame (x to the right, y up and z aft, in metres) with the hub at --hub, the
nose pointing to -z, and one blade upright. The texture, prop.png, is written beside it at 2048 px:
laminated plies of two woods across the blade, and steel for the hub.

Usage: python3 scripts/aces/wood_prop.py OUT --hub X,Y,Z [--radius 1.4] [--pitch 2.4]
Needs numpy and Pillow.
"""
import argparse, math, os
import numpy as np
from PIL import Image, ImageFilter

SECTION = 24                                                    # points around a blade section
STATIONS = [(0.10, 0.160, 0.085), (0.22, 0.185, 0.066), (0.40, 0.212, 0.046), (0.60, 0.236, 0.034),
            (0.80, 0.248, 0.026), (0.95, 0.250, 0.022), (1.10, 0.238, 0.018), (1.25, 0.206, 0.014),
            (1.34, 0.160, 0.012), (1.38, 0.110, 0.010), (1.40, 0.050, 0.008)]   # radius, chord, thickness
CAMBER = 0.035                                                  # of the chord
PIVOT = 0.4                                                     # the chord fraction that stays on the radial axis
BOSS_RADIUS, BOSS_HALF = 0.115, 0.055
BOLTS, BOLT_RADIUS, BOLT_PCD, BOLT_HEIGHT = 8, 0.011, 0.085, 0.014
WOOD_TOP = 0.2                                                  # the texture's t from here up is wood, below it steel


def unit(v):
    return v / np.linalg.norm(v)


def section(x, thickness):
    """Returns the section's closed outline, leading edge round the back to the trailing edge and round
    the face to the leading edge, as (chordwise, normal) per chord, for the chord fractions x and a
    thickness as a fraction of the chord."""
    yt = 5 * thickness * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1015 * x ** 4)
    yc = 4 * CAMBER * x * (1 - x)
    return yc + yt, yc - yt * 0.35                              # the back is full, the face nearly flat


def outline(chord, thickness):
    """The section's SECTION points in chord metres from its pivot: (q toward the trailing edge, n toward the nose)."""
    k = np.arange(SECTION // 2 + 1)
    x = 0.5 * (1 - np.cos(np.pi * k / (SECTION // 2)))          # cosine spacing, dense at the ends
    back, face = section(x, thickness / chord)
    pts = [(xi, bi) for xi, bi in zip(x, back)] + [(xi, fi) for xi, fi in zip(x[-2::-1], face[-2::-1])]
    return [((xi - PIVOT) * chord, n * chord) for xi, n in pts]


def blade_grid(radius_scale, pitch):
    """The blade as a grid of positions, [station][point], in the game's frame (x nose, y left, z up),
    blade upright, turning clockwise from behind."""
    t_hat, a_hat, z_hat = np.array([0, -1.0, 0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0])
    grid = []
    for r, chord, thick in STATIONS:
        r *= radius_scale
        beta = math.atan2(pitch, 2 * math.pi * max(r, 0.25))    # the root's twist is held, it is hub
        c_hat = -math.cos(beta) * t_hat - math.sin(beta) * a_hat
        n_hat = -math.sin(beta) * t_hat + math.cos(beta) * a_hat
        grid.append([r * z_hat + q * c_hat + n * n_hat for q, n in outline(chord, thick)])
    return np.array(grid)


def turn(p):
    """A point of the first blade as the second, the first turned half a turn about the nose axis."""
    return np.array([p[0], -p[1], -p[2]])


class Mesh:
    def __init__(self):
        self.vt, self.tris = [], []

    def add(self, p, n, uv):
        """Adds a vertex, in the game's frame, as X-Plane's: x right, y up, z aft."""
        self.vt.append((-p[1], p[2], -p[0], -n[1], n[2], -n[0], uv[0], uv[1]))
        return len(self.vt) - 1


def add_blade(mesh, grid, flip):
    """Adds the blade: its skin as a grid with smooth normals, and its tip cap."""
    J, N = len(grid), len(grid[0])
    centre = [np.mean(row, axis=0) for row in grid]
    first = len(mesh.vt)
    ids = np.zeros((J, N + 1), dtype=int)
    for j in range(J):
        for i in range(N + 1):
            p = grid[j][i % N]
            along = grid[min(J - 1, j + 1)][i % N] - grid[max(0, j - 1)][i % N]
            around = grid[j][(i + 1) % N] - grid[j][(i - 1) % N]
            n = unit(np.cross(along, around))
            if np.dot(n, p - centre[j]) < 0:
                n = -n
            u = 0.04 + 0.92 * (STATIONS[j][0] - STATIONS[0][0]) / (STATIONS[-1][0] - STATIONS[0][0])
            v = WOOD_TOP + 0.04 + (1 - WOOD_TOP - 0.08) * i / N
            ids[j][i] = mesh.add(turn(p) if flip else p, turn(n) if flip else n, (u, v))
    for j in range(J - 1):
        for i in range(N):
            a, b, c, d = ids[j][i], ids[j][i + 1], ids[j + 1][i + 1], ids[j + 1][i]
            mesh.tris += [(a, b, c), (a, c, d)]
    # the tip, a fan about its centre, with the outline's own normal
    tip = grid[-1]
    n = unit(grid[-1].mean(axis=0) - grid[-2].mean(axis=0))
    mid = mesh.add(turn(tip.mean(axis=0)) if flip else tip.mean(axis=0), turn(n) if flip else n, (0.98, 0.6))
    ring = [mesh.add(turn(p) if flip else p, turn(n) if flip else n, (0.98, 0.6)) for p in tip]
    for i in range(N):
        mesh.tris.append((mid, ring[i], ring[(i + 1) % N]))
    return mesh


def add_hub(mesh):
    """The hub boss: a drum on the shaft with a bolt circle on its nose face, all on the steel strip."""
    steel = (0.5, 0.07)
    sides = 32
    for x, nx in ((BOSS_HALF, 1.0), (-BOSS_HALF, -1.0)):        # the two faces
        mid = mesh.add((x, 0, 0), (nx, 0, 0), steel)
        ring = [mesh.add((x, BOSS_RADIUS * math.sin(2 * math.pi * k / sides), BOSS_RADIUS * math.cos(2 * math.pi * k / sides)),
                         (nx, 0, 0), steel) for k in range(sides)]
        for k in range(sides):
            mesh.tris.append((mid, ring[k], ring[(k + 1) % sides]))
    rim = []
    for k in range(sides + 1):
        s, c = math.sin(2 * math.pi * k / sides), math.cos(2 * math.pi * k / sides)
        rim.append([mesh.add((x, BOSS_RADIUS * s, BOSS_RADIUS * c), (0, s, c), steel) for x in (-BOSS_HALF, BOSS_HALF)])
    for k in range(sides):
        a, b = rim[k], rim[k + 1]
        mesh.tris += [(a[0], b[0], b[1]), (a[0], b[1], a[1])]
    for m in range(BOLTS):                                      # bolt heads standing on the nose face
        phi = 2 * math.pi * m / BOLTS
        cy, cz = BOLT_PCD * math.sin(phi), BOLT_PCD * math.cos(phi)
        top = mesh.add((BOSS_HALF + BOLT_HEIGHT, cy, cz), (1, 0, 0), steel)
        ring_top, ring_base = [], []
        for k in range(8):
            s, c = math.sin(2 * math.pi * k / 8), math.cos(2 * math.pi * k / 8)
            ring_top.append(mesh.add((BOSS_HALF + BOLT_HEIGHT, cy + BOLT_RADIUS * s, cz + BOLT_RADIUS * c), (1, 0, 0), steel))
        side = []
        for k in range(9):
            s, c = math.sin(2 * math.pi * k / 8), math.cos(2 * math.pi * k / 8)
            side.append([mesh.add((x, cy + BOLT_RADIUS * s, cz + BOLT_RADIUS * c), (0, s, c), steel)
                         for x in (BOSS_HALF, BOSS_HALF + BOLT_HEIGHT)])
        for k in range(8):
            mesh.tris.append((top, ring_top[k], ring_top[(k + 1) % 8]))
            a, b = side[k], side[k + 1]
            mesh.tris += [(a[0], b[0], b[1]), (a[0], b[1], a[1])]
    return mesh


def write_obj8(path, hub, blades, boss):
    """Writes the two groups, each turned about the hub by the propeller's rotation."""
    vt, groups = [], []
    for mesh in (blades, boss):
        base = len(vt)
        vt += [tuple(np.add(v[:3], hub)) + v[3:] for v in mesh.vt]
        groups.append([i + base for tri in mesh.tris for i in tri])
    lines = ['I', '800', 'OBJ', '', 'TEXTURE prop.png', '', 'POINT_COUNTS %d 0 0 %d' % (len(vt), sum(len(g) for g in groups)), '']
    lines += ['VT ' + ' '.join('%.6f' % x for x in v) for v in vt] + ['']
    for g in groups:
        lines += ['IDX %d' % i for i in g]
    lines.append('')
    offset = 0
    for g in groups:
        lines += ['ANIM_begin',
                  'ANIM_trans %.6f %.6f %.6f %.6f %.6f %.6f 0.000000 0.000000 none' % (*hub, *hub),
                  'ANIM_rotate 0.000000 0.000000 -1.000000 0.000000 -360.000000 0.000000 360.000000 '
                  'sim/flightmodel2/engines/prop_rotation_angle_deg[0]',
                  'ANIM_trans %.6f %.6f %.6f %.6f %.6f %.6f 0.000000 0.000000 none' % (*(-x for x in hub), *(-x for x in hub)),
                  'TRIS %d %d' % (offset, len(g)), 'ANIM_end']
        offset += len(g)
    open(path, 'w').write('\n'.join(lines) + '\n')


def write_texture(path, size=2048):
    """Laminated plies of two woods, lighter and darker, running along the blade, and steel below."""
    rng = np.random.default_rng(1917)
    h = int(size * (1 - WOOD_TOP))
    y = np.arange(h)[:, None] / h
    plies = 14
    ply = np.floor(y * plies).astype(int)
    tone = np.where(ply % 2 == 0, 0.0, 1.0)                     # alternate ash and mahogany
    base = np.array([205, 150, 92]) * (1 - tone[..., None]) + np.array([150, 92, 52]) * tone[..., None]
    grain = rng.normal(0, 1, (h, size // 8))
    grain = np.asarray(Image.fromarray(((grain - grain.min()) / np.ptp(grain) * 255).astype(np.uint8)).resize((size, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.2)), dtype=float) / 255
    rings = 0.5 + 0.5 * np.sin((y * 90 + grain * 4.0) * 2 * math.pi)
    shade = 0.82 + 0.18 * (0.6 * grain + 0.4 * rings)
    seam = np.where(np.abs((y * plies) % 1.0) < 0.015, 0.55, 1.0)  # the glue lines
    wood = np.clip(base * (shade * seam)[..., None], 0, 255).astype(np.uint8)
    steel_h = size - h
    steel = rng.normal(0, 1, (steel_h, size))
    steel = np.clip(118 + 8 * steel, 0, 255).astype(np.uint8)
    image = np.concatenate([wood, np.repeat(steel[..., None], 3, axis=2)], axis=0)
    Image.fromarray(image).save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out')
    ap.add_argument('--hub', required=True, help="the hub in X-Plane's frame, x,y,z in metres")
    ap.add_argument('--radius', type=float, default=1.4)
    ap.add_argument('--pitch', type=float, default=2.4)
    args = ap.parse_args()
    hub = [float(x) for x in args.hub.split(',')]
    os.makedirs(args.out, exist_ok=True)
    grid = blade_grid(args.radius / STATIONS[-1][0], args.pitch)
    blades = Mesh()
    add_blade(blades, grid, False)
    add_blade(blades, grid, True)
    boss = add_hub(Mesh())
    write_obj8(os.path.join(args.out, 'prop.obj'), hub, blades, boss)
    write_texture(os.path.join(args.out, 'prop.png'))
    print('wrote prop.obj: %d blade triangles, %d hub triangles; prop.png' % (len(blades.tris), len(boss.tris)))


if __name__ == '__main__':
    main()
