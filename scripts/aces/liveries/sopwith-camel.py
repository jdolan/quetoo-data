"""The Sopwith Camel's liveries: see aclivery.py. The default is an RFC one, a dark green fuselage with a
roundel, B | and | letter bars and the serial F6314, a white cowl, and a tricolour rudder."""
import os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import marks

AIRCRAFT = 'sopwith-camel'
SANS = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(HERE, '..', '..', '..', 'target', 'aces', 'models', 'aircraft', AIRCRAFT)

BLACK, WHITE, RED = (22, 22, 24), (236, 234, 228), (196, 34, 36)
INK = (24, 24, 26, 255)

PLATE = marks.lettering('B6313', 400, SANS, colour=INK)
RUDDER_B = marks.lettering('B', 400, SANS, colour=INK)
RUDDER_NUMBER = marks.lettering('6313', 400, SANS, colour=INK)


def heart_picture(w=640, h=560):
    """A red heart pierced by a white arrow, which leans toward the tail (to the right as seen from the left)."""
    S = 4
    im = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    pts = [((px + 17) / 34 * 0.86 * w * S + 0.07 * w * S, (1 - (py + 17.5) / 30.5 * 0.86 - 0.07) * h * S)
           for px, py in zip(x, y)]
    d.polygon(pts, fill=RED + (255,))
    white = WHITE + (255,)
    a, b = (0.88 * w * S, 0.10 * h * S), (0.12 * w * S, 0.90 * h * S)      # fletching, head
    d.line([a, b], fill=white, width=int(0.035 * w * S))
    ux, uy = (b[0] - a[0]), (b[1] - a[1])
    n = np.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    tip = (b[0] + ux * 0.04 * w * S, b[1] + uy * 0.04 * w * S)
    d.polygon([tip, (b[0] - uy * 0.06 * w * S, b[1] + ux * 0.06 * w * S), (b[0] + uy * 0.06 * w * S, b[1] - ux * 0.06 * w * S)],
              fill=white)
    for k in (0, 1):                                                      # the fletching's feathers
        o = k * 0.06 * w * S
        base = (a[0] - ux * o, a[1] - uy * o)
        d.polygon([base, (base[0] - ux * 0.05 * w * S - uy * 0.06 * w * S, base[1] - uy * 0.05 * w * S + ux * 0.06 * w * S),
                   (base[0] - ux * 0.0 - uy * 0.06 * w * S + 0.0, base[1] + ux * 0.06 * w * S)], fill=white)
    return im.resize((w, h), Image.LANCZOS)


HEART = heart_picture()


def fin_heart(P, N):
    w = 0.42
    h = w * HEART.height / HEART.width
    return marks.side(HEART, -2.00 - w / 2, -2.00 + w / 2, 0.50 - h / 2, 0.50 + h / 2, P, N)


def stripes(P, N):
    """Four white and three black stripes all round the fuselage ahead of the tail, 0.07 m each."""
    w, x0 = 0.07, -1.15
    items = [(marks.colours(WHITE if k % 2 == 0 else BLACK, P['x'].shape),
              marks.cover(w / 2 - np.abs(P['x'] - (x0 + (k + 0.5) * w))).astype(np.float32)) for k in range(7)]
    return marks.layers(*items)


def forward(P, N):
    return P['x'] > 0.92


def aft(P, N):
    return P['x'] < -1.68


def plate_text(P, N):
    """B6313 in the serial's plate on each side, 0.085 m to a capital."""
    h = 0.085
    w = h * PLATE.width / PLATE.height * 1.0
    return marks.side(PLATE, -1.425 - w / 2, -1.425 + w / 2, 0.125 - h * 1.18 / 2, 0.125 + h * 1.18 / 2, P, N)


def rudder_text(P, N):
    items = []
    for pic, cy, h in ((RUDDER_B, 0.612, 0.125), (RUDDER_NUMBER, 0.427, 0.125)):
        w = h * pic.width / pic.height
        items.append(marks.side(pic, -2.555 - w / 2, -2.555 + w / 2, cy - h / 2, cy + h / 2, P, N))
    return marks.layers(*items)


def boxes(*rects):
    return lambda X, Y: np.any([(X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) for x0, y0, x1, y1 in rects], axis=0)


def painted(rects, bright=True, margin=5, keep_circles=()):
    """The texels of the default's white lettering (or the plate's dark text) in `rects`, with a margin, from the
    shipped texture, leaving what is inside `keep_circles` (cx, cy, r)."""
    def f(X, Y):
        rgb = np.asarray(Image.open(os.path.join(SHIPPED, 'camel_side.jpg')).convert('RGB'), np.float32) / 255
        lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        sat = rgb.max(-1) - rgb.min(-1)
        box = boxes(*rects)(X, Y)
        found = box & ((lum > 0.42) & (sat < 0.2) if bright else (lum < 0.5) & (sat < 0.25))
        found = ndimage.binary_dilation(found, iterations=margin)
        for cx, cy, r in keep_circles:
            found &= np.hypot(X - cx, Y - cy) > r
        return found
    return f


LETTERS = [(675, 1385, 868, 1655), (1140, 1385, 1212, 1655), (878, 1550, 950, 1612),
           (675, 545, 868, 808), (1140, 545, 1212, 808)]
ROUNDELS = [(1003, 1488, 108), (1003, 651, 108)]
PLATES = [(1342, 1452, 1466, 1484), (1342, 599, 1466, 631)]
RUDDER_TEXT = [(1725, 430, 1805, 492), (1685, 484, 1835, 548), (1715, 1280, 1800, 1340), (1685, 1334, 1830, 1398)]

ABOUT = {
    'barker': "William Barker's Sopwith Camel B6313 of 66 Squadron, Italy, 1918: a black cowl and nose, a band of four "
              "white and three black stripes, a black tail with a red heart, B6313 on the fuselage and rudder.",
}

LIVERIES = {
    'barker': {
        'camel_side': [
            # the default's letters, bars and serial painted out
            dict(op='erase', texels=painted(LETTERS, keep_circles=ROUNDELS), soften=11, grain=True),
            dict(op='erase', texels=painted(PLATES, bright=False, margin=3), soften=5),
            dict(op='erase', texels=painted(RUDDER_TEXT, bright=False, margin=3), soften=5),
            # the cowl, white in the texture at its left edge
            dict(op='recolour', **{'from': (230, 230, 230)}, to=BLACK, contrast=0.6, tol=40,
                 texels=boxes((0, 380, 500, 820), (0, 1250, 500, 1650))),
            dict(op='fill', to=BLACK, contrast=0.5, where=forward,
                 parts=r'/(cowl|tank-fuel|fuselage-duct|engine-air-intake|cartridge-chute|fuselage-cover-plate-[PS]|top-deck|fuselage-mid|fuselage-aft)$'),
            dict(op='fill', to=BLACK, contrast=0.5, where=aft, parts=r'/(fuselage-mid|fuselage-aft|tail)$'),
            dict(op='draw', draw=stripes, parts=r'/(fuselage-mid|fuselage-aft)$'),
            dict(op='draw', draw=fin_heart, parts=r'/tail$'),
            dict(op='draw', draw=plate_text, parts=r'/fuselage-aft$'),
            dict(op='draw', draw=rudder_text, parts=r'/rudder-surface$'),
        ],
    },
}


def serial_pictures(serial):
    """The serial's picture for the fuselage's plate, and the rudder's two (its first letter, and its figures)."""
    return (marks.lettering(serial, 400, SANS, colour=INK), marks.lettering(serial[0], 400, SANS, colour=INK),
            marks.lettering(serial[1:], 400, SANS, colour=INK))


def serial_marks(serial):
    plate, letter, figures = serial_pictures(serial)

    def on_plate(P, N):
        h = 0.085
        w = h * plate.width / plate.height
        return marks.side(plate, -1.425 - w / 2, -1.425 + w / 2, 0.125 - h * 1.18 / 2, 0.125 + h * 1.18 / 2, P, N)

    def on_rudder(P, N):
        items = []
        for pic, cy, h in ((letter, 0.612, 0.125), (figures, 0.427, 0.125)):
            w = h * pic.width / pic.height
            items.append(marks.side(pic, -2.555 - w / 2, -2.555 + w / 2, cy - h / 2, cy + h / 2, P, N))
        return marks.layers(*items)
    return on_plate, on_rudder


COWL_PARTS = r'/(cowl|tank-fuel|fuselage-duct|engine-air-intake|cartridge-chute|fuselage-cover-plate-[PS])$'


def painted_out():
    """The default's letters, bars, serial plates and rudder serial painted out (as barker does)."""
    return [dict(op='erase', texels=painted(LETTERS, keep_circles=ROUNDELS), soften=11, grain=True),
            dict(op='erase', texels=painted(PLATES, bright=False, margin=3), soften=5),
            dict(op='erase', texels=painted(RUDDER_TEXT, bright=False, margin=3), soften=5)]


# <<brown>>
BROWN_PLATE, BROWN_RUDDER = serial_marks('B7270')
RED_COWL = (176, 34, 30)
ABOUT['brown'] = ("Roy Brown's Sopwith Camel B7270 of 209 Squadron, April 1918: the default's green with a red cowl, B7270 "
                  "on the fuselage's plate and the rudder.")
LIVERIES['brown'] = {
    'camel_side': painted_out() + [
        dict(op='recolour', **{'from': (230, 230, 230)}, to=RED_COWL, contrast=0.6, tol=40,
             texels=boxes((0, 380, 500, 820), (0, 1250, 500, 1650))),
        dict(op='fill', to=RED_COWL, contrast=0.5, parts=COWL_PARTS),
        dict(op='draw', draw=BROWN_PLATE, parts=r'/fuselage-aft$'),
        dict(op='draw', draw=BROWN_RUDDER, parts=r'/rudder-surface$'),
    ],
}
# <</brown>>

# <<aero148>>
D_PLATE, D_RUDDER = serial_marks('D9516')
PC10 = (66, 82, 66)


def triangle(P, N):
    """The 148th Aero Squadron's white triangle, apex up, aft of the roundel: 0.40 m a side."""
    cx, cy, s = -0.78, -0.02, 0.40
    h = s * 0.866
    x, y = P['x'] - cx, P['y'] - (cy - h / 3)               # the centroid at (cx, cy)
    d1 = y                                                   # the base
    d2 = (h - y) * 0.5 - np.abs(x) * 0.866 + 0.0             # the two sides, as signed distances inside
    d = np.minimum(d1, (h - y) * 0.5 - np.abs(x) * 0.866)
    d = np.minimum(d, (2 * h / 3 - (y - h / 3) * 0 - y) * 0 + d)   # (no further cut)
    ok = np.abs(N['z']) > 0.7
    return marks.colours((236, 234, 228), P['x'].shape), np.where(ok, marks.cover(d), 0).astype(np.float32)


ABOUT['aero148'] = ("A Sopwith Camel of the 148th Aero Squadron, 1918, as photographed at Petit Synthe: the white triangle "
                    "aft of the roundel and the serial D9516, on the default's green with the cowl painted to match.")
LIVERIES['aero148'] = {
    'camel_side': painted_out() + [
        dict(op='recolour', **{'from': (230, 230, 230)}, to=PC10, contrast=0.6, tol=40,
             texels=boxes((0, 380, 500, 820), (0, 1250, 500, 1650))),
        dict(op='fill', to=PC10, contrast=0.5, parts=COWL_PARTS),
        dict(op='draw', draw=triangle, parts=r'/fuselage-aft$'),
        dict(op='draw', draw=D_PLATE, parts=r'/fuselage-aft$'),
        dict(op='draw', draw=D_RUDDER, parts=r'/rudder-surface$'),
    ],
}
# <</aero148>>
