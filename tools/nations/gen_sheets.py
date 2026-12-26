#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the building sheets of a nation with the image generation built into the Codex CLI (ChatGPT login).

usage: gen_sheets.py <nation dir> <reference png dir> [sheet[:variant] ...]
       gen_sheets.py <nation dir> <reference png dir> --fix <sheet> "<what to change>"
Existing files are never regenerated. Delete a file to get a new one.
"""
import json, subprocess, sys, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

nation_dir, ref_dir = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
cfg = json.loads((nation_dir / "nation.json").read_text())
out_dir = nation_dir / "sheets"
HEAD = "Use the built-in image_gen tool (imagegen skill, built-in mode, NOT the CLI/API) to generate exactly ONE image. "
TAIL = "\nAfter generating, copy the file to ./out.png in the current directory. Do nothing else."
BG = "perfectly flat solid magenta (#FF00FF) background"

BASE = """{refs}

Generate a sprite sheet in a strict 4 columns x 2 rows grid (landscape), """ + BG + """, no ground shadows, no text, no grid lines, wide empty margins around every item, nothing touching another cell. Same fixed camera angle, same light from the upper left and same crisp pre-rendered pixel-art look as the reference, but for a new {style}.
IMPORTANT: every building has exactly one clearly visible CLOSED {door} at ground level on its RIGHT-hand visible facade (the wall facing the lower RIGHT of the picture, as in the reference). No door on the left facade. No people, no animals, no smoke, no fire.
Cells, left to right, top row then bottom row:
{cells}"""
EDIT = """The attached image is the EDIT TARGET: a 4x2 sprite sheet of game buildings on flat magenta. Edit it and keep the exact same canvas size, positions, sizes, silhouettes, camera and flat #FF00FF background. """
VARIANTS = {
    "winter": EDIT + "Make the winter version: the identical buildings with white snow lying on roofs, ledges, tops of walls, log piles and ground plants. Change nothing else.",
    "skeleton": EDIT + "Make the construction-site version: replace every building, in exactly the same place with the same footprint and the same outer dimensions, by its unfinished frame: low foundation with a little gravel, thin light-brown wooden posts and beams outlining the volume of the final building, open and see-through (magenta visible between the beams). No roof covering, no walls, no goods.",
    "window": EDIT + "Some of the buildings have one large pitch-black work opening (a big black window, workshop opening, forge arch or furnace mouth, clearly bigger than the normal small windows). Paint ONLY the black area of these openings in flat pure yellow (#FFFF00) without any shading or detail, at most one yellow area per building. Buildings without such an opening get none. Do not touch the doors and small windows. Leave every other pixel unchanged.",
    "door": EDIT + "Paint ONLY the surface of the one ground-level entrance door on the right-hand facade of every building (for mines: the dark tunnel opening) in flat pure cyan (#00FFFF) without any shading or detail. Exactly one cyan area per building. Leave every other pixel unchanged.",
}


def run(prompt, images, target):
    if target.exists():
        return f"{target.name}: exists"
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write"]
        for i in images:
            cmd += ["-i", str(i)]
        r = subprocess.run(cmd + ["-"], input=HEAD + prompt + TAIL, text=True, cwd=tmp, capture_output=True, timeout=900)
        out = Path(tmp) / "out.png"
        if not out.exists():
            return f"{target.name}: FAILED\n{r.stdout[-600:]}{r.stderr[-600:]}"
        shutil.copy(out, target)
    return f"{target.name}: ok"


def base(sheet):
    cells = "\n".join(f"{n}. {d}" for n, d in enumerate(cfg["sheets"][sheet].values(), 1))
    first = out_dir / (next(iter(cfg["sheets"])) + ".png")
    images = [ref_dir / f"{sheet}.png"]
    refs = "Image 1 is the reference: the same eight buildings, in the same cell order, of another nation in a 1996 isometric strategy game (pre-rendered 2D pixel art). Match its camera and its relative building sizes."
    if first.exists() and sheet != first.stem:
        images.append(first)
        refs += " Image 2 is an already finished sheet of the NEW nation: match its materials, colours and level of detail exactly."
    return run(BASE.format(refs=refs, style=cfg["style"], cells=cells, door=cfg.get("door", "wooden entrance door")), images, out_dir / f"{sheet}.png")


def fix(sheet, instruction):
    """Edit a finished base sheet in place; its variants have to be generated again"""
    src = out_dir / f"{sheet}.png"
    old = src.rename(out_dir / f"{sheet}_old.png")
    msg = run(EDIT + instruction + " Change nothing else.", [old], src)
    if src.exists():
        old.unlink()
        for v in VARIANTS:
            (out_dir / f"{sheet}_{v}.png").unlink(missing_ok=True)
    else:
        old.rename(src)
    return msg


def variant(job):
    sheet, v = job
    src = out_dir / f"{sheet}.png"
    prompt = VARIANTS[v]
    if v == "window":
        # Small windows are easily missed, so name the buildings whose worker is visible in an opening
        work = json.loads((Path(__file__).parent / "work_animations.json").read_text())
        cells = [f"{name} ({('top', 'bottom')[n // 4]} row, number {n % 4 + 1})" for n, name in enumerate(cfg["sheets"][sheet]) if name in work]
        if cells:
            prompt += " Exactly these buildings have such an opening, even if it is only a small window: " + ", ".join(cells) + "."
    return run(prompt, [src], out_dir / f"{sheet}_{v}.png") if src.exists() else f"{sheet}: base missing"


if sys.argv[3:4] == ["--fix"]:  # --fix <sheet> "<what to change>"
    print(fix(sys.argv[4], sys.argv[5]))
    sys.argv[3:] = [f"{sys.argv[4]}:{v}" for v in VARIANTS]
wanted = sys.argv[3:] or [f"{s}:{v}" for s in cfg["sheets"] for v in ("base", *VARIANTS)]
wanted = [w if ":" in w else w + ":base" for w in wanted]
out_dir.mkdir(exist_ok=True)
with ThreadPoolExecutor(4) as ex:
    for m in ex.map(base, [w.split(":")[0] for w in wanted if w.endswith(":base")]):
        print(m, flush=True)
    for m in ex.map(variant, [w.split(":") for w in wanted if not w.endswith(":base")]):
        print(m, flush=True)
