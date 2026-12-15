"""The Caudron G.4: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from acmaterials import G4_LOWER, G4_UPPER
from common import CLASSES, RIDGE

AIRCRAFT = 'caudron-g4'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.099 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2

# FGAddon's Caudron-G4/Models, converted as target/aces/docs/models-caudron-g4.txt says (from a copy of
# g4.ac with its fabric made opaque; its UVs are the original's). The engines' turned cylinder blocks
# take the engine's texture as blocpiston.ac does. Its linen is the *tissus and *couvre* objects; the
# ailerons', elevator's, fins' and rudders' own objects (aileronD, profondeur, derive, directionDE ...)
# are their wooden frames, which sample the struts' wood, as the struts do.
SOURCE = '~/Coding/aces-sources/caudron-g4/dl/x/Caudron-G4/Models'
FILES = [('g4.ac', 'g4'), ('Interior/interior.ac', 'interior'), ('Interior/Seat/seat.ac', 'seat'),
         ('Engine/rhone.ac', 'rhone'), ('Engine/blocpiston.ac', 'bloc')]
DROPS = [r'^g4/(freins|aileH|aileB|propblur[DG]|propdisc[DG])$', r'^rhone[^/]*/moteurlow$',
         r'^interior/intvitres$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/caudron-g4/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'tissus[BH]?$|/(derivecouvre|dir[DG]couvre[EI])$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/(caches2?|trous|bol[DG]|tourvitres)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice[DG]$', 'prop'),
            (r'.', 'strut'),
        ],
        # The livery paints no ribs: they are drawn from the model, at the stations of the wings' own
        # ribs (acmaterials.py's) and at acmaterials.py's spacings on the tail.
        ribs=[
            dict(RIDGE, name='upper wing', objects=r'/(ailetissusH|aileron[DG]tissus)$', span='z', mirror=True,
                 stations=G4_UPPER),
            dict(RIDGE, name='lower wing', objects=r'/ailetissusB$', span='z', mirror=True, stations=G4_LOWER),
            dict(RIDGE, name='tailplane and elevator', objects=r'/proftissus$', span='z', mirror=True,
                 spacing=0.29, offset=0.268),
            dict(RIDGE, name='fins and rudders', objects=r'/(derivetissus|derivecouvre|dir[DG]couvre[EI])$', span='y',
                 spacing=0.2, offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/caudron-g4/interior',
                     rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/caudron-g4/seat', rules=[(r'.', 'interior')]),
    'engine': dict(source='Engine/engine.png', material='aircraft/caudron-g4/engine', rules=[(r'.', 'fittings')]),
}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|seat', dict(hardness=2.0, specularity=1.5)),
    (r'engine', dict(hardness=3.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
