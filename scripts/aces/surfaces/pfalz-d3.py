"""The Pfalz D.III: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, so the faces of its one texture, pfalz, are split by where they lie on
the model, in pfalz-d3.obj's axes: x toward the nose, y up, z toward the left wing. The upscales the
shipped textures were made from are not kept, so the diffuse maps stay as they are."""
from common import CLASSES, TAPE

AIRCRAFT = 'pfalz-d3'

SOURCE = '~/Coding/aces-sources/pfalz-d3/x/Pfalz-DIII'


def wing(P, N):
    upper = (P['y'] > 0.85) & (P['y'] < 1.45)
    lower = (P['y'] > -0.55) & (P['y'] < -0.1) & (abs(P['z']) > 0.4)
    return (upper | lower) & (abs(N['y']) > 0.3)


SKINS = {
    'pfalz': dict(
        source='Pfalz_DIII.png', material='aircraft/pfalz-d3/pfalz',
        parts=[
            ('wings', wing, 'ribbed'),
            ('tailplane', lambda P, N: (P['x'] < -1.9) & (P['y'] > 0.05) & (P['y'] < 0.35) & (abs(N['y']) > 0.5),
             'ribbed'),
            ('fin and rudder', lambda P, N: (P['x'] < -2.0) & (P['y'] > 0.2) & (abs(N['z']) > 0.6), 'ribbed'),
            ('wheel covers', lambda P, N: (P['y'] < -0.9) & (abs(N['z']) > 0.7), 'fabric'),
            ('tyres', lambda P, N: P['y'] < -0.9, 'tyre'),
            ('guns', lambda P, N: (P['x'] > 0.5) & (P['x'] < 2.2) & (P['y'] > 0.35) & (P['y'] < 0.75)
             & (abs(P['z']) < 0.25), 'gunmetal'),
            ('interplane struts', lambda P, N: (abs(P['z']) > 0.5) & (P['y'] > -0.1) & (P['y'] < 0.85)
             & (abs(N['y']) < 0.5), 'strut'),
            ('cowl', lambda P, N: P['x'] > 2.2, 'metal'),
            ('fuselage', None, 'fabric'),
        ],
        # The paint shades its ribs faintly under the lozenge, 0.278 m apart where they show clearest,
        # on the upper wing: an even comb of that spacing, laid on each large island.
        ribs=[dict(TAPE, name='wings and tail', objects=r'^(wings|tailplane|fin and rudder)$', span='z',
                   stations='comb', spacing=0.278, min_island=100000)],
    ),
    'panel': dict(source='cockpit/-PANELS-/Panel.png', material='aircraft/pfalz-d3/panel',
                  parts=[('instruments and cockpit', None, 'interior')]),
    'propeller': dict(source='objects/prop.png', material='aircraft/pfalz-d3/propeller',
                      parts=[('propeller', None, 'prop')]),
}

MATERIALS = [
    (r'pfalz', dict(hardness=2.0, specularity=1.5)),
    (r'panel', dict(hardness=2.0, specularity=1.5)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'screen_glass', dict(hardness=3.0, specularity=6.0)),
]
