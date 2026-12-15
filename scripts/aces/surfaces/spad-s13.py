"""The SPAD S.XIII: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, so each texture's faces are split by where they lie on the model, in
spad-s13.obj's axes: x toward the nose, y up, z toward the left wing."""
from common import CLASSES, TAPE

AIRCRAFT = 'spad-s13'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.087 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2.5

# SPAD_XIII.zip, extracted: X-Plane's own `SPAD XIII` directory. Each texture here is the original
# that the shipped one was upscaled from.
SOURCE = '~/Coding/aces-sources/spad13/x/SPAD XIII'
UP = '~/Coding/aces-sources/spad13/up/'


def upper_wing(P, N):
    return P['y'] > 0.75


def lower_wing(P, N):
    return P['y'] < -0.02


SKINS = {
    'ali': dict(
        source='objects/ALI.png', material='aircraft/spad-s13/ali', diffuse=UP + 'ALI_ultrasharp-4x.png',
        parts=[
            ('upper wing', lambda P, N: upper_wing(P, N) & (abs(N['y']) > 0.3), 'ribbed'),
            ('lower wing', lambda P, N: lower_wing(P, N) & (abs(N['y']) > 0.3), 'ribbed'),
            ('struts and wires', None, 'strut'),
        ],
        # The paint's ribs are a row of faint lines 0.156 m apart, the clearest under the upper wing.
        ribs=[dict(TAPE, name='wings', objects=r'wing$', span='z', stations='comb', spacing=0.156,
                   sag=0.001, strength=4.9, min_island=100000)],
    ),
    'stab': dict(
        source='objects/STAB.png', material='aircraft/spad-s13/stab', diffuse=UP + 'STAB_ultrasharp-4x.png',
        parts=[('tailplane and elevator', None, 'ribbed')],
        # Faint lines 0.258 m apart, found under the tailplane, where they are clearest.
        ribs=[dict(TAPE, name='tailplane', objects=r'^tailplane', span='z', stations='comb', spacing=0.258,
                   strength=5.6, min_island=100000)],
    ),
    'fuso': dict(
        source='objects/FUSO.png', material='aircraft/spad-s13/fuso', diffuse=UP + 'FUSO_ultrasharp-4x.png',
        parts=[
            ('fin and rudder', lambda P, N: (P['x'] < -2.0) & (P['y'] > 0.4) & (abs(N['z']) > 0.5), 'ribbed'),
            ('wheel covers', lambda P, N: (P['y'] < -0.8) & (P['x'] > 1.6) & (abs(N['z']) > 0.7), 'fabric'),
            ('tyres', lambda P, N: (P['y'] < -0.8) & (P['x'] > 1.6), 'tyre'),
            ('cabane struts', lambda P, N: (P['y'] > 0.62) & (P['x'] > 0.8), 'strut'),
            ('cowl and panels', lambda P, N: P['x'] > 1.2, 'metal'),
            ('fuselage', None, 'fabric'),
        ],
        ribs=[dict(TAPE, name='fin and rudder', objects=r'^fin and rudder$', span='y', spacing=0.2,
                   offset=0.0, strength=4.2)],
    ),
    'dentro': dict(
        source='objects/DENTRO.png', material='aircraft/spad-s13/dentro',
        parts=[
            ('guns', lambda P, N: (P['y'] > 0.45) & (P['x'] > 1.45), 'gunmetal'),
            ('cockpit', None, 'interior'),
        ],
    ),
    'cockpit': dict(source='cockpit_inn.png', material='aircraft/spad-s13/cockpit',
                    parts=[('instruments and controls', None, 'fittings')]),
    'panel': dict(source='cockpit/-PANELS-/panel.png', material='aircraft/spad-s13/panel',
                  parts=[('instrument faces', None, 'gauge')]),
    'propeller': dict(source='objects/elica.png', material='aircraft/spad-s13/propeller',
                      parts=[('propeller', None, 'prop')]),
}

MATERIALS = [
    (r'(ali|stab|fuso)(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),     # and their liveries'
    (r'dentro', dict(hardness=2.0, specularity=1.5)),
    (r'cockpit', dict(hardness=3.0, specularity=2.0)),
    (r'panel', dict(hardness=2.0, specularity=2.0)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'fuso_glass', dict(hardness=3.0, specularity=6.0)),
]
