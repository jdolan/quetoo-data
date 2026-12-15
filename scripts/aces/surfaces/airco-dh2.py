"""The Airco D.H.2: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, TAPE

AIRCRAFT = 'airco-dh2'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.141 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.25

# FGAddon's Airco-DH2/Models, converted as target/aces/docs/models-airco-dh2.txt says. Its tailplane
# is derive, its elevator profondeur and its rudder, with no fin, direction; elevators are fittings at
# the nose, anneaux the arches behind the seat and patte the tail skid. The engine's
# turned cylinder blocks take its texture as blocpiston.ac does. The instruments' faces take textures
# of their own, flat.
SOURCE = '~/Coding/aces-sources/dh2/dl/x/Airco-DH2/Models'
FILES = [('dh2.ac', 'dh2'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Seat/seat.ac', 'seat'), ('Engine/gnome.ac', 'gnome'), ('Engine/blocpiston.ac', 'blocpiston')]
DROPS = [r'^dh2/(propdisc|propblur|freins)$', r'^gnome/lowpoly$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/airco-dh2/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB]|aileron[DG][BH]|derive|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/gun$', 'gunmetal'),
            (r'/(trous|portemunitions)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(TAPE, name='wings', objects=r'/(ailes[HB]|aileron[DG][BH])$', span='z', stations='comb',
                 spacing=0.2575, min_island=20000),
            dict(TAPE, name='tailplane and elevator', objects=r'/(derive|profondeur)$', span='z', mirror=True,
                 spacing=0.22, offset=0.0),
            dict(TAPE, name='rudder', objects=r'/direction$', span='y', spacing=0.2, offset=-0.15),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/airco-dh2/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/airco-dh2/panel', rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/airco-dh2/seat', rules=[(r'.', 'interior')]),
    'gnome': dict(source='Engine/gnome.png', material='aircraft/airco-dh2/gnome', rules=[(r'.', 'fittings')]),
}



def horns_and_fittings(P, N):
    """The control horns, the arches behind the seat and the fittings at the nose: all but the
    propeller (at propeller.obj's origin) and the tail skid, which are wood."""
    return (abs(P['x']) > 0.1) & ~((P['x'] < -2.5) & (P['y'] < 0.0))


# The control horns of the ailerons, elevator and rudder sample the propeller's wood, and the tank
# straps and nose fittings sit beside it, painted as wood; the propeller's linen came of the horns'
# class. Give them texels of their own, painted with the same wood: the D.H.2 was built of wood
# throughout but for its steel-tube booms. They leave the patch of wood the propeller and tail skid
# keep, whole: some of the horns' faces lie between its blades.
SPLITS = [
    dict(name='horns and fittings', skin='texture', objects=r'/(aileron[DG]H|direction|profondeur|anneaux|elevators)$',
         wearing=[(1795, 505, 2048, 775)], test=horns_and_fittings, rect=(1810, 1040, 2040, 1270),
         copy=(1800, 515, 2040, 765), cls='strut'),
]

UNIFORM = {k: 0.6 for k in ('alt', 'asi', 'rpm')}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'gnome', dict(hardness=3.0, specularity=2.0)),
    (r'alt|asi|rpm', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
