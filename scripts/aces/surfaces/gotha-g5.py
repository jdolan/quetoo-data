"""The Gotha G.V: what each of its parts is made of, and how each looks. See acsurfaces.py. An AI
bomber, so less polished than the fighters."""
from common import CLASSES, RIDGE

AIRCRAFT = 'gotha-g5'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.078 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 3

# The fuselage's paint is a blocky enlargement, which the linen's full detail raises into a hammered
# skin.
# ROUGHNESS multiplies this too: 2 at roughness 3 draws as 6 did at 1.
CLASSES = dict(CLASSES, fabric=dict(CLASSES['fabric'], detail=2.0))

# FGAddon's Gotha-G-V/Models, converted as target/aces/docs/models-gotha-g5.txt says. Its tailplane is
# ailes2, its elevator profondeur and its rudder direction. The instruments' faces take textures of
# their own, flat.
SOURCE = '~/Coding/aces-sources/gotha-g5/dl/x/Gotha-G-V/Models'
FILES = [('GV.ac', 'GV'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Seats/seat.ac', 'seat'), ('Effects/Weapons/3D/guns.ac', 'guns'), ('Engine/mercedes.ac', 'mercedes')]
DROPS = [r'^GV/(propdisc|propblur)[GD]$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/gotha-g5/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB2]|aileron[DG][BH]|profondeur|direction)$', 'ribbed'),
            (r'/(fuselage|bosse)$', 'fabric'),
            (r'/(reservoir|trous|trous\.002|bol[DG])$', 'metal'),
            (r'/(supportbombes|supportcables|axesprof|tiges)$', 'fittings'),
            (r'/roues[DG]$', 'tyre'),
            (r'/helice[DG]$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(RIDGE, name='wings', objects=r'/(ailes[HB]|aileron[DG][BH])$', span='z', mirror=True, spacing=0.35,
                 offset=0.0),
            dict(RIDGE, name='tailplane and elevator', objects=r'/(ailes2|profondeur)$', span='z', mirror=True,
                 spacing=0.25, offset=0.0),
            dict(RIDGE, name='rudder', objects=r'/direction$', span='y', spacing=0.25, offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/gotha-g5/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/gotha-g5/panel', rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seats/seat.png', material='aircraft/gotha-g5/seat', rules=[(r'.', 'interior')]),
    'guns': dict(source='Effects/Weapons/3D/guns.png', material='aircraft/gotha-g5/guns', rules=[(r'.', 'gunmetal')]),
    'engine': dict(source='Engine/engine.png', material='aircraft/gotha-g5/engine', rules=[(r'.', 'metal')]),
}

# The rudder's and elevator's horns sample a square of the metal palette, which the struts, tank,
# holes, bomb racks and rods share: it is steel, not the surfaces' linen.
REGIONS = [dict(skin='texture', rect=(1092, 1811, 1204, 2013), cls='fittings')]

UNIFORM = {k: 0.6 for k in ('airtemp', 'asi', 'bank', 'compass', 'mag-switch', 'man', 'rpm', 'selector', 'yoke')}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'guns|engine', dict(hardness=2.5, specularity=2.0)),
    (r'airtemp|asi|bank|compass|mag-switch|man|rpm|selector|yoke', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
