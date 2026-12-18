"""The Nieuport 17: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, so each texture's faces are split by where they lie on the model, in
nieuport-17.obj's axes: x toward the nose, y up, z toward the left wing. The XP12 package's author
made normal maps for the wings and the fuselage (ALI_NML.png, FUSO_NML.png): faint, but drawn where
the seams and panels are, so they are raised and kept, as the D.VII's are. Their ribs were crisp
lines and stitched tapes: the ribs are smooth ridges instead, the D.VII's style, where the paint
draws them."""
from common import CLASSES, RIDGE

AIRCRAFT = 'nieuport-17'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.098 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2.25

# Nieuport XVII_12_0_4.zip, extracted, and the upscales its notes describe.
SOURCE = '~/Coding/aces-sources/nieuport-n17/x/Nieuport XVII_12_0_4'
UP = '~/Coding/aces-sources/nieuport-n17/up/'

# Where an authored map gives the relief, the paint's own detail would only double it; on the wings,
# it would raise the ribs' painted lines into crisp seams over their ridges.
CLASSES = dict(CLASSES, ribbed=dict(CLASSES['ribbed'], detail=0.0),
               fabric=dict(CLASSES['fabric'], detail=0.0))

# The ribs' lines that ALI.png paints on the wings' tops, in metres along z (toward the left wing);
# its undersides paint few. Each wing's paint misses one, where the author's normal map has it or the
# other side does: +0.71 m on the upper wing, +1.26 m on the lower.
N17_UPPER = [-3.75, -3.42, -3.07, -2.75, -2.45, -2.15, -1.80, -1.38, -1.02, -0.68, -0.38, -0.01, 0.20, 0.46, 0.71,
             0.96, 1.25, 1.51, 1.84, 2.12, 2.45, 2.76, 3.07, 3.35, 3.63, 3.89]
N17_LOWER = [-3.47, -3.16, -2.88, -2.55, -2.27, -1.98, -1.65, -1.27, -0.87, -0.46, 0.48, 0.87, 1.26, 1.66,
             2.00, 2.31, 2.58, 2.88, 3.15, 3.40, 3.64]

# A wing's or the tailplane's faces are of pieces no more than a quarter of a metre thick, and of many
# faces. A strut leaning across the wing's texture has faces that face up or down as a wing's do, but its
# piece is a metre tall; and a fitting's plates (a cabane's, a wire's), whose UVs the author laid over the
# struts' wood, are pieces of a few faces. The ribs are not drawn on either, where they would streak the
# strut's wood.
def SLAB(pc):
    return ((pc['hi'][:, 1] - pc['lo'][:, 1]) < 0.25) & (pc['faces'] > 40)


# The tail's ribs are closer than the wings' (0.19 m and 0.223 m, to the wings' 0.26 to 0.41), so that at
# the wings' strength of 8 (RIDGE) their ridges stand closer, and the small surfaces look corrugated. The
# strength follows the spacing, as a ridge's flank slope does: the tailplane's is 0.6 of the wings', and
# the rudder's, whose ribs are a little further apart and which showed a touch too much, 0.75.
TAIL_STRENGTH = 4.8
RUDDER_STRENGTH = 6.0

SKINS = {
    'ali': dict(
        source='objects/ALI.png', material='aircraft/nieuport-17/ali', diffuse=UP + 'ALI_ultrasharp-4x.png',
        parts=[
            ('tailplane', lambda P, N, pc: SLAB(pc) & (abs(N['y']) > 0.25) & (P['x'] < -1.5), 'ribbed'),
            ('upper wing', lambda P, N, pc: SLAB(pc) & (abs(N['y']) > 0.25) & (P['y'] > 0.4), 'ribbed'),
            ('lower wing', lambda P, N, pc: SLAB(pc) & (abs(N['y']) > 0.25), 'ribbed'),
            ('struts, wires and edges', None, 'strut'),
        ],
        # The ribs as smooth ridges, under the lines ALI.png paints for them (N17_UPPER, N17_LOWER), and
        # on the tailplane at the spacing of its lines, in place of ALI_NML.png's ribs, which were
        # crisp lines and stitched tapes.
        ribs=[
            dict(RIDGE, name='upper wing', objects=r'^upper wing$', span='z', stations=N17_UPPER, steady=True),
            dict(RIDGE, name='lower wing', objects=r'^lower wing$', span='z', stations=N17_LOWER, steady=True),
            dict(RIDGE, name='tailplane', objects=r'^tailplane$', span='z', mirror=True, spacing=0.19,
                 offset=0.17, steady=True, strength=TAIL_STRENGTH),
        ],
    ),
    'fuso': dict(
        source='objects/FUSO.png', material='aircraft/nieuport-17/fuso', diffuse=SOURCE + '/objects/FUSO.png',
        parts=[
            ('rudder', lambda P, N: (P['x'] < -1.97) & (P['y'] > 0.42) & (abs(N['z']) > 0.5), 'ribbed'),
            ('wheel covers', lambda P, N: (P['y'] < -0.8) & (P['x'] > 1.6) & (abs(N['z']) > 0.7), 'fabric'),
            ('tyres', lambda P, N: (P['y'] < -0.8) & (P['x'] > 1.6), 'tyre'),
            ('undercarriage', lambda P, N: P['y'] < -0.45, 'strut'),
            ('cowl and panels', lambda P, N: P['x'] > 1.55, 'metal'),
            ('fuselage', None, 'fabric'),
        ],
        # The rudder's ribs as ridges, at the lines FUSO.png and FUSO_NML.png draw for them; the authored
        # map's seams and panels for the rest.
        ribs=[dict(RIDGE, name='rudder', objects=r'^rudder$', span='y', spacing=0.223, offset=0.43,
                    strength=RUDDER_STRENGTH)],
        authored=dict(path='objects/FUSO_NML.png', strength=6.0, smooth=1.0,
                      classes=['fabric', 'tyre', 'strut', 'metal']),
    ),
    'dentro': dict(
        source='objects/DENTRO.png', material='aircraft/nieuport-17/dentro',
        parts=[
            ('gun', lambda P, N: (P['y'] > 0.45) & (P['x'] > 1.45), 'gunmetal'),
            ('cockpit', None, 'interior'),
        ],
        authored=dict(path='objects/DENTRO_NML.png', strength=3.0, smooth=1.0),
    ),
    'cockpit': dict(source='cockpit_inn.png', material='aircraft/nieuport-17/cockpit',
                    parts=[('instruments and controls', None, 'fittings')]),
    'panel': dict(source='cockpit/-PANELS-/panel.png', material='aircraft/nieuport-17/panel',
                  parts=[('instrument faces', None, 'gauge')]),
    'clock': dict(source='objects/instruments/clock.png', material='aircraft/nieuport-17/clock',
                  parts=[('clock', None, 'gauge')]),
    'mirror': dict(source='objects/mirror.png', material='aircraft/nieuport-17/mirror',
                   parts=[('mirror', None, 'fittings')]),
    'rhone': dict(source='objects/motore.png', material='aircraft/nieuport-17/rhone',
                  parts=[('engine', None, 'fittings')]),
    'propeller': dict(source='objects/elica.png', material='aircraft/nieuport-17/propeller',
                      parts=[('propeller', None, 'prop')]),
}

MATERIALS = [
    (r'(ali|fuso)(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),     # and their liveries'
    (r'dentro', dict(hardness=2.0, specularity=1.5)),
    (r'cockpit|mirror', dict(hardness=3.0, specularity=2.0)),
    (r'rhone', dict(hardness=3.0, specularity=2.0)),
    (r'panel|clock', dict(hardness=2.0, specularity=2.0)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'screen_glass', dict(hardness=3.0, specularity=6.0)),
]
