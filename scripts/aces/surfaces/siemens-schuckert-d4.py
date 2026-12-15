"""The Siemens-Schuckert D.IV: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, and this aircraft's UVs are a palette: 80 to 100 per cent of the texels
its textures use are shared by faces from different places on the model. So each texture is classed by
its swatches, what each is painted as (REGIONS), not by where its faces lie, and no rib can be drawn
on it: a rib drawn in metres from a texel's place would be wrong for all but one of the faces that
share it. The wings' faces are given UVs of their own (UNWRAP), so they have ribs."""
from common import CLASSES, RIDGE

AIRCRAFT = 'siemens-schuckert-d4'

# The engine's cooling fins are painted as fine light and dark steps: relief, which metal's usual
# faint detail, faded at every step as if it were a marking, would lose. Its metal keeps them; the
# cowl's metal is flat paint, which takes no relief either way.
# The lozenge's hexagons are flat colour, whose upscaler mottle the linen's full detail raises into
# blisters: the linen keeps its weave and little detail, on the wings and elsewhere.
CLASSES = dict(CLASSES, metal=dict(CLASSES['metal'], detail=6.0), fabric=dict(CLASSES['fabric'], detail=3.0),
               ribbed=dict(CLASSES['ribbed'], detail=3.0))

SOURCE = '~/Coding/aces-sources/siemens-schuckert-d4/x/Siemens Schuckert D-IV to upload'
UP = '~/Coding/aces-sources/siemens-schuckert-d4/up/'

# The wings' own layout (acunwrap.py): each wing's top and underside a planform seen from above, in a
# texture of 2048 by 1024, at about 200 texels a metre (the palette's strip had 210 to 220), half the
# video memory of the palette's 2048 px; the struts' and cables' swatches, and the lozenge the two
# broad interplane struts sample, copied at half their scale below them. Baked from the package's
# texture, its upscale and the shipped diffuse, the first two into UNW.
UNW = '~/Coding/aces-sources/siemens-schuckert-d4/unwrapped/'
UNWRAP = dict(
    material='aircraft/siemens-schuckert-d4/wings',
    size=(2048, 1024),
    # The lozenge's strip, which the wings' faces sample; the struts' swatches are below it.
    palette=(0.0, 0.0, 1.0, 0.3),
    planforms=[('upper wing', (0.95, 1.15)), ('lower wing', (-0.40, -0.05))],
    keep=0.5,
    images=[('wings.jpg', 'wings.jpg'),
            (SOURCE + '/objects/voilure_paint.png', UNW + 'voilure_paint.png'),
            (UP + 'voilure_paint_ultrasharp-4x.png', UNW + 'voilure_paint_ultrasharp-4x.png')],
)

SKINS = {
    # The wings' and ailerons' planforms, above; below them, the lozenge of the two broad interplane
    # struts, and the cables' and the other struts' swatches. From UNWRAP's bakes of the package's
    # texture and its upscale. The ribs are smooth ridges, at a spacing guessed (0.30 m), as the
    # D.IV's drawings to hand do not give it.
    'wings': dict(source='../../unwrapped/voilure_paint.png', material='aircraft/siemens-schuckert-d4/wings',
                  diffuse=UNW + 'voilure_paint_ultrasharp-4x.png', parts=[('wings', None, 'ribbed')],
                  ribs=[dict(RIDGE, name='wings', objects=r'^wings$', span='z', mirror=True, spacing=0.30,
                             offset=0.0)]),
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

# The wings' undersides off-white, not lozenge, and the two broad interplane struts aluminium: Jay's
# choice. UNWRAP's layout puts each wing's underside in its own band, which these cover with half of
# the margin about it, where its leading and trailing edges are unrolled; the struts' lozenge is the
# first rectangle along the foot.
PAINTS = [
    dict(skin='wings', rect=(8, 225, 1708, 446), colour=(228, 225, 212), uneven=0.02),
    dict(skin='wings', rect=(8, 661, 1708, 882), colour=(228, 225, 212), uneven=0.02),
    dict(skin='wings', rect=(16, 891, 215, 1004), colour=(172, 175, 178), uneven=0.02),
]

# The relief as the engine draws it twice the maps' slopes, near the D.VII's: see LIVERIES.md.
ROUGHNESS = 2.0

REGIONS = [
    # UNWRAP's layout: the interplane struts, now aluminium, then the cables' and struts' swatches.
    dict(skin='wings', rect=(16, 891, 215, 1004), cls='metal'),
    dict(skin='wings', rect=(231, 891, 699, 1008), cls='strut'),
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
