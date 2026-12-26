#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the portraits of the (up to 3) leaders of a nation for the lobby and the statistics window.

usage: gen_portraits.py <nation dir> <reference.png>

The reference shows portraits which are already in the game. The leaders are described in nation.json:
"portraits": {"first_image": <first free number in data/RTTR/assets/base/io_new>, "leaders": {"<name>": "<description>"}}
The sheet is <nation dir>/sheets/portraits.png. It is not generated again if it exists.
"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
from spritelib import *

SIZE = (34, 47)
nation, reference = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
cfg = json.loads((nation / "nation.json").read_text())["portraits"]
leaders = cfg["leaders"]
assert 1 <= len(leaders) <= 3
sheet = nation / "sheets" / "portraits.png"
PROMPT = """Use the built-in image_gen tool (imagegen skill, built-in mode, NOT the CLI/API) to generate exactly ONE image.
The attached image is the reference: tiny painted portraits of leaders from a 1996 strategy game. Match their painting style, framing and light.
Generate {n} separate upright rectangular portraits side by side in one row on a perfectly flat solid magenta (#FF00FF) background. Every portrait has exactly the proportions 34:47 (width:height), sharp straight edges, no frame, no text, and a wide magenta gap to its neighbours and to the image border.
Every portrait shows only head, neck and shoulders. The head is LARGE and fills most of the picture, with a clearly readable face, strong contrast and few big details, because the picture is reduced to 34x47 pixels. Behind the head there is a desaturated blue-grey background with a very faint motif. No player colours. Every portrait is a dignified ruler. No magenta or pink inside the portraits.
From left to right:
{cells}
After generating, copy the file to ./out.png in the current directory. Do nothing else."""

if not sheet.exists():
    sheet.parent.mkdir(exist_ok=True)
    cells = "\n".join(f"{n}. {text}" for n, text in enumerate(leaders.values(), 1))
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-i", str(reference), "-"],
                           input=PROMPT.format(n=len(leaders), cells=cells), text=True, cwd=tmp, capture_output=True, timeout=900)
        out = Path(tmp) / "out.png"
        assert out.exists(), r.stdout[-600:] + r.stderr[-600:]
        shutil.copy(out, sheet)

a = np.array(Image.open(sheet).convert("RGB")).astype(float)
mask = ~((a[..., 0] > 170) & (a[..., 2] > 170) & (a[..., 1] < 110))


def runs(line):
    """Start and end of all long runs of True"""
    edges = np.flatnonzero(np.diff(np.r_[0, line.astype(int), 0]))
    return [(s, e) for s, e in zip(edges[::2], edges[1::2]) if e - s > 60]


columns = runs(mask.mean(0) > 0.3)
assert len(columns) == len(leaders), f"{len(columns)} portraits found"
for nr, (name, (x0, x1)) in enumerate(zip(leaders, columns), cfg["first_image"]):
    y0, y1 = runs(mask[:, x0:x1].mean(1) > 0.5)[0]
    x0, x1, y0, y1 = x0 + 4, x1 - 4, y0 + 4, y1 - 4  # Without the blurred edge
    # Cut to the right proportions, keep the top because of the head-dresses
    w, h = x1 - x0, y1 - y0
    if w * SIZE[1] > h * SIZE[0]:
        x0, w = x0 + (w - h * SIZE[0] // SIZE[1]) // 2, h * SIZE[0] // SIZE[1]
    else:
        h = w * SIZE[1] // SIZE[0]
    full = np.ones(SIZE[::-1], bool)
    rgb, _ = shrink(a[y0:y0 + h, x0:x0 + w], np.ones((h, w)), SIZE)
    idx = quantize(sharpen(rgb, full, 0.6), full)
    target = ROOT / f"data/RTTR/assets/base/io_new/{nr:03}.rle.nx{SIZE[0] // 2}.ny{SIZE[1] // 2}.bmp"
    to_rgba(idx).convert("RGB").save(target)
    print(f"{name}: {target.name}")
