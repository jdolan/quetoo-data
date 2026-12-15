"""The SPAD XIII's liveries: see aclivery.py. The default is an American one of the 94th Aero
Squadron: the French factory's camouflage, American roundels and rudder stripes, the hat in the ring
and the number 1."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import marks, emblems

AIRCRAFT = 'spad-s13'

BLUE, WHITE = (38, 40, 130), (236, 234, 228)
RED_F, WHITE_F, BLUE_F = (0.80, 0.14, 0.12), (0.93, 0.92, 0.89), (0.10, 0.16, 0.48)
NUMBER_FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'

# The roundels in ali.jpg (texels: centre and radius): the upper wing's top, the lower wing's underside.
ROUNDELS = [(254, 216, 200), (1782, 218, 200), (253, 1138, 210), (1785, 1138, 210)]


def in_roundels(X, Y):
    return np.any([(X - x) ** 2 + (Y - y) ** 2 < r * r for x, y, r in ROUNDELS], axis=0)


def boxes(*rects):
    return lambda X, Y: np.any([(X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) for x0, y0, x1, y1 in rects], axis=0)


def stripe(X, Y):
    # The 94th's diagonal stripe across the upper wing.
    a, b = np.array([500.0, 425.0]), np.array([885.0, 0.0])
    t = np.clip(((X - a[0]) * (b[0] - a[0]) + (Y - a[1]) * (b[1] - a[1])) / np.dot(b - a, b - a), 0, 1)
    return np.hypot(X - (a[0] + t * (b[0] - a[0])), Y - (a[1] + t * (b[1] - a[1]))) < 75


def sides(P, N):
    return np.abs(N['z']) > 0.7


def glyph(text, size):
    img = Image.new('L', (size, size), 0)
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(NUMBER_FONT, size)
    d.text((size / 2, size / 2), text, font=f, fill=255, anchor='mm')
    return np.asarray(img, np.float32) / 255


TWO = glyph('2', 512)


def guynemer_marks(P, N):
    """On both sides of the fuselage, where the 94th's hat in the ring and number were: SPA 3's
    stork, wings low, flying toward the nose, and a white 2 behind it."""
    x, y = P['x'], P['y']
    colour = np.zeros(x.shape + (3,), np.float32)
    cover = np.zeros(x.shape, np.float32)
    side = sides(P, N)
    # The stork, about a point on the fuselage's side (u forward, v up, in metres over 1.35: it is
    # drawn 0.85 m from beak to feet).
    u, v = (x - (-0.42)) / 1.35, (y - 0.20) / 1.35
    body = (u / 0.15) ** 2 + (v / 0.045) ** 2 < 1
    t = np.clip((u - 0.10) / 0.19, 0, 1)
    neck = (u > 0.08) & (u < 0.30) & (np.abs(v - (0.01 + 0.03 * t)) < 0.016)
    head = (u - 0.30) ** 2 + (v - 0.045) ** 2 < 0.022 ** 2
    beak = (u > 0.31) & (u < 0.42) & (np.abs(v - (0.045 - 0.12 * (u - 0.31))) < 0.010 * (1 - (u - 0.31) / 0.11))
    legs = (u < -0.10) & (u > -0.33) & (np.abs(v - (-0.012 - 0.08 * (-0.10 - u))) < 0.008)
    # The near wing, lowered: from the shoulder down and back to its tip, its last third black.
    wu, wv = u - 0.02, v + 0.01
    along = -wv / 0.24                                           # 0 at the shoulder, 1 at the tip
    centre = -0.10 * along - 0.02
    half = 0.075 * (1 - 0.5 * along)
    wing = (along > 0) & (along < 1) & (np.abs(wu - centre) < half)
    tip = wing & (along > 0.62)
    for m, c in ((wing, WHITE_F), (body, WHITE_F), (neck, WHITE_F), (head, WHITE_F), (tip, (0.05, 0.05, 0.05)),
                 (beak, RED_F), (legs, RED_F)):
        m = m & side
        colour[m] = c
        cover[m] = 1
    # The 2, 0.40 m tall, where the 1 was, reading toward the tail on the left side and toward the
    # nose on the right, as it does to a man standing by each.
    across = np.where(N['z'] > 0, -(x - (-0.98)), x - (-0.98))
    gx = np.clip((across / 0.40 + 0.5) * 511, 0, 511).astype(int)
    gy = np.clip(((0.21 - y) / 0.40 + 0.5) * 511, 0, 511).astype(int)
    inside = side & (np.abs(x + 0.98) < 0.2) & (np.abs(y - 0.21) < 0.2)
    g = np.where(inside, TWO[gy, gx], 0)
    colour[g > 0] = WHITE_F
    cover = np.maximum(cover, g)
    return colour, cover


def french_rudder(P, N):
    """The rudder's stripes in the French order, blue at the hinge and red at the trailing edge."""
    x = P['x']
    colour = np.zeros(x.shape + (3,), np.float32)
    colour[:] = WHITE_F
    colour[x > -2.65] = BLUE_F
    colour[x < -2.85] = RED_F
    cover = ((x < -2.43) & (P['y'] > 0.2) & sides(P, N)).astype(np.float32)
    return colour, cover


ABOUT = {
    'guynemer': "Georges Guynemer's SPAD XIII n.2, S.504, of SPA 3, the Storks, 1917: French roundels and "
                "rudder, the stork, the number 2; the camouflage the default's.",
}

LIVERIES = {
    'guynemer': {
        'ali': [
            # French roundels: the American ones' blue and white swapped.
            dict(op='recolour', **{'from': BLUE}, to=WHITE, texels=in_roundels),
            dict(op='recolour', **{'from': WHITE}, to=BLUE, texels=in_roundels),
            dict(op='erase', texels=boxes((1240, 30, 1380, 392))),
            dict(op='erase', texels=stripe, soften=15),
        ],
        'fuso': [
            # The hat in the ring, the 1s, and the American star on the wheel covers.
            dict(op='erase', texels=boxes((1230, 170, 1345, 350), (1445, 165, 1522, 333),
                                          (1000, 675, 1120, 860), (856, 675, 930, 843), (1150, 1170, 1440, 1470)),
                 soften=15),
            dict(op='draw', draw=guynemer_marks),
            dict(op='draw', draw=french_rudder),
        ],
    },
}


# The default's hat in the ring and its 1, on both sides of the fuselage (texels of fuso.jpg: the left side's, then
# the right's), the star on the wheel covers, and the 94th's 1 and stripe on the upper wing.
OLD_MARKS = [(1226, 164, 1378, 352), (1442, 162, 1525, 336), (996, 672, 1150, 862), (852, 672, 934, 846)]
STAR = (1150, 1170, 1440, 1470)
WING_STRIPE = [dict(op='erase', texels=boxes((1240, 30, 1380, 392))), dict(op='erase', texels=stripe, soften=15)]
FRENCH_ROUNDELS = [dict(op='recolour', **{'from': BLUE}, to=WHITE, texels=in_roundels),
                   dict(op='recolour', **{'from': WHITE}, to=BLUE, texels=in_roundels)]

# <<rickenbacker>>
HAT = emblems.hat_in_ring()


def rickenbacker_marks(P, N):
    """The 94th's hat in the ring, 0.43 m tall, and a large white 1 aft of it: both sides of the fuselage."""
    return marks.layers(marks.emblem(HAT, -0.47, 0.185, 0.49, P, N, nose='left'),
                        marks.lettered('1', NUMBER_FONT, -0.98, 0.21, 0.46, P, N))


ABOUT['rickenbacker'] = ("Eddie Rickenbacker's SPAD XIII S4523 of the 94th Aero Squadron, 1918: the hat in the ring, "
                         "the 1, American roundels and rudder.")
LIVERIES['rickenbacker'] = {
    'fuso': [dict(op='inpaint', texels=boxes(*OLD_MARKS)),
             dict(op='draw', draw=rickenbacker_marks)],
}
# <</rickenbacker>>

# <<luke>>
EAGLE = emblems.eagle_27th()


def luke_marks(P, N):
    """The 27th's eagle, stooping toward the nose, 0.56 m wide, with Luke's 26 aft of it."""
    return marks.layers(marks.emblem(EAGLE, -0.52, 0.215, 0.56, P, N, nose='right'),
                        marks.lettered('26', NUMBER_FONT, -1.08, 0.21, 0.40, P, N))


ABOUT['luke'] = ("Frank Luke's SPAD XIII of the 27th Aero Squadron, 1918: the squadron's eagle and the number 26, "
                 "American roundels and rudder.")
LIVERIES['luke'] = {
    'ali': WING_STRIPE,
    'fuso': [dict(op='inpaint', texels=boxes(*OLD_MARKS)),
             dict(op='draw', draw=luke_marks)],
}
# <</luke>>

# <<fonck>>
STORK_103 = emblems.stork(wings='level')


def fonck_marks(P, N):
    """SPA 103's stork, flying toward the nose, wings swept out, 0.62 m from beak to feet."""
    return marks.emblem(STORK_103, -0.55, 0.20, 0.62, P, N, nose='left')


ABOUT['fonck'] = "Rene Fonck's SPAD XIII of SPA 103, the Storks, 1918: French roundels and rudder, SPA 103's stork."
LIVERIES['fonck'] = {
    'ali': FRENCH_ROUNDELS + WING_STRIPE,
    'fuso': [dict(op='inpaint', texels=boxes(*OLD_MARKS, STAR)),
             dict(op='draw', draw=fonck_marks),
             dict(op='draw', draw=french_rudder)],
}
# <</fonck>>
