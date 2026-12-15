"""The Fokker E.III: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, RIDGE

AIRCRAFT = 'fokker-e3'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.096 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 2.25

# FGAddon's Fokker-Eindecker-EIII/Models, converted as target/aces/docs/models-fokker-e3.txt says.
# The turned copies of the compass and of the cylinder blocks keep the originals' UVs. The wing is
# ailes and the warping panels ailesD1 to 3 and ailesG1 to 3. The instruments' faces take textures of
# their own, flat.
SOURCE = '~/Coding/aces-sources/fokker-e3/dl/x/Fokker-Eindecker-EIII/Models'
FILES = [('eiii.ac', 'eiii'), ('Interior/interior.ac', 'interior'), ('Interior/Panel/panel.ac', 'panel'),
         ('Interior/Panel/Instruments/compass/compass.ac', 'compass'), ('Engine/Oberursel-UI.ac', 'Oberursel-UI'),
         ('Engine/blocpiston.ac', 'bloc')]
DROPS = [r'^eiii/(propblur|propdisc)$', r'/HDR[^/]*$', r'^Oberursel-UI/moteurlow$']

SKINS = {
    'texture': dict(
        source='texture.png', material='aircraft/fokker-e3/texture', diffuse=SOURCE + '/texture.png',
        rules=[
            (r'/(ailes|ailes[DG][123]|profondeur|direction)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/(capot|protection|trous)$', 'metal'),
            (r'/gun$', 'gunmetal'),
            (r'/poignees$', 'fittings'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        ribs=[
            dict(RIDGE, name='wing', objects=r'/(ailes|ailes[DG][123])$', span='z', mirror=True, spacing=0.30,
                 offset=0.37),
            dict(RIDGE, name='elevator', objects=r'/profondeur$', span='z', mirror=True, spacing=0.22, offset=0.0),
            dict(RIDGE, name='rudder', objects=r'/direction$', span='y', spacing=0.2, offset=0.0),
        ],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/fokker-e3/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/fokker-e3/panel', rules=[(r'.', 'interior')]),
    'compass': dict(source='Interior/Panel/Instruments/compass/compass.png', material='aircraft/fokker-e3/compass',
                    rules=[(r'/(face|marques)$', 'gauge'), (r'/tour$', 'fittings'), (r'.', 'interior')]),
    'oberursel-ui': dict(source='Engine/Oberursel-UI.png', material='aircraft/fokker-e3/oberursel-ui',
                         rules=[(r'.', 'fittings')]),
}

# The rudder's post samples the handles' strip of metal, which its linen class took: it is steel. The
# cockpit's bracing and stick sample the seat's paint, so they are taken as the seat is.
REGIONS = [dict(skin='texture', rect=(1836, 1092, 1850, 1194), cls='fittings')]

UNIFORM = {k: 0.6 for k in ('alt', 'asi', 'tach', 'turn')}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|compass', dict(hardness=2.0, specularity=1.5)),
    (r'oberursel-ui', dict(hardness=3.0, specularity=2.0)),
    (r'alt|asi|tach|turn', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
