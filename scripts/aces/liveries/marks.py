"""Markings the liveries share, drawn as functions of a texel's place on the model for aclivery.py's `draw`
step: P and N are the texels' positions and normals in the OBJ's axes (x toward the nose, y up, z toward
the left wing). Each returns a colour and a coverage; their edges are a few millimetres soft, so that they
stay crisp at the texture's resolution."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SOFT = 0.004                                     # metres: the width of an edge's blend


def cover(distance, soft=SOFT):
    """A coverage from a signed distance inside a shape (metres, positive inside)."""
    return np.clip(0.5 + distance / soft, 0, 1).astype(np.float32)


def colours(rgb, shape):
    return np.broadcast_to(np.array(rgb, np.float32) / 255, shape + (3,))


def lettering(text, size, font, colour=(238, 236, 229, 255), pad=6):
    """A picture of `text` in `font`, tight about its letters, `size` pixels to its em."""
    f = ImageFont.truetype(font, size)
    box = f.getbbox(text, anchor='ls')
    im = Image.new('RGBA', (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - box[0], pad - box[1]), text, font=f, fill=colour, anchor='ls')
    return im


def sample(image, u, v):
    """The picture's RGBA at (u, v) in 0..1, bilinear, transparent outside it."""
    a = np.asarray(image, np.float32) / 255
    a = np.concatenate([a[..., :3] * a[..., 3:], a[..., 3:]], -1)          # premultiplied
    h, w = a.shape[:2]
    x, y = u * w - 0.5, v * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]

    def at(xi, yi):
        ok = ((xi >= 0) & (xi < w) & (yi >= 0) & (yi < h))[..., None]
        return np.where(ok, a[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)], 0)

    px = (at(x0, y0) * (1 - fx) * (1 - fy) + at(x0 + 1, y0) * fx * (1 - fy) +
          at(x0, y0 + 1) * (1 - fx) * fy + at(x0 + 1, y0 + 1) * fx * fy)
    alpha = px[..., 3]
    rgb = px[..., :3] / np.maximum(alpha[..., None], 1e-6)
    return rgb, alpha


def side(image, x0, x1, y0, y1, P, N, both=True, only=None):
    """A picture laid on the fuselage's sides between x0 (aft) and x1 (nose) and y0 (low) and y1 (high). It reads
    toward the tail from the nose end on the left side, and toward the nose from the tail end on the right, as it
    does to a man standing by each (left to right as he sees it). `only` is 'left' or 'right' for one side."""
    left = N['z'] > 0
    t = np.where(left, (x1 - P['x']) / (x1 - x0), (P['x'] - x0) / (x1 - x0))
    s = (y1 - P['y']) / (y1 - y0)
    rgb, a = sample(image, t, s)
    ok = np.abs(N['z']) > 0.7
    if only == 'left':
        ok &= left
    elif only == 'right':
        ok &= ~left
    return rgb, np.where(ok, a, 0).astype(np.float32)


def disc(P, N, cx, cy, radius, rgb, only=None):
    """A flat disc on the fuselage's sides at (cx, cy) (x and y), the same on both."""
    d = radius - np.hypot(P['x'] - cx, P['y'] - cy)
    ok = np.abs(N['z']) > 0.7
    if only == 'left':
        ok &= N['z'] > 0
    elif only == 'right':
        ok &= N['z'] < 0
    return colours(rgb, P['x'].shape), np.where(ok, cover(d), 0).astype(np.float32)


def layers(*items):
    """Several (colour, coverage) drawn over one another, first below: one colour and coverage."""
    premul, alpha = 0.0, 0.0
    for c, a in items:
        a = np.asarray(a, np.float32)
        premul = np.asarray(c, np.float32) * a[..., None] + premul * (1 - a[..., None])
        alpha = a + alpha * (1 - a)
    return premul / np.maximum(alpha[..., None], 1e-6), alpha


def polygon_picture(polys, size, box):
    """A transparent RGBA picture of `size` (w, h) with polygons drawn at 4x and reduced, from `polys`:
    [(colour, [(x, y), ...]), ...] in the coordinates of `box` (x0, y0, x1, y1) with y up."""
    w, h = size
    big = Image.new('RGBA', (w * 4, h * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    x0, y0, x1, y1 = box
    for colour, pts in polys:
        d.polygon([((x - x0) / (x1 - x0) * w * 4, (y1 - y) / (y1 - y0) * h * 4) for x, y in pts], fill=tuple(colour) + (255,))
    return big.resize((w, h), Image.LANCZOS)
