"""The Handley Page O/400: what each of its parts is made of, and how each looks. See acsurfaces.py. An
AI bomber, so less polished than the fighters."""
import os, sys
import numpy as np
from common import CLASSES, TAPE

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'liveries'))
import marks

AIRCRAFT = 'handley-page-o400'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.102 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2

# FGAddon's Handley-Page-O-400/Models, converted as target/aces/docs/models-handley-page-o400.txt says.
# Its upper wing is aileH, aileHG and aileHD, its lower aileB, aileBG and aileBD, its two tailplanes and
# elevators profondeurH and profondeurB, its fins derive and its rudders directionD and directionG.
SOURCE = '~/Coding/aces-sources/hp-o400/dl/x/Handley-Page-O-400/Models'
I = 'Interior/Panel/Instruments/'
FILES = [('hpO400.ac', 'hpO400'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         (I + 'alt/alt.ac', 'alt'), (I + 'Pedals/pedals.ac', 'pedals'), (I + 'Yoke/yoke.ac', 'yoke')]
DROPS = [r'^hpO400/(propdisc|propblur)[GD]$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/handley-page-o400/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(aile[HB][DG]?|aileron[DG]|profondeur[BH]|derive|direction[DG])$', 'ribbed'),
            (r'/(fuselage|porte)$', 'fabric'),
            (r'/(moteurs|echappe|tourtrous|trous[DG]?|bol[DG])$', 'metal'),
            (r'/roue[DG][12]$', 'tyre'),
            (r'/helice[DG]$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(TAPE, name='upper wing', objects=r'/(aileH[DG]?|aileron[DG])$', span='z', mirror=True,
                 spacing=0.33, offset=0.0),
            dict(TAPE, name='lower wing', objects=r'/aileB[DG]?$', span='z', mirror=True, spacing=0.33,
                 offset=0.71),
            dict(TAPE, name='tailplanes', objects=r'/profondeur[BH]$', span='z', mirror=True, spacing=0.25,
                 offset=0.0),
            dict(TAPE, name='fins and rudders', objects=r'/(derive|direction[DG])$', span='y', spacing=0.25,
                 offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/handley-page-o400/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/handley-page-o400/panel',
                  rules=[(r'.', 'interior')]),
    'alt': dict(source=I + 'alt/alt.png', material='aircraft/handley-page-o400/alt',
                rules=[(r'/(main_face|inner_face)$', 'gauge'), (r'.', 'fittings')]),
    'pedals': dict(source=I + 'Pedals/pedals.png', material='aircraft/handley-page-o400/pedals',
                   rules=[(r'.', 'fittings')]),
    'yoke': dict(source=I + 'Yoke/yoke.png', material='aircraft/handley-page-o400/yoke', rules=[(r'.', 'fittings')]),
}

# The elevators' hinge edges sample the struts' strip: paint, not linen. The cabin's bars sample its floor and
# frames, so they are taken as the floor is. (The right rudder's face had a rectangle here, too, for the nose
# fitting's olive swatch that its edges sampled: it classed the face's own texels as paint, and the rudder showed a
# flat square. The fitting has texels of its own now, below, and the rectangle is gone.)
REGIONS = [dict(skin='texture', rect=(277, 1810, 294, 2034), cls='strut')]


def under_nose(P, N):
    """The fitting under the nose (antenne): forward of the wings, where the rudders are not."""
    return P['x'] > 0.0


# The fitting under the nose (antenne) wore texels that the right rudder's face samples: its class, strut, took
# them, and the rudder showed a flat, ribless patch. It has texels of its own now.
SPLITS = [
    dict(name='antenne', skin='texture', objects=r'/antenne$', wearing=[r'/antenne$'], test=under_nose,
         rect=(1544, 520, 1661, 735), colour=(78, 76, 61), cls='strut'),
]

# RFC roundels and rudder stripes, which the airliner's paint lacks: drawn into the source and the remade diffuse
# (see acsurfaces.py's MARKS), so that the maps are made from the marked paint. Blue outermost, then white, then a
# red heart; the rudders' stripes blue at the hinge, white, red at the trailing edge, as the S.E.5a's. Positions are
# the OBJ's axes: x toward the nose, y up, z toward the left wing, in metres.
BLUE, WHITE, RED = (36, 52, 120), (238, 236, 230), (194, 38, 36)


def rings(distance, facing, radius):
    items = [(marks.colours(rgb, distance.shape), np.where(facing, marks.cover(radius * k - distance), 0).astype(np.float32))
             for k, rgb in ((1.0, BLUE), (0.62, WHITE), (0.30, RED))]
    return marks.layers(*items)


def wing_top(P, N):
    """The upper wing's top, a roundel on each side, 2.0 m across, mid-chord."""
    d = np.minimum(np.hypot(P['x'] - 4.37, P['z'] - 7.0), np.hypot(P['x'] - 4.37, P['z'] + 7.0))
    return rings(d, (N['y'] > 0.7) & (P['y'] > 1.0), 1.0)


def wing_under(P, N):
    """The lower wing's underside, a roundel on each side, 1.7 m across."""
    d = np.minimum(np.hypot(P['x'] - 4.35, P['z'] - 6.0), np.hypot(P['x'] - 4.35, P['z'] + 6.0))
    return rings(d, (N['y'] < -0.7) & (P['y'] < 0.0), 0.85)


def fuselage_sides(P, N):
    """The fuselage's sides, a roundel 1.0 m across aft of the windows and the door."""
    d = np.hypot(P['x'] + 4.2, P['y'] + 0.25)
    return rings(d, np.abs(N['z']) > 0.7, 0.5)


def rudder_stripes(P, N):
    """Both rudders, every face, in thirds of their 1.5 m chord: blue at the hinge, white, red at the trailing edge."""
    x = P['x']
    items = [(marks.colours(rgb, x.shape), marks.cover(np.minimum(x - a, b - x), 0.006).astype(np.float32))
             for a, b, rgb in ((-8.20, -7.0, BLUE), (-8.70, -8.20, WHITE), (-9.6, -8.70, RED))]
    return marks.layers(*items)


MARKS = {'texture': [
    dict(op='draw', draw=wing_top, parts=r'/(aileH[DG]?|aileron[DG])$'),
    dict(op='draw', draw=wing_under, parts=r'/aile(B[DG]?|ron[DG])$'),
    dict(op='draw', draw=fuselage_sides, parts=r'/fuselage$'),
    dict(op='draw', draw=rudder_stripes, parts=r'/direction[DG]$'),
]}

UNIFORM = {'asi': 0.6, 'turn': 0.6}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel', dict(hardness=2.0, specularity=1.5)),
    (r'alt|pedals|yoke', dict(hardness=2.5, specularity=2.0)),
    (r'asi|turn', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
