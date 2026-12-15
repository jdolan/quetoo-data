"""The Nieuport 17's liveries: see aclivery.py. The default is an Italian one: a silver-grey fuselage with
Francesco Baracca's black prancing horse on each side, a green, white and red rudder numbered N 2614, and
no roundels on its wings."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
import marks

AIRCRAFT = 'nieuport-17'
SERIF = '/System/Library/Fonts/Supplemental/Times New Roman.ttf'
HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(HERE, '..', '..', '..', 'target', 'aces', 'models', 'aircraft', AIRCRAFT)

BLUE, WHITE, RED = (35, 50, 120), (232, 230, 224), (198, 40, 40)
GREY = (182, 182, 180)                             # the wings' linen
GREEN = (9, 69, 30)                                # the default rudder's, in its texture


def heart_mask(w, h, S):
    """A heart's mask at S times (w, h): two round lobes and a point, in a unit box (y up)."""
    m = Image.new('L', (w * S, h * S), 0)
    d = ImageDraw.Draw(m)
    r = 0.265
    tip = np.array([0.5, 0.0])
    pts = [tip]
    for sgn in (-1, 1):
        c = np.array([0.5 + sgn * 0.235, 0.69])
        d.ellipse([(c[0] - r) * w * S, (1 - c[1] - r) * h * S, (c[0] + r) * w * S, (1 - c[1] + r) * h * S], fill=255)
        v = c - tip
        D = np.hypot(*v)
        ang = np.arccos(r / D)                       # the tangent point's angle at the circle's centre
        base = np.arctan2(-v[1], -v[0])
        t = c + r * np.array([np.cos(base + sgn * ang), np.sin(base + sgn * ang)])
        pts.append(t)
    pts.insert(2, np.array([0.5, 0.74]))
    d.polygon([(x * w * S, (1 - y) * h * S) for x, y in [pts[0], pts[1], pts[2], pts[3]]], fill=255)
    return m


def emblem_picture(w=720, h=800):
    """Nungesser's emblem: a black heart with a white border, and in it a coffin between two candles over a
    skull and crossed bones, all white."""
    from PIL import ImageFilter
    white, black = (240, 238, 232), (12, 12, 14)
    S = 4
    big = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0))
    outer = heart_mask(w, h, S)
    inner = Image.fromarray(((ndimage.distance_transform_edt(np.asarray(outer) > 127) > 0.045 * w * S) * 255).astype(np.uint8))
    big.paste(white + (255,), mask=outer)
    big.paste(black + (255,), mask=inner)
    d = ImageDraw.Draw(big)

    shift = [0.0]                                                 # the group being drawn is lowered by this

    def P(pts):
        return [(x * w * S, (1 - y + shift[0]) * h * S) for x, y in pts]

    def poly(pts, fill):
        d.polygon(P(pts), fill=fill + (255,))

    def ellipse(cx, cy, rx, ry, fill):
        d.ellipse([(cx - rx) * w * S, (1 - cy - ry + shift[0]) * h * S, (cx + rx) * w * S, (1 - cy + ry + shift[0]) * h * S], fill=fill + (255,))

    def line(a, b, width, fill):
        (x0, y0), (x1, y1) = P([a, b])
        d.line([x0, y0, x1, y1], fill=fill + (255,), width=int(width * w * S))

    shift[0] = 0.035
    for sgn in (-1, 1):                                          # the candles, each in a flared stick
        cx = 0.5 + sgn * 0.29
        poly([(cx - 0.020, 0.52), (cx + 0.020, 0.52), (cx + 0.018, 0.80), (cx - 0.018, 0.80)], white)
        poly([(cx - 0.038, 0.45), (cx + 0.038, 0.45), (cx + 0.028, 0.49), (cx + 0.020, 0.52), (cx - 0.020, 0.52),
              (cx - 0.028, 0.49)], white)
        poly([(cx - 0.028, 0.49), (cx + 0.028, 0.49), (cx + 0.024, 0.475), (cx - 0.024, 0.475)], black)
        poly([(cx, 0.885), (cx + 0.026, 0.83), (cx + 0.014, 0.805), (cx - 0.014, 0.805), (cx - 0.026, 0.83)], white)
    # The coffin: a hexagonal lid with a black cross, in a thin black line inside its white edge.
    coffin = [(0.31, 0.705), (0.38, 0.79), (0.62, 0.79), (0.69, 0.705), (0.62, 0.62), (0.38, 0.62)]
    shift[0] = 0.05
    poly(coffin, white)
    cy = 0.705
    d.line(P([(0.5 + (x - 0.5) * 0.86, cy + (y - cy) * 0.78) for x, y in coffin + coffin[:1]]), fill=black + (255,),
           width=int(0.007 * w * S), joint='curve')
    poly([(0.491, 0.645), (0.509, 0.645), (0.509, 0.765), (0.491, 0.765)], black)
    poly([(0.45, 0.715), (0.55, 0.715), (0.55, 0.733), (0.45, 0.733)], black)
    shift[0] = 0.085
    # The crossed bones, each with a pair of knobs at its ends, then the skull over them.
    for a, b in (((0.405, 0.43), (0.595, 0.315)), ((0.405, 0.315), (0.595, 0.43))):
        line(a, b, 0.030, white)
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = np.hypot(dx, dy)
        for (ex, ey), away in ((a, -1), (b, 1)):
            for k in (-1, 1):
                ox, oy = -dy / n * 0.020 * k, dx / n * 0.020 * k
                ellipse(ex + ox + away * dx / n * 0.008, ey + oy + away * dy / n * 0.008, 0.021, 0.021, white)
    ellipse(0.5, 0.50, 0.121, 0.111, black)                         # a black edge about the skull
    poly([(0.42, 0.468), (0.58, 0.468), (0.562, 0.378), (0.438, 0.378)], black)
    ellipse(0.5, 0.50, 0.108, 0.098, white)                         # cranium
    poly([(0.43, 0.455), (0.57, 0.455), (0.553, 0.39), (0.447, 0.39)], white)      # jaw
    for ex in (0.458, 0.542):
        ellipse(ex, 0.51, 0.029, 0.032, black)
    poly([(0.5, 0.478), (0.487, 0.447), (0.513, 0.447)], black)
    for k in range(5):                                             # teeth
        x = 0.466 + 0.017 * k
        line((x, 0.39), (x, 0.43), 0.0042, black)
    line((0.44, 0.43), (0.56, 0.43), 0.0042, black)
    return big.resize((w, h), Image.LANCZOS)


EMBLEM = emblem_picture()


def emblem(P, N):
    """On each side of the fuselage, where the horse was, 0.50 m wide."""
    w = 0.50
    h = w * EMBLEM.height / EMBLEM.width
    return marks.side(EMBLEM, 0.16 - w / 2, 0.16 + w / 2, 0.19 - h / 2, 0.19 + h / 2, P, N)


def horses(X, Y):
    """The texels of the default's black horses, and a margin about each, from the shipped texture."""
    rgb = np.asarray(Image.open(os.path.join(SHIPPED, 'fuso.jpg')).convert('RGB'), np.float32) / 255
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    box = np.zeros(lum.shape, bool)
    box[100:440, 960:1230] = True
    box[700:1040, 960:1230] = True
    return ndimage.binary_dilation(box & (lum < 0.55), iterations=18)


def digits_picture():
    return marks.lettering('1895', 400, SERIF, colour=(78, 78, 84, 255))


DIGITS = digits_picture()


def rudder_digits(P, N):
    """The serial's digits on each side of the rudder, 0.31 m wide, where the Italian 2614 was."""
    w = 0.31
    h = w * DIGITS.height / DIGITS.width
    return marks.side(DIGITS, -2.55 - w / 2, -2.55 + w / 2, 0.875 - h / 2, 0.875 + h / 2, P, N)


def roundel(P, N, centres, radius, top):
    d = np.full(P['x'].shape, 9.0, np.float32)
    for cx, cz in centres:
        d = np.minimum(d, np.hypot(P['x'] - cx, P['z'] - cz))
    facing = (N['y'] > 0.7) if top else (N['y'] < -0.7)
    items = [(marks.colours(rgb, d.shape), np.where(facing, marks.cover(radius * k - d), 0).astype(np.float32))
             for k, rgb in ((1.0, RED), (0.66, WHITE), (0.33, BLUE))]
    return marks.layers(*items)


def upper_roundels(P, N):
    return roundel(P, N, [(1.69, 2.35), (1.69, -2.35)], 0.45, True)


def lower_roundels(P, N):
    return roundel(P, N, [(1.26, 2.2), (1.26, -2.2)], 0.32, False)


def box(*rects):
    return lambda X, Y: np.any([(X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) for x0, y0, x1, y1 in rects], axis=0)


ABOUT = {
    'nungesser': "Charles Nungesser's Nieuport 17 N1895 of the French escadrille N65, 1916: the silver machine with "
                 "the black heart, skull, coffin and candles on each side, and the French roundels and rudder.",
}

LIVERIES = {
    'nungesser': {
        'fuso': [
            dict(op='patch', texels=horses, offset=(260, 13), soften=15, dark=0.5),
            dict(op='draw', draw=emblem, parts=r'^fuselage$'),
            # the rudder: the Italian green becomes the French blue, and its serial N 1895
            dict(op='fill', to=BLUE, texels=box((1470, 1490, 1570, 1790), (1750, 1490, 1850, 1790)),
                 contrast=0.9),
            dict(op='fill', to=RED, texels=box((1659, 1490, 1760, 1790), (1938, 1490, 2048, 1790)),
                 contrast=0.9),
            dict(op='erase', texels=box((1577, 1590, 1658, 1626), (1851, 1590, 1934, 1627)), soften=9),
            dict(op='draw', draw=rudder_digits, parts=r'^rudder$'),
        ],
        'ali': [
            # the Italian wings' green and red undersides' tips, as the grey of the rest
            dict(op='recolour', **{'from': GREEN}, to=GREY, texels=box((0, 0, 560, 800), (1490, 0, 2048, 800)), contrast=0.5),
            dict(op='recolour', **{'from': (168, 42, 32)}, to=GREY, texels=box((0, 0, 560, 800), (1490, 0, 2048, 800)),
                 contrast=0.5),
            dict(op='draw', draw=upper_roundels, parts=r'^upper wing$'),
            dict(op='draw', draw=lower_roundels, parts=r'^lower wing$'),
        ],
    },
}
