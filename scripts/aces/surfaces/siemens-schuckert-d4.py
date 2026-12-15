"""The Siemens-Schuckert D.IV: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, and this aircraft's UVs are a palette: 80 to 100 per cent of the texels
its textures use are shared by faces from different places on the model. So each texture is classed by
its swatches, what each is painted as (REGIONS), not by where its faces lie, and no rib can be drawn:
a rib drawn in metres from a texel's place would be wrong for all but one of the faces that share it."""
from common import CLASSES, TAPE

AIRCRAFT = 'siemens-schuckert-d4'

# The engine's cooling fins are painted as fine light and dark steps: relief, which metal's usual
# faint detail, faded at every step as if it were a marking, would lose. Its metal keeps them; the
# cowl's metal is flat paint, which takes no relief either way.
# The lozenge's hexagons are flat colour, whose upscaler mottle the linen's full detail raises into
# blisters: the linen keeps its weave and little detail.
CLASSES = dict(CLASSES, metal=dict(CLASSES['metal'], detail=6.0), fabric=dict(CLASSES['fabric'], detail=3.0))

SOURCE = '~/Coding/aces-sources/siemens-schuckert-d4/x/Siemens Schuckert D-IV to upload'
UP = '~/Coding/aces-sources/siemens-schuckert-d4/up/'

SKINS = {
    # The lozenge's strip is the wings, ailerons and the rest of the fabric; below it, the cables' and
    # the struts' swatches.
    'wings': dict(source='objects/voilure_paint.png', material='aircraft/siemens-schuckert-d4/wings',
                  diffuse=UP + 'voilure_paint_ultrasharp-4x.png', parts=[('wings', None, 'fabric')]),
    # The fuselage's texture, which the cockpit's material shares: the blue plywood skin is the rest.
    'fuselage': dict(source='objects/fuselage_paint.png', material='aircraft/siemens-schuckert-d4/fuselage',
                     aliases=['aircraft/siemens-schuckert-d4/interior'], parts=[('fuselage', None, 'plywood')]),
    # The engine's texture, which the propeller's material shares: metal, but for the blade's swatch.
    'engine': dict(source='objects/moteur_paint.png', material='aircraft/siemens-schuckert-d4/engine',
                   aliases=['aircraft/siemens-schuckert-d4/propeller'], parts=[('engine', None, 'metal')],
                   edge_fade=(1.0, 2.0)),
    'spandau': dict(source='objects/spandau_paint.png', material='aircraft/siemens-schuckert-d4/spandau',
                    parts=[('guns', None, 'gunmetal')]),
}

REGIONS = [
    dict(skin='wings', rect=(110, 750, 1900, 1240), cls='strut'),
    # The cowl's grey, which the cockpit's walls share.
    dict(skin='fuselage', rect=(1335, 55, 1995, 515), cls='metal'),
    # The lozenge of the elevator and the axle's wing, and the rudder's white.
    dict(skin='fuselage', rect=(65, 695, 1475, 1105), cls='fabric'),
    dict(skin='fuselage', rect=(0, 1145, 725, 1635), cls='fabric'),
    # The ventral fin's and tail skid's wood, and the struts' and undercarriage's dark grey.
    dict(skin='fuselage', rect=(1565, 600, 1700, 1125), cls='strut'),
    dict(skin='fuselage', rect=(1725, 600, 1860, 1155), cls='strut'),
    # The wheels, and the coaming's and cockpit's leather and wood.
    dict(skin='fuselage', rect=(1565, 1495, 1990, 1895), cls='tyre'),
    dict(skin='fuselage', rect=(890, 1688, 1540, 2048), cls='interior'),
    dict(skin='engine', rect=(1790, 170, 2048, 1280), cls='prop'),
]

MATERIALS = [
    (r'wings|fuselage|interior', dict(hardness=2.0, specularity=1.5)),
    (r'engine|propeller', dict(hardness=2.5, specularity=2.0)),
    (r'spandau', dict(hardness=2.5, specularity=2.0)),
]
