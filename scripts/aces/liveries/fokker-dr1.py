"""The Fokker Dr.I's liveries: see aclivery.py. The default is the model's own: a red upper wing, tail,
cowling and wheels, the rest of the upper surfaces and the forward fuselage olive, the undersides pale
blue. The parts that share texels limit what a livery can paint apart (LIVERIES.md, section 2): the
cowling's front ring is the wheel covers' disc, and the struts are one strip."""
import numpy as np
from PIL import Image, ImageDraw

AIRCRAFT = 'fokker-dr1'

# The skin's own paints, as the shipped diffuse has them.
# STRUTS is the undercarriage legs' strip. The interplane and cabane struts' is a green of its own, not
# OLIVE, and the forward fuselage's panels are a darker, streaked olive than the wings': DARK_OLIVE,
# which lies beyond the 25 degrees of hue that a recolour of OLIVE takes.
RED, OLIVE, DARK_OLIVE = (184, 40, 38), (89, 107, 77), (46, 61, 49)
BLUE, STRUTS = (185, 214, 218), (169, 199, 196)
# The factory finish, olive-brown streaked over tan, as the National Warplane Museum's Dr.I wears it:
# FACTORY for the surfaces the default paints olive or red, FACTORY_DARK for the fuselage's dark panels.
# The three liveries that wear the finish (factory, lothar, voss) all take these.
FACTORY, FACTORY_DARK = (146, 116, 68), (100, 76, 42)
# A livery's.
WHITE, YELLOW, CREAM = (232, 230, 222), (222, 182, 40), (236, 232, 214)
JET = (40, 38, 40)                      # Jacobs's black
WHITE_CROSS = (240, 238, 230)
BLAU = (52, 102, 186)                   # Jasta 26's and Jasta 18's blue
PALE = (212, 221, 218)                  # their pale grey-white
HULL = r'/fuselage/hull$'
GAUGES = r'^(entzundung|benzin|hohe|umlaufe|uhr|kompass|geschwindigkeit|propulsion)/'


TAIL = r'/(hstab|left_elevator|right_elevator)$'


def under(P, N):
    return N['y'] < -0.5


def above(P, N):
    return N['y'] >= -0.5

# The tailplane's and elevators' tops and undersides share their texels: they take one paint, the
# tops'. A step that paints the undersides leaves them out.


def rudder(P, N):
    # The rudder behind the fuselage's end, and above it.
    return (P['x'] < -2.2) | (P['y'] > 0.4)


def aft(P, N):
    # The fuselage aft of the cockpit, where the model's own paint turns from olive to red.
    return P['x'] < -0.05


def sides(P, N):
    return np.abs(N['z']) > 0.7


def cowl(P, N):
    # The cowling's barrel, ahead of the fuselage; not the upper wing's leading edge above it, nor the
    # wheels below, which share its front ring.
    return (P['x'] > 2.3) & (np.abs(P['y']) < 0.75) & (np.abs(P['z']) < 0.9)


def voss_face(P, N):
    """Werner Voss's face on the cowling of F.I 103/17, broadly as the photographs show it: an eye
    and its brow high on either side of the barrel, and a moustache's curl below each. The barrel's
    front ring is the wheel covers' disc, so nothing is drawn there."""
    theta = np.degrees(np.arctan2(P['z'], P['y']))             # 0 at the top, + toward the left
    x = P['x']
    colour = np.zeros(x.shape + (3,), np.float32)
    cover = np.zeros(x.shape, np.float32)
    black, white = (0.04, 0.04, 0.04), (0.96, 0.95, 0.9)
    for side in (-1, 1):
        t = side * theta                                          # this side's angle from the top
        eye = ((t - 34) / 13.0) ** 2 + ((x - 2.62) / 0.065) ** 2 < 1
        pupil = ((t - 34) / 6.0) ** 2 + ((x - 2.625) / 0.032) ** 2 < 1
        ring = np.hypot((t - 34) / 21.0, (x - 2.60) / 0.10)
        brow = (np.abs(ring - 1.0) < 0.13) & (t < 34) & (x > 2.56)
        tache_t = 50 + 45 * np.clip((2.73 - x) / 0.16, 0, 1)      # it curls down and back
        tache = (np.abs(t - tache_t) < 6.0 * (1.0 - 0.6 * np.clip((2.73 - x) / 0.16, 0, 1))) & (x > 2.57) & (x < 2.74)
        for m, c in ((eye, white), (pupil, black), (brow, black), (tache, black)):
            colour[m] = c
            cover[m] = 1
    return colour, cover




def olive_region(X, Y):
    """The fuselage's panels in the skin, with their padding (the left side's, the right's and the top
    deck's): the places the second, greyer match may take, which are clear of the black crosses."""
    def box(x0, y0, x1, y1):
        return (X >= x0) & (X < x1) & (Y >= y0) & (Y < y1)
    return box(240, 1075, 740, 1245) | box(650, 1330, 1100, 1490) | box(1190, 1660, 1600, 1880)


def panels(to, where=None, **kw):
    """The fuselage's dark streaked olive panels (and its lighter olive), repainted `to`. A second,
    greyer match takes the streaks' darkest, least saturated texels. With no `where` they take the
    padding about the panels too, which the fuselage's faces do not use."""
    sel = dict(parts=HULL, where=where) if where else dict(texels=olive_region, not_parts=GAUGES)
    first = dict(sel, texels=lambda X, Y: (Y >= 1040) & (X >= 125) & ~((X >= 1180) & (Y < 1640))) if not where else sel
    return [dict(op='recolour', **{'from': DARK_OLIVE}, tol=55, to=to, **first, **kw),
            dict(op='recolour', **{'from': (46, 52, 46)}, tol=70, to=to, **sel, **kw)]


# The interplane and cabane struts' strip (x 1228-1270, y 1136-1377 of the 2048 px skin) and the legs'
# (x 1186-1227) are painted flat, with a margin of padding that mipmaps reach: a recolour left the
# struts' green at their edges and corners.
def legs_strip(X, Y):
    return (X >= 1182) & (X <= 1227) & (Y >= 1132) & (Y <= 1381)


def struts_strip(X, Y):
    return (X >= 1228) & (X <= 1272) & (Y >= 1132) & (Y <= 1381)


def struts(to, legs=None):
    """The struts' strip painted `to`, and the legs' `legs` (they keep the default's if None); as one
    fill where they are the same, so that no seam lies between them."""
    if legs == to:
        return [dict(op='fill', to=to, texels=lambda X, Y: legs_strip(X, Y) | struts_strip(X, Y), contrast=0.2)]
    out = [dict(op='fill', to=to, texels=struts_strip, contrast=0.2)]
    if legs:
        out.append(dict(op='fill', to=legs, texels=legs_strip, contrast=0.2))
    return out


def bare_metal(to):
    """The engine cover, wing mount and skid plate, bare aluminium in the default, painted `to`."""
    return [dict(op='fill', to=to, parts=r'/metal/(engine_cover|wing_mount|engine_skitplate)$')]


def jasta26_x(P, N):
    """The black X in the white band of Jasta 26's fuselage, on either side."""
    u, v = P['x'] - 0.70, P['y'] - 0.0
    a = np.abs(u * 0.45 - v * 0.25) / np.hypot(0.45, 0.25)
    b = np.abs(u * 0.45 + v * 0.25) / np.hypot(0.45, 0.25)
    on = ((a < 0.05) | (b < 0.05)) & (np.abs(v) < 0.46) & (np.abs(u) < 0.30) & (np.abs(N['z']) > 0.7)
    colour = np.zeros(on.shape + (3,), np.float32)
    colour[on] = (0.03, 0.03, 0.04)
    return colour, on.astype(np.float32)


def dove_picture():
    """A white bird in flight, nose-left, after the profile of Jasta 18's: the far wing raised forward, the
    near wing swept up and back, a round head with its beak, a body, a fanned tail and a trailing foot.
    Drawn at four times its size and reduced, for smooth edges."""
    k = 4
    im = Image.new('RGBA', (330 * k, 265 * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    white = (244, 243, 238, 255)

    def poly(points, close=True):
        d.polygon([((x - 188) * k, (y - 90) * k) for x, y in points], fill=white)
    poly([(195, 128), (232, 128), (262, 158), (300, 200), (292, 228), (250, 205)])             # far wing
    poly([(292, 205), (330, 168), (385, 128), (450, 108), (512, 96), (488, 124), (470, 150),
          (450, 168), (432, 200), (392, 232), (352, 262)])                                       # near wing
    poly([(250, 232), (285, 214), (332, 218), (385, 250), (410, 290), (395, 312), (350, 290),
          (300, 268), (262, 252)])                                                               # body
    d.ellipse([(238 - 188) * k, (222 - 90) * k, (284 - 188) * k, (262 - 90) * k], fill=white)  # head
    poly([(246, 236), (212, 240), (244, 250)])                                                   # beak
    poly([(385, 255), (440, 240), (498, 222), (492, 236), (500, 252), (486, 266), (500, 282),
          (460, 288), (430, 298), (410, 300)])                                                   # fanned tail
    d.line([((330 - 188) * k, (345 - 90) * k), ((405 - 188) * k, (318 - 90) * k)], fill=white, width=5 * k)
    return im


DOVE = dove_picture()


def stamp(image, x0, x1, y0, y1, P, N):
    """An RGBA picture laid on both sides of the fuselage between x0 (aft) and x1 (nose), y0 (low) and y1
    (high), its left end toward the nose. Returns its colour and coverage."""
    a = np.asarray(image, np.float32) / 255
    h, w = a.shape[:2]
    t = (x1 - P['x']) / (x1 - x0)                 # the nose end first, on either side: a bird faces forward
    col = np.clip((t * (w - 1)).round().astype(int), 0, w - 1)
    row = np.clip(((y1 - P['y']) / (y1 - y0) * (h - 1)).round().astype(int), 0, h - 1)
    inside = (t >= 0) & (t <= 1) & (P['y'] >= y0) & (P['y'] <= y1) & (np.abs(N['z']) > 0.7)
    px = a[row, col]
    return px[..., :3], np.where(inside, px[..., 3], 0.0).astype(np.float32)


def dove(P, N):
    return stamp(DOVE, 0.10, 0.95, -0.22, 0.44, P, N)


def jacobs_cross(P, N):
    """Jacobs's fuselage cross on either side: a crisp white cross (about 0.5 m, its arms 0.15 wide) over a black
    field that covers the old black cross and its white border, with smooth edges."""
    cx, cy, half, arm, field = -0.69, 0.045, 0.255, 0.075, 0.34
    u, v = P['x'] - cx, P['y'] - cy
    soft = 0.004

    def inside(d):
        return np.clip(0.5 + d / soft, 0, 1)
    box = np.minimum(inside(field - np.abs(u)), inside(field - np.abs(v)))
    bars = np.maximum(np.minimum(inside(half - np.abs(u)), inside(arm - np.abs(v))),
                      np.minimum(inside(arm - np.abs(u)), inside(half - np.abs(v))))
    side = (np.abs(N['z']) > 0.7).astype(np.float32)
    cover = np.where(bars > 0.0, 1.0, box) * side
    colour = np.array(JET, np.float32) / 255 * (1 - bars[..., None]) + np.array(WHITE_CROSS, np.float32) / 255 * bars[..., None]
    return colour, cover.astype(np.float32)


def band(lo, hi):
    return lambda P, N: (P['x'] >= lo) & (P['x'] < hi)


ABOUT = {
    'factory': "A Dr.I as Fokker delivered it in early 1918: olive-brown streaked over tan on the upper surfaces and "
               "sides, pale blue below, white cross fields and rudder.",
    'richthofen': "Manfred von Richthofen's 425/17, all red, with a white rudder.",
    'lothar': "Lothar von Richthofen's 454/17, March 1918: factory finish and pale blue, Jasta 11's red cowling, "
              "struts, legs and wheels, his yellow tail, the cross fields olive-brown.",
    'voss': "Werner Voss's F.I 103/17, September 1917: factory finish and pale blue, a yellow cowling with a face "
            "(and yellow wheel covers, which share its front ring).",
    'jacobs': "Josef Jacobs's Dr.I of Jasta 7, 1918: all black, with white crosses on the fuselage and a white rudder.",
    'jasta26': "A Dr.I of Jasta 26, 1918: black fuselage with white bands, a white X and the cross, a blue cowling, "
               "upper surfaces, struts and wheels, a pale tail.",
    'jasta18': "A Dr.I of Jasta 18, 1918: blue to the cockpit with a white dove, pale grey-white aft, blue upper "
               "surfaces, struts and wheels.",
}

# What the three factory finishes share: the default's red and olive become the factory's, its dark
# fuselage panels the darker, the undersides pale blue, the rudder white.
def factory_finish():
    return [
        dict(op='recolour', **{'from': RED}, to=FACTORY),
        dict(op='recolour', **{'from': OLIVE}, to=FACTORY),
        *panels(FACTORY_DARK),
        dict(op='recolour', **{'from': RED}, to=BLUE, parts=r'_bottom$|/fuselage/hull$', where=under),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
    ]




def airframe(livery):
    """A livery's steps with the instruments' dials, which no livery changes, left out of any that names
    no part and no texels."""
    return {skin: [dict(st, not_parts=GAUGES) if 'parts' not in st and 'texels' not in st else st for st in steps]
            for skin, steps in livery.items()}


_LIVERIES = {
    'factory': {'dr1': factory_finish() + struts(STRUTS) + [
        dict(op='field', to=WHITE, parts=HULL, where=lambda P, N: aft(P, N) & sides(P, N)),
    ]},
    'richthofen': {'dr1': [
        dict(op='recolour', **{'from': OLIVE}, to=RED),
        *panels(RED, contrast=0.5),
        dict(op='recolour', **{'from': BLUE}, to=RED),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
    ] + bare_metal(RED) + struts(RED, legs=RED)},
    'lothar': {'dr1': factory_finish() + [
        # Jasta 11's red: the cowling, the wheel covers, the struts and the legs.
        dict(op='recolour', **{'from': RED}, to=RED, where=cowl),
        dict(op='recolour', **{'from': RED}, to=RED, parts=r'/disk_[lr][io]$'),
    ] + struts(RED, legs=RED) + [
        # His yellow: the fuselage aft of the cockpit, all round, and the tail.
        dict(op='recolour', **{'from': RED}, to=YELLOW, parts=HULL, where=aft),
        dict(op='recolour', **{'from': RED}, to=YELLOW, parts=r'/(hstab|left_elevator|right_elevator|rudder)$'),
        dict(op='field', to=FACTORY, parts=r'/fuselage/(hull|rudder)$', where=lambda P, N: (aft(P, N) & sides(P, N)) | rudder(P, N)),
    ]},
    'voss': {'dr1': factory_finish() + struts(STRUTS) + [
        dict(op='field', to=WHITE, parts=HULL, where=lambda P, N: aft(P, N) & sides(P, N)),
        dict(op='recolour', **{'from': RED}, to=YELLOW, where=cowl),
        # The cowling's front ring is the wheel covers' disc: yellow, so the wheel covers are too.
        dict(op='recolour', **{'from': RED}, to=YELLOW, parts=r'/disk_[lr][io]$'),
        dict(op='draw', draw=voss_face, where=cowl),
    ]},
    'jacobs': {'dr1': [
        dict(op='recolour', **{'from': RED}, to=JET),
        dict(op='recolour', **{'from': OLIVE}, to=JET),
        *panels(JET),
        dict(op='recolour', **{'from': BLUE}, to=JET),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
        # White crosses on black: drawn crisp over a black field that covers each old cross and its border.
        dict(op='draw', draw=jacobs_cross, parts=HULL, where=lambda P, N: aft(P, N) & sides(P, N)),
    ] + bare_metal(JET) + struts(JET, legs=JET)},
    'jasta26': {'dr1': [
        dict(op='recolour', **{'from': RED}, to=BLAU),
        dict(op='recolour', **{'from': OLIVE}, to=BLAU),
        *panels(JET),
        # The fuselage's bands, from the nose: black, the white X, black, the white cross, black, pale.
        dict(op='recolour', **{'from': RED}, to=JET, parts=HULL, where=band(-1.80, 2.47)),
        *panels(JET, where=band(-1.80, 2.47)),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=HULL, where=band(0.30, 1.11)),
        *panels(WHITE, where=band(0.30, 1.11)),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=HULL, where=band(-1.14, -0.40)),
        dict(op='recolour', **{'from': RED}, to=PALE, parts=HULL, where=band(-9.0, -1.80)),
        dict(op='recolour', **{'from': RED}, to=PALE, parts=r'/(hstab|left_elevator|right_elevator)$'),
        dict(op='recolour', **{'from': RED}, to=BLUE, parts=r'_bottom$|/fuselage/hull$', where=under),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
        dict(op='field', to=WHITE, parts=HULL, where=lambda P, N: band(-1.14, -0.40)(P, N) & sides(P, N)),
        dict(op='draw', draw=jasta26_x, parts=HULL, where=sides),
    ] + struts(BLAU, legs=BLAU)},
    'jasta18': {'dr1': [
        dict(op='recolour', **{'from': RED}, to=BLAU),
        dict(op='recolour', **{'from': OLIVE}, to=BLAU),
        *panels(BLAU),
        dict(op='recolour', **{'from': RED}, to=PALE, parts=HULL, where=aft),
        dict(op='recolour', **{'from': RED}, to=PALE, parts=r'/(hstab|left_elevator|right_elevator)$'),
        dict(op='recolour', **{'from': RED}, to=BLUE, parts=r'_bottom$|/fuselage/hull$', where=under),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
        dict(op='draw', draw=dove, parts=HULL, where=sides),
    ] + struts(BLAU, legs=BLAU)},
}

LIVERIES = {name: airframe(skins) for name, skins in _LIVERIES.items()}
