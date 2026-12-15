"""Emblems for the liveries, drawn from smooth outlines (Catmull-Rom curves through hand-placed points) and
filled at four times the size, then reduced: each returns an RGBA picture for marks.side or emblem().
Coordinates are in a picture's own units, x right and y DOWN, from the top left."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SS = 4


def curve(points, closed=True, per=12):
    """A Catmull-Rom curve through the points, as a polyline."""
    p = [np.array(q, float) for q in points]
    n = len(p)
    out = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        a, b, c, d = (p[(i - 1) % n], p[i], p[(i + 1) % n], p[(i + 2) % n]) if closed else \
            (p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, n - 1)])
        for t in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t +
                              (-a + 3 * b - 3 * c + d) * t ** 3))
    if not closed:
        out.append(p[-1])
    return [tuple(q) for q in out]


def rotate(points, deg, about=(0, 0)):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return [(about[0] + (x - about[0]) * c - (y - about[1]) * s, about[1] + (x - about[0]) * s + (y - about[1]) * c)
            for x, y in points]


def move(points, dx, dy, scale=1.0):
    return [(x * scale + dx, y * scale + dy) for x, y in points]


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def poly(self, pts, colour):
        self.d.polygon([(x * SS, y * SS) for x, y in pts], fill=tuple(colour) + (255,))

    def smooth(self, pts, colour, closed=True):
        self.poly(curve(pts, closed), colour)

    def ellipse(self, cx, cy, rx, ry, colour, deg=0):
        pts = [(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 90, endpoint=False)]
        self.poly(rotate(pts, deg, (cx, cy)) if deg else pts, colour)

    def line(self, pts, width, colour):
        self.d.line([(x * SS, y * SS) for x, y in pts], fill=tuple(colour) + (255,), width=int(width * SS), joint='curve')

    def text(self, xy, s, font, size, colour, anchor='mm'):
        f = ImageFont.truetype(font, int(size * SS))
        self.d.text((xy[0] * SS, xy[1] * SS), s, font=f, fill=tuple(colour) + (255,), anchor=anchor)

    def done(self):
        return self.im.resize((self.w, self.h), Image.LANCZOS)


def tube(points, w0, w1, per=10):
    """A polygon along a smooth centre line, `w0` wide at its start and `w1` at its end."""
    line = np.array(curve(points, False, per))
    n = len(line)
    left, right = [], []
    for i in range(n):
        d = line[min(i + 1, n - 1)] - line[max(i - 1, 0)]
        d = d / max(np.hypot(*d), 1e-6)
        nx, ny = -d[1], d[0]
        w = (w0 + (w1 - w0) * i / (n - 1)) / 2
        left.append((line[i][0] + nx * w, line[i][1] + ny * w))
        right.append((line[i][0] - nx * w, line[i][1] - ny * w))
    return left + right[::-1]


def star(cx, cy, r, deg=-90):
    pts = []
    for i in range(10):
        a = math.radians(deg + i * 36)
        rr = r if i % 2 == 0 else r * 0.4
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


RED, WHITE, BLUE = (198, 36, 38), (238, 236, 229), (40, 48, 132)
BLACK, YELLOW = (22, 22, 24), (232, 190, 40)


def hat_in_ring(w=400, h=400):
    """The 94th Aero Squadron's Uncle Sam hat thrown through a red ring: a top hat tilted over, its crown
    striped red and white, a blue band of white stars about its foot and a white brim."""
    r = Canvas(w, h)
    cx, cy = w / 2, h / 2
    r.ellipse(cx, cy, 110, 175, RED)
    cut = Image.new('L', r.im.size, 255)
    ImageDraw.Draw(cut).ellipse([(cx - 80) * SS, (cy - 146) * SS, (cx + 80) * SS, (cy + 146) * SS], fill=0)
    r.im.putalpha(Image.fromarray((np.asarray(r.im.getchannel('A'), np.float32) * np.asarray(cut, np.float32) / 255)
                                  .astype(np.uint8)))
    ring = r.done()
    c = Canvas(w, h)
    # the hat, drawn upright about (0, 0) then turned: its crown rises from y = 0 to -150, 105 wide at the foot
    def hat(points):
        return move(rotate(points, -32, (0, 0)), cx + 6, cy + 34)
    crown = [(-52, 0), (52, 0), (46, -150), (-46, -150)]
    c.poly(hat(crown), WHITE)
    for i in range(5):                                     # five red stripes: crown seen from the front
        x0 = -52 + i * 20.8
        a0, a1 = x0 / 52 * 46, (x0 + 10.4) / 52 * 46
        c.poly(hat([(x0, 0), (x0 + 10.4, 0), (a1, -150), (a0, -150)]), RED)
    c.poly(hat([(-52, 0), (52, 0), (50, -34), (-50, -34)]), BLUE)         # the band, low on the crown
    for sx in (-34, -17, 0, 17, 34):
        c.poly(hat(star(sx, -17, 7.0)), WHITE)
    # the crown's top
    c.poly(hat([(46 * math.cos(t), -150 + 14 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 60)]), (216, 214, 206))
    c.poly(hat([(46 * math.cos(t) * 0.85, -150 + 14 * math.sin(t) * 0.85) for t in np.linspace(0, 2 * math.pi, 60)]), (40, 40, 60))
    # the brim, a wide ellipse at the foot, white with a blue underside showing
    c.poly(hat([(92 * math.cos(t), 12 * math.sin(t) + 2) for t in np.linspace(0, 2 * math.pi, 80)]), BLUE)
    c.poly(hat([(92 * math.cos(t), 9 * math.sin(t) - 2) for t in np.linspace(0, 2 * math.pi, 80)]), WHITE)
    img = c.done()
    # the ring passes behind the hat's brim: ring first, hat over it
    base = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    base.alpha_composite(ring)
    base.alpha_composite(img)
    return base


def eagle_27th(w=616, h=405):
    """The 27th Aero Squadron's eagle: a bald eagle stooping to the right with its wings swept back, white head,
    yellow beak and feet, black and grey wings, before a red disc."""
    GREY, LIGHT, DARK = (150, 150, 146), (206, 205, 198), BLACK
    c = Canvas(w, h)
    c.ellipse(268, 168, 160, 160, RED)
    # the far wing, swept out to the right: grey above, black flight feathers below
    c.smooth([(250, 112), (320, 84), (420, 80), (520, 110), (612, 158), (560, 160), (430, 138), (330, 138), (262, 154)], GREY)
    c.poly([(330, 138), (430, 138), (520, 154), (612, 158), (566, 176), (540, 170), (524, 186), (490, 174), (470, 190),
            (440, 166), (410, 176), (388, 160), (360, 160), (330, 150)], DARK)
    # the near wing, raised and swept back to the left
    c.smooth([(262, 44), (190, 46), (110, 92), (52, 170), (24, 262), (8, 340), (34, 322), (62, 238), (120, 150),
              (200, 104), (270, 100)], GREY)
    inner = [(246, 62), (178, 74), (118, 120), (80, 196), (56, 288), (36, 340), (56, 318), (66, 342), (92, 298),
             (106, 318), (130, 264), (150, 288), (172, 224), (196, 240), (214, 190), (236, 196), (244, 150), (256, 110)]
    c.poly(inner, DARK)
    for sx, sy in ((150, 124), (156, 176), (112, 156)):                 # the pale flecks in the black
        c.ellipse(sx, sy, 11, 7, LIGHT, 30)
    # the body: white-grey, the neck feathers serrated, tapering to the feet
    c.poly([(238, 150), (300, 146), (338, 168), (350, 218), (330, 232), (318, 270), (300, 316), (282, 350), (262, 318),
            (270, 292), (244, 276), (252, 252), (232, 232), (244, 206), (226, 188)], LIGHT)
    for i in range(7):
        y = 172 + i * 14
        c.poly([(300 + i * 4, y), (338, y - 6), (338, y + 4)], GREY)
    # the head: white, the beak hooked and yellow, a dark eye
    c.ellipse(362, 238, 34, 28, WHITE, -8)
    c.poly([(380, 226), (410, 252), (414, 268), (402, 284), (386, 276), (376, 258)], YELLOW)
    c.poly([(396, 262), (414, 268), (402, 284), (394, 280)], (188, 150, 30))
    c.ellipse(376, 232, 5, 4, BLACK)
    # the feet: yellow legs, black talons
    c.line([(284, 332), (292, 372)], 11, YELLOW)
    c.line([(304, 322), (322, 368)], 11, YELLOW)
    for pts in ([(292, 372), (284, 392)], [(292, 372), (304, 396)], [(292, 372), (318, 390)],
                [(322, 368), (316, 392)], [(322, 368), (338, 388)], [(322, 368), (348, 372)]):
        c.line(pts, 6, BLACK)
    return c.done()


def stork(w=600, h=400, wings='up', colour=(238, 236, 229), beak=(200, 44, 36)):
    """The Cigognes' stork, flying toward the left: a white body, a long neck and red beak, red legs trailing, and
    wings raised (`up`, SPA 3's) or swept out level (`level`, SPA 103's), tipped black."""
    c = Canvas(w, h)
    shade = tuple(int(v * 0.80) for v in colour)
    if wings == 'up':
        far = [(300, 208), (330, 148), (388, 96), (452, 54), (498, 40), (502, 62), (470, 80), (496, 98), (452, 118),
               (404, 160), (366, 212)]
        far_tip = [(498, 40), (502, 62), (470, 80), (496, 98), (462, 112), (448, 86), (456, 58), (474, 44)]
        near = [(262, 212), (276, 148), (322, 88), (388, 38), (446, 14), (454, 36), (418, 58), (444, 76), (404, 98),
                (364, 148), (330, 216)]
        near_tip = [(446, 14), (454, 36), (418, 58), (444, 76), (412, 92), (394, 66), (402, 36), (420, 20)]
    else:
        far = [(300, 214), (350, 150), (430, 98), (520, 70), (548, 86), (500, 116), (536, 132), (470, 160), (400, 214)]
        far_tip = [(520, 70), (548, 86), (500, 116), (536, 132), (486, 150), (466, 122), (480, 92)]
        near = [(262, 216), (290, 150), (356, 96), (440, 50), (528, 26), (560, 44), (506, 76), (550, 92), (482, 118),
                (402, 158), (344, 222)]
        near_tip = [(528, 26), (560, 44), (506, 76), (550, 92), (500, 108), (470, 90), (480, 52), (500, 34)]
    c.smooth(far, shade)
    c.poly(far_tip, (60, 60, 64))
    # legs, trailing behind
    c.line([(386, 236), (470, 246), (556, 262)], 7, beak)
    c.line([(380, 244), (462, 262), (540, 282)], 7, beak)
    # the body and its short tail
    c.smooth([(404, 214), (350, 196), (276, 200), (214, 224), (198, 250), (250, 266), (330, 262), (398, 244), (430, 232)],
             colour)
    c.poly([(392, 228), (440, 218), (462, 238), (440, 248), (396, 250)], colour)
    c.poly([(440, 218), (462, 238), (440, 248), (428, 232)], (60, 60, 64))
    # the neck, an S forward, the head and the long beak
    c.line(curve([(236, 214), (190, 188), (150, 206), (116, 196)], False), 16, colour)
    c.ellipse(104, 194, 17, 13, colour, -10)
    c.poly([(94, 186), (10, 214), (14, 220), (96, 204)], beak)
    c.ellipse(100, 190, 3.2, 3.2, BLACK)
    c.smooth(near, colour)
    c.poly(near_tip, (60, 60, 64))
    return c.done()


def horse(w=420, h=520, colour=BLACK):
    """The cavallino rampante: a stallion rearing on its hind legs toward the right, forelegs folded, mane and
    tail flying, in one colour."""
    c = Canvas(w, h)
    k = colour
    c.poly(tube([(110, 335), (145, 388), (100, 434), (112, 494)], 40, 15), k)               # hind legs
    c.poly(tube([(128, 335), (172, 392), (150, 440), (174, 494)], 36, 14), k)
    c.poly(tube([(90, 300), (44, 300), (14, 346), (30, 420), (12, 470)], 34, 4), k)         # the tail
    c.poly(tube([(100, 296), (50, 280), (16, 296), (2, 350)], 26, 3), k)
    c.ellipse(168, 262, 104, 56, k, -52)                                                    # the body
    c.poly(tube([(212, 220), (256, 150), (290, 100)], 100, 58), k)                         # the neck
    c.poly(tube([(288, 96), (326, 122), (362, 158)], 62, 28), k)                           # the head
    c.ellipse(318, 116, 36, 30, k, 40)
    c.poly([(284, 92), (282, 40), (312, 80)], k)                                            # ears
    c.poly([(298, 84), (312, 38), (332, 86)], k)
    # the mane: tongues streaming back from the crest
    for pts, w0 in (([(276, 84), (240, 64), (200, 74)], 26), ([(262, 116), (224, 102), (184, 120)], 28),
                    ([(246, 150), (206, 146), (168, 168)], 28), ([(228, 186), (190, 192), (156, 218)], 26)):
        c.poly(tube(pts, w0, 2), k)
    # forelegs, folded at the knee
    c.poly(tube([(240, 214), (308, 244), (350, 204)], 34, 16), k)
    c.poly(tube([(224, 244), (278, 292), (338, 290)], 32, 14), k)
    return c.done()


def red_star(w=400, h=400, colour=(200, 32, 34)):
    """A five-pointed star, one point up, filling the picture."""
    c = Canvas(w, h)
    r = min(w, h) / 2 * 0.99
    c.poly(star(w / 2, h / 2 + r * 0.04, r), colour)
    return c.done()


def rose(w=300, h=420):
    """A rose in profile: a pink bloom of overlapping petals round a darker heart, on a green stem with two leaves,
    leaning a little to the right."""
    c = Canvas(w, h)
    GREEN, DARK = (52, 112, 58), (36, 84, 44)
    c.poly(tube([(150, 190), (160, 280), (176, 400)], 14, 8), GREEN)                     # the stem
    c.ellipse(112, 292, 52, 22, GREEN, -35)                                               # the leaves
    c.ellipse(112, 292, 40, 5, DARK, -35)
    c.ellipse(206, 336, 50, 20, GREEN, 38)
    c.ellipse(206, 336, 38, 4, DARK, 38)
    c.poly([(128, 176), (172, 176), (166, 206), (134, 206)], DARK)                         # the calyx
    cx, cy = 150, 112
    for i in range(6):                                                                      # outer petals
        a = math.radians(i * 60 + 12)
        c.ellipse(cx + 54 * math.cos(a), cy + 46 * math.sin(a), 52, 44, (214, 78, 112), math.degrees(a))
    for i in range(5):                                                                      # middle petals
        a = math.radians(i * 72 + 40)
        c.ellipse(cx + 30 * math.cos(a), cy + 26 * math.sin(a), 38, 32, (194, 52, 92), math.degrees(a))
    c.ellipse(cx, cy, 34, 30, (166, 34, 76))                                                # the heart
    c.ellipse(cx + 6, cy - 2, 20, 17, (136, 22, 60))
    c.ellipse(cx + 8, cy - 4, 9, 8, (104, 14, 46))
    return c.done()


if __name__ == '__main__':
    import sys
    arg = sys.argv[3] if len(sys.argv) > 3 else None
    (globals()[sys.argv[2]](wings=arg) if arg else globals()[sys.argv[2]]()).save(sys.argv[1])
