"""The Fokker D.VII's liveries: see aclivery.py. Its maps are hand-made and it has no surfaces recipe,
so its steps name places, not parts, and each livery keeps the default's specular maps. The default
is the model's own: a blue nose, a black and white checked tail and lozenge wings.

The fuselage's sides, top and bottom are four long strips of hull.jpg, checked white and black from the
cockpit aft; the tailplane and elevators' checks are in wings.jpg's corners; the nose is the same navy as
the wheels and struts (floaters.jpg). The fuselage's two white rudder fields and their crosses are the
hull's. A livery repaints the checks and the navy, and draws its markings as a function of place."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

AIRCRAFT = 'fokker-d7'
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'

WHITE = (236, 235, 230)
# The blue of the struts, the axle's wing and the wheels (floaters).
BLUE = (15, 50, 90)


NAVY = (17, 51, 88)                     # the hull's and floaters' blue
CHECK_WHITE, CHECK_BLACK = (200, 200, 200), (30, 30, 30)


def fuselage(P, N):
    """The fuselage's checked strips (sides, top, bottom), not the rudder's fields at its end."""
    return (P['x'] > -3.2) & (P['x'] < 1.7) & ~((P['x'] < -2.9) & (P['y'] > 0.35))


def rudder_fields(P, N):
    return (P['x'] < -2.9) & (P['y'] > 0.35)


def forward(P, N):
    return P['x'] > 0.9


def aft(P, N):
    return P['x'] <= 0.9


# The tailplane's and elevators' checks, in wings.jpg's corners (2048 px).
def tail_corners(X, Y):
    return ((X < 760) & (Y < 520)) | ((X > 1340) & (Y < 1200)) | ((X < 420) & (Y > 1500) & (Y < 1680))


def checks(to, **kw):
    """The fuselage's checks repainted one colour, and the tail's in the wings."""
    return {'hull': [dict(op='recolour', **{'from': CHECK_WHITE}, to=to, contrast=0.15, where=fuselage, but_crosses=True),
                     dict(op='recolour', **{'from': CHECK_BLACK}, to=to, contrast=0.15, where=fuselage, but_crosses=True)],
            'wings': [dict(op='recolour', **{'from': CHECK_WHITE}, to=to, contrast=0.15, texels=tail_corners, but_crosses=True),
                      dict(op='recolour', **{'from': CHECK_BLACK}, to=to, contrast=0.15, texels=tail_corners, but_crosses=True)]}


def stamp(image, x0, x1, y0, y1, P, N):
    """An RGBA picture (PIL, 'RGBA') laid on both sides of the fuselage between x0 (aft) and x1 (nose) and y0 (low) and
    y1 (high), reading nose-left on the side facing the viewer on either side. Returns colour and coverage."""
    a = np.asarray(image, np.float32) / 255
    h, w = a.shape[:2]
    left = N['z'] > 0
    t = np.where(left, (x1 - P['x']) / (x1 - x0), (P['x'] - x0) / (x1 - x0))
    col = np.clip((t * (w - 1)).round().astype(int), 0, w - 1)
    row = np.clip(((y1 - P['y']) / (y1 - y0) * (h - 1)).round().astype(int), 0, h - 1)
    inside = (t >= 0) & (t <= 1) & (P['y'] >= y0) & (P['y'] <= y1) & (np.abs(N['z']) > 0.7)
    px = a[row, col]
    return px[..., :3], np.where(inside, px[..., 3], 0.0).astype(np.float32)


def skull_picture():
    """A white skull above crossed bones, with black eyes, nose and teeth."""
    S = 600
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    white, black = (244, 243, 238, 255), (10, 10, 10, 255)
    for sgn in (-1, 1):                                            # the crossed bones
        a, b = (S * 0.14, S * (0.50 if sgn < 0 else 0.98)), (S * 0.86, S * (0.98 if sgn < 0 else 0.50))
        d.line([a, b], fill=white, width=int(S * 0.075))
        for p in (a, b):
            for k in (-1, 1):
                q = (p[0] + (-1 if p is a else 1) * S * 0.015, p[1] + k * S * 0.045)
                d.ellipse([q[0] - S * 0.05, q[1] - S * 0.05, q[0] + S * 0.05, q[1] + S * 0.05], fill=white)
    d.ellipse([S * 0.22, S * 0.03, S * 0.78, S * 0.60], fill=white)                 # cranium
    d.rounded_rectangle([S * 0.32, S * 0.46, S * 0.68, S * 0.70], radius=int(S * 0.04), fill=white)   # jaw
    for cx in (0.38, 0.62):
        d.ellipse([S * (cx - 0.08), S * 0.25, S * (cx + 0.08), S * 0.44], fill=black)
    d.polygon([(S * 0.5, S * 0.42), (S * 0.45, S * 0.54), (S * 0.55, S * 0.54)], fill=black)
    for k in range(5):
        x = S * (0.37 + 0.065 * k)
        d.line([(x, S * 0.60), (x, S * 0.69)], fill=black, width=int(S * 0.012))
    d.line([(S * 0.34, S * 0.60), (S * 0.66, S * 0.60)], fill=black, width=int(S * 0.012))
    return im


def bolt_picture():
    """A white lightning bolt, tapering, from the top left to the bottom right (nose-left)."""
    W, H = 1000, 300
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(40, 30), (560, 150), (330, 160), (950, 270)]
    for (x0, y0), (x1, y1), (w0, w1) in zip(pts, pts[1:], [(14, 30), (30, 24), (24, 6)]):
        n = 40
        for k in range(n + 1):
            t = k / n
            x, y, w = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w0 + (w1 - w0) * t
            d.ellipse([x - w, y - w, x + w, y + w], fill=(244, 243, 238, 255))
    return im


def text_picture(text, size):
    im = Image.new('RGBA', (size * len(text), int(size * 1.3)), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((im.width / 2, im.height / 2), text, font=ImageFont.truetype(FONT, size),
                            fill=(236, 235, 228, 255), anchor='mm')
    return im


SKULL, BOLT, NUMBER = skull_picture(), bolt_picture(), text_picture('251', 220)


def skull(P, N):
    return stamp(SKULL, -1.35, -0.55, -0.12, 0.62, P, N)


def bolt(P, N):
    return stamp(BOLT, -1.75, 0.15, 0.02, 0.58, P, N)


def number(P, N):
    return stamp(NUMBER, -1.55, -0.45, 0.0, 0.40, P, N)


def lettering(text, size, font, colour=(238, 237, 230, 255)):
    """A picture of `text` in `font`, tight about its letters, with room for none: `size` texels tall."""
    f = ImageFont.truetype(font, size)
    box = f.getbbox(text, anchor='ls')
    im = Image.new('RGBA', (box[2] - box[0] + 8, box[3] - box[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - box[0], 4 - box[1]), text, font=f, fill=colour, anchor='ls')
    return im


UDET_RED = (178, 30, 26)
LO = lettering('LO!', 800, '/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf')
DDN = lettering('Du doch nicht!!', 400, '/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf')


def lo(P, N):
    """LO! on both sides of the fuselage, aft of the cockpit, reading nose-right as the picture is laid."""
    return stamp(LO, -1.95, -0.85, 0.02, 0.02 + 1.1 * LO.height / LO.width, P, N)


def upper_wing_top(P, N):
    return (P['y'] > 1.0) & (N['y'] > -0.75)           # its top and its edges, not its underside


def stripes(P, N, width=0.28, edge=0.006):
    """Red and white stripes across the upper wing's top, along its chord, the red ones drawn with a
    smooth edge. Returns the red and the red's coverage."""
    u = np.mod(P['z'], 2 * width)
    sd = np.where(u < width, np.minimum(u, width - u), -np.minimum(u - width, 2 * width - u))
    cover = np.clip(0.5 + sd / edge, 0, 1).astype(np.float32)
    return np.broadcast_to(np.array(UDET_RED, np.float32) / 255, P['z'].shape + (3,)), cover


def elevators_top(P, N):
    return (P['x'] < -2.5) & (P['y'] > 0.3) & (P['y'] < 0.7) & (N['y'] > 0.5)


def ddn(P, N):
    """Du doch nicht!! across the elevators' tops, upright and reading left to right to a man behind the tail
    (up is toward the nose, the left is the aircraft's right, -z), 2.3 m by its height."""
    w = 2.3
    h = w * DDN.height / DDN.width
    a = np.asarray(DDN, np.float32) / 255
    t = (-P['z'] + w / 2) / w
    r = (P['x'] - (-2.88 - h / 2)) / h                # 0 at the aft edge of the letters, 1 at the fore edge
    col = np.clip((t * (a.shape[1] - 1)).round().astype(int), 0, a.shape[1] - 1)
    row = np.clip(((1 - r) * (a.shape[0] - 1)).round().astype(int), 0, a.shape[0] - 1)
    px = a[row, col]
    inside = (t >= 0) & (t <= 1) & (r >= 0) & (r <= 1)
    return px[..., :3], np.where(inside, px[..., 3], 0).astype(np.float32)


ABOUT = {
    'udet': "Ernst Udet's D.VII of Jasta 4, 1918: a red fuselage, tail, nose and struts, LO! in white on "
            "the fuselage, Du doch nicht!! on the elevators and a red and white striped upper wing.",
    'goring': "Hermann Goering's D.VII (F) 5125/18, autumn 1918: white all over, painted over the lozenge, "
              "the crosses kept.",
    'hantelmann': "Georg von Hantelmann's D.VII of Jasta 15, 1918: a red nose, a blue fuselage and a white skull "
                  "and crossbones, lozenge wings.",
    'jasta12': "A D.VII of Jasta 12, 1918: blue all over with a white lightning bolt on the fuselage, "
               "lozenge wings.",
    'dutch251': "A D.VII of the Dutch army's air service after the war (251): dark green all over, a white "
                "number and the orange disc, in place of the crosses.",
}

# White over everything but the crosses, with a little of what it covers showing through.
WHITEN = [dict(op='fill', to=WHITE, contrast=0.08, but_crosses=True)]

HANTELMANN_RED, HANTELMANN_BLUE = (172, 36, 30), (34, 72, 150)
GREEN, ORANGE = (40, 58, 44), (226, 120, 30)
J12_BLUE = (30, 68, 156)


def merged(*recipes):
    out = {}
    for r in recipes:
        for skin, steps in r.items():
            out.setdefault(skin, []).extend(steps)
    return out


LIVERIES = {
    'udet': merged(checks(UDET_RED), {
        'hull': [dict(op='recolour', **{'from': NAVY}, to=UDET_RED, contrast=0.8),
                 dict(op='draw', draw=lo, where=fuselage)],
        'wings': [dict(op='fill', to=WHITE, contrast=0.08, where=upper_wing_top, but_black=True, cross_margin=6),
                  dict(op='draw', draw=stripes, where=upper_wing_top, but_black=True, cross_margin=6),
                  dict(op='fill', to=WHITE, contrast=0.08, where=upper_wing_top, halo=True, cross_margin=9),
                  dict(op='draw', draw=ddn, where=elevators_top)],
        'floaters': [dict(op='recolour', **{'from': NAVY}, to=UDET_RED, contrast=0.6)]}),
    'goring': {'hull': WHITEN, 'wings': WHITEN,
               # The struts, axle wing and wheel covers white too; the tyres stay as they are.
               'floaters': [dict(op='recolour', **{'from': BLUE}, to=WHITE, contrast=0.3)]},
    'hantelmann': merged(checks(HANTELMANN_BLUE), {
        'hull': [dict(op='recolour', **{'from': NAVY}, to=HANTELMANN_BLUE, contrast=0.8),
                 dict(op='recolour', **{'from': NAVY}, to=HANTELMANN_RED, contrast=0.8, where=forward),
                 dict(op='recolour', **{'from': CHECK_WHITE}, to=HANTELMANN_RED, contrast=0.15,
                      where=lambda P, N: fuselage(P, N) & forward(P, N), but_crosses=True),
                 dict(op='recolour', **{'from': CHECK_BLACK}, to=HANTELMANN_RED, contrast=0.15,
                      where=lambda P, N: fuselage(P, N) & forward(P, N), but_crosses=True),
                 dict(op='draw', draw=skull, where=lambda P, N: fuselage(P, N))],
        'floaters': [dict(op='recolour', **{'from': NAVY}, to=HANTELMANN_BLUE, contrast=0.6)]}),
    'jasta12': merged(checks(J12_BLUE), {
        'hull': [dict(op='recolour', **{'from': NAVY}, to=J12_BLUE, contrast=0.8),
                 dict(op='draw', draw=bolt, where=fuselage)]}),
    'dutch251': merged(checks(GREEN), {
        'hull': [dict(op='recolour', **{'from': NAVY}, to=GREEN, contrast=0.8),
                 dict(op='recolour', **{'from': WHITE}, to=GREEN, contrast=0.2, where=rudder_fields),
                 dict(op='roundel', colours=[ORANGE], where=rudder_fields),
                 dict(op='draw', draw=number, where=fuselage)],
        'wings': [dict(op='fill', to=GREEN, contrast=0.15, but_crosses=True),
                  dict(op='roundel', colours=[ORANGE], scale=0.42)],
        'floaters': [dict(op='recolour', **{'from': NAVY}, to=GREEN, contrast=0.6)]}),
}
