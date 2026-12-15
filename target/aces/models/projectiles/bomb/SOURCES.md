# The bomb

`tris.obj` and `skin.jpg` are "Mk82 500lb low drag general purpose bomb" by Mystic Mike (Mike Hosker),
from https://opengameart.org/content/mk82-500lb-low-drag-general-purpose-bomb, licensed GPL 2.0 or, at
your option, any later version.

- The model is turned 180 degrees about Z, so that its nose points along +X, the way the client game
  points a bomb as it falls. Its `usemtl` names this material.
- `skin.jpg` is the original `skin.png`, which is fully opaque, as JPEG.
- The Mk82 is a 1950s design, 2.22 m long. The client game scales it to `CG_BOMB_LENGTH`, about a WWI
  Cooper bomb's length, as a stand-in until a period bomb is modelled.
