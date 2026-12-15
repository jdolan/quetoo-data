"""The Caproni Ca.3: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, RIDGE

AIRCRAFT = 'caproni-ca3'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.085 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2.5

# The nacelle's and booms' paint is mottled, which the linen's full detail raises into a hammered skin.
# ROUGHNESS multiplies this too: 2.4 at roughness 2.5 draws as 6 did at 1.
CLASSES = dict(CLASSES, fabric=dict(CLASSES['fabric'], detail=2.4))

# FGAddon's Caproni-Ca3/Models, converted as target/aces/docs/models-caproni-ca3.txt says, with its
# turned copies (the pusher engine and the tail gun's rail) in ca3/src, whose UVs are the originals'.
# Its booms are supports, its nacelle fuselage and avant, its struts montants, and its propellers'
# hubs bol, painted as their wood. The rev counters' faces take a texture of their own, flat.
SOURCE = '~/Coding/aces-sources/dl-Caproni-Ca3/x/Caproni-Ca3/Models'
FILES = [('ca3.ac', 'ca3'), ('Interior/interior.ac', 'interior'), ('../../../../ca3/src/tailrail-aft.ac', 'tailrail'),
         ('Interior/Panel/panel.ac', 'panel'), ('Interior/Seats/seat.ac', 'seat'),
         ('Engine/Isotta-Fraschini-V4-B.ac', 'engine'), ('../../../../ca3/src/engine-pusher.ac', 'pusher'),
         ('Effects/Weapons/3D/gun.ac', 'gun')]
DROPS = [r'^ca3/(propdisc|propblur)[GCD]$', r'^interior/tailgardefou2$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/caproni-ca3/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB2]|aileron[DG][BH]|profondeur|direction[CDG])$', 'ribbed'),
            (r'/(fuselage|avant|supports)$', 'fabric'),
            (r'/(radiators|reservoirs|trous|tuyeaux|rebord)$', 'metal'),
            (r'/(attaches|poulies|supportbombes)$', 'fittings'),
            (r'/roues[ADG]$', 'tyre'),
            (r'/(helice|bol)[CDG]$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(RIDGE, name='wings', objects=r'/(ailes[HB]|aileron[DG][BH])$', span='z', mirror=True,
                 spacing=0.38, offset=0.0),
            dict(RIDGE, name='tailplane and elevator', objects=r'/(ailes2|profondeur)$', span='z', mirror=True,
                 spacing=0.3, offset=0.0),
            dict(RIDGE, name='rudders', objects=r'/direction[CDG]$', span='y', spacing=0.25, offset=0.14),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/caproni-ca3/interior',
                     rules=[(r'/(grille|gardefou1|nozegardefou2|tailgardefou2)$', 'fittings'), (r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/caproni-ca3/panel',
                  rules=[(r'/manette[CLR]$', 'fittings'), (r'.', 'interior')]),
    'seat': dict(source='Interior/Seats/seat.png', material='aircraft/caproni-ca3/seat', rules=[(r'.', 'interior')]),
    'engine': dict(source='Engine/engine.png', material='aircraft/caproni-ca3/engine', rules=[(r'.', 'metal')]),
    'gun': dict(source='Effects/Weapons/3D/gun.png', material='aircraft/caproni-ca3/gun', rules=[(r'.', 'gunmetal')]),
}

# The control horns of the ailerons, elevator and rudders sample one strip of the metal palette, which
# the tanks, struts and fittings share: it is metal, not the surfaces' linen.
REGIONS = [dict(skin='texture', rect=(1145, 1905, 1162, 2000), cls='fittings')]

UNIFORM = {'rpm': 0.6}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'engine|gun', dict(hardness=2.5, specularity=2.0)),
    (r'rpm', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
