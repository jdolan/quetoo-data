"""The Ansaldo SVA.5: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, TAPE

AIRCRAFT = 'ansaldo-sva5'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.128 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.5

# FGAddon's Ansaldo-SVA5/Models, converted as target/aces/docs/models-ansaldo-sva5.txt says. Its
# tailplane is ailes2, its elevator profondeur, its fin derive, its rudder direction and its tail skid
# pate. The instruments' faces take textures of their own, flat.
SOURCE = '~/Coding/aces-sources/sva5/dl/x/Ansaldo-SVA5/Models'
FILES = [('sva5.ac', 'sva5'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Seat/seat.ac', 'seat'), ('Interior/Panel/Instruments/yoke/yoke.ac', 'yoke')]
DROPS = [r'^sva5/(propblur|propdisc)$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/ansaldo-sva5/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB2]|aileron[DG]|derive|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/(bol|trous|echappes|oil|oil\.001|tourvitres)$', 'metal'),
            (r'/attaches$', 'fittings'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(TAPE, name='upper wing', objects=r'/(ailesH|aileron[DG])$', span='z', mirror=True, spacing=0.30,
                 offset=0.0),
            dict(TAPE, name='lower wing', objects=r'/ailesB$', span='z', mirror=True, spacing=0.30, offset=0.414),
            dict(TAPE, name='tailplane and elevator', objects=r'/(ailes2|profondeur)$', span='z', mirror=True,
                 spacing=0.22, offset=0.0),
            dict(TAPE, name='fin and rudder', objects=r'/(derive|direction)$', span='y', spacing=0.2, offset=0.1),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/ansaldo-sva5/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/ansaldo-sva5/panel',
                  rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/ansaldo-sva5/seat', rules=[(r'.', 'interior')]),
    'yoke': dict(source='Interior/Panel/Instruments/yoke/yoke.png', material='aircraft/ansaldo-sva5/yoke',
                 rules=[(r'.', 'fittings')]),
}

def horns(P, N):
    """The horns of the ailerons, elevator and rudder: all on the tail skid's patch of wood but the skid,
    under the tail."""
    return P['y'] > -0.15


# The control horns sample the tail skid's wood, and their linen class took the skid's texels there:
# give them steel of their own. They leave the patch of wood the skid keeps, whole.
SPLITS = [
    dict(name='horns', skin='texture', objects=r'/(aileron[DG]|profondeur|direction)$',
         wearing=[(800, 1780, 1280, 2048)], test=horns, rect=(1430, 870, 1710, 1150), colour=(110, 112, 115),
         cls='fittings'),
]

# The fuselage's object holds the engine's louvred side panels and the radiator's grille at the nose,
# painted as metal.
REGIONS = [dict(skin='texture', rect=r, cls='metal')
           for r in ((255, 128, 776, 241), (1230, 437, 1751, 551), (1536, 1533, 1794, 1797))]
# The ailerons' hinge edges sample the cables' strip of the metal palette: that strip is the cables'.
REGIONS += [dict(skin='texture', rect=(1840, 1895, 2034, 1911), cls='strut')]

UNIFORM = {k: 0.6 for k in ('alt', 'oilpress', 'tach')}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'yoke', dict(hardness=2.5, specularity=2.0)),
    (r'alt|oilpress|tach', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
