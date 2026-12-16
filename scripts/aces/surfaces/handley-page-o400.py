"""The Handley Page O/400: what each of its parts is made of, and how each looks. See acsurfaces.py. An
AI bomber, so less polished than the fighters."""
from common import CLASSES, TAPE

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

UNIFORM = {'asi': 0.6, 'turn': 0.6}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel', dict(hardness=2.0, specularity=1.5)),
    (r'alt|pedals|yoke', dict(hardness=2.5, specularity=2.0)),
    (r'asi|turn', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
