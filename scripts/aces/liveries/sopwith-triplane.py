"""The Sopwith Triplane's liveries: see aclivery.py. The default is Raymond Collishaw's 'Black Maria' of
10 Naval Squadron's B Flight, the Black Flight, in 1917: its black cowling and wheel covers, and its
name in a swatch of the fuselage's palette, which both sides of the fuselage sample. The flight's
other four, which differed from it only by their names, are its liveries. Their serials are not
agreed, so each keeps the default's."""

AIRCRAFT = 'sopwith-triplane'

NAME = '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf'


def named(name):
    # The name's swatch in fuselage.jpg, painted over in its olive and written in small capitals as
    # tall as the default's.
    return {'fuselage': [dict(op='text', rect=(150, 556, 732, 642), ground=(68, 61, 33), font=NAME,
                              smallcaps=True, cap=51, text='\u2018%s\u2019' % name)]}


ABOUT = {
    'black-prince': "10 Naval Squadron's 'Black Prince', Marcus Alexander's, of Collishaw's Black Flight, 1917.",
    'black-roger': "10 Naval Squadron's 'Black Roger', Ellis Reid's (some say 'Black George'), of the Black Flight, 1917.",
    'black-death': "10 Naval Squadron's 'Black Death', John Sharman's, of the Black Flight, 1917.",
    'black-sheep': "10 Naval Squadron's 'Black Sheep', Gerald Nash's, of the Black Flight, 1917.",
}

LIVERIES = {
    'black-prince': named('Black Prince'),
    'black-roger': named('Black Roger'),
    'black-death': named('Black Death'),
    'black-sheep': named('Black Sheep'),
}
