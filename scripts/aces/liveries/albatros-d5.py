"""The Albatros D.Va's liveries: see aclivery.py. The default is Kissenberth's: a black fuselage and tail with the
edelweiss on both sides, the Eisernes Kreuz forward of the tail and on the rudder, and D.2263 on the rudder."""
import os
import numpy as np
from PIL import Image

AIRCRAFT = 'albatros-d5'
HERE = os.path.dirname(os.path.abspath(__file__))
SHIPPED = os.path.join(HERE, '..', '..', '..', 'target', 'aces', 'models', 'aircraft', AIRCRAFT)
NARROW = '/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf'

# The default's edelweiss (texels of fuselage.jpg: the upper panel's, then the lower's), its crosses, with their white
# borders (fuselage, then the rudder's two), and the serial's two places on the rudder.
EDELWEISS = [(1070, 10, 1450, 270), (1050, 320, 1425, 585)]
# Each cross is kept as its two arms, so that the petal tips beside the fuselage's corners are not.
CROSSES = [(1414, 121, 1596, 201), (1458, 76, 1538, 256), (890, 433, 1090, 513), (950, 380, 1030, 566),
           (750, 1190, 1050, 1315), (840, 1110, 960, 1395), (1550, 1195, 1840, 1315), (1635, 1110, 1755, 1400)]
SERIALS = [(1040, 1240, 1260, 1350), (1335, 1240, 1555, 1350)]
FIELD = (22, 19, 14)


def boxes(rects):
    return lambda X, Y: np.any([(X >= x0) & (X < x1) & (Y >= y0) & (Y < y1) for x0, y0, x1, y1 in rects], axis=0)


def repaint(rects=(), keep=CROSSES, apart=()):
    """The texels of `rects` (the whole skin if none) other than those of the crosses' bright parts (their white
    borders and grey) within `keep`, and other than the boxes `apart`: what a livery repaints."""
    def f(X, Y):
        rgb = np.asarray(Image.open(os.path.join(SHIPPED, 'fuselage.jpg')).convert('RGB'), np.float32) / 255
        lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        m = boxes(rects)(X, Y) if rects else np.ones(X.shape, bool)
        m &= ~(boxes(keep)(X, Y) & (lum > 0.1))
        if apart:
            m &= ~boxes(apart)(X, Y)
        return m
    return f


ABOUT, LIVERIES = {}, {}

# <<richthofen>>
RED = (168, 30, 28)
ABOUT['richthofen'] = ("Manfred von Richthofen's Albatros D.V 1177/17 of Jasta 11, 1917: red fuselage, tail, spinner and "
                       "undercarriage, the crosses kept, and D.1177/17 on the rudder; the wings are the default's.")
LIVERIES['richthofen'] = {
    'fuselage': [
        dict(op='fill', to=RED, contrast=0.4, texels=repaint(apart=EDELWEISS)),
        dict(op='fill', to=RED, contrast=0, texels=repaint(EDELWEISS)),
        dict(op='text', rect=SERIALS[0], text='D.1177/17', font=NARROW, colour=(24, 18, 18), fill=0.9),
        dict(op='text', rect=SERIALS[1], text='D.1177/17', font=NARROW, colour=(24, 18, 18), fill=0.9),
    ],
}
# <</richthofen>>

# <<schleich>>
WHITE = (236, 234, 226)


def band(P, N):
    """The white band all round the fuselage just aft of the cockpit, 0.12 m wide."""
    d = 0.06 - np.abs(P['x'] - 0.30)
    c = np.clip(0.5 + d / 0.004, 0, 1).astype(np.float32)
    return np.broadcast_to(np.array(WHITE, np.float32) / 255, P['x'].shape + (3,)), c


ABOUT['schleich'] = ("Eduard Ritter von Schleich's black Albatros D.Va, 'the Black Knight', Jasta 21 and 32b: the black "
                     "fuselage with a white band behind the cockpit, the edelweiss and the serial painted out.")
LIVERIES['schleich'] = {
    'fuselage': [
        dict(op='fill', to=FIELD, contrast=0, texels=repaint(EDELWEISS)),
        dict(op='text', rect=SERIALS[0], text=' ', font=NARROW),
        dict(op='text', rect=SERIALS[1], text=' ', font=NARROW),
        dict(op='draw', draw=band, parts=r'^fuselage and fins$'),
    ],
}
# <</schleich>>
