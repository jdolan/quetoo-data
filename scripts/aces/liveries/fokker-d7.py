"""The Fokker D.VII's liveries: see aclivery.py. Its maps are hand-made and it has no surfaces recipe,
so its steps name places, not parts, and each livery keeps the default's specular maps. The default
is the model's own: a blue nose, a black and white checked tail and lozenge wings."""

AIRCRAFT = 'fokker-d7'

WHITE = (236, 235, 230)
# The blue of the struts, the axle's wing and the wheels (floaters).
BLUE = (15, 50, 90)

ABOUT = {
    'goring': "Hermann Goering's D.VII (F) 5125/18, autumn 1918: white all over, painted over the lozenge, "
              "the crosses kept.",
}

# White over everything but the crosses, with a little of what it covers showing through.
WHITEN = [dict(op='fill', to=WHITE, contrast=0.08, but_crosses=True)]

LIVERIES = {
    'goring': {'hull': WHITEN, 'wings': WHITEN,
               # The struts, axle wing and wheel covers white too; the tyres stay as they are.
               'floaters': [dict(op='recolour', **{'from': BLUE}, to=WHITE, contrast=0.3)]},
}
