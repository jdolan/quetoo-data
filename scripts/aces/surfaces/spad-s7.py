"""The SPAD VII: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, TAPE

AIRCRAFT = 'spad-s7'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.133 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.5

# FGAddon's SPAD-VII/Models, converted as target/aces/docs/models-spad-s7.txt says. The
# instruments' faces take textures of their own, flat.
SOURCE = '~/Coding/aces-sources/fg-src/spad7/Models'

# The livery's mottle is paint, not relief: a third of the paint's detail the others take.
CLASSES = dict(CLASSES, ribbed=dict(CLASSES['ribbed'], detail=4.0), fabric=dict(CLASSES['fabric'], detail=5.0))
FILES = [('spadvii.ac', 'spadvii'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Seat/seat.ac', 'seat')]
DROPS = [r'^spadvii/(propblur|propdisc)$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/spad-s7/texture',
        diffuse='~/Coding/aces-sources/up/spad7_texture.png',
        rules=[
            (r'/(ailes[HB]|aileron[DG]|derive|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/guns$', 'gunmetal'),
            (r'/(echappes|trous|bol|tourvitres|divers)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        # The livery paints no ribs: they are drawn from the model, at acmaterials.py's spacings.
        ribs=[
            dict(TAPE, name='upper wing', objects=r'/(ailesH|aileron[DG])$', span='z', mirror=True, spacing=0.29,
                 offset=0.0),
            dict(TAPE, name='lower wing', objects=r'/ailesB$', span='z', mirror=True, spacing=0.29, offset=0.40),
            dict(TAPE, name='tailplane and elevator', objects=r'/profondeur$', span='z', mirror=True,
                 spacing=0.22, offset=0.0),
            dict(TAPE, name='fin and rudder', objects=r'/(derive|direction)$', span='y', spacing=0.2, offset=0.5),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/spad-s7/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/spad-s7/panel', rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/spad-s7/seat', rules=[(r'.', 'interior')]),
}

UNIFORM = {k: 0.6 for k in ('alt', 'divers', 'fuelselector', 'pump', 'turn')}

MATERIALS = [
    (r'texture(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'alt|divers|fuelselector|pump|turn', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
