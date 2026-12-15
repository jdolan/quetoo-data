"""The SPAD VII's liveries: see aclivery.py. The default is a French one: the factory camouflage, French roundels
and rudder, and a V with a bird on each side of the fuselage."""
import numpy as np
import marks, emblems

AIRCRAFT = 'spad-s7'

SCRIPT = '/System/Library/Fonts/Supplemental/Brush Script.ttf'
RED, WHITE, BLUE = (196, 40, 40), (236, 234, 228), (60, 80, 120)
GREEN_I = (30, 120, 60)

# The default's V and bird on its fuselage (texels of texture.jpg: the left side's, then the right's).
OLD_V = [(1210, 252, 1392, 392), (648, 576, 832, 722)]
# The wings' roundels (texel centre and radius) and the rudder's panels.
ROUNDELS = [(196, 989, 120), (1189, 989, 120)]
RUDDERS = [(1735, 70, 1895, 350), (100, 400, 262, 660)]


def boxes(*rects):
    return lambda X, Y: np.any([(X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) for x0, y0, x1, y1 in rects], axis=0)


def in_roundels(X, Y):
    return np.any([(X - x) ** 2 + (Y - y) ** 2 < r * r for x, y, r in ROUNDELS], axis=0)


ABOUT, LIVERIES = {}, {}

# <<guynemer>>
STORK = emblems.stork(wings='up')
NAME = 'Vieux Charles'


def guynemer_marks(P, N):
    """SPA 3's stork, wings raised, flying toward the nose, aft of the cockpit, and the name forward of it."""
    return marks.layers(marks.emblem(STORK, -0.68, 0.22, 0.66, P, N, nose='left'),
                        marks.lettered(NAME, SCRIPT, 0.08, 0.20, 0.085, P, N, size=300))


ABOUT['guynemer'] = ("Georges Guynemer's SPAD VII S254 'Vieux Charles' of N3 / SPA 3, the Storks, 1917: French roundels "
                     "and rudder, the stork, the name.")
LIVERIES['guynemer'] = {
    'texture': [dict(op='inpaint', texels=boxes(*OLD_V)),
                dict(op='draw', draw=guynemer_marks)],
}
# <</guynemer>>

