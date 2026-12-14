"""The Nieuport 17: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, so each texture's faces are split by where they lie on the model, in
nieuport-17.obj's axes: x toward the nose, y up, z toward the left wing. The XP12 package's author
made normal maps for the wings and the fuselage (ALI_NML.png, FUSO_NML.png): faint, but drawn where
the ribs, seams and panels are, so they are raised and kept, as the D.VII's are, in place of ribs
found in the paint."""
from common import CLASSES

AIRCRAFT = 'nieuport-17'

# Nieuport XVII_12_0_4.zip, extracted, and the upscales its notes describe.
SOURCE = '~/Coding/aces-sources/nieuport-n17/x/Nieuport XVII_12_0_4'
UP = '~/Coding/aces-sources/nieuport-n17/up/'

# Where an authored map gives the relief, the paint's own detail would only double it.
CLASSES = dict(CLASSES, ribbed=dict(CLASSES['ribbed'], detail=0.0),
               fabric=dict(CLASSES['fabric'], detail=0.0))

SKINS = {
    'ali': dict(
        source='objects/ALI.png', material='aircraft/nieuport-17/ali', diffuse=UP + 'ALI_ultrasharp-4x.png',
        parts=[
            ('wings and tailplane', lambda P, N: abs(N['y']) > 0.25, 'ribbed'),
            ('struts, wires and edges', None, 'strut'),
        ],
        authored=dict(path='objects/ALI_NML.png', strength=22.0, smooth=1.0, classes=['ribbed']),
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
        # The rudder's ribs are in the authored map.
        authored=dict(path='objects/FUSO_NML.png', strength=6.0, smooth=1.0),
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
    (r'ali|fuso', dict(hardness=2.0, specularity=1.5)),
    (r'dentro', dict(hardness=2.0, specularity=1.5)),
    (r'cockpit|mirror', dict(hardness=3.0, specularity=2.0)),
    (r'rhone', dict(hardness=3.0, specularity=2.0)),
    (r'panel|clock', dict(hardness=2.0, specularity=2.0)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'screen_glass', dict(hardness=3.0, specularity=6.0)),
]
