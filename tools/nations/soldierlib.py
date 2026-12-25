# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Convert the renderings of render_soldiers.py into sprites"""
import numpy as np
from PIL import Image
from spritelib import *

SCALE, W, H, ORIGIN = 8, 72, 56, (36, 42)


def load(path):
    a = np.array(Image.open(path).convert("RGBA")).astype(float)
    rgb, cov = shrink(a[..., :3], a[..., 3] / 255, (W, H))
    mask = cov > 0.42
    r, g, b = np.moveaxis(rgb, -1, 0)
    team = (b > 1.35 * g) & (b > 1.35 * r) & mask
    rgb = sharpen(np.clip((rgb - 110) * 1.15 + 112, 0, 255), mask, 0.6)
    return quantize(rgb, mask, team)
