#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build all game archives of a nation from its image sheets and soldier renderings.

usage: build_nation.py <nation dir> <renderings dir> <work dir> <lstpacker> <unpacked bab_z dir>
Writes data/RTTR/assets/nations/<Name>/ and <work dir>/consts.txt with the tables for the C++ code.
"""
import json, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from spritelib import *
import soldierlib

nation_dir, renders, work, packer, generic = [Path(a).resolve() for a in sys.argv[1:6]]
cfg = json.loads((nation_dir / "nation.json").read_text())
dest = ROOT / "data/RTTR/assets/nations" / cfg["name"]
abbr = cfg["name"][:3].lower()
TYPES = re.findall(r"^\s+(\w+),\s*// \d+", (ROOT / "libs/s25main/gameTypes/BuildingType.h").read_text(), re.M)
assert len(TYPES) == 40

# Reference per building: width, height, x center and bottom relative to the origin (average look of the Romans)
REF = json.loads((Path(__file__).parent / "reference_sizes.json").read_text())
NATIVE_SCALE = 0.31  # sheet pixels to game pixels if nothing else is known


def pixel_stone(rows, colors):
    """Boundary stone drawn pixel by pixel in nation.json: 1-4 are the shades of the player color (light to dark), dot is
    transparent. A stone is only about 15 pixels high, too small for details of a scaled image"""
    idx = np.full((len(rows) + 1, len(rows[0])), TRANSPARENT, "uint8")
    for y, row in enumerate(rows, 1):
        for x, c in enumerate(row):
            if c in "1234":
                idx[y, x] = TEAM[int(c) - 1]
            elif c != ".":
                rgb = [[[int(colors[c][i:i + 2], 16) for i in (1, 3, 5)]]]
                idx[y, x] = quantize(np.array(rgb, float), np.ones((1, 1), bool))[0, 0]
    mask = idx != TRANSPARENT
    # Snow lies one pixel high on everything which is open to the top
    winter = idx.copy()
    snow = quantize(np.array([[[245, 248, 255.0]]]), np.ones((1, 1), bool))[0, 0]
    for x in np.where(mask.any(0))[0]:
        winter[np.argmax(mask[:, x]) - 1, x] = snow
    return idx, winter, shadow(mask, mask), (len(rows[0]) // 2, len(rows) - 1)


def key(im):
    """Magenta to alpha. Partly covered pixels do not contribute to the color"""
    a = im.astype(float)
    m = np.minimum(a[..., 0], a[..., 2]) - a[..., 1]
    # Only magenta-like colors: red and blue must be similar. Keeps purple grapes and red paint
    bright = np.minimum(a[..., 0], a[..., 2])
    alpha = np.where((m > 150) | ((m > 95) & (bright > 170)), 0.0, 1.0)
    edge = (alpha > 0) & (nd.uniform_filter(alpha, 3) < 0.99) & (m > 25)
    weight = np.where(edge, 0.05, alpha)  # colors bleeding from the background
    return a, alpha, weight


def biggest(mask):
    lab, n = nd.label(mask)
    return lab == 1 + np.argmax(nd.sum(mask, lab, range(1, n + 1))) if n else mask


def cells(sheet):
    base = Image.open(nation_dir / "sheets" / f"{sheet}.png").convert("RGB")
    res = {}
    for v in ("", "_winter", "_skeleton", "_door", "_window"):
        im = Image.open(nation_dir / "sheets" / f"{sheet}{v}.png").convert("RGB")
        res[v] = np.array(im if im.size == base.size else im.resize(base.size, Image.LANCZOS))
    h, w = res[""].shape[:2]
    # Items may cross the grid lines, so assign connected parts to the cell which contains their center
    lab, n = nd.label(nd.binary_dilation(key(res[""])[1] > 0, iterations=5))
    size = nd.sum(lab > 0, lab, range(1, n + 1))
    centers = nd.center_of_mass(lab > 0, lab, range(1, n + 1))
    for c, name in enumerate(cfg["sheets"][sheet]):
        parts = [i + 1 for i, (y, x) in enumerate(centers) if size[i] > 150 and int(y * 2 / h) * 4 + int(x * 4 / w) == c]
        own = nd.binary_dilation(np.isin(lab, parts), iterations=10)
        ys, xs = np.where(own)
        sl = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        cell = {v: a[sl].copy() for v, a in res.items()}
        for v, a in cell.items():
            a[~own[sl]] = (255, 0, 255)
            if v in ("_door", "_window"):
                continue
            if name not in cfg.get("purple", []):  # Shaded background seen through the building
                f = a.astype(int)
                spill = (np.minimum(f[..., 0], f[..., 2]) - f[..., 1] > 20) & (f[..., 0] < 1.6 * f[..., 2]) & (key(a)[1] > 0)
                a[spill] = (f[spill].min(-1, keepdims=True) * np.array([1.25, 1.1, 0.9]) + np.array([14, 8, 2])).clip(0, 255)
            if sheet in cfg.get("red_tint", {}):  # Correct the shade of red walls, otherwise the palette may turn them pink
                f = a.astype(float)
                red = (f[..., 0] > 1.5 * f[..., 1]) & (f[..., 0] > 1.4 * f[..., 2]) & (key(a)[1] > 0)
                a[red] = (f[red] * cfg["red_tint"][sheet]).clip(0, 255)
        yield name, cell


def sprite(img, scale):
    rgb, alpha, weight = key(img)
    size = (round(img.shape[1] * scale), round(img.shape[0] * scale))
    col, _ = shrink(rgb, np.maximum(weight, 1e-4 * alpha), size)
    _, cov = shrink(rgb, alpha, size)
    mask = cov > 0.45
    lab, n = nd.label(mask, np.ones((3, 3)))  # remove specks
    if n:
        sizes = nd.sum(mask, lab, range(1, n + 1))
        mask = np.isin(lab, 1 + np.where(sizes >= 6)[0])
    return quantize(sharpen(col, mask, 0.45), mask), mask


def shadow(mask, solid):
    """Shadow on the ground: light comes from the left, so the silhouette falls to the upper right"""
    h, w = mask.shape
    out = np.zeros((h, w + h), bool)
    for x in range(w):
        ys = np.where(mask[:, x])[0]
        if not len(ys):
            continue
        bottom = np.where(solid[:, x])[0].max(initial=ys.max())
        for y in ys:
            z = bottom - y
            sx, sy = x + 0.62 * z, bottom - 0.22 * z
            out[int(sy), int(sx)] = True
    out = nd.binary_closing(np.pad(out, 3), np.ones((3, 3)))[3:-3, 3:-3]
    out[:, :w] &= ~solid
    return np.where(out, 0, TRANSPARENT).astype("uint8")


def make_icon(img):
    _, alpha, _ = key(img)
    ys, xs = np.where(alpha > 0)
    s = min(32 / (np.ptp(xs) + 1), 32 / (np.ptp(ys) + 1))
    idx, _ = sprite(img, s)
    idx, _, _ = crop(idx, 0, 0)
    return idx, idx.shape[1] // 2, idx.shape[0] // 2


WORK = json.loads((Path(__file__).parent / "work_animations.json").read_text())
buildings, icons, consts, summer, winter = {}, {}, {}, {}, {}
for sheet in cfg["sheets"]:
    for name, im in cells(sheet):
        _, alpha, _ = key(im[""])
        ys, xs = np.where(alpha > 0)
        bw, bh = np.ptp(xs) + 1, np.ptp(ys) + 1
        ov = cfg.get("placement", {}).get(name, {})
        if name == "BoundaryStone" and "boundary_stone" in cfg:
            boundary = pixel_stone(**cfg["boundary_stone"])
            continue
        if name == "BoundaryStone":
            idx, mask = sprite(im[""], 15 / bh)
            widx, _ = sprite(im["_winter"], 15 / bh)
            yy, xx = np.where(mask)
            # The upper part of the post gets the player color
            rows = np.arange(mask.shape[0])[:, None]
            band = mask & (rows >= yy.min() + 3) & (rows <= yy.min() + 5)
            for arr in (idx, widx):
                shade = TEAM[np.clip((np.arange(mask.shape[1]) - xx.min()) * 4 // max(1, np.ptp(xx) + 1), 0, 3)]
                arr[band] = np.broadcast_to(shade, mask.shape)[band]
            origin = (int(xx.mean()), int(yy.max()) - 1)
            boundary = (idx, widx, shadow(mask, mask), origin)
            continue
        ref = REF[name]
        scale = ov.get("scale") or float(np.clip(np.sqrt(ref["w"] * ref["h"] / (bw * bh)), 0.285, 0.36))
        a = im["_door"].astype(float)
        door = biggest((a[..., 1] > 180) & (a[..., 2] > 180) & (a[..., 0] < 110))
        sw, sh = round(alpha.shape[1] * scale), round(alpha.shape[0] * scale)
        door_s = shrink(np.dstack([door * 1.0] * 3), door.astype(float), (sw, sh))[1] > 0.45
        idx, mask = sprite(im[""], scale)
        yy, xx = np.where(mask)
        dy, dx = np.where(door_s)
        # The settler walks along the line x == y from the flag. The threshold has to be on this line.
        tx, ty = (dx.mean(), dy.max() - 1) if len(dx) else (xx.mean(), yy.max() - 6)
        cx, bottom = (xx.min() + xx.max()) / 2, yy.max()
        cost = lambda d: (cx - (tx - d) - ref["cx"]) ** 2 + (1.8 * (bottom - (ty - d) - ref["bottom"])) ** 2
        d = ov["door_y"] if "door_y" in ov else min(range(2, 20), key=cost)
        nx, ny = round(tx - d), round(ty - d)
        consts[name] = {"door": d}
        # Place the animation of the worker into the black opening. Mines: into the entrance
        a = im["_window"].astype(float)
        opening = biggest((a[..., 0] > 190) & (a[..., 1] > 190) & (a[..., 2] < 90))
        anim = WORK.get("Mine" if name.endswith("Mine") else name)
        if anim:
            o = door_s if name.endswith("Mine") else shrink(np.dstack([opening * 1.0] * 3), opening.astype(float), (sw, sh))[1] > 0.45
            oy, ox = np.where(o)
            assert len(ox), f"No opening marked for {name}, check the window variant of {sheet}"
            x0, x1, y0, y1 = ox.min() - nx, ox.max() + 1 - nx, oy.min() - ny, oy.max() + 1 - ny
            px = round((x0 + x1) / 2 - (anim[0] + anim[2]) / 2)
            py = round((y0 + y1) / 2 - (anim[1] + anim[3]) / 2) if anim[3] - anim[1] < 16 else round(y1 - 1 - anim[3])
            consts[name]["work"] = (px, py)
            print(f"  opening of {name}: {x1 - x0}x{y1 - y0}, animation {anim[2] - anim[0]}x{anim[3] - anim[1]} at {px},{py}")
        widx, wmask = sprite(im["_winter"], scale)
        sidx, smask = sprite(im["_skeleton"], scale)
        didx = np.full(idx.shape, TRANSPARENT, "uint8")
        if len(dx):
            # Dark interior with a lighter threshold and jamb
            q = lambda c: quantize(np.array([[c]], float), np.ones((1, 1), bool))[0, 0]
            didx[door_s] = q((28, 16, 8))
            for x in np.unique(dx):
                col = dy[dx == x]
                didx[col.max(), x] = q((120, 84, 48))
            didx[dy[dx == dx.min()], dx.min()] = q((84, 48, 24))
        buildings[name] = dict(b=(idx, nx, ny), bs=(shadow(mask, mask), nx, ny), s=(sidx, nx, ny), ss=(shadow(smask, smask), nx, ny),
                               d=(didx, nx, ny), w=(widx, nx, ny), ws=(shadow(wmask, wmask), nx, ny))
        icons[name] = make_icon(im[""])
        print(f"{name:15} scale {scale:.3f} door {d:3} x {xx.min() - nx}..{xx.max() - nx} y {yy.min() - ny}..{yy.max() - ny}")


def parse_color(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


# ---- Flags: a waving banner with player color -------------------------------------------------------------------
FLAGS = {"poles": ["#965c2c", "#d6cec4", "#607850"], "emblem": "sun"} | cfg.get("flags", {})


def flag(kind, step):
    s = 6
    im = Image.new("RGBA", (24 * s, 40 * s))
    dr = ImageDraw.Draw(im)
    ph = 2 * np.pi * step / 8
    pole = parse_color(FLAGS["poles"][kind])
    dr.rectangle((3 * s, 3 * s, 4.6 * s, 34 * s), fill=pole + (255,))
    dr.ellipse((2.4 * s, 1 * s, 5.2 * s, 4 * s), fill=(240, 190, 50, 255))
    length, height = [(11, 8), (12, 11), (9, 7)][kind]
    for x in range(int(length * s)):
        f = x / (length * s)
        y0 = (4 + 1.5 * f * np.sin(ph - 5 * f) + (0.5 * f * height if kind == 0 else 0)) * s
        hh = height * (1 - f * [1.0, 0.25, 0.1][kind])  # pennant, gonfalon with tails, square
        if kind == 1 and f > 0.62:
            hh *= 1.0
        light = int(200 + 55 * np.sin(ph - 5 * f + 1.2))
        px = 4.6 * s + x
        dr.line((px, y0, px, y0 + hh * s), fill=(0, 0, light, 255))
        if kind == 1:
            if f > 0.6:  # swallow tail
                g = (f - 0.6) / 0.4 * 0.42
                dr.line((px, y0 + hh * s * (0.5 - g), px, y0 + hh * s * (0.5 + g)), fill=(0, 0, 0, 0))
            elif FLAGS["emblem"] == "step" and 0.14 < f < 0.54:  # golden step pyramid
                g = 0.3 - 0.2 * (int(abs(f - 0.34) / 0.07) / 2)
                dr.line((px, y0 + hh * s * (0.72 - 1.5 * g), px, y0 + hh * s * 0.72), fill=(250, 200, 60, 255))
            elif FLAGS["emblem"] == "feathers" and 0.16 < f < 0.56:  # two white feathers with dark tips
                g = (f - 0.16) % 0.2
                if g < 0.12:
                    dr.line((px, y0 + hh * s * (0.2 + g), px, y0 + hh * s * 0.72), fill=(255, 255, 255, 255))
                    dr.line((px, y0 + hh * s * 0.66, px, y0 + hh * s * 0.8), fill=(30, 20, 16, 255))
            elif FLAGS["emblem"] == "coin" and 0.16 < f < 0.52:  # golden coin with a square hole
                g = np.sqrt(max(0, 1 - ((f - 0.34) / 0.18) ** 2)) * 0.26
                hole = 0.09 if abs(f - 0.34) < 0.06 else 0
                for s0 in (-1, 1):
                    dr.line((px, y0 + hh * s * (0.5 + s0 * hole), px, y0 + hh * s * (0.5 + s0 * max(g, hole))), fill=(250, 200, 60, 255))
            elif FLAGS["emblem"] == "lotus" and 0.12 < f < 0.56:  # white lotus with three petals and golden base
                g = max(0.5 * max(0, 1 - abs(f - 0.34) / 0.09), 0.36 * max(0, 1 - abs(f - 0.21) / 0.09), 0.36 * max(0, 1 - abs(f - 0.47) / 0.09), 0.1)
                dr.line((px, y0 + hh * s * (0.7 - g), px, y0 + hh * s * 0.7), fill=(255, 244, 240, 255))
                dr.line((px, y0 + hh * s * 0.68, px, y0 + hh * s * 0.8), fill=(250, 200, 60, 255))
            elif FLAGS["emblem"] == "sun" and 0.18 < f < 0.48:  # golden sun
                g = np.sqrt(max(0, 1 - ((f - 0.33) / 0.15) ** 2)) * 0.2
                dr.line((px, y0 + hh * s * (0.5 - g), px, y0 + hh * s * (0.5 + g)), fill=(250, 200, 60, 255))
    a = np.array(im).astype(float)
    rgb, cov = shrink(a[..., :3], a[..., 3] / 255, (24, 40))
    mask = cov > 0.45
    team = mask & (rgb[..., 2] > 1.4 * rgb[..., 0])
    # Distribute the four shades over the light/dark waves
    rgb[team] = np.interp(rgb[..., 2][team], [145, 255], [45, 135])[:, None]
    return quantize(rgb, mask, team), mask


# ---- Mill: rotating sails in the plane of the left wall ----------------------------------------------------------
SAILS = {"cloth": "#e2d6b8", "frame": "#86582c"} | cfg.get("sails", {})


def sails(step):
    s, size = 6, 76
    cloth, frame = parse_color(SAILS["cloth"]) + (255,), parse_color(SAILS["frame"]) + (255,)
    im = Image.new("RGBA", (size * s, size * s))
    dr = ImageDraw.Draw(im)
    u, v = np.array([0.86, 0.42]), np.array([0.0, -1.0])  # wall directions on the screen
    c = np.array([size / 2, size / 2])
    P = lambda a, b: tuple((c + u * a + v * b) * s)
    for q in range(4):
        t = np.pi / 2 * q + np.pi / 2 * step / 8
        ax, bx = np.array([np.cos(t), np.sin(t)]), np.array([-np.sin(t), np.cos(t)])
        pt = lambda l, w: P(*(ax * l + bx * w))
        dr.polygon([pt(8, 0.4), pt(30, 0.4), pt(30, 7), pt(8, 7)], fill=cloth)
        for l in (8, 13.5, 19, 24.5, 30):
            dr.line([pt(l, 0), pt(l, 7)], fill=frame, width=int(1.1 * s))
        dr.line([pt(8, 7), pt(30, 7)], fill=frame, width=int(1.0 * s))
        dr.line([pt(0, 0), pt(31, 0)], fill=(104, 62, 28, 255), width=int(1.7 * s))
    dr.ellipse([*(c * s - 2.2 * s), *(c * s + 2.2 * s)], fill=(80, 46, 22, 255))
    a = np.array(im).astype(float)
    rgb, cov = shrink(a[..., :3], a[..., 3] / 255, (size, size))
    mask = cov > 0.42
    return quantize(sharpen(rgb, mask, 0.4), mask), mask, size // 2


# ---- Write everything --------------------------------------------------------------------------------------------
def pack(folder, target):
    shutil.copy(ROOT / "external/libsiedler2/examples/pal5.act", work)
    r = subprocess.run([packer, folder.name], cwd=folder.parent, input="\n", text=True, capture_output=True)
    out = folder.parent / (folder.name + ".NEW.LST")
    assert out.exists(), r.stdout[-500:] + r.stderr
    shutil.move(out, target)  # the work dir may be on another disk


def fresh(name):
    d = work / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    return d


dest.mkdir(parents=True, exist_ok=True)
char = fresh("charburner")
char_id = cfg["nation_index"] * 8
for is_winter, arch in ((False, f"{abbr}_z"), (True, f"w{abbr}_z")):
    d = fresh(arch)
    for name, b in buildings.items():
        img, sha = (b["w"], b["ws"]) if is_winter else (b["b"], b["bs"])
        if name == "Charburner":
            save(char, char_id + (6 if is_winter else 1), "rle", *img)
            save(char, char_id + (7 if is_winter else 5), "rle", *b["d"])
            if not is_winter:
                save(char, char_id + 2, "shadow", *sha)
                save(char, char_id + 3, "rle", *b["s"])
                save(char, char_id + 4, "shadow", *b["ss"])
                save(char, char_id + 8, "rle", *icons[name])
            continue
        nr = 250 + 5 * TYPES.index(name)
        save(d, nr, "rle", *img)
        save(d, nr + 1, "shadow", *sha)
        if name != "Headquarters":
            save(d, nr + 2, "rle", *b["s"])
            save(d, nr + 3, "shadow", *b["ss"])
        save(d, nr + 4, "rle", *b["d"])
    idx, widx, sh, (nx, ny) = boundary
    save(d, 0, "player", widx if is_winter else idx, nx, ny)
    save(d, 1, "shadow", sh, nx, ny)
    for kind in range(3):
        for step in range(8):
            f, m = flag(kind, step)
            save(d, 100 + 20 * kind + step, "player", f, 4, 34)
            save(d, 110 + 20 * kind + step, "shadow", shadow(m, m), 4, 34)
    hx, hy = cfg["mill_hub"]
    for step in range(8):
        f, m, c = sails(step)
        save(d, 460 + 5 * step, "rle", f, c - hx, c - hy)
        # Lying on the ground right of the mill
        lying = np.array(Image.fromarray((m * 255).astype("uint8")).resize((76, 26))) > 127
        save(d, 461 + 5 * step, "shadow", np.where(lying, 0, TRANSPARENT).astype("uint8"), 38 - 46, 13 + 12)
    for nr in (450, 451, 455, 456):  # Construction sign and foundation stone are shared by all nations
        for f in generic.glob(f"{nr}.*"):
            shutil.copy(f, d)
    pack(d, dest / f"{arch}.lst")
pack(char, dest / "charburner.lst")

d = fresh(f"{abbr}_icon")
for name, ic in icons.items():
    if name != "Charburner":
        save(d, TYPES.index(name), "rle", *ic)
pack(d, dest / f"{abbr}_icon.lst")

RANKS = ("private", "privatefirstclass", "sergeant", "officer", "general")
d = fresh("rom_bobs")
nr = cfg["first_fight_id"]
hits = nr + len(RANKS) * 2 * 32
WHITE = int(np.argmin(((PAL[SAFE] - 255) ** 2).sum(-1)))
for r, rank in enumerate(RANKS):
    for side in range(2):
        nx = soldierlib.ORIGIN[0] + (12 if side == 0 else -12)
        for anim in ("attack", "defend0", "defend1", "defend2"):
            for i in range(8):
                idx = soldierlib.load(renders / f"{rank}_{anim}_{side}_{i}.png")
                save(d, nr, "player", idx, nx, soldierlib.ORIGIN[1])
                if anim == "defend0" and i == 0:
                    white = np.where(idx != TRANSPARENT, SAFE[WHITE], TRANSPARENT).astype("uint8")
                    save(d, hits + 2 * r + side, "player", white, nx, soldierlib.ORIGIN[1])
                nr += 1
pack(d, dest / "rom_bobs.lst")

# Walking figures: overlays of jobs.bob. Archive index = overlay index + 96 (number of body images)
d = dest / "jobs.bob"
shutil.rmtree(d, ignore_errors=True)
d.mkdir()
overlay, bob_id = cfg["first_overlay_id"], 93 + (cfg["nation_index"] - 4) * 6
links = [f"# Soldiers and scout of the {cfg['name']}. Generated by tools/nations/build_nation.py",
         "# <link-index> <overlay-index>, link-index is [id][animStep][fat][direction]: [][8][2][6]"]
for n, fig in enumerate(RANKS + ("scout",)):
    links.append(f"# Job ID {bob_id + n} - {fig}")
    for step in range(8):
        for direction in range(6):
            idx = soldierlib.load(renders / f"{fig}_walk_{direction}_{step}.png")
            save(d, overlay + 96, "player", idx, soldierlib.ORIGIN[0], soldierlib.ORIGIN[1] - 1)
            links.append(f"{((bob_id + n) * 8 + step) * 12 + direction}\t{overlay}")
            overlay += 1
(d / "mapping.links").write_text("\n".join(links) + "\n")

# ---- Constants and preview ---------------------------------------------------------------------------------------
doors = [consts.get(t, {"door": 0})["door"] for t in TYPES]
with open(work / "consts.txt", "w") as f:
    f.write(f"DOOR_CONSTS: {{{', '.join(map(str, doors))}}}\n")
    # Production sign left of the door. None at HQ, lookout tower, storehouse, harbor and the unused type
    signs = ["{0, 0}" if i in (0, 14, 29, 30, 39) else f"{{{d - 13}, {d - 10}}}" for i, d in enumerate(doors)]
    f.write(f"BUILDING_SIGN_CONSTS: {{{{{', '.join(signs)}}}}}\n")
    for name, c in consts.items():
        if "work" in c:
            f.write(f"work offset {name}: {{{c['work'][0]}, {c['work'][1]}}}\n")

CW, CH, Z = 160, 150, 3
names = list(buildings)
sheet = Image.new("RGB", (CW * 5, CH * 8), (74, 112, 44))
for n, name in enumerate(names):
    ox, oy = n % 5 * CW + 75, n // 5 * CH + 122
    b = buildings[name]
    sh, nx, ny = b["bs"]
    m = Image.fromarray(np.where(sh != TRANSPARENT, 100, 0).astype("uint8"))
    sheet.paste((0, 0, 0), (ox - nx, oy - ny), m)
    im = to_rgba(b["b"][0])
    sheet.paste(im, (ox - nx, oy - ny), im)
big = sheet.resize((sheet.width * Z, sheet.height * Z), 0)
dr = ImageDraw.Draw(big)
for n, name in enumerate(names):
    ox, oy = (n % 5 * CW + 75) * Z, (n // 5 * CH + 122) * Z
    for g in range(-110, 90, 10):
        c = (255, 255, 0) if g == 0 else (255, 255, 255) if g % 50 == 0 else (120, 150, 90)
        if -75 <= g < 80:
            dr.line((ox + g * Z, oy + 25 * Z, ox + g * Z, oy + 27 * Z), fill=c)
            dr.line((ox + g * Z, oy - 118 * Z, ox + g * Z, oy + 24 * Z), fill=c) if g % 20 == 0 else None
        if g < 30:
            dr.line((ox - 72 * Z, oy + g * Z, ox + 80 * Z, oy + g * Z), fill=c) if g % 20 == 0 else None
    dr.text((ox - 70 * Z, oy - 120 * Z), name, fill="white")
big.save(work / "preview_grid.png")
sheet.resize((sheet.width * 2, sheet.height * 2), 0).save(work / "preview.png")
