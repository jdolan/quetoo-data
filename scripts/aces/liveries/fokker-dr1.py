"""The Fokker Dr.I's liveries: see aclivery.py. The default is the model's own: a red upper wing, tail,
cowling and wheels, the rest of the upper surfaces and the forward fuselage olive, the undersides pale
blue. The parts that share texels limit what a livery can paint apart (LIVERIES.md, section 2): the
cowling's front ring is the wheel covers' disc, and the struts are one strip."""
import numpy as np

AIRCRAFT = 'fokker-dr1'

# The skin's own paints, as the shipped diffuse has them.
# STRUTS is the undercarriage legs' strip; the interplane and cabane struts' is OLIVE.
RED, OLIVE, BLUE, STRUTS = (184, 40, 38), (89, 107, 77), (185, 214, 218), (169, 199, 196)
# A livery's.
WHITE, YELLOW, CREAM = (232, 230, 222), (222, 182, 40), (236, 232, 214)


TAIL = r'/(hstab|left_elevator|right_elevator)$'


def under(P, N):
    return N['y'] < -0.5


def above(P, N):
    return N['y'] >= -0.5

# The tailplane's and elevators' tops and undersides share their texels: they take one paint, the
# tops'. A step that paints the undersides leaves them out.


def rudder(P, N):
    # The rudder behind the fuselage's end, and above it.
    return (P['x'] < -2.2) | (P['y'] > 0.4)


def aft(P, N):
    # The fuselage aft of the cockpit, where the model's own paint turns from olive to red.
    return P['x'] < -0.05


def sides(P, N):
    return np.abs(N['z']) > 0.7


def cowl(P, N):
    # The cowling's barrel, ahead of the fuselage; not the upper wing's leading edge above it, nor the
    # wheels below, which share its front ring.
    return (P['x'] > 2.3) & (np.abs(P['y']) < 0.75) & (np.abs(P['z']) < 0.9)


def voss_face(P, N):
    """Werner Voss's face on the cowling of F.I 103/17, broadly as the photographs show it: an eye
    and its brow high on either side of the barrel, and a moustache's curl below each. The barrel's
    front ring is the wheel covers' disc, so nothing is drawn there."""
    theta = np.degrees(np.arctan2(P['z'], P['y']))             # 0 at the top, + toward the left
    x = P['x']
    colour = np.zeros(x.shape + (3,), np.float32)
    cover = np.zeros(x.shape, np.float32)
    black, white = (0.04, 0.04, 0.04), (0.96, 0.95, 0.9)
    for side in (-1, 1):
        t = side * theta                                          # this side's angle from the top
        eye = ((t - 34) / 13.0) ** 2 + ((x - 2.62) / 0.065) ** 2 < 1
        pupil = ((t - 34) / 6.0) ** 2 + ((x - 2.625) / 0.032) ** 2 < 1
        ring = np.hypot((t - 34) / 21.0, (x - 2.60) / 0.10)
        brow = (np.abs(ring - 1.0) < 0.13) & (t < 34) & (x > 2.56)
        tache_t = 50 + 45 * np.clip((2.73 - x) / 0.16, 0, 1)      # it curls down and back
        tache = (np.abs(t - tache_t) < 6.0 * (1.0 - 0.6 * np.clip((2.73 - x) / 0.16, 0, 1))) & (x > 2.57) & (x < 2.74)
        for m, c in ((eye, white), (pupil, black), (brow, black), (tache, black)):
            colour[m] = c
            cover[m] = 1
    return colour, cover


ABOUT = {
    'factory': "A Dr.I as Fokker delivered it in early 1918: olive streaked over the upper surfaces and sides, pale "
               "blue below, white cross fields and rudder.",
    'richthofen': "Manfred von Richthofen's 425/17, all red, with a white rudder.",
    'lothar': "Lothar von Richthofen's 454/17, March 1918: factory olive and pale blue, Jasta 11's red cowling, "
              "struts, legs and wheels, his yellow tail, the cross fields olive.",
    'voss': "Werner Voss's F.I 103/17, September 1917: factory olive and pale blue, a yellow cowling with a face "
            "(and yellow wheel covers, which share its front ring).",
}

LIVERIES = {
    'factory': {'dr1': [
        dict(op='recolour', **{'from': RED}, to=OLIVE),
        dict(op='recolour', **{'from': RED}, to=BLUE, parts=r'_bottom$|/fuselage/hull$', where=under),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
        dict(op='field', to=WHITE, parts=r'/fuselage/hull$', where=lambda P, N: aft(P, N) & sides(P, N)),
    ]},
    'richthofen': {'dr1': [
        dict(op='recolour', **{'from': OLIVE}, to=RED),
        dict(op='recolour', **{'from': BLUE}, to=RED),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
    ]},
    'lothar': {'dr1': [
        dict(op='recolour', **{'from': RED}, to=OLIVE),
        dict(op='recolour', **{'from': RED}, to=BLUE, parts=r'_bottom$|/fuselage/hull$', where=under),
        # Jasta 11's red: the cowling, the wheel covers, the struts and the legs.
        dict(op='recolour', **{'from': RED}, to=RED, where=cowl),
        dict(op='recolour', **{'from': RED}, to=RED, parts=r'/disk_[lr][io]$'),
        dict(op='recolour', **{'from': OLIVE}, to=RED, parts=r'/(wing_support(#\d+)?|wing_strut_(left|right))$'),
        dict(op='recolour', **{'from': STRUTS}, to=RED, parts=r'/cylinder(#\d+)?$'),
        # His yellow: the fuselage aft of the cockpit, all round, and the tail.
        dict(op='recolour', **{'from': RED}, to=YELLOW, parts=r'/fuselage/hull$', where=aft),
        dict(op='recolour', **{'from': RED}, to=YELLOW, parts=r'/(hstab|left_elevator|right_elevator|rudder)$'),
        dict(op='field', to=OLIVE, parts=r'/fuselage/(hull|rudder)$', where=lambda P, N: (aft(P, N) & sides(P, N)) | rudder(P, N)),
    ]},
    'voss': {'dr1': [
        dict(op='recolour', **{'from': RED}, to=OLIVE),
        dict(op='recolour', **{'from': RED}, to=BLUE, parts=r'_bottom$|/fuselage/hull$', where=under),
        dict(op='recolour', **{'from': RED}, to=WHITE, parts=r'/fuselage/rudder$', where=rudder),
        dict(op='field', to=WHITE, parts=r'/fuselage/hull$', where=lambda P, N: aft(P, N) & sides(P, N)),
        dict(op='recolour', **{'from': RED}, to=YELLOW, where=cowl),
        # The cowling's front ring is the wheel covers' disc: yellow, so the wheel covers are too.
        dict(op='recolour', **{'from': RED}, to=YELLOW, parts=r'/disk_[lr][io]$'),
        dict(op='draw', draw=voss_face, where=cowl),
    ]},
}
