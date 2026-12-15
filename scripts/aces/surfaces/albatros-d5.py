"""The Albatros D.Va: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, so each texture's faces are split by where they lie on the model, in
albatros-d5.obj's axes: x toward the nose, y up, z toward the left wing. The author's normal maps
are not used: the wings' are a fine weave that aliases, with OpenGL's green, and the fuselage's next
to flat (target/aces/docs/models-albatros-d5.txt)."""
import numpy as np
from common import CLASSES, TAPE

AIRCRAFT = 'albatros-d5'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.104 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2

SOURCE = '~/Coding/aces-sources/albatros-d5a/x/Albatros_DVa'
UP = '~/Coding/aces-sources/albatros-d5a/up/'


def small(Q):
    return Q['faces'] < 200


def radiator(P, N, Q):
    """The radiator's grille, flush in the upper wing's centre section, to starboard."""
    zmax = np.maximum(abs(Q['lo'][:, 2]), abs(Q['hi'][:, 2]))
    return small(Q) & (Q['lo'][:, 1] > 1.05) & (zmax < 0.7)


def struts(P, N, Q):
    """The interplane V struts, the centre-section N struts and their fittings: every small piece."""
    return small(Q)


def wings(texture):
    return dict(
        source='objects/Albatros_DVa_%s.png' % texture, material='aircraft/albatros-d5/' + texture.replace(
            'left_wings', 'wings_left').replace('right_wings', 'wings_right'),
        diffuse=UP + 'Albatros_DVa_%s_remacri-4x.png' % texture,
        parts=[('radiator', radiator, 'metal'), ('struts', struts, 'strut'), ('wings', None, 'ribbed')],
        # The liveries paint the rib tapes as pale lines, 0.34 m apart: an even comb of that spacing,
        # laid on each large island.
        ribs=[dict(TAPE, name='wings', objects=r'^wings$', span='z', stations='comb', spacing=0.34,
                   min_island=100000)])


def tail_fabric(P, N, Q):
    """The tailplane and elevator, flat and wide, and the rudder, aft of the fin's post: linen over
    steel tube. The fins, above and below, are the fuselage's plywood."""
    lo, hi = Q['lo'], Q['hi']
    zmax = np.maximum(abs(lo[:, 2]), abs(hi[:, 2]))
    flat = (lo[:, 0] < -1.5) & (hi[:, 1] - lo[:, 1] < 0.1) & (zmax > 0.5)
    rudder = (lo[:, 0] < -3.0) & (zmax < 0.05) & (lo[:, 1] > 0.25)
    return flat | rudder


def undercarriage(P, N, Q):
    return small(Q) & (Q['lo'][:, 1] < -0.9)


def guns(P, N, Q):
    """The two Spandaus before the cockpit, either side of the centre line."""
    lo, hi = Q['lo'], Q['hi']
    zc = (lo[:, 2] + hi[:, 2]) / 2
    return (lo[:, 0] > 1.5) & (hi[:, 0] < 2.5) & (lo[:, 1] > 0.6) & (abs(zc) > 0.1) & (abs(zc) < 0.35)


def engine(P, N, Q):
    """The engine and what is forward of the cockpit: pieces wholly before it."""
    return Q['lo'][:, 0] > 1.25


SKINS = {
    'wings_left': wings('left_wings'),
    'wings_right': wings('right_wings'),
    'fuselage': dict(
        source='objects/Albatros_DVa_fuselage.png', material='aircraft/albatros-d5/fuselage',
        diffuse=UP + 'Albatros_DVa_fuselage_remacri-4x.png',
        parts=[('spinner', lambda P, N: P['x'] > 3.4, 'metal'),
               ('undercarriage', undercarriage, 'strut'),
               ('tailplane, elevator and rudder', tail_fabric, 'fabric'),
               ('fuselage and fins', None, 'plywood')]),
    # The cockpit's material is the parts texture's, at another roughness: its faces sample it too.
    'parts': dict(
        source='objects/Parts.png', material='aircraft/albatros-d5/parts', aliases=['aircraft/albatros-d5/cockpit'],
        parts=[('elevator horns', lambda P, N: P['x'] < -2.5, 'fittings'),
               ('guns', guns, 'gunmetal'),
               ('engine', engine, 'metal'),
               ('cockpit and fuselage inside', None, 'interior')]),
    'wheels': dict(
        source='objects/wheels.png', material='aircraft/albatros-d5/wheels',
        parts=[('covers', lambda P, N: abs(N['z']) > 0.7, 'fabric'), ('tyres', None, 'tyre')]),
    'propeller': dict(source='../../prop/prop.png', material='aircraft/albatros-d5/propeller',
                      parts=[('propeller', None, 'prop')]),
}

# The plates where the centre-section struts meet the upper wing sample a grey square of their own.
REGIONS = [dict(skin='wings_right', rect=(1930, 40, 2048, 170), cls='fittings')]

UNIFORM = {'ias': 0.5, 'instruments': 0.6}

MATERIALS = [
    (r'(wings_left|wings_right|fuselage)(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),
    (r'parts|cockpit', dict(hardness=2.0, specularity=1.5)),
    (r'wheels', dict(hardness=2.0, specularity=1.5)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'ias|instruments', dict(hardness=2.0, specularity=2.0)),
    (r'screen_glass', dict(hardness=3.0, specularity=6.0)),
]
