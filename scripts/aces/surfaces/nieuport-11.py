"""The Nieuport 11: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, RIDGE

AIRCRAFT = 'nieuport-11'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.146 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.25

# FGAddon's Nieuport-11/Models, converted as target/aces/docs/models-nieuport-11.txt says. The
# engine's turned cylinder blocks take its texture as rhone9C.ac does; blocpiston.ac stands for them.
# The instruments' faces take textures of their own, flat.
SOURCE = '~/Coding/aces-sources/nieuport11/dl/x/Nieuport-11/Models'
FILES = [('nieuport11.ac', 'nieuport11'), ('Interior/interior.ac', 'interior'),
         ('Interior/Panel/panel.ac', 'panel'), ('Engine/rhone9C.ac', 'rhone9C'), ('Engine/blocpiston.ac', 'bloc')]
DROPS = [r'^nieuport11/(propblur|propdisc|freins)$', r'/HDR[^/]*$', r'^rhone9C/moteurlow$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/nieuport-11/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB2]|aileron[DG]|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/gun$', 'gunmetal'),
            (r'/(capot|trous|caches|tourvitres)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(RIDGE, name='upper wing', objects=r'/(ailesH|aileron[DG])$', span='z', mirror=True, spacing=0.30,
                 offset=0.0),
            dict(RIDGE, name='lower wing', objects=r'/ailesB$', span='z', mirror=True, spacing=0.30, offset=0.42),
            dict(RIDGE, name='tailplane and elevator', objects=r'/(ailes2|profondeur)$', span='z', mirror=True,
                 spacing=0.20, offset=0.0),
            dict(RIDGE, name='rudder', objects=r'/direction$', span='y', spacing=0.18, offset=0.3),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/nieuport-11/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/nieuport-11/panel',
                  rules=[(r'.', 'interior')]),
    'rhone9c': dict(source='Engine/rhone9C.png', material='aircraft/nieuport-11/rhone9c', rules=[(r'.', 'fittings')]),
}

UNIFORM = {k: 0.6 for k in ('alt', 'asi', 'fuel', 'turn')}

MATERIALS = [
    (r'texture(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel', dict(hardness=2.0, specularity=1.5)),
    (r'rhone9c', dict(hardness=3.0, specularity=2.0)),
    (r'alt|asi|fuel|turn', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
