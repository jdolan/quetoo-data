"""The Pfalz D.III: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, so the faces of its one texture, pfalz, are split by where they lie on
the model, in pfalz-d3.obj's axes: x toward the nose, y up, z toward the left wing. The upscales the
shipped textures were made from are not kept, so the diffuse maps stay as they are."""
import numpy as np
from common import CLASSES, TAPE

AIRCRAFT = 'pfalz-d3'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.118 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.75

SOURCE = '~/Coding/aces-sources/pfalz-d3/x/Pfalz-DIII'


def struts(P, N, Q):
    """The splayed wooden interplane struts and the inverted-U centre-section struts, whole: each a piece
    of the mesh, joined through its corners (Q, its bounds)."""
    lo, hi = Q['lo'], Q['hi']
    zmin = np.minimum(abs(lo[:, 2]), abs(hi[:, 2]))
    zmax = np.maximum(abs(lo[:, 2]), abs(hi[:, 2]))
    interplane = (zmin > 2.0) & (hi[:, 1] - lo[:, 1] > 0.8) & (Q['faces'] > 50)
    cabane = ((zmax <= 0.85) & (lo[:, 0] > 1.0) & (hi[:, 0] < 2.6) & (lo[:, 1] > 0.3) & (lo[:, 1] < 0.8)
              & (hi[:, 1] > 1.0) & (hi[:, 1] < 1.25))
    return interplane | cabane


def struts_and_legs(P, N, Q):
    """The struts, and the legs of the centre-section struts, which the mesh joins to the fuselage: the
    faces between the fuselage and the wing's centre section, of those that sample the lozenge."""
    legs = ((P['x'] > 1.3) & (P['x'] < 2.4) & (abs(P['z']) > 0.15) & (abs(P['z']) < 0.85) & (P['y'] > 0.45)
            & (P['y'] < 1.0))
    return struts(P, N, Q) | legs


def centre(P, N, Q):
    """The pieces on the upper wing's centre section: the flush radiator (to starboard), the gravity
    tank (to port), the radiator's filler and the fittings."""
    lo, hi = Q['lo'], Q['hi']
    zmax = np.maximum(abs(lo[:, 2]), abs(hi[:, 2]))
    return (zmax < 0.85) & (lo[:, 0] > 1.3) & (hi[:, 0] < 2.45) & (lo[:, 1] > 0.98) & ((hi - lo).max(1) < 1.0)


def wing(P, N):
    upper = (P['y'] > 0.85) & (P['y'] < 1.45)
    lower = (P['y'] > -0.55) & (P['y'] < -0.1) & (abs(P['z']) > 0.4)
    return (upper | lower) & (abs(N['y']) > 0.3)


SKINS = {
    'pfalz': dict(
        source='Pfalz_DIII.png', material='aircraft/pfalz-d3/pfalz',
        parts=[
            ('radiator and tank', centre, 'metal'),
            ('struts', struts, 'strut'),
            ('wings', wing, 'ribbed'),
            ('tailplane', lambda P, N: (P['x'] < -1.9) & (P['y'] > 0.05) & (P['y'] < 0.35) & (abs(N['y']) > 0.5),
             'ribbed'),
            ('fin and rudder', lambda P, N: (P['x'] < -2.0) & (P['y'] > 0.2) & (abs(N['z']) > 0.6), 'ribbed'),
            ('wheel covers', lambda P, N: (P['y'] < -0.9) & (abs(N['z']) > 0.7), 'fabric'),
            ('tyres', lambda P, N: P['y'] < -0.9, 'tyre'),
            ('guns', lambda P, N: (P['x'] > 0.5) & (P['x'] < 2.2) & (P['y'] > 0.35) & (P['y'] < 0.75)
             & (abs(P['z']) < 0.25), 'gunmetal'),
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

# The palette maps the struts and the radiator's and tank's panels onto the wings' lozenge, so they
# wore it. `acsurfaces.py split` gave them texels of their own, in free corners of the texture, and
# painted them: the wooden struts in the factory's silver-grey (silbergrau), the radiator's and the
# tank's panels in bare metal.
# The parts whose texels are the lozenge's bands (the palette puts the tyres and wheel covers there).
LOZENGE = ['wings', 'tailplane', 'fin and rudder', 'tyres', 'wheel covers']
SPLITS = [
    dict(name='struts', skin='pfalz', test=struts_and_legs, wearing=LOZENGE, rect=(921, 498, 1113, 690),
         colour=(168, 170, 166), cls='strut'),
    dict(name='radiator and tank', skin='pfalz', test=centre, wearing=LOZENGE, rect=(2, 1500, 98, 1694),
         colour=(150, 152, 155), cls='metal'),
]

MATERIALS = [
    (r'pfalz', dict(hardness=2.0, specularity=1.5)),
    (r'panel', dict(hardness=2.0, specularity=1.5)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'screen_glass', dict(hardness=3.0, specularity=6.0)),
]
