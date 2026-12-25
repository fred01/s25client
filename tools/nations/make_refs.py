#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Create the Roman reference sheets for the image generation, in the same 4x2 layout as the sheets of the nation.

usage: make_refs.py <nation dir> <output dir> <unpacked charburner dir> <unpacked ROM_Z dir> [<more unpacked ROM_Z dirs>...]
The ROM_Z archives are S2/DATA/MBOB/ROM_Z.LST and those of the addon buildings in data/RTTR/assets/addons.
The sheets contain original game graphics: do not commit them.
"""
import json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
TRANSPARENT = 254
ROMANS = 2
nation_dir, out, charburner, *archives = [Path(a) for a in sys.argv[1:]]
TYPES = re.findall(r"^\s+(\w+),\s*// \d+", (ROOT / "libs/s25main/gameTypes/BuildingType.h").read_text(), re.M)


def sprites(*dirs):
    return {int(f.name.split(".")[0]): f for d in dirs for f in d.glob("*.bmp")}


def load(path):
    im = Image.open(path)
    idx = np.array(im)
    pal = np.array(im.getpalette()[:768]).reshape(-1, 3)
    return Image.fromarray(np.dstack([pal[idx], np.where(idx == TRANSPARENT, 0, 255)]).astype("uint8"))


buildings, char = sprites(*archives), sprites(charburner)
out.mkdir(parents=True, exist_ok=True)
for sheet, names in json.loads((nation_dir / "nation.json").read_text())["sheets"].items():
    res = Image.new("RGB", (600, 280), (255, 0, 255))
    for n, name in enumerate(names):
        if name == "Charburner":
            path = char[ROMANS * 8 + 1]
        else:  # Everything which is no building is the boundary stone
            path = buildings[250 + 5 * TYPES.index(name) if name in TYPES else 0]
        im = load(path)
        im = im.crop(im.getbbox())
        res.paste(im, (n % 4 * 150 + (150 - im.width) // 2, n // 4 * 140 + 133 - im.height), im)
    res.resize((1800, 840), Image.NEAREST).save(out / f"{sheet}.png")
