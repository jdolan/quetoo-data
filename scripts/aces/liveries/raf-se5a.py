"""The S.E.5a's liveries: see aclivery.py. The default is the model's own: khaki-green doped linen over
its wings and fuselage, RFC roundels on the wings and a tricolour rudder."""
import numpy as np
from PIL import ImageFont
import marks

AIRCRAFT = 'raf-se5a'
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'

WHITE, BLUE, RED = (236, 234, 228), (40, 54, 108), (215, 53, 46)
ROUNDEL_WHITE = (225, 225, 225)

G = marks.lettering('G', 900, FONT)


def mccudden_marks(P, N):
    """McCudden's B4863 of 56 Squadron: the RFC roundel on each side of the fuselage, the machine's letter G
    in white forward of it, and the squadron's white band about the fuselage ahead of the tailplane."""
    x, y = P['x'], P['y']
    fuselage = np.ones(x.shape, np.float32)
    # The band: 0.30 m, all the way round, just forward of the tail.
    band = marks.cover(0.15 - np.abs(x - (-2.05)))
    items = [(marks.colours(WHITE, x.shape), band)]
    cx, cy, R = -1.40, 0.11, 0.205
    for r, rgb in ((R, BLUE), (R * 0.66, ROUNDEL_WHITE), (R * 0.33, RED)):
        c, a = marks.disc(P, N, cx, cy, r, rgb)
        items.append((c, a))
    # The G, 0.33 m tall, on each side, reading as a man standing by it sees it.
    h = 0.33
    w = h * G.width / G.height
    items.append(marks.side(G, -0.62 - w / 2, -0.62 + w / 2, 0.14 - h / 2, 0.14 + h / 2, P, N))
    return marks.layers(*items)


ABOUT = {
    'mccudden': "Captain James McCudden's S.E.5a B4863 of 56 Squadron, autumn 1917: the RFC roundel and a white "
                "G on the fuselage and the squadron's white band ahead of the tail.",
}

LIVERIES = {
    'mccudden': {
        'texture': [dict(op='draw', draw=mccudden_marks, parts=r'/fuselage$')],
    },
}
