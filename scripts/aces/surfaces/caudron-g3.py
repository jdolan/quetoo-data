"""The Caudron G.3: what each of its parts is made of, and how each looks. See acsurfaces.py."""
import os
from common import CLASSES, RIDGE

AIRCRAFT = 'caudron-g3'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.098 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2.25

# FGAddon's Caudron-G3/Models, converted as target/aces/docs/models-caudron-g3.txt says, from the
# prepared copy of g3.ac (its fabric made opaque; its UVs are the original's). The engine's turned
# cylinder blocks take the engine's texture as rhone.ac does; blocpiston.ac stands for them. Its linen
# is the *tissus and *couvre objects; the control surfaces' own objects (aileronD, profondeur, derive,
# directionD ...) are their wooden frames, which sample the struts' wood, as the struts do.
SOURCE = '~/Coding/aces-sources/caudron-g3/dl/x/Caudron-G3/Models'
FILES = [(os.path.expanduser('~/Coding/aces-sources/caudron-g3/work/Models/g3.ac'), 'g3'),
         ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Seat/seat.ac', 'seat'), ('Engine/rhone.ac', 'rhone'), ('Engine/blocpiston.ac', 'bloc')]
DROPS = [r'^g3/(propblur|propdisc|freins|aileH|aileB)$', r'^rhone/moteurlow$', r'/HDR[^/]*$',
         r'^interior/intvitres$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/caudron-g3/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'tissus[BH]?$|/(derivecouvre|dir[DG]couvre)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/(capot|trous|bol|tourvitres)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        # The livery paints no ribs: they are drawn from the model, at acmaterials.py's spacings.
        ribs=[
            dict(RIDGE, name='upper wing', objects=r'/(ailetissusH|aileron[DG]tissus)$', span='z', mirror=True,
                 spacing=0.3, offset=0.0),
            dict(RIDGE, name='lower wing', objects=r'/ailetissusB$', span='z', mirror=True, spacing=0.3,
                 offset=0.0),
            dict(RIDGE, name='tailplane and elevator', objects=r'/proftissus$', span='z', mirror=True,
                 spacing=0.25, offset=0.0),
            dict(RIDGE, name='fins and rudders', objects=r'/derivetissus$', span='y', spacing=0.2, offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/caudron-g3/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/caudron-g3/panel',
                  rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/caudron-g3/seat', rules=[(r'.', 'interior')]),
    'engine': dict(source='Engine/engine.png', material='aircraft/caudron-g3/engine', rules=[(r'.', 'fittings')]),
}

UNIFORM = {'alt': 0.6, 'asi': 0.6, 'tach': 0.6}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'engine', dict(hardness=3.0, specularity=2.0)),
    (r'alt|asi|tach', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
