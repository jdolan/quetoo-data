"""What the aces aircraft's parts are made of, and how each looks: the classes and rib tapes that a
recipe here starts from, as tuned on the Fokker Dr.I. See acsurfaces.py.

detail: the source texture's own relief. weave and grain: generated linen and wood grain, as slope per
unit height, and tint_weave and tint_grain the same laid into the diffuse map's colour, as a fraction
of its brightness. spec: the specular map's base, varied by grime by up to `grime`.
"""

CLASSES = {
    'ribbed': dict(colour=(230, 60, 60), about='doped linen over ribs: wings, tailplane, elevator, fin and '
                   'rudder; strong ribs', detail=12.0, weave=0.025, tint_weave=0.02, spec=0.18, grime=0.5),
    'metal': dict(colour=(60, 140, 255), about='sheet metal: cowls and panels; nearly flat, bright',
                  detail=2.0, spec=0.55, grime=0.3),
    'gunmetal': dict(colour=(90, 90, 200), about='guns; nearly flat, oily', detail=4.0, spec=0.45,
                     grime=0.5),
    'fittings': dict(colour=(150, 150, 220), about='small metal parts: levers, switches, fittings',
                     detail=4.0, spec=0.5, grime=0.4),
    'strut': dict(colour=(60, 220, 220), about='painted struts, wooden and steel, and wires; smooth, faint '
                  'grain', grain=0.015, tint_grain=0.03, spec=0.3),
    'prop': dict(colour=(255, 140, 0), about='varnished laminated wood propeller; faint grain',
                 detail=10.0, grain=0.03, spec=0.45, grime=0.25),
    'interior': dict(colour=(170, 120, 70), about='the cockpit\'s walls, floor and seat: wood and linen; '
                     'faint', detail=8.0, spec=0.3, grime=0.4),
    'gauge': dict(colour=(255, 255, 255), about='printed instrument faces; flat, with a glint for their '
                  'glass', spec=0.6, grime=0.1),
    'tyre': dict(colour=(40, 40, 40), about='rubber tyres; flat, dull', spec=0.1, grime=0.3),
    'fabric': dict(colour=(240, 200, 40), about='doped linen over the fuselage frame; faint weave',
                   detail=16.0, weave=0.025, tint_weave=0.02, spec=0.18, grime=0.5),
    'plywood': dict(colour=(200, 150, 90), about='plywood skin, painted or varnished; smooth, faint grain',
                    detail=4.0, grain=0.01, spec=0.3, grime=0.4),
}

# Rib tapes: half-width, its rounded shoulders, height and the sag between ribs, in metres, and the
# stitches along the chord. strength scales their slopes.
TAPE = dict(chord='x', tape=0.02, tape_soft=0.008, tape_height=0.0018, sag=0.002, stitch=0.065,
            stitch_height=0.0006, strength=8.0)

# Smooth ridges, the Fokker D.VII's own maps' style: the fabric rounded over each rib and sagging a
# little between them, with no tape, stitching or seam. Measured from the D.VII's upper wing as the
# engine shades it (its normal map times its roughness of 8): each ridge about 14 cm wide, its
# flanks at most 27 to 28 degrees, 5.4 cm apart at their steepest, and the bays between them within
# 3 degrees of flat. A Gaussian of deviation 2.7 cm and 2.9 mm high, at a strength of 8, is that
# ridge, and 0.5 mm of sag, that bay.
RIDGE = dict(chord='x', tape_height=0.0, ridge=0.027, ridge_height=0.0029, sag=0.0005, strength=8.0)
