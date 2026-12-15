"""The Sopwith Camel: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, TAPE

AIRCRAFT = 'sopwith-camel'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.139 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.25

# FGAddon's sopwithCamel/Models, converted as target/aces/docs/models-sopwith-camel.txt says. Only
# camel.ac takes the liveries; the instruments, guns, engine and cockpit take the photographic
# material textures, each of one class.
SOURCE = '~/Coding/aces-sources/camel-dl/x/sopwithCamel/Models'
UP = '~/Coding/aces-sources/camel/up/'
FILES = [('camel.ac', 'camel')]
DROPS = [r'^camel/(nose-textured|pilot|pennants-flight-commander|chocks|fuselage)$', r'^camel/strut-cross-bracing/box$']

# The cockpit's and the engine's materials, the Dr.I's.
CLASSES = dict(
    CLASSES,
    leather=dict(detail=8.0, bands=[(2, 0.0006, 1.0), (6, 0.0012, 0.6)], spec=0.35, grime=0.4),
    varnish=dict(detail=5.5, spec=0.45, grime=0.4),
    alloy=dict(detail=6.0, spec=0.8, grime=0.25),
    cast=dict(detail=6.0, spec=0.5, grime=0.4),
    cord=dict(detail=6.0, spec=0.25, grime=0.3),
)

SKINS = {
    'camel_plan': dict(
        source='Liveries/camel_plan.png', material='aircraft/sopwith-camel/camel_plan', diffuse=UP + 'camel_plan.png',
        rules=[
            (r'/(wing-upper-top|wing-upper-(centre|bottom)|aileron-(upper|lower)-[a-z]+(-[PS])?|wing-lower-centre'
             r'|wing-(top|bottom)|elevator-surface|horizontal_stabiliser_fixed)$', 'ribbed'),
            (r'/axle-assmbly/', 'strut'),
        ],
        # The paint shows the wings' and tailplane's ribs as lines, 0.26 m apart on the wings and 0.24 m
        # on the tailplane, measured in the paint: the tapes are laid on them, as an even comb. The
        # elevator's UVs spread across the whole skin, the wings' panels with it, so no rib of its own can
        # be drawn without drawing it on the wings.
        # Both wings share each panel's texels, so the comb is fitted on the distance from the centre line.
        ribs=[dict(TAPE, name='wings', objects=r'/(wing|aileron)', span='z', mirror=True, stations='comb',
                   spacing=0.26, min_island=100000),
              dict(TAPE, name='tailplane', objects=r'/horizontal_stabiliser_fixed$', span='z', mirror=True,
                   stations='comb', spacing=0.24)],
    ),
    'camel_side': dict(
        source='Liveries/camel_side.png', material='aircraft/sopwith-camel/camel_side', diffuse=UP + 'camel_side.png',
        rules=[
            (r'/(rudder-surface|tail)$', 'ribbed'),
            (r'/(cowl|fuselage-cover-plate-[PS]|tank-fuel|fuselage-duct|engine-air-intake|cartridge-chute)$', 'metal'),
            (r'.', 'fabric'),
        ],
        ribs=[dict(TAPE, name='fin and rudder', objects=r'/(rudder-surface|tail)$', span='y', spacing=0.18,
                   offset=0.0, strength=4.0)],
    ),
    'camel_side_brown': dict(source='Liveries/camel_side_brown.png', material='aircraft/sopwith-camel/camel_side_brown',
                             rules=[(r'.', 'fabric')]),
}



def axle(P, N):
    """The undercarriage's axle and its fittings, below the lower wing."""
    return P['y'] < -0.9


# The axle and its fittings sample the lower wing's top, its ribs and roundel's edge with it: give them
# its khaki green (PC10) of their own.
SPLITS = [
    dict(name='axle', skin='camel_plan', objects=r'/axle-assmbly/', wearing=[r'/axle-assmbly/'], test=axle,
         rect=(1440, 1416, 2040, 1796), colour=(68, 83, 74), cls='strut'),
]

TEXTURES = {
    'wood1': dict(source='Textures/wood1.rgb', cls='varnish'),
    'leather': dict(source='Textures/leather.rgb', cls='leather'),
    'horsehair_5f4026': dict(source='Textures/horsehair.rgb', cls='leather'),
    'wicker-small_a97617': dict(source='Textures/wicker-small.rgb', cls='varnish'),
    'woundstring': dict(source='Textures/woundstring.rgb', cls='cord'),
    'brushed_alloy': dict(source='Textures/brushed_alloy.rgb', cls='alloy'),
    'brushed_brass2': dict(source='Textures/brushed_brass2.rgb', cls='alloy'),
    'brushed_brass_ffebad': dict(source='Textures/brushed_brass.rgb', cls='alloy'),
    'cast': dict(source='Textures/cast.rgb', cls='cast'),
    'bolt-m8': dict(source='Textures/bolt-M8.rgb', cls='cast'),
    'rivet_888888': dict(source='Textures/rivet.rgb', cls='cast'),
    'slot_screw': dict(source='Textures/slot_screw_med_button_head.rgb', cls='cast'),
    'screw-brass-csk': dict(source='Textures/screw-brass-csk.rgb', cls='alloy'),
}

# The dials, the panel's photograph, the quadrant, the thread and the untextured parts' colours.
UNIFORM = {'asi': 0.6, 'asi_adada9': 0.6, 'asi_ffffc7': 0.6, 'camel-psi': 0.6, 'camel-tacho_ffffc7': 0.6,
           'comp_ffebad': 0.6, 'markvaaltimeter': 0.6, 'mkv_face': 0.6, 'panel-shot': 0.4, 'quadrant': 0.5,
           'thread': 0.3, 'thread_a6a5a3': 0.3, 'palette': 0.5}

MATERIALS = [
    (r'(camel_plan|camel_side|camel_side_brown)(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),     # and their liveries'
    (r'wood1(_[0-9a-f]{6})?', dict(hardness=2.5, specularity=2.0, normalmap='wood1', specularmap='wood1')),
    (r'leather|horsehair_5f4026', dict(hardness=1.5, specularity=1.5)),
    (r'wicker-small_a97617|woundstring', dict(hardness=1.5, specularity=1.5)),
    (r'brushed_alloy(_[0-9a-f]{6})?', dict(hardness=4.0, specularity=3.0, normalmap='brushed_alloy',
                                           specularmap='brushed_alloy')),
    (r'brushed_brass2(_[0-9a-f]{6})?', dict(hardness=4.0, specularity=3.0, normalmap='brushed_brass2',
                                            specularmap='brushed_brass2')),
    (r'brushed_brass_ffebad', dict(hardness=4.0, specularity=3.0)),
    (r'cast(_[0-9a-f]{6})?', dict(hardness=3.0, specularity=2.0, normalmap='cast', specularmap='cast')),
    (r'bolt-m8(_[0-9a-f]{6})?', dict(hardness=3.0, specularity=2.0, normalmap='bolt-m8', specularmap='bolt-m8')),
    (r'rivet_888888', dict(hardness=3.0, specularity=2.0)),
    (r'slot_screw(_[0-9a-f]{6})?', dict(hardness=3.0, specularity=2.0, normalmap='slot_screw',
                                        specularmap='slot_screw')),
    (r'screw-brass-csk(_[0-9a-f]{6})?', dict(hardness=4.0, specularity=3.0, normalmap='screw-brass-csk',
                                             specularmap='screw-brass-csk')),
    (r'asi(_[0-9a-f]{6})?|camel-psi|camel-tacho_ffffc7|comp_ffebad|markvaaltimeter|mkv_face|panel-shot|quadrant',
     dict(hardness=2.0, specularity=2.0)),
    (r'thread(_[0-9a-f]{6})?', dict(hardness=1.5, specularity=1.0)),
    (r'palette', dict(hardness=3.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
