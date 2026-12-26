#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare the start places of a map in games between AIs.

usage: balance.py <ai-battle> <map.swd> <out dir> [number of seeds, default 5] [game frames, default 90000]

In 8 rotations every player (and so every nation, see README.md) starts once at every place, which separates the effect
of the place from that of the player. The logs stay in the out dir, existing ones are not played again. Only for maps
with 8 players. ai-battle does not run the Lua script of the map.
"""
import os, re, subprocess, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

PLACES = "Rome Birka Kyiv Babylon Timbuktu Kyoto Tikal Apacheria".split()
PLAYERS = 8

exe, src, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3]).resolve()
seeds = int(sys.argv[4]) if len(sys.argv) > 4 else 5
frames = sys.argv[5] if len(sys.argv) > 5 else "90000"
out.mkdir(parents=True, exist_ok=True)

data = src.read_bytes()
layer0 = data.index(b"\x10\x27\x00\x00\x00\x00")
w, h = np.frombuffer(data, "<u2", 2, layer0 + 6).astype(int)
n = int(w * h)
index, kind = (layer0 + i * (n + 16) + 16 for i in (4, 5))
hqs = [p for p in range(n) if data[kind + p] == 0x80]
if len(hqs) != PLAYERS:
    sys.exit(f"{len(hqs)} headquarters instead of {PLAYERS}")
for k in range(PLAYERS):
    rotated = bytearray(data)
    for p in hqs:
        rotated[index + p] = (data[index + p] + k) % PLAYERS
    (out / f"k{k}.swd").write_bytes(rotated)


def play(job):
    k, seed = job
    log = out / f"r{k}_{seed}.txt"
    if log.exists():
        return
    home = out / f"home{k}_{seed}"  # settings and logs of parallel games must not mix
    home.mkdir(exist_ok=True)
    cmd = [exe, "-m", out / f"k{k}.swd", *["--ai", "aijh"] * PLAYERS, "--maxGF", frames,
           "--random_init", str(seed), "--random_ai_init", str(seed)]
    part = log.with_suffix(".part")
    with part.open("w") as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=exe.parent.parent, env={**os.environ, "HOME": str(home)}, check=True)
    part.rename(log)


with ThreadPoolExecutor(os.cpu_count()) as pool:
    list(pool.map(play, [(k, s) for s in range(1, seeds + 1) for k in range(PLAYERS)]))

by_place, by_player, games = defaultdict(list), defaultdict(list), 0
for log in out.glob("r*_*.txt"):
    k = int(re.match(r"r(\d)", log.name)[1])
    table = [line.split("│") for line in log.read_text().splitlines() if "AIJH" in line][-PLAYERS:]
    if len(table) < PLAYERS:
        print("no result in", log)
        continue
    games += 1
    for player, row in enumerate(table):
        result = int(row[2]), int(row[4])  # country, soldiers
        by_place[PLACES[(player - k) % PLAYERS]].append(result)
        by_player[f"player {player}"].append(result)
print(games, "games")
for group in by_place, by_player:
    for name, results in group.items():
        r = np.array(results)
        err = r.std(0) / len(r) ** 0.5
        lost = ((r[:, 0] < 1000) | (r[:, 1] < 25)).sum()
        print(f"{name:10} country {r[:, 0].mean():5.0f} ±{err[0]:3.0f}  soldiers {r[:, 1].mean():4.0f} ±{err[1]:2.0f}  crushed {lost}")
    print()
