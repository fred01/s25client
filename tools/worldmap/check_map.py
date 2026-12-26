#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check whether the ore of a map (.swd) can be mined: usage: check_map.py <map.swd> [x,y ...]

Prints how many mine places no military building can ever cover, how many each headquarters can reach by land, how far
the mine places are from the next building place, and how much is blocked by objects. For every x,y the surroundings are
drawn as text: H headquarters, T tree, # granite, c/i/g/r mine place with coal/iron/gold/granite, ^ other mountain,
~ water, + place for a big building, - place for a hut, . nothing (flags at most).

The building rules are an approximation of BQCalculator, good enough to compare maps and places.
"""
import sys
import numpy as np

WATER, DESERT = 5, (4, 7)
BUILDABLE, MOUNTAIN = (0, 8, 9, 10, 14, 15, 18), (1, 11, 12, 13)
STATIC = [0x0B, *range(0x15, 0x22), *range(0x2C, 0x36)]  # decoration that blocks its node
HUT_RADIUS, BIG_RADIUS, HQ_RADIUS = 8, 10, 8  # slightly less than the castle and the headquarters have

d = open(sys.argv[1], "rb").read()
layer0 = d.index(b"\x10\x27\x00\x00\x00\x00")  # block header of the first layer: id 10000, unknown 0, w, h, size
W, H = np.frombuffer(d, "<u2", 2, layer0 + 6).astype(int)
N = W * H


def layer(i):
    return np.frombuffer(d, np.uint8, N, layer0 + i * (N + 16) + 16).reshape(H, W).astype(int)


alt, t1, t2, oi, ot, res = layer(0), layer(1) & 63, layer(2) & 63, layer(4), layer(5), layer(11)
rows, cols = np.mgrid[0:H, 0:W]
odd = rows & 1
E, W_ = (rows, (cols + 1) % W), (rows, (cols - 1) % W)
SE, SW = ((rows + 1) % H, (cols + odd) % W), ((rows + 1) % H, (cols + odd - 1) % W)
NE, NW = ((rows - 1) % H, (cols + odd) % W), ((rows - 1) % H, (cols + odd - 1) % W)
NB = [W_, NW, NE, E, SE, SW]
around = np.stack([t1[NW], t2[NW], t1[NE], t2, t1, t2[W_]])  # the six triangles of a node


def grow(m, n):
    for _ in range(n):
        m = m | np.any([m[nb] for nb in NB], 0)
    return m


static = (ot == 0xC8) & np.isin(oi, STATIC)
tree, granite = (ot >= 0xC4) & (ot <= 0xC6), (ot == 0xCC) | (ot == 0xCD)
slope = np.max([abs(alt - alt[n]) for n in NB], 0)
slope2 = np.max([abs(alt - alt[a][b]) for a in NB for b in NB], 0)
hut = np.isin(around, BUILDABLE).all(0) & (slope <= 3) & (alt[SE] <= alt + 1) & ~static
big = hut & (slope2 <= 2)
rock = np.isin(around, MOUNTAIN).all(0)
ore = rock & (res >= 0x40) & (res < 0x60)
mine_terrain = rock & (alt[SE] <= alt + 3)
mine = mine_terrain & ore & ~static
hqs = sorted(((oi[y, x], y, x) for y, x in np.argwhere(ot == 0x80)))


def dist(y, x):
    dx = 2 * cols + odd - (2 * x + (y & 1))
    return np.hypot((dx + W) % (2 * W) - W, rows - y) / 2


print(f"{W}x{H}, {len(hqs)} players, {mine.sum()} mine places on ore")
print("never coverable by a military building:", (mine & ~grow(hut, HUT_RADIUS) & ~grow(big, BIG_RADIUS)).sum())
for player, y, x in hqs:
    land = np.zeros((H, W), bool)
    land[y, x] = True
    land = grow(land, HQ_RADIUS)
    while True:  # build at the border until the land does not grow any more
        inner = ~grow(~land, 1)
        more = land | grow(hut & inner, HUT_RADIUS) | grow(big & inner, BIG_RADIUS)
        if (more == land).all():
            break
        land = more
    text = []
    for r in (30, 50):
        near = mine & (dist(y, x) < r)
        text.append(f"within {r}: {near.sum()} mine places, {(near & ~land).sum()} not reachable by land")
    print(f"player {player} at {x},{y}:", "; ".join(text))

print("mine places by steps to the next building place (sand: desert within 12 steps)")
sand = grow(np.isin(around, DESERT).all(0), 12)
steps, m = np.full((H, W), 99), hut
for i in range(25):
    steps[m & (steps == 99)] = i
    m = grow(m, 1)
for name, zone in (("sand", mine & sand), ("other", mine & ~sand)):
    if zone.any():
        print(f"  {name}: {zone.sum()} places,", *(f">{r}: {100 * (steps[zone] > r).mean():.1f}%" for r in (3, 5, 7)))

if mine_terrain.any() and ore.any():
    print("mine places blocked by", *(f"{n}: {100 * o[mine_terrain].mean():.1f}%" for n, o in
                                       (("static objects", static), ("trees", tree), ("granite", granite))))
    share = [100 * grow(mine_terrain & ~o, 2)[ore].mean() for o in (static & False, static, static | tree | granite)]
    print("ore in reach of a mine: %.2f%%, without places under static objects %.2f%%, under any object %.2f%%" % tuple(share))

for arg in sys.argv[2:]:
    cx, cy = map(int, arg.split(","))
    print(f"\n{cx},{cy}")
    for y in range(cy - 25, cy + 26):
        line = []
        for x in range(cx - 27, cx + 28):
            p = y % H, x % W
            line.append(
                "H" if ot[p] == 0x80 else "T" if tree[p] else "#" if granite[p]
                else {0x40: "c", 0x48: "i", 0x50: "g", 0x58: "r"}[res[p] & 0xF8] if mine[p]
                else "^" if np.isin(around[:, p[0], p[1]], MOUNTAIN).any() else "~" if (around[:, p[0], p[1]] == WATER).any()
                else "+" if big[p] else "-" if hut[p] else ".")
        print(" " * (y & 1) + " ".join(line))
