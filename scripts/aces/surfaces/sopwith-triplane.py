"""The Sopwith Triplane: what each of its parts is made of, and how each looks. See acsurfaces.py.

X-Plane's OBJ8 names no parts, and this aircraft's SketchUp UVs are a palette: 80 to 100 per cent of
the texels its textures use are shared by faces from different places on the model. So each texture
is classed by its swatches, what each is painted as (REGIONS), not by where its faces lie, and no rib
can be drawn: a rib drawn in metres from a texel's place would be wrong for all but one of the faces
that share it. The upscales the diffuse maps were made from are not kept, so they are not remade."""
from common import CLASSES, TAPE

AIRCRAFT = 'sopwith-triplane'

SOURCE = '~/Coding/aces-sources/triplane/x/sopwith_triplane_v.1.0_XP_10.51'

# The swatches are flat paint, sampled by tiny triangles whose UVs jump from one to the next, and at
# about 260 texels a metre, half most aircraft's. Generated linen there is a coarse, random relief from
# triangle to triangle, which the engine showed as white noise on the wings' roundels and tailplane and
# around the cockpit: the linen takes no relief at all. The struts' swatch is a photograph of wood,
# whose own grain is their relief: the generated grain is laid only on a strut part's own texels, and
# these are the fuselage's.
CLASSES = dict(CLASSES, fabric=dict(CLASSES['fabric'], detail=0.0, weave=0.0, tint_weave=0.0),
               strut=dict(CLASSES['strut'], detail=5.0))


def skin(texture, material, cls):
    return dict(source='objects/%s.png' % texture, material='aircraft/sopwith-triplane/' + material,
                parts=[(material, None, cls)])


SKINS = {
    'fuselage': skin('fuse_and_dark_colors_texture', 'fuselage', 'fabric'),
    'gear': skin('undercarriage_02', 'gear', 'strut'),
    'gun': skin('vickers_texture_01', 'gun', 'gunmetal'),
    'propeller': skin('prop_motor_texture', 'propeller', 'prop'),
    'tank': skin('fuel_tank_pressure_prop_texture', 'tank', 'metal'),
    'cockpit': skin('cockpit_shell_texture', 'cockpit', 'interior'),
}

REGIONS = [
    # The fuselage's swatches: the struts' wood, the black, the tyres' grey, the cockpit's green, the
    # leather cuff and the cowl's aluminium; the rest, the sides, underside, markings and the rudder's
    # stripes, is linen.
    dict(skin='fuselage', rect=(1214, 470, 1756, 1676), cls='strut'),
    dict(skin='fuselage', rect=(580, 966, 936, 1336), cls='strut'),
    dict(skin='fuselage', rect=(942, 970, 1210, 1340), cls='tyre'),
    dict(skin='fuselage', rect=(580, 1360, 926, 1630), cls='interior'),
    dict(skin='fuselage', rect=(66, 1646, 594, 1904), cls='interior'),
    dict(skin='fuselage', rect=(674, 1784, 2024, 2016), cls='metal'),
    # The undercarriage's tyre tread.
    dict(skin='gear', rect=(32, 48, 2000, 1448), cls='tyre'),
    # The gun's wood and its orange swatch (the ammunition box's leather).
    dict(skin='gun', rect=(1060, 532, 1948, 988), cls='prop'),
    dict(skin='gun', rect=(32, 1020, 1040, 1600), cls='interior'),
    # The engine's swatches beside the blade.
    dict(skin='propeller', rect=(400, 32, 1840, 1480), cls='metal'),
    # The fuel pump's little propeller.
    dict(skin='tank', rect=(40, 20, 1952, 320), cls='prop'),
    # The cockpit's metal and brass fittings, along its top.
    dict(skin='cockpit', rect=(0, 0, 2048, 470), cls='fittings'),
]

# The wings and wires, all flat linen and paint, have no normal map, as before: one shine each.
UNIFORM = {'dash': 0.5, 'gauges': 0.6, 'pump': 0.5, 'sight': 0.6, 'wings': 0.18, 'wires': 0.3}

MATERIALS = [
    (r'wings|fuselage(-[A-Za-z0-9_-]+)?|gear|wires', dict(hardness=2.0, specularity=1.5)),     # and its liveries'
    (r'gun|tank', dict(hardness=2.5, specularity=2.0)),
    (r'propeller', dict(hardness=2.5, specularity=2.0)),
    (r'cockpit', dict(hardness=2.0, specularity=1.5)),
    (r'dash|gauges|pump|sight', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
