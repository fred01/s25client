# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers: Settlers 2 palette, downscaling, quantisation and the file names lstpacker understands"""
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PAL = np.frombuffer((ROOT / "external/libsiedler2/examples/pal5.act").read_bytes()[:768], "uint8").reshape(-1, 3).astype(float)
TRANSPARENT = 254
TEAM = np.arange(128, 132)  # 4 shades of the player color, bright to dark
# Colors which are used by the original building sprites. The others are animated (water, lava, fire) or reserved.
SAFE = np.array(sorted(set(range(1, 248)) - set(range(128, 132)) - set(range(224, 254))))
LUMA = np.array([0.3, 0.59, 0.11])


def shrink(rgb, alpha, size):
    """Alpha weighted area downscaling. Returns colors and coverage"""
    f = lambda c: np.array(Image.fromarray(c.astype("float32")).resize(size, Image.BOX))
    cov = f(alpha)
    return np.dstack([f(rgb[..., i] * alpha) / np.maximum(cov, 1e-3) for i in range(3)]), cov


def sharpen(rgb, mask, amount=0.5):
    p = np.pad(np.where(mask[..., None], rgb, 0), ((1, 1), (1, 1), (0, 0)))
    m = np.pad(mask.astype(float), 1)
    s = lambda a: a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:]
    n = s(m)
    blur = s(p) / np.maximum(n, 1)[..., None]
    return np.clip(np.where((n > 0)[..., None], rgb + amount * (rgb - blur), rgb), 0, 255)


def quantize(rgb, mask, team=None):
    """To palette indices. Pixels in `team` become shades of the player color"""
    d = ((rgb[..., None, :] - PAL[SAFE]) ** 2 * LUMA).sum(-1)
    out = SAFE[d.argmin(-1)].astype("uint8")
    if team is not None and team.any():
        lum = rgb @ np.array([0.35, 0.35, 0.3])
        out = np.where(team, TEAM[np.digitize(-lum, [-125, -88, -55])], out).astype("uint8")
    return np.where(mask, out, TRANSPARENT).astype("uint8")


def crop(idx, nx, ny):
    """Remove transparent borders and adapt the origin"""
    ys, xs = np.where(idx != TRANSPARENT)
    if not len(ys):
        return idx[:1, :1], 0, 0
    return idx[ys.min():ys.max() + 1, xs.min():xs.max() + 1], nx - int(xs.min()), ny - int(ys.min())


def save(directory, nr, kind, idx, nx, ny):
    """Write <nr>.<kind>.nx<nx>.ny<ny>.bmp, kind is one of rle, player, shadow"""
    idx, nx, ny = crop(idx, nx, ny)
    im = Image.fromarray(idx, "P")
    im.putpalette(PAL.astype("uint8").tobytes())
    im.save(Path(directory) / f"{nr}.{kind}.nx{nx}.ny{ny}.bmp")


def to_rgba(idx):
    return Image.fromarray(np.dstack([PAL[idx], (idx != TRANSPARENT) * 255]).astype("uint8"))
