"""The RAF S.E.5a: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, TAPE

AIRCRAFT = 'raf-se5a'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.143 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.25

# FGAddon's RAF-S-E-5/Models, converted as target/aces/docs/models-raf-se5a.txt says. The
# instruments' faces take textures of their own, flat.
SOURCE = '~/Coding/aces-sources/se5a/dl/x/RAF-S-E-5/Models'
FILES = [('se5.ac', 'se5'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Effects/Weapons/3D/gun.ac', 'gun')]
DROPS = [r'^se5/(propblur|propdisc)$', r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/raf-se5a/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes[HB2]|aileron[DG][BH]|derive|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/(capot|trous|bol|bouchon|air|moteur|echapes|tourvitres)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(TAPE, name='upper wing', objects=r'/(ailesH|aileron[DG]H)$', span='z', mirror=True, spacing=0.30,
                 offset=0.0),
            dict(TAPE, name='lower wing', objects=r'/(ailesB|aileron[DG]B)$', span='z', mirror=True, spacing=0.30,
                 offset=0.30),
            dict(TAPE, name='tailplane and elevator', objects=r'/(ailes2|profondeur)$', span='z', mirror=True,
                 spacing=0.22, offset=0.0),
            dict(TAPE, name='fin and rudder', objects=r'/(derive|direction)$', span='y', spacing=0.2, offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/raf-se5a/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/raf-se5a/panel', rules=[(r'.', 'interior')]),
    'gun': dict(source='Effects/Weapons/3D/gun.png', material='aircraft/raf-se5a/gun', rules=[(r'.', 'gunmetal')]),
}

# The fin's lower part, under the fuselage, is painted as wood, apart from the fin's linen.
REGIONS = [dict(skin='texture', rect=(1350, 1620, 1790, 1960), cls='strut')]

UNIFORM = {k: 0.6 for k in ('ai', 'alt', 'asi', 'tach', 'vsi')}

MATERIALS = [
    (r'texture(-[A-Za-z0-9_-]+)?', dict(hardness=2.0, specularity=1.5)),     # and its liveries'
    (r'interior|panel', dict(hardness=2.0, specularity=1.5)),
    (r'gun', dict(hardness=2.0, specularity=1.5)),
    (r'ai|alt|asi|tach|vsi', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
