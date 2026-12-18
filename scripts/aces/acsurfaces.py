#!/usr/bin/env python3
"""Relief and shine for an aces aircraft, part by part: its normal maps, specular maps and material
values, made from the original textures of its source model and from what each part is made of.

A recipe, scripts/aces/surfaces/<aircraft>.py, says where the source model is, what each of its parts
is made of (a class: ribbed fabric, metal, wood, ...), and how each class looks. Where the paint makes
part of one object another material, REGIONS gives a rectangle of the skin another class. Then:

    python3 acsurfaces.py labels surfaces/fokker-dr1.py OUT_DIR
    python3 acsurfaces.py build surfaces/fokker-dr1.py
    python3 acsurfaces.py mats surfaces/fokker-dr1.py

`labels` draws, for each skin the recipe names, an overlay of its classes to check by eye: the skin
with each part outlined and named, and each texel's class as a flat colour. It prints each part's
texels, and every pair of parts that share texels, which cannot be painted apart. `build` writes, beside the
aircraft's OBJs, each texture's <name>_norm.jpg and <name>_spec.jpg and the .mat values, and records
what it did in acsurfaces.json; `mats` writes only the .mat values. acmaterials.py leaves an aircraft
with a recipe here alone.

Skins. A skin is a texture that many parts share, as a FlightGear livery does. The converted OBJs have
no part names, but the source model's AC3D files do: each object that uses the skin is read as
ac2obj.py read it for the conversion (the same files and --drop rules) and its UV triangles drawn into
a mask, and its class is the first rule whose pattern matches its path. Where parts of two classes
share texels, the class that comes first in CLASSES takes them.

Relief is made from the source model's own texture, resized smoothly to the shipped size, never from
an upscaled one, whose invented grain would read as relief. It is of three kinds, each a slope summed
per texel and confined to the texels its class's parts use, and, where the source's author made a
normal map (`authored`), that map's slopes, smoothed and raised, take the place of painted ribs:
- ribs: rib tapes, their stitching and the fabric's sag between them (acmaterials.profile). Where the
  skin paints its ribs, they are found in the texture, island by island (paint_ribs), so that wings
  that share an island all take them where the paint has them; elsewhere they are drawn at a spacing
  in metres from each texel's place on the model.
- detail: the source texture's luminance less an edge-preserving (guided) blur of itself, as
  acmaterials.py takes it, with what remains at a strong colour step faded out.
- weave and grain: generated linen and wood grain, laid along the texture. A skin whose recipe names
  its `diffuse` source (the upscale its diffuse map was made from) has its diffuse map remade from it
  with the same weave and grain laid faintly into its colour.
A specular map is each class's base value, varied by the texture's grime: where the paint is darker
than its surroundings, less shine. The engine scales it by the material's hardness; its specularity
(how tight the highlight) is the material's, one for all of a skin.

A texture that one class covers (TEXTURES) takes its relief from its own source and its shine from
the class; one of flat colours or printed faces (UNIFORM) takes a specular map of one value. Every map
is written at its texture's own size, which the engine expects. MATERIALS sets each .mat's hardness and
specularity, and gives a tinted texture (brushed_alloy_ccb24c, which ac2obj.py writes for a coloured
material) its untinted one's maps. A material with a normal map takes the recipe's ROUGHNESS (1 if it
has none), or its MATERIALS rule's own `roughness`: the engine multiplies the map's slopes by it, as
the D.VII's hand-made maps take 8. PAINTS repaints a rectangle of a skin one colour, in its source and
its remade diffuse, as a split's finish is painted, where the model's paint is wrong for the part. MARKS
draws markings into a skin's source and remade diffuse, as aclivery.py's steps do (`draw`, `fill`, ...), for a
model whose own paint lacks them (a civil airliner's, given its roundels and rudder stripes): the diffuse and
the specular map are made from the marked paint, and the weave is laid over the markings as over the rest.

Convention: tangent space, red along +u, green down the image (Quetoo's OBJ loader negates v), no
heightmap in alpha; normal maps are JPEG at quality 98 with no chroma subsampling, specular maps at 90.
"""
import argparse, glob, importlib.util, inspect, json, os, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage, signal
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ac2obj
import acmaterials as am

SIDECAR = 'acsurfaces.json'
JPEG_QUALITY_SPEC = 90
FONT = '/System/Library/Fonts/Helvetica.ttc'
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def fail(msg):
    sys.exit('acsurfaces: ' + msg)


def load_recipe(path):
    # A recipe may import what the recipes share (surfaces/common.py) from beside it.
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec = importlib.util.spec_from_file_location('surfaces_recipe', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def aircraft_dir(recipe):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'target', 'aces',
                        'models', 'aircraft', recipe.AIRCRAFT)


def read_source(path):
    """A source texture as float RGB: FlightGear's SGI images, or anything Pillow reads."""
    if not os.path.exists(path):
        fail('no source texture %s' % path)
    img = ac2obj.read_sgi(path) if path.lower().endswith(('.rgb', '.rgba', '.sgi')) else Image.open(path)
    return img.convert('RGB')


def resized(img, size):
    """Smoothly, by Lanczos: the source's own detail, nothing invented."""
    return np.asarray(img.resize(size, Image.LANCZOS)).astype(np.float32) / 255

# ---------------------------------------------------------------------------------------------
# Labels


def source_objects(recipe, texture):
    """{path: [uv triangles]} of every object, not dropped, whose texture is `texture` (a basename)."""
    drops = [re.compile(r) for r in recipe.DROPS]
    out = {}
    for f, root in recipe.FILES:
        mats, world = ac2obj.read_ac(os.path.join(os.path.expanduser(recipe.SOURCE), f), root)

        def visit(o):
            if any(d.search(o.path) for d in drops):
                return
            if o.texture and os.path.basename(o.texture) == texture:
                for flags, mat, refs in o.surfs:
                    if flags & 0xF or len(refs) < 3:
                        continue
                    if mats[mat][2] >= ac2obj.GLASS_TRANS:
                        continue
                    uvs = [(r[1] * o.texrep[0] + o.texoff[0], r[2] * o.texrep[1] + o.texoff[1])
                           for r in refs]
                    for k in range(1, len(uvs) - 1):
                        out.setdefault(o.path, []).append((uvs[0], uvs[k], uvs[k + 1]))
            for k in o.kids:
                visit(k)
        visit(world)
    return out


def draw_mask(tris, w, h):
    """The texels the triangles cover, wrapping as the GPU's repeat sampler does."""
    img = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(img)
    for t in tris:
        t = np.asarray(t, float)
        t = t - np.floor(t.min(axis=0))
        pts = [(u * w, (1.0 - v) * h) for u, v in t]
        d.polygon(pts, fill=255, outline=255)
        if t.max() > 1.0:
            # Past the texture's edge: the rest of it wraps.
            for dx in (0, -w):
                for dy in (0, h):
                    if dx or dy:
                        d.polygon([(x + dx, y + dy) for x, y in pts], fill=255, outline=255)
    return np.asarray(img) > 0


def pieces(P):
    """The bounds of each face's piece, the faces it is joined to through shared corners, as {'lo': (n, 3),
    'hi': (n, 3), 'faces': (n,)}: so that a test can take a whole strut, or a whole tank, at once."""
    keys, inv = np.unique(np.round(P.reshape(-1, 3), 4), axis=0, return_inverse=True)
    nf = len(P)
    rows = np.repeat(np.arange(nf), 3)
    graph = coo_matrix((np.ones(3 * nf), (rows, nf + inv.reshape(-1))), shape=(nf + len(keys),) * 2)
    lab = connected_components(graph, directed=False)[1][:nf]
    lo = np.full((lab.max() + 1, 3), np.inf)
    hi = np.full((lab.max() + 1, 3), -np.inf)
    np.minimum.at(lo, lab, P.min(1))
    np.maximum.at(hi, lab, P.max(1))
    return {'lo': lo[lab], 'hi': hi[lab], 'faces': np.bincount(lab)[lab]}


def run_test(test, P, N, Pf):
    """A part's or a split's test, of each face's centre and facing, and of its piece if it asks."""
    if len(inspect.signature(test).parameters) == 3:
        return np.asarray(test(P, N, pieces(Pf)), bool)
    return np.asarray(test(P, N), bool)


def model_parts(f, parts):
    """{part: [uv triangles]} of a material's faces in the OBJs, for a model whose source has no part
    names: each face is taken by the first part whose test its centre and facing (and, if it takes a
    third argument, its piece's bounds: pieces) pass (positions in the OBJ's own axes, x toward the
    nose, y up, z toward the left wing, as acmaterials' rib sets select them). A part's test of None
    takes every face left."""
    P, N = face_tests(f.P, f.N)
    left = np.ones(len(f), bool)
    out = {}
    for name, test, cls in parts:
        k = left & (np.ones(len(f), bool) if test is None else run_test(test, P, N, f.P))
        if k.any():
            out[name] = [tuple(map(tuple, t)) for t in f.T[k]]
        left &= ~k
    if left.any():
        fail('%d faces fall in no part; end the parts with one whose test is None' % left.sum())
    return out


def classify(path, rules):
    for pattern, cls in rules:
        if re.search(pattern, path):
            return cls
    fail('no rule classifies %s' % path)


class Skin:
    """A skin's parts, each one's mask and class, and each texel's class (-1: unused). The parts are
    the source model's AC3D objects that use the skin, classed by `rules`, or, where the source names
    no parts, the model's own faces, split by `parts` (model_parts)."""

    def __init__(self, recipe, name, w, h, faces):
        spec = recipe.SKINS[name]
        self.names = list(recipe.CLASSES)
        self.shape = (h, w)
        self.splits = [x for x in getattr(recipe, 'SPLITS', []) if x['skin'] == name]
        if 'parts' in spec:
            objs = model_parts(skin_faces(faces, spec), spec['parts'])
            classes = {p: cls for p, test, cls in spec['parts']}
            self.classes = {p: classes[p] for p in objs}
        else:
            # The texture the AC3D objects name, where the source drawn from is another (a livery).
            texture = os.path.basename(spec.get('texture', spec['source']))
            objs = source_objects(recipe, texture)
            if not objs:
                fail('%s: no source object uses %s' % (name, texture))
            self.classes = {p: classify(p, spec['rules']) for p in objs}
        self.masks = {p: draw_mask(t, w, h) for p, t in objs.items()}
        if 'parts' not in spec:
            # The source's UVs predate a split: the objects it moved no longer use the texels they wore.
            self.worn = {x['name']: split_worn(self, x, h, w) for x in self.splits}
            for split in self.splits:
                for p in self.masks:
                    if re.search(split['objects'], p):
                        self.masks[p] &= ~self.worn[split['name']]
        for c in set(self.classes.values()):
            if c not in self.names:
                fail('%s: class %s is not in CLASSES' % (name, c))
        # Where two classes share texels, the one first in CLASSES takes them: paint it last.
        self.label = np.full((h, w), -1, np.int16)
        self.clash = np.zeros((h, w), bool)
        for p, m in sorted(self.masks.items(), key=lambda kv: -self.names.index(self.classes[kv[0]])):
            c = self.names.index(self.classes[p])
            self.clash |= m & (self.label >= 0) & (self.label != c)
            self.label[m] = c
        # The texels a split gave its parts are of the split's class, whatever part their faces fall in.
        # So are a region's, where the paint makes part of one object another material, such as a fin
        # whose lower part is painted as wood.
        for split in getattr(recipe, 'SPLITS', []) + getattr(recipe, 'REGIONS', []):
            if split['skin'] == name:
                x0, y0, x1, y1 = split['rect']
                block = self.label[y0:y1, x0:x1]
                if 'parts' not in spec and 'test' in split:
                    # No source object's UVs reach a split's rectangle: the model's faces there say.
                    block[:] = np.where(draw_mask(skin_faces(faces, spec).T, w, h)[y0:y1, x0:x1],
                                        self.names.index(split['cls']), block)
                else:
                    block[block >= 0] = self.names.index(split['cls'])

    def mask(self, cls):
        return self.label == self.names.index(cls)

    def objects(self, pattern):
        """The union of the masks of the objects whose path matches."""
        out = np.zeros(self.shape, bool)
        found = False
        for p, m in self.masks.items():
            if re.search(pattern, p):
                out |= m
                found = True
        if not found:
            fail('no source object matches %s' % pattern)
        return out

    def shared(self, any_class=False):
        """(part, part, texels) for each pair of parts that use the same texels: of different classes,
        or of any, for a painter, to whom every pair is a constraint."""
        out = []
        items = sorted(self.masks.items())
        for i, (p, m) in enumerate(items):
            for q, n in items[i + 1:]:
                if any_class or self.classes[p] != self.classes[q]:
                    k = int((m & n).sum())
                    if k:
                        out.append((p, q, k))
        return out


def short(path):
    return path.rsplit('/', 1)[-1]


def outlines(masks, h, w):
    edge = np.zeros((h, w), bool)
    for m in masks.values():
        edge |= m & ~ndimage.binary_erosion(m, iterations=2)
    return edge


def draw_names(img, masks, font):
    """Each object's name at the middle of its largest island, kept inside the image."""
    d = ImageDraw.Draw(img)
    w, h = img.size
    for p, m in sorted(masks.items(), key=lambda kv: -kv[1].sum()):
        lab, n = ndimage.label(m)
        if not n:
            continue
        k = int(np.argmax(ndimage.sum(m, lab, range(1, n + 1)))) + 1
        cy, cx = ndimage.center_of_mass(lab == k)
        text = short(p)
        bb = d.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        cx = min(max(cx, tw / 2 + 4), w - tw / 2 - 4)
        cy = min(max(cy, th / 2 + 4), h - th / 2 - 4)
        bb = d.textbbox((cx, cy), text, font=font, anchor='mm')
        d.rectangle((bb[0] - 3, bb[1] - 2, bb[2] + 3, bb[3] + 2), fill=(0, 0, 0))
        d.text((cx, cy), text, font=font, fill=(255, 255, 255), anchor='mm')


def overlay(recipe, skin, diffuse, path, panel=1536):
    """Two panels, the skin with each object outlined and named, and each texel's class as a flat
    colour with stripes where parts of two classes share texels; a legend below."""
    h, w = diffuse.shape[:2]
    edge = outlines(skin.masks, h, w)
    a = diffuse.astype(np.float32) / 255
    used = skin.label >= 0
    a[~used] *= 0.35
    a[edge] = (1.0, 1.0, 1.0)
    b = np.full((h, w, 3), 0.16, np.float32)
    for i, c in enumerate(skin.names):
        b[skin.label == i] = np.array(recipe.CLASSES[c].get('colour', (128, 128, 128)), np.float32) / 255
    yy, xx = np.mgrid[0:h, 0:w]
    b[skin.clash & (((xx + yy) // 8) % 2 == 0)] = (1.0, 0.0, 1.0)
    b[edge] = (0.0, 0.0, 0.0)

    font = ImageFont.truetype(FONT, max(12, panel // 90))
    panels = []
    for arr in (a, b):
        img = Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8), 'RGB')
        img = img.resize((panel, round(panel * h / w)), Image.LANCZOS)
        small = {p: np.asarray(Image.fromarray(m).resize(img.size, Image.NEAREST))
                 for p, m in skin.masks.items()}
        draw_names(img, small, font)
        panels.append(img)

    lf = ImageFont.truetype(FONT, max(16, panel // 70))
    line_h = int(lf.size * 1.45)
    rows = [(c, sorted(set(short(p) for p in skin.masks if skin.classes[p] == c))) for c in skin.names]
    rows = [r for r in rows if r[1]]
    pairs = skin.shared()
    ph = panels[0].height
    sheet = Image.new('RGB', (2 * panel + 16, ph + line_h * (2 * len(rows) + 3 + len(pairs))),
                      (24, 24, 24))
    sheet.paste(panels[0], (0, 0))
    sheet.paste(panels[1], (panel + 16, 0))
    d = ImageDraw.Draw(sheet)
    y = ph + line_h // 2
    for c, objs in rows:
        d.rectangle((20, y + 4, 20 + line_h, y + line_h - 4), fill=tuple(recipe.CLASSES[c]['colour']))
        d.text((40 + line_h, y), '%s: %s' % (c, recipe.CLASSES[c]['about']), font=lf, fill=(240, 240, 240))
        y += line_h
        d.text((40 + line_h, y), ', '.join(objs), font=lf, fill=(160, 160, 160))
        y += line_h
    d.rectangle((20, y + 4, 20 + line_h, y + line_h - 4), fill=(41, 41, 41))
    d.text((40 + line_h, y), 'unused by any face. Magenta stripes: texels that parts of two classes '
           'share (the class listed first takes them):', font=lf, fill=(240, 240, 240))
    y += line_h
    for p, q, k in pairs:
        d.text((40 + line_h, y), '%s (%s) and %s (%s): %d texels' % (
            short(p), skin.classes[p], short(q), skin.classes[q], k), font=lf, fill=(255, 120, 255))
        y += line_h
    sheet.save(path, quality=92)


def cmd_labels(recipe, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    directory = aircraft_dir(recipe)
    faces = load_faces(directory)
    for name, spec in recipe.SKINS.items():
        path = am.find_image(directory, name)
        diffuse = np.asarray(Image.open(path).convert('RGB'))
        h, w = diffuse.shape[:2]
        skin = Skin(recipe, name, w, h, faces)
        for p in sorted(skin.masks):
            print('%-50s %-8s %7d texels' % (p, skin.classes[p], skin.masks[p].sum()))
        # Every pair that shares texels, whatever its classes: such parts cannot be painted apart.
        for p, q, k in skin.shared(any_class=True):
            print('shared: %s and %s, %d texels' % (p, q, k))
        if 'parts' not in spec:
            check_uvs(faces, spec, skin, w, h)
        out = os.path.join(out_dir, name + '_labels.jpg')
        overlay(recipe, skin, diffuse, out)
        print('wrote', out)


def load_faces(directory):
    return am.load_objs([o for o in sorted(glob.glob(os.path.join(directory, '*.obj')))
                         if os.path.basename(o) not in ('pilot.obj', 'crew.obj')])


def skin_faces(faces, spec):
    """The faces that sample a skin: its material's, and those of the materials that alias it (a .mat of
    the same diffuse map, such as a cockpit's)."""
    fs = [faces[spec['material']]] + [faces[m] for m in spec.get('aliases', [])]
    return fs[0] if len(fs) == 1 else am.Faces.concat(fs)


def check_uvs(faces, spec, skin, w, h):
    """The source's UVs must be the shipped model's: compare the texels each uses."""
    material = spec['material']
    obj = am.rasterize(skin_faces(faces, spec), w, h)[3] > 0
    src = skin.label >= 0
    iou = (src & obj).sum() / max((src | obj).sum(), 1)
    print('%s: source and OBJ UVs overlap, IoU %.3f' % (material, iou))
    if iou < 0.95:
        fail('%s: the source model\'s UVs are not the OBJ\'s (IoU %.3f); check FILES and DROPS'
             % (material, iou))

# ---------------------------------------------------------------------------------------------
# Relief


def masked_blur(a, m, sigma):
    m = m.astype(np.float32)
    return ndimage.gaussian_filter(a * m, sigma) / np.maximum(ndimage.gaussian_filter(m, sigma), 1e-6)


def luminance(rgb):
    return rgb @ LUMA


def slopes_of(height, mask):
    """d/dcolumn and d/drow of a height known inside `mask`, by central differences, the height
    first carried out of the mask from its nearest texel so that a part's edge makes no step."""
    if mask.any():
        _, (iy, ix) = ndimage.distance_transform_edt(~mask, return_indices=True)
        height = height[iy, ix]
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    return gx * mask, gy * mask


def paint_ribs(lum, island, mpp, span_dir, rs, label):
    """Rib tapes where the skin paints them, in one UV island: each rib's tape is a line painted
    brighter than the fabric beside it, across the island. Its luminance, less its surroundings, is
    averaged across the island at each place along it (the span), and each peak is a rib. Done in the
    texture, not on the model, so that the wings that share an island (a FlightGear livery's
    undersides often do) all take the ribs where the paint has them. Returns the height in metres."""
    ys, xs = np.nonzero(island)
    d = np.asarray(span_dir, np.float64)
    d /= np.linalg.norm(d)
    t = xs * d[0] + ys * d[1]                     # texels along the span
    c = -xs * d[1] + ys * d[0]                    # texels across it, along the chord
    m = float(np.median(mpp[island]))
    hp = lum - masked_blur(lum, island, 30)
    step = 0.5
    lo = t.min()
    k = np.floor((t - lo) / step).astype(int)
    n = np.bincount(k)
    p = np.bincount(k, hp[ys, xs]) / np.maximum(n, 1)
    have = n > 0
    p = np.interp(np.arange(len(p)), np.nonzero(have)[0], p[have])
    p = ndimage.gaussian_filter1d(p, rs.get('smooth', 0.004) / m / step)
    p = p - ndimage.gaussian_filter1d(p, 0.1 / m / step)
    lo_sp, hi_sp = rs.get('spacing_range', (0.15, 0.4))
    if rs.get('stations') == 'comb':
        st = comb(p, lo, step, m, lo_sp, hi_sp, rs, label)
        return rib_profile(t, c, m, island, rs, st)
    peaks, _ = signal.find_peaks(p, distance=max(1, int(lo_sp / m / step)),
                                 prominence=rs.get('prominence', 0.6) * p.std())
    st = (lo + (peaks + 0.5) * step) * m          # metres along the island
    if len(st) < 3:
        fail('%s: %d ribs found in the paint; give it a spacing instead' % (label, len(st)))
    gaps = np.diff(st)
    spacing = float(np.median(gaps))
    if gaps.max() > hi_sp:
        # A rib the paint hides (under a marking): fill the gap at the spacing beside it.
        filled = [st[0]]
        for a, b in zip(st[:-1], st[1:]):
            n = max(int(round((b - a) / spacing)), 1)
            filled.extend(a + (b - a) * i / n for i in range(1, n + 1))
        st = np.array(filled)
    print('  %s: %d ribs in the paint, %.3f m apart (%.3f..%.3f), %d after filling gaps' % (
        label, len(peaks), spacing, gaps.min(), gaps.max(), len(st)))
    return rib_profile(t, c, m, island, rs, st)


def rib_profile(t, c, m, island, rs, stations):
    """The rib tapes' height, in metres, over the island's texels, from stations in metres along it."""
    ys, xs = np.nonzero(island)
    P = {'t': t * m, 'c': c * m}
    prof = dict(rs, span='t', chord='c', mirror=False, stations=stations)
    soft = np.maximum(rs.get('tape_soft', 0.003), 1.5 * m)
    hgt = np.zeros(island.shape, np.float32)
    hgt[ys, xs] = am.profile(P, prof, soft)
    return hgt


def comb(p, lo, step, m, lo_sp, hi_sp, rs, label):
    """Rib stations at one spacing, where a skin paints its ribs as a regular row of thin lines,
    light or dark, too faint or too broken for each to be found alone: the spacing that best repeats
    the lines' energy along the span (or the rib set's own `spacing`, give or take 1%, where the
    paint is too faint to find it), and the phase that best lays a comb of it on them."""
    line = p - ndimage.gaussian_filter1d(p, 0.02 / m / step)
    e = ndimage.gaussian_filter1d(line * line, rs.get('tape', 0.02) / 2 / m / step)
    e = e - e.mean()
    n = len(e)
    if rs.get('spacing'):
        spacings = rs['spacing'] / m / step * np.linspace(0.99, 1.01, 9)
    else:
        lags = np.arange(max(1, int(lo_sp / m / step)), min(n - 1, int(hi_sp / m / step)) + 1)
        if not len(lags):
            fail('%s: the island is too short for a rib spacing in %s m' % (label, (lo_sp, hi_sp)))
        ac = np.array([np.dot(e[:-k], e[k:]) / (n - k) for k in lags])
        spacings = lags[np.argmax(ac)] * np.linspace(0.97, 1.03, 25)
    best = None
    x = np.arange(n)
    for spacing in spacings:
        for phase in np.arange(0, spacing, 0.5):
            score = np.interp(np.arange(phase, n, spacing), x, e).mean()
            if best is None or score > best[0]:
                best = (score, spacing, phase)
    score, spacing, phase = best
    st = (lo + (np.arange(phase, n, spacing) + 0.5) * step) * m
    print('  %s: %d ribs as a comb in the paint, %.3f m apart' % (label, len(st), spacing * step * m))
    return st


AXES = {'x': 0, 'y': 1, 'z': 2}


def steady_span(pos, mask, axis, tol=0.02, min_island=20000):
    """`pos` with each island's span coordinate made one smooth surface over the island. A texel's
    position is that of the largest face that covers it, and where faces overlap in the texture (a
    stabiliser and its elevator, mapped over one another a few centimetres apart; a fitting's fan of
    slivers across a wing) the winner changes from texel to texel, so that a rib's phase jumps there and
    its slopes make streaks of the jump. Each island of `mask` has a cubic fitted to its span coordinate
    over its texels, refitted without those more than `tol` metres off it; the texels that stay off it are
    given the fit's value, and the rest are left as they are."""
    k = AXES[axis]
    out = pos.copy()
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    for i in range(1, n + 1):
        island = lab == i
        if island.sum() < min_island:
            continue
        ys, xs = np.nonzero(island)
        u = (xs - xs.mean()) / max(np.ptp(xs), 1) * 2.0
        v = (ys - ys.mean()) / max(np.ptp(ys), 1) * 2.0
        A = np.stack([u ** a * v ** b for a in range(4) for b in range(4 - a)], axis=1)
        z = pos[ys, xs, k].astype(np.float64)
        keep = np.ones(len(z), bool)
        for _ in range(8):
            c = np.linalg.lstsq(A[keep], z[keep], rcond=None)[0]
            res = np.abs(A @ c - z)
            keep = res < tol
        bad = ~keep
        out[ys[bad], xs[bad], k] = (A @ c)[bad]
    return out


def rib_height(pos, mpp, mask, rs):
    """The rib set's height, in metres, at the texels in `mask` (acmaterials.profile)."""
    if rs.get('steady'):
        pos = steady_span(pos, mask, rs['span'])
    P = {a: pos[..., k][mask] for a, k in AXES.items()}
    soft = np.maximum(rs.get('tape_soft', 0.003), 1.5 * mpp[mask])
    hgt = np.zeros(mask.shape, np.float32)
    hgt[mask] = am.profile(P, rs, soft)
    return hgt


def height_slopes(hgt, mask, mpp, strength):
    """Slopes of a height in metres, per metre of the surface, times `strength`."""
    gx, gy = slopes_of(hgt, mask)
    per = np.where(mask, np.maximum(mpp, 1e-6), 1.0)
    return gx / per * strength, gy / per * strength


def rib_slopes(skin, geom, lum, rs, label):
    """Slopes of one rib set over the texels of its objects: from the paint, island by island, or at
    stations or a spacing in metres along the span of the model."""
    pos, mpp, count = geom['pos'], geom['mpp'], geom['count']
    mask = skin.objects(rs['objects']) & (count > 0)
    if rs.get('stations') not in ('paint', 'comb'):
        hgt = rib_height(pos, mpp, mask, rs)
        sx, sy = height_slopes(hgt, mask, mpp, rs.get('strength', 6.0))
        return sx, sy, mask
    hgt = np.zeros(mask.shape, np.float32)
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    for k in range(1, n + 1):
        island = lab == k
        if island.sum() < rs.get('min_island', 20000):
            continue
        # The span's direction in the texture, from the texels' places on the model. A mirrored set's
        # texels may be either wing's, so its distance from the centre line is what is fitted.
        ys, xs = np.nonzero(island)
        s = pos[..., AXES[rs['span']]][island]
        if rs.get('mirror'):
            s = np.abs(s)
        A = np.stack([xs, ys, np.ones_like(xs)], axis=1).astype(np.float64)
        g = np.linalg.lstsq(A, s, rcond=None)[0][:2]
        hgt += paint_ribs(lum, island, mpp, g, rs, '%s, island at %d,%d' % (label, xs.min(), ys.min()))
    sx, sy = height_slopes(hgt, mask, mpp, rs.get('strength', 6.0))
    return sx, sy, mask


def detail_slopes(rgb, bands, edge_fade=(0.02, 0.06)):
    """acmaterials' detail: luminance less a guided blur of itself, colour steps faded out."""
    lum = luminance(rgb)
    hgt = np.zeros_like(lum)
    for r, eps, weight in bands:
        hgt += weight * (lum - am.guided(lum, r, eps))
    gx, gy = am.grad(hgt)
    soft = ndimage.gaussian_filter(rgb, (1.5, 1.5, 0), mode='wrap')
    edge = np.zeros_like(lum)
    for c in range(3):
        ex = ndimage.sobel(soft[..., c], axis=1, mode='wrap')
        ey = ndimage.sobel(soft[..., c], axis=0, mode='wrap')
        edge = np.maximum(edge, np.hypot(ex, ey) / 8.0)
    lo, hi = edge_fade
    fade = np.clip((edge - lo) / (hi - lo), 0, 1)
    fade = ndimage.maximum_filter(fade, 7, mode='wrap')
    keep = 1.0 - ndimage.gaussian_filter(fade, 2.0, mode='wrap')
    return gx * keep, gy * keep


def authored_slopes(path, size, smooth):
    """The slopes of a normal map that the source's author made (X-Plane's _NML.png: red and green the
    normal's x and y, in Quetoo's convention, alpha the specular), smoothed by `smooth` texels of its
    own and resized: a faint map, raised many times, terraces in its 8-bit steps unless smoothed."""
    if not os.path.exists(path):
        fail('no authored normal map %s' % path)
    n = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255 * 2 - 1
    nz = np.sqrt(np.clip(1 - n[..., 0] ** 2 - n[..., 1] ** 2, 0.01, 1))
    out = []
    for slope in (-n[..., 0] / nz, -n[..., 1] / nz):
        slope = ndimage.gaussian_filter(slope, smooth, mode='wrap')
        out.append(np.asarray(Image.fromarray(slope, 'F').resize(size, Image.LANCZOS)))
    return out


def weave(h, w, period, seed=1):
    """Linen as a height of unit spread: threads along both axes of the texture, `period` texels
    long, a texel thick, of uneven thickness. Not the exact grid of a weave, whose period near the
    texel's would shimmer as it is filtered."""
    rng = np.random.default_rng(seed)
    warp = ndimage.gaussian_filter(rng.normal(size=(h, w)).astype(np.float32), (period * 1.5, 0.7), mode='wrap')
    weft = ndimage.gaussian_filter(rng.normal(size=(h, w)).astype(np.float32), (0.7, period * 1.5), mode='wrap')
    slub = ndimage.gaussian_filter(rng.normal(size=(h, w)).astype(np.float32), period * 2, mode='wrap')
    hgt = warp / warp.std() + weft / weft.std() + 0.3 * slub / slub.std()
    hgt -= hgt.mean()
    return hgt / hgt.std()


def grain(h, w, angle, period=7.0, seed=2):
    """Wood grain as a height of unit spread: growth rings `period` texels apart, wavering, with fine
    fibres, running at `angle` radians from the image's x axis."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    across = -x * np.sin(angle) + y * np.cos(angle)
    waver = ndimage.gaussian_filter(rng.normal(size=(h, w)).astype(np.float32), 24, mode='wrap')
    waver = waver / waver.std() * period * 0.8
    rings = np.cos(2 * np.pi * (across + waver) / period)
    rings = np.sign(rings) * np.abs(rings) ** 0.5
    fibre = rng.normal(size=(h, w)).astype(np.float32)
    # Fibres run along the grain: smooth along it far more than across.
    c, s = abs(np.cos(angle)), abs(np.sin(angle))
    fibre = ndimage.gaussian_filter(fibre, (1.0 + 30 * s, 1.0 + 30 * c), mode='wrap')
    hgt = rings + 0.5 * fibre / fibre.std()
    hgt -= hgt.mean()
    return hgt / hgt.std()


def principal_angle(mask):
    """The angle of the longest axis of the texels in `mask`, from the image's x axis."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 2:
        return 0.0
    c = np.cov(np.stack([xs, ys]).astype(np.float64))
    vals, vecs = np.linalg.eigh(c)
    v = vecs[:, np.argmax(vals)]
    return float(np.arctan2(v[1], v[0]))


def fade_edges(mask, erode=2):
    """Relief faded in from a part's edges, so that a UV seam stays flat."""
    m = ndimage.binary_erosion(mask, iterations=erode) if erode else mask
    return ndimage.gaussian_filter(m.astype(np.float32), 1.0) * mask


def pad(a, used, reach=8):
    """Carry values into the unused texels around the used ones, as a bake dilates, so that a mip
    level at a part's edge does not blend in the flat or the black of what is unused."""
    dist, (iy, ix) = ndimage.distance_transform_edt(~used, return_indices=True)
    out = a.copy()
    near = (~used) & (dist <= reach)
    out[near] = a[iy[near], ix[near]]
    return out


def tilt_degrees(sx, sy):
    return np.degrees(np.arctan(np.hypot(sx, sy)))


def write_normal(sx, sy, path):
    n = am.encode(sx, sy)
    out = np.clip(np.round((n * 0.5 + 0.5) * 255), 0, 255).astype(np.uint8)
    am.save_jpeg(Image.fromarray(out, 'RGB'), path)


def write_spec(spec, path):
    out = np.clip(np.round(spec * 255), 0, 255).astype(np.uint8)
    img = Image.fromarray(np.repeat(out[..., None], 3, axis=2), 'RGB')
    img.save(path, 'JPEG', quality=JPEG_QUALITY_SPEC, optimize=True)
    png = os.path.splitext(path)[0] + '.png'
    if os.path.exists(png):
        os.remove(png)


def grime(rgb, mask, spread):
    """1 where the paint is as bright as its surroundings, less where it is darker (dirt, oil, wear),
    more where lighter; `spread` is how far it may go from 1."""
    lum = luminance(rgb) + 0.02
    rel = lum / np.maximum(masked_blur(lum, mask, 24), 1e-3)
    return np.clip(1 + (rel - 1) * 1.5, 1 - spread, 1 + spread)


def class_relief(skin, cls, spec, detail, h, w):
    """The slopes a class gives its texels (its detail, weave and grain), and the overlay that tints
    the diffuse map with the same weave and grain: a fraction of its brightness, up or down."""
    m = skin.mask(cls)
    sx = np.zeros((h, w), np.float32)
    sy = np.zeros((h, w), np.float32)
    tint = np.zeros((h, w), np.float32)
    fade = fade_edges(m)
    if spec.get('detail'):
        k = spec['detail'] * am.DETAIL_UNIT
        sx += detail[0] * k * fade
        sy += detail[1] * k * fade
    if spec.get('weave'):
        hw = weave(h, w, spec.get('weave_period', 4.0))
        gx, gy = am.grad(hw)
        sx += gx * spec['weave'] * fade
        sy += gy * spec['weave'] * fade
        tint += hw * spec.get('tint_weave', 0.0) * fade
    if spec.get('grain'):
        # Each part's grain runs along its own longest axis. Where parts share texels (a palette's
        # cables), the first takes them: grains summed would be as strong as the parts are many.
        done = np.zeros((h, w), bool)
        for p, pm in skin.masks.items():
            pm = pm & m & ~done
            if skin.classes[p] != cls or not pm.any():
                continue
            done |= pm
            hg = grain(h, w, principal_angle(pm), spec.get('grain_period', 7.0))
            gx, gy = am.grad(hg)
            f = fade_edges(pm)
            sx += gx * spec['grain'] * f
            sy += gy * spec['grain'] * f
            tint += hg * spec.get('tint_grain', 0.0) * f
    return sx, sy, tint


def build_skin(recipe, name, directory, faces, record):
    spec = recipe.SKINS[name]
    path = am.find_image(directory, name)
    w, h = Image.open(path).size
    skin = Skin(recipe, name, w, h, faces)
    if 'parts' not in spec:
        check_uvs(faces, spec, skin, w, h)
    rgb = resized(read_source(os.path.join(os.path.expanduser(recipe.SOURCE), spec['source'])), (w, h))
    for split in getattr(recipe, 'SPLITS', []) + getattr(recipe, 'PAINTS', []):
        if split['skin'] == name:
            # The texels a split gave its parts hold its finish, not what the source has there.
            paint(rgb, split, w, h)
    marks = marker(recipe, name, directory, w, h)
    if marks:
        rgb = marks(rgb)
    lum = luminance(rgb)
    pos, _, mpp, count, _, _ = am.rasterize(skin_faces(faces, spec), w, h)
    geom = dict(pos=pos, mpp=mpp, count=count)
    print('%s: %dx%d, from %s' % (name, w, h, spec['source']))

    # A skin whose steps are relief, not markings (an engine's fins), keeps them: edge_fade (1.0, 2.0).
    detail = detail_slopes(rgb, spec.get('bands', am.FABRIC), spec.get('edge_fade', (0.02, 0.06)))
    sx = np.zeros((h, w), np.float32)
    sy = np.zeros((h, w), np.float32)
    used = skin.label >= 0
    tint = np.zeros((h, w), np.float32)
    for cls in skin.names:
        if not skin.mask(cls).any():
            continue
        rx, ry, tx = class_relief(skin, cls, recipe.CLASSES[cls], detail, h, w)
        sx += rx
        sy += ry
        tint += tx

    if spec.get('authored'):
        # The source's own normal map, raised: its author's ribs, seams and panels, where they are.
        a = spec['authored']
        ax, ay = authored_slopes(os.path.join(os.path.expanduser(recipe.SOURCE), a['path']), (w, h),
                                 a.get('smooth', 1.0))
        for cls in a.get('classes', skin.names):
            m = skin.mask(cls)
            sx += ax * a['strength'] * m
            sy += ay * a['strength'] * m

    for rs in spec.get('ribs', []):
        rx, ry, m = rib_slopes(skin, geom, lum, rs, rs['name'])
        m &= skin.mask(rs.get('class', 'ribbed'))
        sx += rx * m
        sy += ry * m

    sx, sy = pad(sx * used, used), pad(sy * used, used)
    write_normal(sx, sy, os.path.join(directory, name + '_norm.jpg'))

    # Specular: each class's base, varied by grime.
    sp = np.zeros((h, w), np.float32)
    for cls in skin.names:
        m = skin.mask(cls)
        if not m.any():
            continue
        cs = recipe.CLASSES[cls]
        sp[m] = (cs['spec'] * grime(rgb, m, cs.get('grime', 0.35)))[m]
    sp = pad(sp, used)
    write_spec(np.clip(sp, 0, 1), os.path.join(directory, name + '_spec.jpg'))

    t = tilt_degrees(sx, sy)
    report = {}
    for cls in skin.names:
        m = skin.mask(cls)
        if m.any():
            report[cls] = dict(texels=int(m.sum()), tilt_mean=round(float(t[m].mean()), 2),
                               tilt_p95=round(float(np.percentile(t[m], 95)), 2),
                               spec_mean=round(float(sp[m].mean()), 3))
            print('  %-8s %7d texels  tilt mean %5.2f p95 %5.2f  spec mean %.3f' % (
                cls, m.sum(), report[cls]['tilt_mean'], report[cls]['tilt_p95'], report[cls]['spec_mean']))
    record.setdefault('skins', {})[name] = dict(source=spec['source'], classes=report)
    if spec.get('diffuse'):
        paints = [p for p in getattr(recipe, 'PAINTS', []) if p['skin'] == name]
        tint_diffuse(spec['diffuse'], path, tint, record['skins'][name], skin.splits + paints, marks)


def marker(recipe, name, directory, w, h):
    """The recipe's MARKS for a skin as a function of its paint (an RGB array, 0 to 1), or None."""
    steps = getattr(recipe, 'MARKS', {}).get(name)
    if not steps:
        return None
    import aclivery
    painter = aclivery.Painter(recipe.AIRCRAFT, recipe, name, directory, w, h)
    return lambda rgb: painter.apply(rgb, steps)


def tint_diffuse(source, path, tint, record, splits=(), marks=None):
    """Remake the diffuse map from its own source (the upscale it was made from), with its splits'
    finishes painted and the weave and grain laid into it: so that a rerun gives the same map, never
    a twice-tinted one."""
    if not path.endswith('.jpg'):
        fail('%s: only an opaque (JPEG) diffuse map takes a tint' % path)
    img = Image.open(os.path.expanduser(source)).convert('RGB')
    h, w = tint.shape
    rgb = np.asarray(img.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
    for split in splits:
        paint(rgb, split, w, h)
    if marks:
        rgb = marks(rgb)
    rgb = np.clip(rgb * (1 + tint[..., None]), 0, 1)
    am.save_jpeg(Image.fromarray(np.round(rgb * 255).astype(np.uint8), 'RGB'), path)
    record['diffuse'] = dict(source=source, tint_spread=round(float(tint[tint != 0].std()), 4)
                             if (tint != 0).any() else 0.0)
    print('  %s: remade from %s, with its weave and grain' % (os.path.basename(path), source))


def build_texture(recipe, name, spec, directory, record):
    """A texture one class covers: its relief from its own source, its shine from the class."""
    path = am.find_image(directory, name)
    w, h = Image.open(path).size
    rgb = resized(read_source(os.path.join(os.path.expanduser(recipe.SOURCE), spec['source'])), (w, h))
    cs = recipe.CLASSES[spec['cls']]
    m = np.ones((h, w), bool)
    out = {}
    if cs.get('detail'):
        # A texture of one material has no markings: no colour step to fade.
        detail = detail_slopes(rgb, cs.get('bands', am.WOOD), edge_fade=(1.0, 2.0))
        sx = detail[0] * cs['detail'] * am.DETAIL_UNIT
        sy = detail[1] * cs['detail'] * am.DETAIL_UNIT
        write_normal(sx, sy, os.path.join(directory, name + '_norm.jpg'))
        t = tilt_degrees(sx, sy)
        out.update(tilt_mean=round(float(t.mean()), 2), tilt_p95=round(float(np.percentile(t, 95)), 2))
    sp = cs['spec'] * grime(rgb, m, cs.get('grime', 0.35))
    write_spec(np.clip(sp, 0, 1), os.path.join(directory, name + '_spec.jpg'))
    out.update(spec_mean=round(float(sp.mean()), 3), source=spec['source'], cls=spec['cls'])
    print('%s: %dx%d, from %s, %s: %s' % (name, w, h, spec['source'], spec['cls'],
                                          ', '.join('%s %s' % kv for kv in out.items() if kv[0].startswith(('tilt', 'spec')))))
    record.setdefault('textures', {})[name] = out


def build_uniform(name, value, directory, record):
    """A specular map of one value, for a texture of flat colours, at the texture's own size: the engine
    resizes, and warns of, a map of any other."""
    w, h = Image.open(am.find_image(directory, name)).size
    write_spec(np.full((h, w), value, np.float32), os.path.join(directory, name + '_spec.jpg'))
    record.setdefault('textures', {})[name] = dict(spec_mean=value, uniform=True)
    print('%s: uniform specular %.2f' % (name, value))

# ---------------------------------------------------------------------------------------------
# Materials


def write_mats(recipe, directory, record):
    """Each .mat's normal and specular maps, its roughness and its hardness and specularity, from
    MATERIALS: the first pattern that matches its name, and the recipe's ROUGHNESS. Every other key is
    left alone."""
    for path in sorted(glob.glob(os.path.join(directory, '*.mat'))):
        name = os.path.basename(path)[:-len('.mat')]
        rule = next((v for k, v in recipe.MATERIALS if re.fullmatch(k, name)), None)
        if rule is None:
            fail('no MATERIALS rule for %s.mat' % name)
        text = open(path).read()
        blocks = list(am.BLOCK.finditer(text))
        if len(blocks) != 1:
            fail('%s.mat has %d blocks' % (name, len(blocks)))
        body = blocks[0].group(1)
        vals = am.block_values(body)
        base = os.path.basename(vals['diffusemap'])
        for key, suffix in (('normalmap', '_norm'), ('specularmap', '_spec')):
            shared = rule.get(key)
            # A tinted texture (brushed_alloy_ccb24c) takes its untinted one's maps by name.
            if shared and shared != base:
                if not am.find_image(directory, shared + suffix):
                    fail('%s.mat: no %s%s' % (name, shared, suffix))
                body = am.set_key(body, key, 'aircraft/%s/%s%s' % (recipe.AIRCRAFT, shared, suffix))
        # Roughness scales the normal map's slopes; with none, the material is flat whatever it says.
        has_normal = am.find_image(directory, base + '_norm') or 'normalmap' in am.block_values(body)
        rough = rule.get('roughness', getattr(recipe, 'ROUGHNESS', 1.0)) if has_normal else 0.0
        body = am.set_key(body, 'roughness', am.fmt(rough))
        body = am.set_key(body, 'hardness', am.fmt(rule['hardness']))
        body = am.set_key(body, 'specularity', am.fmt(rule['specularity']))
        out = text[:blocks[0].start(1)] + body + text[blocks[0].end(1):]
        if out != text:
            open(path, 'w').write(out)
        record.setdefault('materials', {})[name] = dict({k: rule[k] for k in ('hardness', 'specularity')},
                                                        roughness=rough)


# ---------------------------------------------------------------------------------------------
# Splits


def paint(rgb, split, w, h):
    """Fill a split's rectangle (texels of the skin at its shipped size) with its finish: one colour,
    a little uneven, as paint is; or, with `copy`, another rectangle of the same skin resized into it,
    such as the wood its faces sampled before they were split."""
    x0, y0, x1, y1 = split['rect']
    if 'copy' in split:
        cx0, cy0, cx1, cy1 = split['copy']
        patch = rgb[cy0:cy1, cx0:cx1]
        zoom = ((y1 - y0) / patch.shape[0], (x1 - x0) / patch.shape[1], 1)
        rgb[y0:y1, x0:x1] = np.clip(ndimage.zoom(patch, zoom, order=1)[:y1 - y0, :x1 - x0], 0, 1)
        return
    rng = np.random.default_rng(3)
    noise = ndimage.gaussian_filter(rng.normal(size=(y1 - y0, x1 - x0)).astype(np.float32), 3)
    noise = noise / max(noise.std(), 1e-6) * split.get('uneven', 0.03)
    colour = np.array(split['colour'], np.float32) / 255
    rgb[y0:y1, x0:x1] = np.clip(colour * (1 + noise[..., None]), 0, 1)


def split_worn(skin, split, h, w):
    """The texels an AC3D skin's split takes its faces from: those of the source objects that its
    `wearing` patterns match, and its rectangles (x0, y0, x1, y1), less every split's rectangle."""
    worn = np.zeros((h, w), bool)
    for p in split['wearing']:
        if isinstance(p, tuple):
            x0, y0, x1, y1 = p
            worn[y0:y1, x0:x1] = True
        else:
            worn |= skin.objects(p)
    for done in skin.splits:
        x0, y0, x1, y1 = done['rect']
        worn[y0:y1, x0:x1] = False
    return worn


def face_tests(P, N):
    """Each face's centre and facing, as model_parts' tests take them."""
    c = P.mean(1)
    n = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-300)
    return ({'x': c[:, 0], 'y': c[:, 1], 'z': c[:, 2]}, {'x': n[:, 0], 'y': n[:, 1], 'z': n[:, 2]})


def cmd_split(recipe):
    """Give parts that share texels with others (a palette's struts, sampling the wings' lozenge) texels
    of their own: each split in SPLITS moves the UVs of the faces its test selects, of those that sit
    on the texels of the parts it names, into its rectangle of free texels, keeping their layout, and
    paints the rectangle with its finish. The OBJs and the shipped diffuse map are rewritten; a
    second run finds nothing left to move."""
    directory = os.path.abspath(aircraft_dir(recipe))
    objs = [o for o in sorted(glob.glob(os.path.join(directory, '*.obj'))) if os.path.basename(o) not in ('pilot.obj', 'crew.obj')]
    for split in recipe.SPLITS:
        spec = recipe.SKINS[split['skin']]
        material = spec['material']
        path = am.find_image(directory, split['skin'])
        w, h = Image.open(path).size
        faces = load_faces(directory)
        f = faces[material]
        if 'parts' in spec:
            parts = model_parts(f, spec['parts'])
            worn = np.zeros((h, w), bool)
            for p in split['wearing']:
                worn |= draw_mask(parts[p], w, h)
            # Texels a split already gave its parts are theirs: never moved again.
            for done in recipe.SPLITS:
                if done['skin'] == split['skin']:
                    x0, y0, x1, y1 = done['rect']
                    worn[y0:y1, x0:x1] = False
        else:
            # An AC3D source names its parts: `wearing` is a list of patterns of its objects' paths.
            worn = Skin(recipe, split['skin'], w, h, faces).worn[split['name']]

        def selected(P, N, T):
            Pd, Nd = face_tests(P, N)
            uv = T.mean(1)
            uv = uv - np.floor(uv)
            px = np.clip((uv[:, 0] * w).astype(int), 0, w - 1)
            py = np.clip(((1 - uv[:, 1]) * h).astype(int), 0, h - 1)
            return run_test(split['test'], Pd, Nd, P) & worn[py, px]

        sel = selected(f.P, f.N, f.T)
        if not sel.any():
            print('%s: nothing left to move' % split['name'])
            continue
        # The rectangle must be free of every other face's texels.
        x0, y0, x1, y1 = split['rect']
        others = draw_mask([tuple(map(tuple, t)) for t in f.T[~sel]], w, h)
        if others[y0:y1, x0:x1].any():
            fail('%s: the rectangle %s is not free' % (split['name'], split['rect']))
        uv = f.T[sel].reshape(-1, 2)
        lo, hi = uv.min(0), uv.max(0)
        margin = 4
        ru = (x1 - x0 - 2 * margin) / w
        rv = (y1 - y0 - 2 * margin) / h
        scale = min(ru / max(hi[0] - lo[0], 1e-9), rv / max(hi[1] - lo[1], 1e-9))
        origin = np.array([(x0 + margin) / w, 1 - (y1 - margin) / h])

        def moved(t):
            return origin + (np.asarray(t) - lo) * scale

        total = 0
        for obj in objs:
            total += move_uvs(obj, material, selected, moved)
        print('%s: %d faces moved into %s, %.2f of their texel density' % (split['name'], total, split['rect'],
                                                                            scale))
        img = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255
        paint(img, split, w, h)
        am.save_jpeg(Image.fromarray(np.round(img * 255).astype(np.uint8), 'RGB'), path)


def move_uvs(path, material, selected, moved):
    """Rewrite the OBJ's faces of `material` that `selected` (P, N, T arrays) picks, each taking new
    texture coordinates `moved` gives, written after the file's last vt line. Returns the count."""
    lines = open(path).read().split('\n')
    v, vt, cur, rows = [], [], None, []
    for i, line in enumerate(lines):
        if line.startswith('v '):
            v.append([float(a) for a in line.split()[1:4]])
        elif line.startswith('vt '):
            vt.append([float(a) for a in line.split()[1:3]])
        elif line.startswith('usemtl '):
            cur = line.split()[1].strip()
        elif line.startswith('f ') and cur == material:
            rows.append(i)
    if not rows:
        return 0
    V, VT = np.array(v), np.array(vt)
    idx = [[tok.split('/') for tok in lines[i].split()[1:]] for i in rows]
    if any(len(t) != 3 for t in idx):
        fail('%s: a face of %s is not a triangle' % (path, material))
    vi = np.array([[int(a[0]) - 1 for a in t] for t in idx])
    ti = np.array([[int(a[1]) - 1 for a in t] for t in idx])
    P, T = V[vi], VT[ti]
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    sel = selected(P, N, T)
    if not sel.any():
        return 0
    new, extra = {}, []
    for k in np.nonzero(sel)[0]:
        toks = idx[k]
        for j in range(3):
            old = ti[k, j]
            if old not in new:
                new[old] = len(VT) + len(extra) + 1
                extra.append(moved(VT[old]))
            toks[j][1] = str(new[old])
        lines[rows[k]] = 'f ' + ' '.join('/'.join(t) for t in toks)
    last_vt = max(i for i, line in enumerate(lines) if line.startswith('vt '))
    lines[last_vt + 1:last_vt + 1] = ['vt %.6f %.6f' % (a, b) for a, b in extra]
    open(path, 'w').write('\n'.join(lines))
    return int(sel.sum())


def cmd_build(recipe):
    directory = os.path.abspath(aircraft_dir(recipe))
    record = {}
    faces = load_faces(directory)
    for name in recipe.SKINS:
        build_skin(recipe, name, directory, faces, record)
    for name, spec in getattr(recipe, 'TEXTURES', {}).items():
        build_texture(recipe, name, spec, directory, record)
    for name, value in getattr(recipe, 'UNIFORM', {}).items():
        build_uniform(name, value, directory, record)
    write_mats(recipe, directory, record)
    with open(os.path.join(directory, SIDECAR), 'w') as f:
        json.dump(record, f, indent=1, sort_keys=True)
        f.write('\n')


def cmd_mats(recipe):
    """Only the .mat values, as build writes them, and their record: for a change of MATERIALS or
    ROUGHNESS, which needs no map remade."""
    directory = os.path.abspath(aircraft_dir(recipe))
    path = os.path.join(directory, SIDECAR)
    record = json.load(open(path)) if os.path.exists(path) else {}
    record.pop('materials', None)
    write_mats(recipe, directory, record)
    with open(path, 'w') as f:
        json.dump(record, f, indent=1, sort_keys=True)
        f.write('\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('labels', help="draw each skin's classes, to check by eye")
    p.add_argument('recipe')
    p.add_argument('out_dir')
    p = sub.add_parser('build', help='write the normal and specular maps and the .mat values')
    p.add_argument('recipe')
    p = sub.add_parser('split', help='give the parts SPLITS names texels of their own, in the OBJs')
    p.add_argument('recipe')
    p = sub.add_parser('mats', help='write only the .mat values (MATERIALS, ROUGHNESS)')
    p.add_argument('recipe')
    args = ap.parse_args()
    recipe = load_recipe(args.recipe)
    if args.cmd == 'labels':
        cmd_labels(recipe, args.out_dir)
    elif args.cmd == 'split':
        cmd_split(recipe)
    elif args.cmd == 'mats':
        cmd_mats(recipe)
    else:
        cmd_build(recipe)


if __name__ == '__main__':
    main()
