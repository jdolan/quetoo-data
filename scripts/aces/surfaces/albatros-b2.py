"""The Albatros B.II: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, RIDGE

AIRCRAFT = 'albatros-b2'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.101 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2

# FGAddon's Albatros-BII/Models, converted as target/aces/docs/models-albatros-b2.txt says. Its
# tailplane is ailes2, its elevator profondeur, its rudder direction and its tail skid bequille; its
# fuselage is skinned in plywood. The compass was converted from a turned copy; its UVs are the original's. The instruments' faces take
# textures of their own, flat.
SOURCE = '~/Coding/aces-sources/albatros-dl/x/Albatros-BII/Models'
FILES = [('albatrosbII.ac', 'albatrosbII'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Seat/seat.ac', 'seat'), ('Interior/Panel/Instruments/compass/compass.ac', 'compass')]
DROPS = [r'^albatrosbII/(propblur|propdisc)$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/albatros-b2/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB2]|aileron[DG]|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'plywood'),
            (r'/(capot|trous|bol|moteur|radiateurs|reservoir|events|tourvitres)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(RIDGE, name='upper wing', objects=r'/(ailesH|aileron[DG])$', span='z', mirror=True, spacing=0.30,
                 offset=0.0),
            dict(RIDGE, name='lower wing', objects=r'/ailesB$', span='z', mirror=True, spacing=0.30, offset=0.48),
            dict(RIDGE, name='tailplane and elevator', objects=r'/(ailes2|profondeur)$', span='z', mirror=True,
                 spacing=0.25, offset=0.0),
            dict(RIDGE, name='rudder', objects=r'/direction$', span='y', spacing=0.22, offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/albatros-b2/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/albatros-b2/panel', rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/albatros-b2/seat', rules=[(r'.', 'interior')]),
    'compass': dict(source='Interior/Panel/Instruments/compass/compass.png', material='aircraft/albatros-b2/compass',
                    rules=[(r'/(face|marques)$', 'gauge'), (r'/tour$', 'fittings'), (r'.', 'interior')]),
}

def horns(P, N):
    """The elevator's horns and the rudder's horn bar: all on the propeller's patch but the propeller
    (at propeller.obj's origin) and the tail skid, below the tail, which are wood."""
    return (abs(P['x']) > 0.1) & (P['y'] > -0.1)


# The elevator's and rudder's horns sample the propeller's wood, which also gave the propeller linen
# where they overlap: give them steel of their own. They leave the patch of wood the propeller and the
# tail skid keep, whole.
SPLITS = [
    dict(name='horns', skin='texture', objects=r'/(profondeur|direction)$', wearing=[(800, 1790, 1540, 2048)],
         test=horns, rect=(1660, 970, 1940, 1250), colour=(110, 112, 115), cls='fittings'),
]

UNIFORM = {k: 0.6 for k in ('alt', 'asi', 'tach', 'turn', 'divers', 'fuelselector', 'pump')}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat|compass', dict(hardness=2.0, specularity=1.5)),
    (r'alt|asi|tach|turn|divers|fuelselector|pump', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
