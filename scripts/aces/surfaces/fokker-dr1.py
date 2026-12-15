"""The Fokker Dr.I: what each of its parts is made of, and how each looks. See acsurfaces.py."""

AIRCRAFT = 'fokker-dr1'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.133 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.5

# FGAddon's fkdr1/Models, converted as target/aces/docs/models-fokker-dr1.txt says. The instruments'
# copies there were turned before conversion; a turn does not move UVs, so the originals serve.
SOURCE = '~/Coding/aces-sources/fg-src/dr1/Models'
FILES = [('dr1.ac', 'dr1'), ('propulsion.ac', 'propulsion'), ('MG-ver6.ac', 'MG-ver6'),
         ('MG-ver6.ac', 'MG-ver6#2'), ('Cockpit/cockpit.ac', 'cockpit'),
         ('Cockpit/entzundung.ac', 'entzundung'), ('Cockpit/benzin.ac', 'benzin'),
         ('Cockpit/hohe.ac', 'hohe'), ('Cockpit/umlaufe.ac', 'umlaufe'), ('Cockpit/uhr.ac', 'uhr'),
         ('Cockpit/kompass.ac', 'kompass'), ('Cockpit/geschwindigkeit.ac', 'geschwindigkeit')]
DROPS = [r'^propulsion/(propeller_disk|engine_disk)$']

# What each part is made of. Where parts of two classes share texels, the class listed first takes
# them. detail: the source texture's own relief, weave and grain: generated linen and wood grain (slope
# per unit height), spec: the specular map's base, varied by grime by up to `grime`.
CLASSES = {
    'ribbed': dict(colour=(230, 60, 60), about='doped linen over ribs: wings, ailerons, axle wing, '
                   'tailplane, elevator, rudder; strong ribs', detail=12.0, weave=0.025, tint_weave=0.02,
                   spec=0.18, grime=0.5),
    'metal': dict(colour=(60, 140, 255), about='sheet metal: cowling, engine cover, skid plate, wing '
                  'mount, wheel covers; nearly flat, bright', detail=2.0, spec=0.55, grime=0.3),
    'strut': dict(colour=(60, 220, 220), about='painted struts, wooden and steel, which share texels; '
                  'smooth, faint grain', grain=0.015, tint_grain=0.03, spec=0.3),
    'prop': dict(colour=(255, 140, 0), about='varnished laminated wood propeller; faint grain',
                 detail=10.0, grain=0.03, spec=0.45, grime=0.25),
    'gauge': dict(colour=(255, 255, 255), about='printed instrument faces; flat, with a glint for '
                  'their glass, which the model lacks', spec=0.6, grime=0.1),
    'fabric': dict(colour=(240, 200, 40), about='doped linen over the fuselage frame; faint weave',
                   detail=16.0, weave=0.025, tint_weave=0.02, spec=0.18, grime=0.5),
    # Textures of their own.
    'leather': dict(detail=8.0, bands=[(2, 0.0006, 1.0), (6, 0.0012, 0.6)], spec=0.35, grime=0.4),
    'varnish': dict(detail=5.5, spec=0.45, grime=0.4),
    'alloy': dict(detail=6.0, spec=0.8, grime=0.25),
    'fins': dict(detail=40.0, spec=0.5, grime=0.3),
    'grimy': dict(spec=0.45, grime=0.5),
}

TAPE = dict(chord='x', tape=0.02, tape_soft=0.008, tape_height=0.0018, sag=0.002, stitch=0.065,
            stitch_height=0.0006, strength=8.0)

SKINS = {
    'dr1': dict(
        source='dr1.rgb', material='aircraft/fokker-dr1/dr1',
        # The shipped skin is this upscale, resized: remade from it with the weave and grain.
        diffuse='~/Coding/aces-sources/up/dr1_dr1.png',
        rules=[
            (r'/(twing|mwing|lwing|gwing)_(top|bottom)$', 'ribbed'),
            (r'/[lr]aileron_(top|bottom)$', 'ribbed'),
            (r'/(hstab|rudder|left_elevator|right_elevator)$', 'ribbed'),
            (r'/fuselage/hull$', 'fabric'),
            (r'/metal/(cowling(#\d+)?|engine_cover|engine_skitplate|wing_mount)$', 'metal'),
            (r'/disk_[lr][io]$', 'metal'),
            (r'/(wing_support(#\d+)?|[lr]hstab_strut|wing_strut_(left|right))$', 'strut'),
            (r'/under_carriage/cylinder(#\d+)?$', 'strut'),
            (r'^propulsion/propeller$', 'prop'),
            (r'^(entzundung|benzin|hohe|umlaufe|uhr|kompass|geschwindigkeit)/', 'gauge'),
        ],
        # The wings' ribs where the paint shows them: their undersides share one island of the skin,
        # and the middle and lower wings' tops another. The tail's, unpainted, at a spacing.
        ribs=[
            dict(TAPE, name='wings', objects=r'/((t|m|l|g)wing|[lr]aileron)_(top|bottom)$', span='z',
                 stations='paint'),
            dict(TAPE, name='tailplane and elevator', objects=r'/(hstab|left_elevator|right_elevator)$',
                 span='z', mirror=True, spacing=0.2, offset=0.0, strength=4.0),
            dict(TAPE, name='rudder', objects=r'/fuselage/rudder$', span='y', spacing=0.18, offset=0.0,
                 strength=4.0),
        ],
    ),
}

# Textures that one class covers: relief from their own source, shine from the class.
TEXTURES = {
    'leather': dict(source='Cockpit/leather.rgb', cls='leather'),
    'wood1': dict(source='Cockpit/wood1.rgb', cls='varnish'),
    'brushed_alloy': dict(source='Cockpit/brushed_alloy.rgb', cls='alloy'),
    'cylinder': dict(source='cylinder.png', cls='fins'),
    'dirtmap': dict(source='Cockpit/dirtmap.rgb', cls='grimy'),
}

# Specular maps of one value, for flat colours and printed faces.
# The wings' crosses, parts of their own over the fabric, share one texture at four places along
# the span, so no ribs can lie under all four: they are flat, and shine as the fabric.
UNIFORM = {'palette': 0.5, 'benzin': 0.6, 'spring': 0.7, 'dr1trans': 0.18}


# Each .mat, by the first pattern its name matches: hardness and specularity, and the untinted
# texture whose maps a tinted one shares.
MATERIALS = [
    (r'dr1(-[A-Za-z0-9_-]+)?|dr1trans', dict(hardness=2.0, specularity=1.5)),     # and its liveries'
    (r'leather', dict(hardness=1.5, specularity=1.5)),
    (r'wood1_808080', dict(hardness=2.0, specularity=1.5, normalmap='wood1', specularmap='wood1')),
    (r'wood1(_[0-9a-f]{6})?', dict(hardness=2.5, specularity=2.0, normalmap='wood1',
                                   specularmap='wood1')),
    (r'brushed_alloy(_[0-9a-f]{6})?', dict(hardness=4.0, specularity=3.0, normalmap='brushed_alloy',
                                           specularmap='brushed_alloy')),
    (r'cylinder', dict(hardness=3.0, specularity=2.0)),
    (r'dirtmap_1a1511', dict(hardness=0.6, specularity=0.5, specularmap='dirtmap')),     # tyres
    (r'dirtmap_(0f131d|262e2b)', dict(hardness=2.0, specularity=1.5, specularmap='dirtmap')),  # guns
    (r'dirtmap(_[0-9a-f]{6})?', dict(hardness=2.5, specularity=2.0, specularmap='dirtmap')),
    (r'palette', dict(hardness=3.0, specularity=2.0)),
    (r'benzin', dict(hardness=2.0, specularity=2.0)),
    (r'spring', dict(hardness=4.0, specularity=3.0)),
]
