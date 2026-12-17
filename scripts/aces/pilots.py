"""
Seats a WWI pilot in each of aces' aircraft, as pilot.obj beside the aircraft's own OBJ, in the
aircraft's own coordinates, so the client game can draw it at the aircraft's pose in external views.

The figure is the seated pilot of FlightGear's ww1_pilot_old, without its control stick (manche) and
goggle glass (lunettesTr). Its origin is the seat. Every aircraft's FlightGear Models/Pilot/
all-pilots.xml places it, as x-m aft, y-m right and z-m up from the aircraft model's origin, which
is what ac2obj.py's --add takes. This script reruns each aircraft's conversion with the figure
added at each crew position in CREW, so that the figure lands in the same frame, with the same
centring, as the aircraft's own OBJ, and then takes the figure's faces out of the result: they are the
faces of its material. The rest of the result is compared, triangle for triangle, with the union of
the aircraft's shipped OBJs (every OBJ in its directory but pilot.obj and the propellers, which the
conversion never carries), to prove that the frame did not move; adding a figure could move it, if
the figure stuck out of the aircraft's bounding box. The airframe's control surfaces, wheels, wings
and tail are lifted into OBJs of their own, so the airframe alone no longer holds every triangle.

A gunner who stands at a ring mount is placed as if on a stool: the seated figure is raised until its
head and shoulders show above the coaming and its lap is below it. The Gotha's nose and rear gunners
are raised 0.10 m from their all-pilots.xml height, the Handley Page's nose gunner 0.16 m from the
pilot's height, and its rear gunner, in the closed rear cabin, 0.75 m from the cabin floor. Every
figure faces forward: --add has no heading, so the Gotha's rear gunner, who faces aft, faces forward.

The Camel's own pilot is a group in camel.ac, which the Camel's conversion drops, and the Dr.I's is
FGData's generic pilot, so neither has a ww1_pilot_old placement. The Camel's figure is seated where
the Camel's own pilot sits, by torso, and the Dr.I's where dr1-base.xml puts the generic pilot, whose
torso and head are ww1_pilot_old's, at the same origin.

Every pilot.obj uses one material, aircraft/pilot/ww1_pilot_old, whose texture and .mat are in
target/aces/models/aircraft/pilot/.

An aircraft with more than one seat has its crew split in two: pilot.obj is the figure in the seat
the cockpit is seen from, nearest model.cfg's eye, which the client game leaves out of the cockpit
view; crew.obj is everyone else, its observers and gunners, whom the pilot sees from the cockpit.
Every figure is the same mesh, written seat by seat, so each is a block of the vertices. With
--split, the crew of the aircraft named, or of all of them, are split as they stand, without a
conversion.

Usage: python3 scripts/aces/pilots.py WORK [name ...]
       python3 scripts/aces/pilots.py --split [name ...]
  WORK  a scratch directory; each aircraft is converted into WORK/<name>/. With no names, all 15.
The conversion commands are each aircraft's own, kept with the sources (SOURCES/glass/<name>/), and
read the inputs they were written against. They were written in a session's scratch folder, which
is gone, and name it, and its Python, in every path: this rewrites those to SOURCES (the aces-sources
folder, ~/Coding/aces-sources, or $ACES_SOURCES) and to PYTHON, the tools' virtual environment beside
quetoo (quetoo/src/tools/.venv, made by `make install-tools`), or $ACES_PYTHON, or else the Python that
runs this. Needs Pillow, for ac2obj.py. A conversion whose inputs are not in SOURCES stops, and says
which; the inputs the restored conversions read, SOURCES/restore, were never copied out of the scratch
folder, so those aircraft cannot be converted again, and --split alone works anywhere.

An aircraft's crew can also be nudged by eye, in aircraftfu (src/tools of quetoo): its N key selects
a figure, and Ctrl+S rewrites pilot.obj and crew.obj and the matching seat of CREW below.
"""
import glob, os, re, shlex, shutil, subprocess, sys

DATA = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCES = os.path.expanduser(os.environ.get('ACES_SOURCES', '~/Coding/aces-sources'))


def tools_python():
    """The Python of quetoo's tools' virtual environment, which has Pillow, beside this checkout."""
    if os.environ.get('ACES_PYTHON'):
        return os.environ['ACES_PYTHON']
    for quetoo in (DATA + '/../quetoo', DATA + '/../../quetoo'):
        python = os.path.abspath(quetoo + '/src/tools/.venv/bin/python3')
        if os.path.exists(python):
            return python
    return sys.executable


PYTHON = tools_python()
AIRCRAFT = DATA + '/target/aces/models/aircraft'
FIGURE = SOURCES + '/aircraft/fg/Aircraft/SPAD-VII/Models/Pilot/ww1_pilot_old.ac'
DROP = r'^ww1_pilot_old(#[0-9]+)?/(manche|lunettesTr)$'
MATERIAL = 'ww1_pilot_old'
SHARED = 'aircraft/pilot/' + MATERIAL

# Crew, in FlightGear's model frame: x aft, y right, z up, metres. Pilots are from each model's
# Models/Pilot/all-pilots.xml. Where that lists no observer or gunner (the Caudrons', Breguet's and
# Albatros's observers, and the Handley Page's gunners) the seat is read off the airframe's cockpit
# openings, and the figure is placed by eye and checked with acview.py --pilot. The Handley Page's nose gunner and
# the Caudron G.4's observer sit as far forward as they can: the figure's feet already reach the front of the
# conversion's bounds (the O/400's nose tip, 9.563 m; the G.4's, 3.615 m), and a figure further forward would
# stand out of the aircraft and move the frame that every other OBJ is in (the run stops at it).
CREW = {
    'albatros-b2': [(-2.04, 0.0, 0.0), (-0.60, 0.0, 0.0)],
    'breguet-14': [(-1.390, 0.010, 0.140), (-0.22, 0.0, 0.140)],
    'caproni-ca3': [(-3.95982, -0.28849, -0.18502), (-3.95982, 0.28849, -0.18502)],
    'sopwith-camel': [(0.276, 0.02, -0.20)],
    'caudron-g3': [(-1.010, 0.0, 0.085), (-1.87, 0.0, 0.085)],
    'caudron-g4': [(-1.567, 0.0, 0.080), (-2.65, 0.0, 0.080)],
    'airco-dh2': [(-2.813, 0.016, -0.123)],
    'fokker-dr1': [(1.0, 0.04, -0.57)],
    'fokker-e3': [(-1.780, 0.0, 0.090)],
    'gotha-g5': [(-4.04435, -0.17981, -0.09947), (-5.42, 0.0, 0.25), (-1.65, 0.0, 0.25)],
    'handley-page-o400': [(-8.010, 0.270, -0.780), (-8.88, 0.0, -0.62), (-0.50, 0.0, -0.73)],
    'nieuport-11': [(-1.317, 0.016, -0.106)],
    'raf-se5a': [(-0.269, 0.016, -0.106)],
    'spad-s7': [(-1.348, 0.0, -0.117)],
    'ansaldo-sva5': [(-0.920, 0.030, 0.190)],
}

# Where each aircraft's conversion lives. 'wrapper' names the script that runs it with its
# arguments; 'script' the script that holds the ac2obj.py command, when that is another.
GLASS = SOURCES + '/glass'
DR1 = SOURCES + '/restore/dr1/work/convert.sh'

# What the conversions name, which this replaces: the old session's scratch folder, the Python in it,
# and the checkout of quetoo-data that ac2obj.py was run from.
SCRATCH_PYTHON = re.compile(r'/private/tmp/claude-\d+/[^/\s"\']+/[^/\s"\']+/scratchpad/venv/bin/python3(?:\.\d+)?')
SCRATCH_FOLDER = re.compile(r'/private/tmp/claude-\d+/[^/\s"\']+/[^/\s"\']+/scratchpad')
OLD_DATA = '/Users/jdolan/Coding/quetoo-data'


def localise(text, name):
    """Returns a conversion script that reads SOURCES and runs PYTHON and this checkout's ac2obj.py, and stops,
    naming it, if the script reads an input that SOURCES does not hold."""
    text = SCRATCH_PYTHON.sub(PYTHON, text)
    text = SCRATCH_FOLDER.sub(SOURCES, text)
    text = text.replace('"$S/venv/bin/python3.12"', shlex.quote(PYTHON)).replace('$S/venv/bin/python3.12', shlex.quote(PYTHON))
    text = text.replace(OLD_DATA, DATA)
    missing = []
    for top, sub in re.findall(r'(?:\$S|' + re.escape(SOURCES) + r')/([A-Za-z0-9_.-]+)(?:/([A-Za-z0-9_.-]+))?', text):
        path = SOURCES + '/' + top + ('/' + sub if top == 'restore' and sub else '')
        if top not in ('venv', 'glass') and not os.path.exists(path) and path not in missing:
            missing.append(path)
    if missing:
        sys.exit('%s: its conversion reads %s, which is not there. %s' % (
            name, ', '.join(missing), 'The restored conversions\' inputs, SOURCES/restore, lived only in a session\'s scratch folder.'
            if any('/restore' in m for m in missing) else 'Set ACES_SOURCES to the aces-sources folder.'))
    return text
# The conversions' folders and output names, where they differ from the aircraft's.
STEM = {'albatros-b2': 'albatros', 'breguet-14': 'breguet14', 'handley-page-o400': 'hp-o400',
        'ansaldo-sva5': 'sva5', 'airco-dh2': 'dh2', 'caproni-ca3': 'ca3', 'nieuport-11': 'nieuport11',
        'raf-se5a': 'se5a', 'sopwith-camel': 'camel', 'spad-s7': 'spad7'}


def stem(name):
    return STEM.get(name, name)


def add_figure(text, crew):
    """Returns the conversion script with the figure added to every ac2obj.py command."""
    extra = ''.join(' --add %s@%s' % (shlex.quote(FIGURE), ','.join('%g' % c for c in at)) for at in crew)
    extra += ' --drop ' + shlex.quote(DROP)
    lines, found = text.split('\n'), 0
    for i, line in enumerate(lines):
        if 'ac2obj.py' in line and not line.lstrip().startswith('#'):
            if not line.endswith(' \\'):
                sys.exit('an ac2obj.py command that does not continue on the next line: ' + line)
            lines[i] = line[:-2] + extra + ' \\'
            found += 1
    if found != 1:
        sys.exit('%d ac2obj.py commands, not 1' % found)
    return '\n'.join(lines)


def convert(name, work):
    """Converts the aircraft with the figure in WORK/<name>/out and returns that directory."""
    where = '%s/%s' % (work, name)
    out = where + '/out'
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where)
    crew = CREW[name]
    if name == 'fokker-dr1':
        script = where + '/convert.sh'
        if not os.path.exists(DR1):
            sys.exit('%s: its conversion, %s, is not there: SOURCES/restore lived only in a session\'s scratch folder' % (name, DR1))
        open(script, 'w').write(localise(add_figure(open(DR1).read(), crew), name))
        cmd = ['bash', script, out]
    else:
        wrapper_path = '%s/%s/convert.sh' % (GLASS, stem(name))
        if not os.path.exists(wrapper_path):
            sys.exit('%s: %s is not there; set ACES_SOURCES to the aces-sources folder' % (name, wrapper_path))
        wrapper = localise(open(wrapper_path).read(), name)
        orig = '%s/%s/convert-orig.sh' % (GLASS, stem(name))
        if os.path.exists(orig):
            script = where + '/convert-orig.sh'
            open(script, 'w').write(localise(add_figure(open(orig).read(), crew), name))
            call = [l for l in wrapper.split('\n') if 'convert-orig.sh' in l]
            if len(call) != 1:
                sys.exit('%s: no single call of convert-orig.sh' % name)
            call = call[0].replace(orig, script).replace('"$OUT"', shlex.quote(out))
            cmd = ['bash', '-c', 'set -euo pipefail; ' + call]
        else:                                                           # caproni-ca3 and gotha-g5
            script = where + '/convert.sh'
            text = re.sub(r'^OUT=.*$', 'OUT=' + shlex.quote(out), add_figure(wrapper, crew), flags=re.M)
            open(script, 'w').write(text)
            cmd = ['bash', script]
    log = open(where + '/convert.log', 'w')
    subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    return out


def read_obj(path):
    v, vt, vn, groups, mat = [], [], [], {}, None
    for line in open(path):
        k, _, rest = line.rstrip('\n').partition(' ')
        if k == 'v': v.append(rest)
        elif k == 'vt': vt.append(rest)
        elif k == 'vn': vn.append(rest)
        elif k == 'usemtl': mat = rest; groups.setdefault(mat, [])
        elif k == 'f': groups[mat].append([tuple(int(i) - 1 for i in c.split('/')) for c in rest.split()])
    return v, vt, vn, groups


def triangle_keys(obj, skip=(), delta=(0, 0, 0)):
    v, vt, vn, groups = obj
    keys = set()
    for mat, faces in groups.items():
        if mat in skip:
            continue
        for f in faces:
            keys.add(tuple(sorted(tuple(round(float(x) - delta[i], 2) for i, x in enumerate(v[c[0]].split())) for c in f)))
    return keys


def bounds(positions):
    pts = [tuple(float(x) for x in p.split()) for p in positions]
    return [(min(p[k] for p in pts), max(p[k] for p in pts)) for k in range(3)]


def shipped_objs(name):
    """Returns the aircraft's shipped OBJs, every one in its directory but the crew's. Its airframe
    has had parts lifted out into OBJs of their own (control surfaces, wheels, wings and tail), so
    the conversion is compared with all of them together."""
    where = '%s/%s' % (AIRCRAFT, name)
    paths = sorted(p for p in glob.glob(where + '/*.obj') if not os.path.basename(p).startswith(('pilot', 'crew', 'propeller')))
    if not paths:
        sys.exit('%s: no shipped OBJs' % name)
    return [read_obj(p) for p in paths]


def shift(obj, shipped):
    """Returns how far the conversion's airframe lies from the shipped one, along each axis. A
    conversion is centred on its whole aircraft's bounds, which the shipped OBJs', made in an earlier
    run, differ from by a few millimetres, so the figure moves by the same to land in the shipped one.
    The airframe's own bounds are used: the figure is not in them. shipped is the list of the
    shipped OBJs, read by read_obj."""
    v, vt, vn, groups = obj
    used = {c[0] for m, faces in groups.items() if not m.endswith('/' + MATERIAL) for f in faces for c in f}
    a = bounds([v[i] for i in sorted(used)])
    b = bounds([p for o in shipped for p in o[0]])
    lo = [a[k][0] - b[k][0] for k in range(3)]
    hi = [a[k][1] - b[k][1] for k in range(3)]
    if any(abs(lo[k] - hi[k]) > 0.002 or abs(lo[k]) > 0.02 for k in range(3)):
        sys.exit('the conversion is not the shipped airframe moved: its bounds differ by %s at the low end, %s at the high' % (lo, hi))
    return [(lo[k] + hi[k]) / 2 for k in range(3)]


def extract(name, out, comment, delta):
    """Writes the figure's faces out of the conversion as pilot.obj, moved by delta, and returns its triangles."""
    obj = read_obj('%s/%s.obj' % (out, stem(name)))
    v, vt, vn, groups = obj
    mats = [m for m in groups if m.endswith('/' + MATERIAL)]
    if len(mats) != 1:
        sys.exit('%s: the figure is in %d materials, not 1: %s' % (name, len(mats), mats))
    faces = groups[mats[0]]
    if any(len(f) != 3 or len(f[0]) != 3 for f in faces):
        sys.exit('%s: a face that is not a v/vt/vn triangle' % name)
    maps = ({}, {}, {})
    lists = ([], [], [])
    src = (v, vt, vn)
    lines = []
    for f in faces:
        corner = []
        for c in f:
            idx = []
            for k in range(3):
                if c[k] not in maps[k]:
                    maps[k][c[k]] = len(lists[k])
                    lists[k].append(src[k][c[k]] if k else ' '.join('%.5f' % (float(x) - delta[i]) for i, x in enumerate(src[0][c[0]].split())))
                idx.append(maps[k][c[k]] + 1)
            corner.append('%d/%d/%d' % tuple(idx))
        lines.append('f ' + ' '.join(corner))
    text = ['# ' + comment] + ['v ' + x for x in lists[0]] + ['vt ' + x for x in lists[1]] + \
           ['vn ' + x for x in lists[2]] + ['usemtl ' + SHARED] + lines
    open('%s/%s/pilot.obj' % (AIRCRAFT, name), 'w').write('\n'.join(text) + '\n')
    return len(faces), mats[0]


def eye_origin(name):
    """The eye of the aircraft's model.cfg, in the game's axes: x forward, y left, z up."""
    text = open('%s/%s/model.cfg' % (AIRCRAFT, name)).read()
    for block in re.findall(r'\{([^}]*)\}', text):
        if re.search(r'"type"\s+"eye"', block):
            return [float(c) for c in re.search(r'"origin"\s+"([^"]+)"', block).group(1).split()]
    sys.exit('%s: model.cfg has no eye' % name)


def write_figures(path, comment, v, vt, vn, faces):
    """Writes the faces, of v/vt/vn corners into the lists, as an OBJ of their own."""
    maps, lists = ({}, {}, {}), ([], [], [])
    lines = []
    for f in faces:
        corner = []
        for c in f:
            idx = []
            for k, src in enumerate((v, vt, vn)):
                if c[k] not in maps[k]:
                    maps[k][c[k]] = len(lists[k])
                    lists[k].append(src[c[k]])
                idx.append(maps[k][c[k]] + 1)
            corner.append('%d/%d/%d' % tuple(idx))
        lines.append('f ' + ' '.join(corner))
    text = ['# ' + comment] + ['v ' + x for x in lists[0]] + ['vt ' + x for x in lists[1]] + \
           ['vn ' + x for x in lists[2]] + ['usemtl ' + SHARED] + lines
    open(path, 'w').write('\n'.join(text) + '\n')


def split_crew(name):
    """Splits the aircraft's pilot.obj into the figure in the seat nearest its eye, as pilot.obj, and
    the rest, as crew.obj. An aircraft of one seat has no crew.obj."""
    directory = '%s/%s' % (AIRCRAFT, name)
    crew = directory + '/crew.obj'
    seats = len(CREW.get(name, ()))
    if seats < 2:
        if os.path.exists(crew):
            os.remove(crew)
        return
    v, vt, vn, groups = read_obj(directory + '/pilot.obj')
    faces = [f for fs in groups.values() for f in fs]
    if len(v) % seats:
        sys.exit('%s: %d vertices are not %d figures' % (name, len(v), seats))
    block = len(v) // seats
    figures = [[] for _ in range(seats)]
    for f in faces:
        owners = {c[0] // block for c in f}
        if len(owners) != 1:
            sys.exit('%s: a face spans two figures' % name)
        figures[owners.pop()].append(f)
    # the OBJ is Y up, its z the game's y: the pilot is the figure whose middle is nearest the eye
    eye = eye_origin(name)
    def distance(i):
        xyz = [[float(c) for c in v[j].split()] for j in range(i * block, (i + 1) * block)]
        mid = [sum(p[k] for p in xyz) / len(xyz) for k in range(3)]
        return (mid[0] - eye[0]) ** 2 + (mid[2] - eye[1]) ** 2
    pilot = min(range(seats), key=distance)
    comment = 'the ww1_pilot_old figure seated in %s, by scripts/aces/pilots.py' % name
    write_figures(directory + '/pilot.obj', comment, v, vt, vn, figures[pilot])
    write_figures(crew, 'the ww1_pilot_old figures of the crew of %s, but its pilot, by scripts/aces/pilots.py' % name,
                  v, vt, vn, [f for i, fs in enumerate(figures) if i != pilot for f in fs])
    print('%-17s %d seats: the pilot, the figure nearest the eye, in pilot.obj; %d in crew.obj' % (name, seats, seats - 1))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == '--split':
        for name in sys.argv[2:] or sorted(CREW):
            split_crew(name)
        return
    work, names = sys.argv[1], sys.argv[2:] or sorted(CREW)
    for name in names:
        out = convert(name, work)
        obj = read_obj('%s/%s.obj' % (out, stem(name)))
        shipped = shipped_objs(name)
        delta = shift(obj, shipped)
        n, mat = extract(name, out, 'the ww1_pilot_old figure seated in %s, by scripts/aces/pilots.py' % name, delta)
        split_crew(name)
        shipped = set().union(*(triangle_keys(o) for o in shipped))
        rest = triangle_keys(obj, skip=(mat,), delta=delta)
        print('%-11s shifted %s; %d seats, %5d pilot triangles; the rest vs shipped: %d / %d triangles match, %d only here, %d only shipped' % (
            name, ['%.4f' % d for d in delta], len(CREW[name]), n, len(rest & shipped), len(shipped), len(rest - shipped), len(shipped - rest)))
        if name == 'spad-s7' or not any(os.path.exists(AIRCRAFT + '/pilot/' + MATERIAL + e) for e in ('.png', '.jpg')):
            os.makedirs(AIRCRAFT + '/pilot', exist_ok=True)
            shutil.copy('%s/%s.png' % (out, MATERIAL), AIRCRAFT + '/pilot/')
            mat_text = open('%s/%s.mat' % (out, MATERIAL)).read().replace(mat, SHARED)
            open('%s/pilot/%s.mat' % (AIRCRAFT, MATERIAL), 'w').write(mat_text)


if __name__ == '__main__':
    main()
