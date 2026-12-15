"""The Breguet 14: what each of its parts is made of, and how each looks. See acsurfaces.py."""
from common import CLASSES, TAPE

AIRCRAFT = 'breguet-14'

# The relief as the engine draws it: the maps' slopes times this. acview's engine-lit renders put
# the change the maps make to the wings at 0.142 of their brightness at 1; this brings it to about
# 0.17, the D.IV's (the D.VII's is 0.19). See LIVERIES.md.
ROUGHNESS = 1.25

# FGAddon's Breguet-14/Models, converted as target/aces/docs/models-breguet-14.txt says. The
# instruments' scaled copies are left out: their faces take textures of their own, flat.
SOURCE = '~/Coding/aces-sources/dl-Breguet-14/x/Breguet-14/Models'
FILES = [('breguet14.ac', 'breguet14'), ('Interior/interior.ac', 'interior'),
         ('Interior/Panel/panel.ac', 'panel'), ('Interior/Seat/seat.ac', 'seat'),
         ('Interior/Panel/Instruments/pedals-yoke/pedals-yoke.ac', 'pedals-yoke')]
DROPS = [r'^breguet14/(propblur|propdisc|cachesfenetres)$', r'^interior/(intparbrise\.001|intcachefentres)$',
         r'/HDR[^/]*$']

SKINS = {
    'texture': dict(
        # The shipped texture.png is the French army's livery, not the default (the Latecoere airline's).
        source='Liveries/2048x2048/army.png', texture='texture.png', material='aircraft/breguet-14/texture',
        diffuse=SOURCE + '/Liveries/2048x2048/army.png',
        rules=[
            (r'/(ailesH|ailesB|ailes2|aileron[DG]|direction|profondeur)$', 'ribbed'),
            (r'/fuselage$', 'fabric'),
            (r'/(echappe|grille|bouchon|trous|bol|tourparbrise|tourvitres)$', 'metal'),
            (r'/roue[DG]$', 'tyre'),
            (r'/helice$', 'prop'),
            (r'.', 'strut'),
        ],
        # The paint's ribs are faint lines about 0.345 m apart: an even comb, laid on each island.
        ribs=[dict(TAPE, name='wings and tail', objects=r'/(ailesH|ailesB|ailes2|aileron[DG]|direction|profondeur)$',
                   span='z', stations='comb', spacing=0.345, min_island=20000)],
    ),
    'interior': dict(source='Interior/interior.png', material='aircraft/breguet-14/interior',
                     rules=[(r'.', 'interior')]),
    'panel': dict(source='Interior/Panel/panel.png', material='aircraft/breguet-14/panel',
                  rules=[(r'.', 'interior')]),
    'seat': dict(source='Interior/Seat/seat.png', material='aircraft/breguet-14/seat', rules=[(r'.', 'interior')]),
    'pedals-yoke': dict(source='Interior/Panel/Instruments/pedals-yoke/pedals-yoke.png',
                        material='aircraft/breguet-14/pedals-yoke', rules=[(r'.', 'fittings')]),
}

# The control horns of the ailerons, elevator and rudder sample a square of the metal palette, which
# the cables, axles, spinner and exhausts share: it is steel, not the surfaces' linen.
REGIONS = [dict(skin='texture', rect=(1846, 1852, 1980, 1986), cls='fittings')]

# The instruments' faces: flat, with a glint for their glass.
UNIFORM = {k: 0.6 for k in ('alt', 'compass', 'controleur', 'fuel', 'oilpress', 'oiltemp', 'press', 'tach',
                            'temp')}

MATERIALS = [
    (r'texture', dict(hardness=2.0, specularity=1.5)),
    (r'interior|panel|seat', dict(hardness=2.0, specularity=1.5)),
    (r'pedals-yoke', dict(hardness=3.0, specularity=2.0)),
    (r'alt|compass|controleur|fuel|oilpress|oiltemp|press|tach|temp', dict(hardness=2.0, specularity=2.0)),
    (r'.*glass.*', dict(hardness=3.0, specularity=6.0)),
]
