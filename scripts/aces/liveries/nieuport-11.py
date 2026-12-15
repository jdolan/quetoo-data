"""The Nieuport 11's liveries: see aclivery.py. The default is a French machine of the factory's camouflage, in green
and brown, with French roundels, a white cube with a black dot on each side of the fuselage, and N 131 on a
tricolour rudder."""
import os
import numpy as np
from PIL import Image
from scipy import ndimage
import marks, emblems

AIRCRAFT = 'nieuport-11'
SERIF = '/System/Library/Fonts/Supplemental/Times New Roman.ttf'
BOLD_SERIF = '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf'

HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(HERE, '..', '..', '..', 'target', 'aces', 'models', 'aircraft', AIRCRAFT)
RED, WHITE, BLUE = (190, 40, 40), (238, 236, 230), (46, 72, 150)
LINEN = (232, 216, 176)
INK = (24, 22, 22)

# The default's roundels (texel centre and the two radii, just outside the red): the upper wing's top, the lower wing's underside.
ROUNDELS = [(190, 928, 113, 123), (1546, 928, 113, 123), (132, 1779, 55, 60), (1364, 1779, 55, 60)]
CUBES = [(1096, 96, 1274, 284), (486, 436, 664, 624)]                      # the white cubes on the fuselage's sides
WHEEL = (1922, 390, 112)                                                   # a wheel's disc: centre and radius
# The rudder's two panels: the white band's texels, and where its lettering was (N, 131, 110, 63).
PANELS = [dict(white=(1856, 1937), blue=(1755, 1851, 1300, 1565), y=0), dict(white=(1842, 1923), blue=(1940, 2035, 1570, 1840), y=270)]
FRENCH_BLUE_PANELS = [(1755, 1300, 1851, 1565), (1940, 1570, 2035, 1840)]


def boxes(*rects):
    return lambda X, Y: np.any([(X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) for x0, y0, x1, y1 in rects], axis=0)


def cubes(X, Y):
    """The texels of the default's white cubes and their black dots and edges, from the shipped texture."""
    rgb = np.asarray(Image.open(os.path.join(SHIPPED, 'texture.jpg')).convert('RGB'), np.float32) / 255
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    box = boxes(*CUBES)(X, Y)
    return ndimage.binary_dilation(box & ((lum > 0.5) | (lum < 0.12)), iterations=9)


def ellipses(*cs, grow=0):
    return lambda X, Y: np.any([((X - x) / (rx + grow)) ** 2 + ((Y - y) / (ry + grow)) ** 2 < 1 for x, y, rx, ry in cs],
                               axis=0)


def outside(*cs):
    """Everything but the roundels, and but the struts' wood in the corner (its texels are shared with the tailplane's)."""
    inside = ellipses(*cs)
    wood = boxes((1690, 0, 2048, 530))
    return lambda X, Y: ~(inside(X, Y) | wood(X, Y))


def rudder_text(lines, bold=False):
    """The rudder's white band painted clean (its old lettering out) and `lines` ((text, top, bottom) on the first panel,
    in texels) written on both panels in black."""
    steps = []
    for p in PANELS:
        x0, x1 = p['white']
        steps.append(dict(op='fill', to=WHITE, contrast=0, parts=r'/direction$',
                          texels=boxes((x0 - 1, 1306 + p['y'], x1 + 2, 1540 + p['y']))))
        for text, y0, y1 in lines:
            steps.append(dict(op='text', rect=(x0 + 4, y0 + p['y'], x1 - 2, y1 + p['y']), text=text,
                              font=BOLD_SERIF if bold else SERIF, colour=INK, fill=0.97))
    return steps


def rudder_blue():
    """The default's teal-grey stripes in a proper French blue."""
    return [dict(op='fill', to=BLUE, texels=boxes(*FRENCH_BLUE_PANELS), contrast=0.5, parts=r'/direction$')]


def linen():
    """The camouflage and the khaki undersides all repainted clear doped linen, the roundels left, the cubes painted
    out."""
    parts = r'/(fuselage|ailes[HB2]|aileron[DG]|profondeur)$'
    return [dict(op='fill', to=LINEN, contrast=0.35, parts=parts, texels=outside(*ROUNDELS)),
            dict(op='inpaint', texels=cubes)]


ABOUT, LIVERIES = {}, {}

# <<navarre>>
BAND = [(-0.95, -0.65, RED), (-0.65, -0.35, WHITE), (-0.35, -0.05, BLUE)]


def band(P, N):
    """The diagonal band round the fuselage, red aft, white, blue forward, leaning forward as it rises."""
    u = P['x'] - 0.75 * (P['y'] - 0.1)
    items = []
    for a, b, rgb in BAND:
        items.append((marks.colours(rgb, u.shape), marks.cover(np.minimum(u - a, b - u), 0.006).astype(np.float32)))
    return marks.layers(*items)


ABOUT['navarre'] = ("Jean Navarre's Nieuport 11 N 576 of escadrille N 67, 1916 (after a box illustration): clear doped linen, "
                    "French roundels, a diagonal blue, white and red band round the fuselage, tricolour wheel covers.")
LIVERIES['navarre'] = {
    'texture': linen() + rudder_blue() + rudder_text([('N', 1318, 1362), ('576', 1366, 1416)]) + [
        dict(op='draw', draw=band, parts=r'/fuselage$'),
        dict(op='disc', at=WHEEL, colours=[RED, WHITE, BLUE]),
    ],
}
# <</navarre>>

# <<rose>>
ROSE = emblems.rose()
CREAM = (236, 224, 190)


def rose_mark(P, N):
    """The rose on each side of the fuselage, behind the cockpit, 0.30 m tall."""
    h = 0.30
    return marks.emblem(ROSE, -0.40, 0.14, h * ROSE.width / ROSE.height, P, N, nose='left')


ABOUT['rose'] = ("The Nieuport XI of the Musee de l'Air et de l'Espace, Le Bourget, as the museum shows it: clear doped linen "
                 "and a polished aluminium cowling, a red rose on the fuselage's side and a striped rudder. The museum says it "
                 "is 'decorated, with no historical foundation, with the insignia of Commander de Rose'.")
LIVERIES['rose'] = {
    'texture': linen() + rudder_blue() + rudder_text([('N', 1318, 1362), ('556', 1366, 1416)]) + [
        dict(op='disc', at=WHEEL, colours=[CREAM]),
        dict(op='draw', draw=rose_mark, parts=r'/fuselage$'),
    ],
}
# <</rose>>

# <<redair>>
RB, GREEN_P = (176, 90, 62), (158, 172, 142)
STAR = emblems.red_star()


def nose(P, N):
    """The fuselage's red-brown: forward of a diagonal behind the cockpit."""
    return P['x'] > 0.40 + 0.9 * (P['y'] - 0.15)


def top(P, N):
    return N['y'] > 0.3


def tips(P, N):
    return (N['y'] > 0.3) & (np.abs(P['z']) > 3.55)


def fuselage_marks(P, N):
    """A red star, 0.40 m across, under the cockpit's rear, and a white XI aft of it, on each side."""
    return marks.layers(marks.emblem(STAR, -0.12, 0.13, 0.40, P, N, nose='left'),
                        marks.lettered('XI', SERIF, -0.78, 0.15, 0.30, P, N))


def upper_star(P, N):
    flat = (P['y'] > 0.5) & (N['y'] > 0.7)
    items = [marks.on_plane(STAR, 1.62, z, 0.95, P, N, flat) for z in (3.0, -3.0)]
    return marks.layers(*items)


def lower_star(P, N):
    flat = (P['y'] < 0.0) & (N['y'] < -0.7)
    items = [marks.on_plane(STAR, 1.30, z, 0.52, P, N, flat) for z in (2.95, -2.95)]
    return marks.layers(*items)


ABOUT['redair'] = ("A Nieuport XI of the Russian Civil War's Red Air Fleet, c. 1919, after a model-kit box illustration "
                   "(Copper State Models' Nieuport XI late): green over red-brown, a red star and XI on the fuselage, a French "
                   "tricolour rudder numbered 1546, red-brown wheel covers.")
LIVERIES['redair'] = {
    'texture': rudder_blue() + rudder_text([('1546', 1318, 1366)]) + [
        # the fuselage: pale green over red-brown
        dict(op='fill', to=GREEN_P, contrast=0.35, parts=r'/fuselage$'),
        dict(op='fill', to=RB, contrast=0.35, parts=r'/fuselage$', where=nose),
        dict(op='inpaint', texels=cubes),
        # wings and tailplane: pale green tops with red-brown tips, red-brown tailplane, clear undersides
        dict(op='fill', to=GREEN_P, contrast=0.35, parts=r'/(ailes[HB]|aileron[DG])$', where=top, texels=outside(*ROUNDELS)),
        dict(op='fill', to=RB, contrast=0.35, parts=r'/(ailes[HB]|aileron[DG])$', where=tips, texels=outside(*ROUNDELS)),
        dict(op='fill', to=RB, contrast=0.35, parts=r'/(ailes2|profondeur)$', texels=outside(*ROUNDELS)),
        dict(op='fill', to=LINEN, contrast=0.35, parts=r'/(ailes[HB]|aileron[DG])$', where=lambda P, N: N['y'] < -0.3,
             texels=outside(*ROUNDELS)),
        dict(op='inpaint', texels=ellipses(*ROUNDELS, grow=6)),
        dict(op='disc', at=WHEEL, colours=[RB]),
        dict(op='draw', draw=fuselage_marks, parts=r'/fuselage$'),
        dict(op='draw', draw=upper_star, parts=r'/(ailes[HB]|aileron[DG])$'),
        dict(op='draw', draw=lower_star, parts=r'/(ailes[HB]|aileron[DG])$'),
    ],
}
# <</redair>>
