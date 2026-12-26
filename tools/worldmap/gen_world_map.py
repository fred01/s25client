#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate the 8 player world map WorldCapitals.swd from Natural Earth data (public domain).

usage: gen_world_map.py <natural earth geojson dir> <out dir>
Needs numpy, scipy and pillow. Input files: ne_50m_land, ne_50m_lakes, ne_50m_rivers_lake_centerlines,
ne_10m_geography_regions_polys (all .geojson). Writes WorldCapitals.swd and preview.png.

Geometry: a node is 56 px wide and 28 px high, so everything is computed in "units" of 28 px: X = 2 * column
(+ 1 in odd rows), Y = row. The map wraps around: east/west is the Pacific, north/south is closed by the ice.
"""
import heapq, json, struct, sys
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

W, H, ICE = 384, 320, 7
rng = np.random.default_rng(1996)

# player slot (same order as in data/maps/WorldCapitals.lua), capital, lon, lat, direction of the home mountains (east, south)
CAPITALS = [
    ("Rome", 12.6, 42.4, (-0.3, -1)),  # Alps
    ("Birka", 14.5, 60.2, (-1, -0.7)),  # Scandinavian mountains
    ("Kyiv", 30.5, 50.4, (-1, 0.5)),  # Carpathians
    ("Babylon", 44.4, 32.5, (1, -0.3)),  # Zagros
    ("Timbuktu", -3.0, 15.5, (1, -0.35)),  # Air
    ("Kyoto", 136.6, 36.0, (0.6, -1)),  # Japanese Alps
    ("Tikal", -90.0, 17.2, (-1, -0.45)),  # Sierra Madre
    ("Apacheria", -108.0, 34.0, (0.1, -1)),  # Rocky Mountains
]
# Kyiv has three neighbours by land and no other mountains around: a second home mountain (Central Russian Upland)
SECOND_MOUNTAIN = {"Kyiv": (0.9, -0.6)}
# distance of the home mountain in units, if not 29: closer where there is little land
HOME_DIST = {"Rome": 25, "Tikal": 25}
HARBORS = [
    ("Ostia", 11.5, 41.5), ("Carthage", 10.2, 36.8), ("Marseille", 5, 43.3), ("Cadiz", -6.3, 36.8), ("Lisbon", -9, 39),
    ("London", 0.8, 51.6), ("Dublin", -6.3, 53.3), ("Birka", 17.5, 59.5), ("Bergen", 5.5, 60.5), ("Gdansk", 19, 54.3),
    ("Reykjavik", -21, 64.3), ("Olbia", 32, 46.6), ("Trebizond", 39.7, 40.8), ("Athens", 23.5, 38), ("Tyre", 35.5, 33.5),
    ("Alexandria", 30, 31), ("Charax", 48, 30.3), ("Muscat", 58.5, 23.4), ("Aden", 45, 13), ("Dakar", -17, 14.7),
    ("Elmina", -1, 5.3), ("Luanda", 13.3, -9), ("Cape Town", 18.6, -33.8), ("Sofala", 35, -20), ("Mombasa", 39.5, -4),
    ("Madagascar", 48.5, -18), ("Calicut", 75.8, 11.5), ("Calcutta", 88.3, 22), ("Singapore", 103, 2), ("Jakarta", 107, -6.4),
    ("Borneo", 115, 5), ("Canton", 113.5, 22.8), ("Shanghai", 121, 31), ("Busan", 128.8, 35.6), ("Osaka", 135.5, 34.5),
    ("Edo", 140.3, 36), ("Vladivostok", 132, 43.3), ("Kamchatka", 160, 55), ("Manila", 121, 15), ("Darwin", 131, -12.7),
    ("Perth", 116, -32), ("Sydney", 151, -33.8), ("Auckland", 175, -38), ("Anchorage", -150, 61.5),
    ("San Francisco", -122, 37.8), ("Guaymas", -111, 28.5), ("New Orleans", -90, 30.3), ("New York", -74, 41),
    ("Halifax", -64, 45.3), ("Veracruz", -97, 20.5), ("Caribbean", -88, 20.8), ("Havana", -80, 22.3), ("Acapulco", -98.5, 17), ("Panama", -80, 8.5),
    ("Caracas", -67, 10.3), ("Lima", -76.8, -12), ("Recife", -35.5, -8), ("Rio", -43, -22.6), ("Buenos Aires", -58, -35.5),
    ("Valparaiso", -71.3, -33), ("Nuuk", -51, 64.5), ("Papua", 145, -6),
]
# river ports: port, lon, lat, mouth lon, lat. The river is made navigable from the sea up to the port, but not further:
# nobody can walk across a navigable river, so the way around its upper end has to stay open.
RIVER_PORTS = [
    ("Thebes", 30.8, 22.5, 29.8, 32.2), ("St. Louis", -90.2, 38.6, -89.5, 28.8), ("Montreal", -75, 45.3, -61, 48.5), ("Manaus", -60, -3.1, -49, 0.8),
    ("Asuncion", -57.6, -25.3, -55.5, -35.8), ("Cologne", 7.5, 50.6, 3.6, 52.3), 
    ("Varanasi", 83, 25.3, 89.5, 21), ("Multan", 71.5, 30.2, 66.3, 23.8), ("Wuhan", 113, 30.4, 123, 31.4), ("Phnom Penh", 105, 12.8, 107, 9),
    ("Nupe", 5, 9.7, 5.5, 3.6), ("Mbandaka", 18.3, 0, 11.5, -6), ("Surgut", 73.4, 61.5, 73, 72.5), ("Yakutsk", 129.7, 62.5, 127, 74),
]
# lon, lat of small terrain features
VOLCANOES = [(15, 37.7), (-19, 64.3), (-98.6, 19.6), (-78.4, -0.7), (-70, -18), (-71.5, -39), (37.3, -3.1), (40.5, 13), (29.3, -1.5), (105.4, -5.5), (115, -8.4),
             (121.5, 14.5), (158.6, 53.5), (160.5, 56), (-153, 59.5), (-121.8, 46.2), (175.6, -39.2), (146, -5.5), (9.2, 4.2), (143, 43.5)]
SWAMPS = [(27, 52.3), (-81, 26.3), (-57, -18), (30.5, 8), (23, -19.3), (75, 59), (69, 58), (-91.5, 30.5), (17, 0.5), (103.5, -1.5), (138.5, -6), (-62, -9), (-85, 52), (89.5, 22.8),
          (-66, 8.5), (113.5, -1.8), (-112, 59), (3.5, 14.8), (47, 31.3)]
LAKES = [(27, 62.5), (29, 61.5), (25, 61), (31.5, 61.5), (13.5, 58.6), (35.5, 62), (-120, 65.5), (-114, 62), (-109, 58.5), (-98, 52.5), (-103, 56), (-94, 60), (-76, 53), (-72, 56), (-112.3, 41),
         (-85, 11.8), (-69.3, -16), (43, 38.6), (100.3, 51), (92, 50.3), (77.5, 42.4), (14.3, 13.2), (36.8, 4), (30, -8), (34.5, -13), (137.5, -28.7), (36, -1), (100, 37), (105, 60), (-5, 57), (60, 53), (-72, -50)]
OASES = [(3, 27), (13, 26), (23.5, 25), (25.5, 29), (20, 19), (28.7, 21), (9.5, 30.5), (48, 22.5), (45, 26), (82, 39.5), (105, 42), (60, 40), (134, -24), (18, -24), (-69, -23)]
REEFS = [(149, -17), (154, -22), (-64.8, 32.3), (-76, 26), (73, 4), (55, -8), (-160, 20.5), (-150, -17), (178, -17), (114, 10), (118, 11.5), (-14, -8), (-29, 38), (65, -20), (-91, -0.7), (-109, -27), (-18, 29), (170, 8),
         (-25, 16), (-34, -20), (-60, -50), (150, 25), (85, -8), (-45, 45), (-130, 5), (-105, 3), (-120, 28), (165, 40), (95, -20), (60, 3)]
# lon, lat, objects
RUIN, TOWER, CASTLE, GRAVE, VIKING, WOOD, TENT, CAVE, GATE, WRECK, SNOWMAN = 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x2C, 0x35, 0x16, 0x15, 0x2B
WHALE, WHALE2, RIBS, DINO, FLOWERS, STALAGMITES = 0x33, 0x34, 0x21, 0x07, 0x09, list(range(0x18, 0x1F))
LANDMARKS = [
    (-1.8, 51.8, STALAGMITES), (-8, 53, [TOWER, GRAVE, FLOWERS]), (-3.5, 57, [CASTLE]), (2.5, 48.5, [GATE, CASTLE]), (-3, 47.8, [0x1C, 0x1D, 0x1E]), (-3.5, 38, [CASTLE, TOWER]),
    (10.5, 51, [CASTLE]), (14, 49, [CASTLE, TOWER]), (24.5, 46, [CASTLE, GRAVE, GRAVE]), (22, 39, [GATE, RUIN, TOWER]), (28, 39, [RUIN, GATE]), (10, 35.8, [CASTLE, RUIN, GRAVE]),
    (31, 29.3, [CASTLE, TOWER, CASTLE]), (33.5, 24, [GATE, RUIN, TOWER]), (36, 30.5, [CAVE, RUIN, CAVE]), (38.5, 34.5, [GATE, RUIN]), (53, 30, [GATE, CASTLE, RUIN]), (39, 12, [TOWER, CAVE]), (31, -20, [CASTLE, RUIN]),
    (18, 48.5, [CAVE]), (37, 55.7, [CASTLE, WOOD]), (42, 58, [WOOD, WOOD, TENT]), (60, 57, [WOOD, WOOD, CAVE]), (67, 39.7, [GATE, CASTLE]), (77, 28.5, [CASTLE, GATE]), (77, 15, [CASTLE, GRAVE]), (80.5, 7.5, [TOWER]),
    (91, 29.6, [CASTLE, TOWER]), (103.5, 14, [CASTLE, GATE, RUIN]), (95, 21, [TOWER, TOWER, TOWER]), (109, 34.5, [GATE, GRAVE, GRAVE, GRAVE]), (116, 40, [CASTLE, GATE]), (110.4, -7.5, [CASTLE]), (128, 37, [TOWER]),
    (105, 47, [TENT, TENT, TENT, TENT]), (112, 46.5, [TENT, TENT]), (90, 47.5, [TENT, TENT, TENT]), (68, 48, [TENT, TENT, TENT]), (103, 43.5, [DINO, RIBS, DINO, 0x08]), (110, 57, [CAVE, SNOWMAN]), (102, 61, [0x1F, 0x20, 0x05, 0x05, 0x1F, 0x20, 0x05, 0x05]),
    (-6, 24, [TENT, TENT, 0x08]), (15, 22, [CAVE, RIBS]), (45, 20, [TENT, TENT]), (26, 28, [WHALE, RIBS]), (35, -3, [DINO, CAVE]), (21, -26, [TENT, CAVE]), (28, -26, [CAVE, CAVE]), (47, -20, [CAVE, GRAVE]),
    (131, -25.3, [0x1D, 0x1C, 0x1E, CAVE]), (142, -23, [DINO, RIBS]), (118, -22, [CAVE]), (146.5, -36.5, [TENT, CAVE]), (147, -42, [RUIN]), (170, -44, [TENT, CAVE]),
    (-72, -13.5, [CASTLE, GATE, TOWER]), (-68.5, -16.5, [GATE, RUIN]), (-75, -14.7, [STALAGMITES[0], STALAGMITES[1], RIBS]), (-68, -44, [DINO, RIBS, DINO]), (-55, -27.5, [CASTLE, GRAVE]), (-63, -5, [RUIN, CAVE]), (-60, 5.5, [CAVE, 0x1D]),
    (-74, 5, [CAVE, GRAVE]), (-47, -13, [CAVE, TENT]), (-65, -31, [TENT, 0x08]), (-89, 20, [CASTLE, TOWER]), (-99, 20.5, [CASTLE, GATE, CASTLE]), (-90, 15, [TOWER, RUIN]),
    (-109, 37, [0x1C, 0x1D, 0x1A, 0x1E, 0x19]), (-112.5, 36.3, [CAVE, CAVE, 0x1D]), (-106, 46, [DINO, DINO, RIBS]), (-101, 43.5, [TENT, TENT, TENT, TENT]), (-98, 38, [TENT, TENT, RIBS]), (-90, 40, [GRAVE, GRAVE, FLOWERS]), (-86, 37.3, [CAVE]),
    (-77, 38.5, [TENT, WOOD]), (-72, 44, [WOOD, WOOD]), (-124, 50, [WOOD, WOOD, TENT]), (-139, 64, [CAVE, TENT, WOOD]), (-120, 38.5, [CAVE, CAVE]), (-80, 48, [WOOD, WOOD]), (-105, 60, [TENT, SNOWMAN]),
    (-56, 51.5, [VIKING, TENT, VIKING]), (-40, 65, [VIKING, SNOWMAN]), (-45, 61, [VIKING, RUIN]), (-22, 65, [VIKING, TENT]), (8, 58.5, [VIKING, WOOD]), (17, 57.5, [VIKING, GRAVE]), (25, 69, [SNOWMAN, TENT, TENT]),
    (68, 69, [SNOWMAN, TENT]), (100, 71, [RIBS, SNOWMAN, DINO]), (145, 68, [SNOWMAN, RIBS, DINO]), (170, 66, [SNOWMAN, WHALE]), (-155, 68, [SNOWMAN, WHALE2]), (-95, 68, [SNOWMAN, SNOWMAN, TENT]), (-70, 68, [SNOWMAN, WHALE]),
    # stranded at the coast
    (12, -20, [WHALE, WRECK, RIBS, WRECK]), (-65, -46, [WHALE2]), (-68, -53, [WRECK, WHALE]), (-60, 45, [WRECK]), (-5.5, 50, [WRECK]), (24, 37, [WRECK]), (114, -28, [WRECK]), (54, 17, [WRECK]), (32, -28, [WRECK]),
    (-75.5, 35.3, [WRECK]), (-73, 19, [WRECK, CAVE]), (-48, -26, [WRECK]), (167, -46, [WHALE2]), (-124, 43, [WHALE]), (80, 14, [WRECK]), (-62, 57, [WHALE]), (50, 13, [WRECK]), (143, 53, [WHALE2]),
]
GREAT_WALL = [(98.5, 40), (103, 38.5), (108, 38.7), (112, 40.3), (117, 41), (121, 41)]
# lon, lat, radius (units), magnification: more room for the capitals on small land
LENSES = [(12.8, 42.3, 52, 2.2), (136.5, 36.5, 66, 2.3), (-90, 17, 56, 1.7), (14, 61, 44, 1.25), (-2, 53.5, 24, 1.4), (173, -41, 30, 1.5)]
# lon/lat lines that must stay land / water, with half width in units
LAND_LINES = [
    ([(31.8, 30.3), (34.5, 30.5)], 5), ([(-83, 8.8), (-80, 8.8), (-77.3, 8)], 5), ([(-95, 17), (-90, 15.6), (-86, 13), (-84, 10.5), (-83, 9)], 7),
    ([(9, 45), (12.5, 42.5), (16, 40.2)], 12), ([(131, 33), (133, 35), (136.5, 36), (139.5, 37), (141, 40)], 11), ([(141, 40), (141.3, 42), (143, 43.3)], 8),
]
WATER_LINES = [
    ([(-9, 35.8), (-5.6, 35.95), (-2, 36)], 4), ([(24, 35.5), (25, 38.5), (26, 40.2), (28, 40.7), (29.1, 41.2), (31, 42.5), (34, 43.3)], 5),
    ([(6, 57.5), (10.5, 57.9), (11.5, 56.5), (12, 55), (14.5, 55), (18, 56)], 5), ([(-6, 49.3), (0, 50.3), (1.6, 51), (3, 53)], 4),
    ([(40, 17), (43, 13), (46, 12)], 4), ([(52, 27), (56.6, 26.3), (59, 25)], 4), ([(97, 5.5), (101, 2.8), (104, 1), (106, 2)], 4),
    ([(-169, 60), (-169, 66), (-168.8, 70)], 6), ([(127, 33.5), (129.6, 34.6), (131.5, 36.5)], 4), ([(33, 28), (36, 24), (40, 17)], 4),
    ([(140, 47), (141.5, 52), (142, 55)], 4), ([(18, 56), (19.8, 58.5), (25, 59.8)], 4), ([(19.8, 58.5), (19.8, 61), (21, 64)], 4), ([(142, -10), (146, -11)], 4), ([(18.8, 39.5), (18, 41.3), (15.5, 43.3), (13.3, 45)], 4),
]
RIVERS = {"Nile", "White Nile", "Blue Nile", "Albert Nile", "Victoria Nile", "Bahr el Jebel", "Nil", "Mississippi", "Missouri", "Rio Grande", "Colorado",
          "Amazon", "Amazonas", "Orinoco", "Paraná", "Volga", "Danube", "Donau", "Dnieper", "Dnipro", "Rhine", "Rhein", "Niger", "Congo", "Zambezi",
          "Ganges", "Indus", "Mekong", "Yangtze", "Chang Jiang", "Huang", "Lena", "Ob", "Yenisey", "Euphrates", "Tigris"}

# terrain ids of the greenland set
T = dict(savannah=0, mount1=1, snow=2, swamp=3, desert=4, water=5, meadow1=8, meadow2=9, meadow3=10, mount2=11, mount3=12, mount4=13,
         steppe=14, flowers=15, alpine=18, lava=16, reef=19)
MINE = (1, 11, 12, 13)
BUILD = (0, 8, 9, 10, 14, 15, 18)
COLORS = {0: (130, 150, 40), 1: (156, 128, 88), 2: (255, 255, 255), 3: (70, 95, 60), 4: (214, 184, 130), 5: (16, 56, 164), 8: (72, 120, 12),
          9: (92, 140, 20), 10: (50, 100, 8), 11: (150, 122, 84), 12: (144, 116, 78), 13: (134, 106, 70), 14: (150, 172, 60), 15: (84, 130, 30), 18: (140, 140, 90),
          16: (230, 90, 20), 19: (40, 100, 190)}

src, out = Path(sys.argv[1]), Path(sys.argv[2])


# ---------------------------------------------------------------- projection
def axis(knots, n):
    """monotonic, smooth mapping position -> coordinate from (start, end, density) pieces"""
    c = np.linspace(knots[0][0], knots[-1][1], 6000)
    d = np.zeros_like(c)
    for a, b, w in knots:
        d[(c >= a) & (c <= b)] = w
    d = ndi.gaussian_filter1d(d, 60, mode="nearest")
    p = np.concatenate([[0], np.cumsum((d[1:] + d[:-1]) / 2)])
    return lambda pos: np.interp(pos, p / p[-1] * n, c)


LON0 = -170
lon_at = axis([(-170, -130, .85), (-130, -70, 1.15), (-70, -35, 1.0), (-35, -12, .45), (-12, 45, 1.45), (45, 100, .85), (100, 150, 1.0), (150, 190, .5)], 2 * W)
_lat = axis([(-56, -35, .7), (-35, 10, .85), (10, 30, 1.0), (30, 62, 1.35), (62, 80, .8)], H - 2 * ICE)
lat_at = lambda y: _lat(H - 2 * ICE - np.clip(y - ICE, 0, H - 2 * ICE))


def base_pos(lon, lat):
    xs, ys = np.arange(0, 2 * W, .25), np.arange(ICE, H - ICE, .25)
    lon = (lon - LON0) % 360 + LON0
    return xs[np.argmin(abs(lon_at(xs) - lon))], ys[np.argmin(abs(lat_at(ys) - lat))]


lenses = [(*base_pos(a, b), r, m) for a, b, r, m in LENSES]


def source(x, y):
    """lon/lat shown at a map position"""
    x, y = np.asarray(x, float) % (2 * W), np.asarray(y, float)
    for cx, cy, r, m in lenses:
        dx, dy = (x - cx + W) % (2 * W) - W, y - cy
        t = np.hypot(dx, dy) / r
        f = np.where(t < 1, 1 / m + (1 - 1 / m) * np.minimum(t, 1) ** 2, 1)
        x, y = (cx + dx * f) % (2 * W), cy + dy * f
    return lon_at(x), lat_at(y)


rows, cols = np.mgrid[0:H, 0:W]
NX, NY = 2.0 * cols + (rows & 1), rows.astype(float)
TX = np.stack([NX, NX + 1])  # centres of the triangles: 0 = below the node (t1), 1 = right of it (t2)
TY = np.stack([NY + 2 / 3, NY + 1 / 3])
nlon, nlat = source(NX, NY)
tlon, tlat = source(TX, TY)


def wrap_d(x, cx):
    return (x - cx + W) % (2 * W) - W


def pos(lon, lat):
    d = ((nlon - ((lon - LON0) % 360 + LON0)) * np.cos(np.radians(lat))) ** 2 + (nlat - lat) ** 2
    i = np.unravel_index(np.argmin(d), d.shape)
    return NX[i], NY[i]


def line_dist(line, x, y):
    pts = [pos(*p) for p in line]
    best = np.full(np.shape(x), 1e9)
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        vx, vy = wrap_d(bx, ax), by - ay
        px, py = wrap_d(x, ax), y - ay
        t = np.clip((px * vx + py * vy) / max(vx * vx + vy * vy, 1e-9), 0, 1)
        best = np.minimum(best, np.hypot(px - t * vx, py - t * vy))
    return best


# ---------------------------------------------------------------- source masks
RES = 10  # px per degree
MW, MH = 360 * RES, 180 * RES


def features(name):
    for f in json.loads((src / f"{name}.geojson").read_text())["features"]:
        yield {k.upper(): v for k, v in f["properties"].items()}, f["geometry"]


def raster(name, want, blur):
    img = Image.new("L", (MW, MH))
    dr = ImageDraw.Draw(img)
    px = lambda ring: [((a + 180) * RES, (90 - b) * RES) for a, b, *_ in ring]
    for prop, geo in features(name):
        if not want(prop):
            continue
        for poly in [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"]:
            dr.polygon(px(poly[0]), fill=255)
            for hole in poly[1:]:
                dr.polygon(px(hole), fill=0)
    return ndi.gaussian_filter(np.asarray(img, float) / 255, blur * RES, mode=("nearest", "wrap"))


def sample(mask, lon, lat):
    return ndi.map_coordinates(mask, [(90 - lat) * RES, (lon + 180) % 360 * RES], order=1, mode="grid-wrap")


def noise(scale, x=NX, y=NY):
    """smooth, seamlessly wrapping noise with about unit variance; scale in units"""
    n = ndi.gaussian_filter(rng.standard_normal((H, 2 * W)), scale, mode="wrap")
    n /= n.std()
    return n[np.asarray(y, int) % H, np.asarray(x, int) % (2 * W)]


land_m = raster("ne_50m_land", lambda p: True, .15)
lake_m = raster("ne_50m_lakes", lambda p: p.get("SCALERANK", 9) <= 1, .12)
region = "ne_10m_geography_regions_polys"
mount_m = raster(region, lambda p: p["FEATURECLA"] == "Range/mtn", .35)
desert_m = raster(region, lambda p: p["FEATURECLA"] == "Desert" and p["NAME"] not in ("PUNJAB", "CAATINGAS"), 1.2)
tibet_m = raster(region, lambda p: p["NAME"] == "PLATEAU OF TIBET", .8)

land = (sample(land_m, tlon, tlat) > .42) & (sample(lake_m, tlon, tlat) < .35)
for line, r in LAND_LINES:
    land |= line_dist(line, TX, TY) < r + noise(3, TX, TY)
for line, r in WATER_LINES:
    land &= line_dist(line, TX, TY) >= r

caps = [(n, *pos(a, b), d) for n, a, b, d in CAPITALS]
cap_nodes = []
for name, x, y, d in caps:
    y = int(y)
    x = int((x - (y & 1)) // 2) % W
    cap_nodes.append((x, y))
caps = [(n, 2.0 * cx + (cy & 1), float(cy), d) for (n, _, _, d), (cx, cy) in zip(caps, cap_nodes)]
cap_t = np.min([np.hypot(wrap_d(TX, x), TY - y) for _, x, y, _ in caps], axis=0)
cap_n = np.min([np.hypot(wrap_d(NX, x), NY - y) for _, x, y, _ in caps], axis=0)
land |= cap_t < 9.5
ice = (TY < ICE) | (TY > H - ICE - 1)
land |= ice

# ---------------------------------------------------------------- node/triangle helpers
odd = rows & 1
E_ = (rows, (cols + 1) % W)
W_ = (rows, (cols - 1) % W)
SE = ((rows + 1) % H, (cols + odd) % W)
SW = ((rows + 1) % H, (cols + odd - 1) % W)
NE = ((rows - 1) % H, (cols + odd) % W)
NW = ((rows - 1) % H, (cols + odd - 1) % W)
NB = [W_, NW, NE, E_, SE, SW]


def around(t):
    """the six triangle values around every node"""
    return np.stack([t[0][NW], t[1][NW], t[0][NE], t[1], t[0], t[1][W_]])


def nodes_to_tris(n):
    out_ = np.zeros((2, H, W), bool)
    out_[0] = n | n[SE] | n[SW]
    out_[1] = n | n[SE] | n[E_]
    return out_


def label(mask):
    """connected components of nodes on the hexagonal, wrapping grid"""
    lab = np.where(mask, np.arange(1, H * W + 1).reshape(H, W), 0)
    while True:
        new = lab
        for nb in NB:
            new = np.maximum(new, np.where(mask, new[nb], 0))
        # pointer jumping
        flat = np.concatenate([[0], new.ravel()])
        new = np.where(mask, np.maximum(new, flat[new]), 0)
        if (new == lab).all():
            return lab
        lab = new


def sizes(lab):
    u, inv, cnt = np.unique(lab, return_inverse=True, return_counts=True)
    return np.where(lab > 0, cnt[inv.reshape(lab.shape)], 0)


def grow(mask, n):
    for _ in range(n):
        mask = mask | np.any([mask[nb] for nb in NB], axis=0)
    return mask


# remove specks: tiny lakes become land, tiny islands become sea
for _ in range(2):
    sea = ~around(land).any(0)
    small = sizes(label(sea))
    speck = (small > 0) & (small < 25)
    land |= nodes_to_tris(speck)
    a = around(land)
    wet = ~land & ~nodes_to_tris(~a.any(0))
    land |= wet & (np.stack([np.minimum(np.minimum(a.sum(0), a.sum(0)[SE]), a.sum(0)[SW]), np.minimum(np.minimum(a.sum(0), a.sum(0)[SE]), a.sum(0)[E_])]) >= 4)
    dry = around(land).any(0)
    small = sizes(label(dry))
    land &= ~nodes_to_tris((small > 0) & (small < 60))

strait = np.any([line_dist(line, TX, TY) < r for line, r in WATER_LINES], axis=0) & ~ice
land &= ~strait

# ---------------------------------------------------------------- terrain
n1, n2, n3 = noise(5, TX, TY), noise(9, TX, TY), noise(2.5, TX, TY)
ter = np.where(n1 > .5, T["meadow1"], np.where(n1 < -.5, T["meadow3"], T["meadow2"]))
ter[(n2 > 1.1) & (n1 > -.3)] = T["flowers"]
alat = abs(tlat)
jungle = (alat < 11 + n2) & ~((tlon > 28 + 2 * n1) & (tlon < 52)) | ((tlon > 92) & (tlon < 125) & (tlat < 20 + n2) & (tlat > -11)) | ((tlon < -58) & (tlon > -96) & (tlat > 7) & (tlat < 19 + n2))
ter[jungle] = np.where(n1 > .9, T["meadow1"], T["meadow3"])[jungle]
sav = (tlon > -20) & (tlon < 52) & (tlat < 18 + n2) & (tlat > -27) & ~jungle | (tlon > 112) & (tlat < -11) | (tlon < -38) & (tlon > -65) & (tlat < -8 + n2) & (tlat > -24)
ter[sav] = np.where(n1 > .8, T["meadow2"], T["savannah"])[sav]
steppe = (tlat > 40) & (tlat < 52 + n2) & (tlon > 42) & (tlon < 118) | (tlat > 29) & (tlat < 49 + n2) & (tlon > -114) & (tlon < -98)
ter[steppe & (n1 > -.6)] = T["steppe"]
des = sample(desert_m, tlon, tlat) + .07 * n1
ter[des > .22] = T["steppe"]
ter[des > .48] = T["desert"]
ter[(tlat > 66 + n2 * 1.5)] = T["alpine"]
ter[(jungle | (tlat > 55) & (tlat < 66)) & (n3 > 2.0)] = T["swamp"]
mscore = sample(mount_m, tlon, tlat) + .1 * n3
ter[(mscore > .3)] = T["alpine"]
mtex = np.choose((noise(6, TX, TY) > 0).astype(int) + 2 * (noise(6, TX, TY) > 0), [1, 11, 12, 13])
ter = np.where(mscore > .45, mtex, ter)
tib = sample(tibet_m, tlon, tlat) + .1 * n1
ter[(tib > .5) & (mscore < .45)] = T["alpine"]
green = (tlon > -60) & (tlon < -17) & (tlat > 59)
greenland = (tlon > -73) & (tlon < -17) & (tlat > 59.5) & ~((tlon > -25) & (tlat < 67.5)) & ~((tlon < -62) & (tlat < 74))
coast_d = ndi.distance_transform_edt(np.pad(land[0], 20, mode="wrap"), sampling=(1, 2))[20:-20, 20:-20]
ter[greenland] = T["alpine"]
ter[greenland & (np.stack([coast_d] * 2) > 5 + n3)] = T["snow"]
ter[(tlat > 74 + n2) & (n3 > -.3)] = T["snow"]
himalaya = (tlon > 72) & (tlon < 96) & (tlat > 27) & (tlat < 37)
ter[himalaya & (mscore > .8) & (n3 > .7)] = T["snow"]
ter[~land] = T["water"]

# capitals: a flat green plain, a home mountain with balanced resources
home = np.zeros((H, W), int)
home_t = np.zeros((2, H, W), int)
mountains = [(name, x, y, d, i + 1) for i, (name, x, y, d) in enumerate(caps)]
mountains += [(name, x, y, SECOND_MOUNTAIN[name], len(caps) + i + 1) for i, (name, x, y, _) in enumerate(caps) if name in SECOND_MOUNTAIN]
for name, x, y, (dx, dy), number in mountains:
    s = np.hypot(dx, dy)
    mx, my = x + dx / s * HOME_DIST.get(name, 29), y + dy / s * HOME_DIST.get(name, 29)
    d = np.hypot(wrap_d(TX, mx), TY - my)
    rim = 13 + 1.5 * n3
    land_ok = (d < rim) & ~strait
    ter = np.where(land_ok, mtex, ter)
    ter = np.where((d >= rim) & (d < rim + 3) & ~strait & (ter == T["water"]), T["alpine"], ter)
    home[np.hypot(wrap_d(NX, mx), NY - my) < 13] = number
    d = np.hypot(wrap_d(TX, x), TY - y)
    plain = np.where(n1 > .3, T["meadow1"], T["meadow2"])
    ter = np.where((d < 19 + 2 * n3) & (ter != T["water"]) & ~land_ok & (home_t == 0) | (d < 9), plain, ter)
    home_t[land_ok] = number
    # nothing but usable land further out: desert -> steppe, snow/swamp -> alpine
    near = d < 42 + 3 * n1
    ter = np.where(near & (ter == T["desert"]), T["steppe"], ter)
    ter = np.where(near & np.isin(ter, (T["snow"], T["swamp"])), T["meadow2"], ter)
# room for buildings at the foot of the home mountains
for name, x, y, (dx, dy), number in mountains:
    s = np.hypot(dx, dy)
    d = np.hypot(wrap_d(TX, x + dx / s * HOME_DIST.get(name, 29)), TY - (y + dy / s * HOME_DIST.get(name, 29)))
    foot = (d < 19 + 1.5 * n3) & (home_t == 0) & np.isin(ter, (*MINE, T["alpine"], T["desert"], T["snow"], T["swamp"]))
    ter[foot] = T["meadow2"]
# only flags can stand on sand: foothills around the mountains in the desert
rocky = np.isin(ter, MINE).any(0)
foothill = np.stack([ndi.distance_transform_edt(~np.pad(rocky, 20, mode="wrap"), sampling=(1, 2))[20:-20, 20:-20]] * 2) < 5 + 2 * n3
ter[foothill & (ter == T["desert"])] = T["steppe"]
ter[ice] = T["snow"]


# ---------------------------------------------------------------- rivers: water triangles on both sides of a chain of edges
def node_at(x, y):
    y = int(round(y))
    return int(round((x - (y & 1)) / 2)) % W, y % H


def step(p, q):
    """neighbour of p closest to q (units), with the two triangles beside the edge"""
    x, y = p
    o = y & 1
    # (dx units, dy, neighbour, triangles (kind, row, col))
    opts = [(2, 0, (x + 1, y), [(1, y, x), (0, y - 1, x + o)]), (-2, 0, (x - 1, y), [(1, y, x - 1), (0, y - 1, x + o - 1)]),
            (1, 1, (x + o, y + 1), [(0, y, x), (1, y, x)]), (-1, 1, (x + o - 1, y + 1), [(0, y, x), (1, y, x - 1)]),
            (1, -1, (x + o, y - 1), [(0, y - 1, x + o), (1, y - 1, x + o - 1)]), (-1, -1, (x + o - 1, y - 1), [(0, y - 1, x + o - 1), (1, y - 1, x + o - 1)])]
    ux, uy = wrap_d(q[0], 2 * x + o), q[1] - y
    b = min(opts, key=lambda t: np.hypot(ux - t[0], (uy - t[1]) * 1.0))
    return (b[2][0] % W, b[2][1] % H), [(k, r % H, c % W) for k, r, c in b[3]]


# coarse lookup lon/lat -> position for the river lines
def positions(pts):
    return [pos(a, b) for a, b in pts]


river = np.zeros((2, H, W), bool)
seen_rivers = Counter()
for prop, geo in features("ne_50m_rivers_lake_centerlines"):
    names = {str(prop.get("NAME")), str(prop.get("NAME_EN"))}
    if not names & RIVERS or not geo:
        continue
    seen_rivers[str(prop.get("NAME_EN"))] += 1
    for line in [geo["coordinates"]] if geo["type"] == "LineString" else geo["coordinates"]:
        pts = positions([p[:2] for p in line[:: max(1, len(line) // 60)]] + [line[-1][:2]])
        cur = node_at(*pts[0])
        for q in pts[1:]:
            goal = node_at(*q)
            for _ in range(60):
                if cur == goal:
                    break
                cur, tris = step(cur, (2 * goal[0] + (goal[1] & 1), goal[1]))
                for t in tris:
                    river[t] = True
river &= (cap_t > 14) & ~np.isin(ter, MINE) & ~ice
bank = np.stack([ndi.distance_transform_edt(~np.pad(river.any(0), 9, mode="wrap"), sampling=(1, 2))[9:-9, 9:-9]] * 2) + .6 * n3
ter[(ter == T["desert"]) & (bank < 9)] = T["steppe"]
ter[np.isin(ter, (T["desert"], T["steppe"])) & (bank < 5)] = T["meadow1"]
ter[river] = T["water"]


# ---------------------------------------------------------------- volcanoes, swamps, lakes, oases
def ring(p, r):
    """nodes within r steps, wrapping"""
    seen = {p}
    edge = [p]
    for _ in range(r):
        nxt = []
        for x, y in edge:
            o = y & 1
            for q in ((x - 1, y), (x + 1, y), (x + o, y + 1), (x + o - 1, y + 1), (x + o, y - 1), (x + o - 1, y - 1)):
                q = (q[0] % W, q[1] % H)
                if q not in seen:
                    seen.add(q)
                    nxt.append(q)
        edge = nxt
    return seen


def tris_of(p):
    x, y = p
    o = y & 1
    return [(0, y, x), (1, y, x), (1, y, (x - 1) % W), (0, (y - 1) % H, (x + o - 1) % W), (1, (y - 1) % H, (x + o - 1) % W), (0, (y - 1) % H, (x + o) % W)]


def paint(p, r, terrain, over=None):
    """set the terrain around a node, outside of the home areas and the sea"""
    for q in ring(p, r - 1) if r > 0 else ():
        for t in tris_of(q):
            if not strait[t] and not ice[t] and (ter[t] in over if over else ter[t] != T["water"]):
                ter[t] = terrain


def feature_node(lon, lat, r):
    """node for a small feature with room for it, None if there is none near the place"""
    fx, fy = pos(lon, lat)
    far = np.hypot(wrap_d(NX, fx), NY - fy)
    inland = ndi.distance_transform_edt(np.pad(~(around(ter) == T["water"]).any(0), 20, mode="wrap"), sampling=(1, 2))[20:-20, 20:-20]
    far = far + np.where((cap_n < 24) | (grow(home > 0, 2)) | (inland < r) | (NY < ICE + 3) | (NY > H - ICE - 4), 1e9, 0)
    i = np.unravel_index(np.argmin(far), far.shape)
    return (int(i[1]), int(i[0])) if far[i] < 14 else None


craters = []
for lon, lat in VOLCANOES:
    p = feature_node(lon, lat, 4)
    if p:
        craters.append(p)
        paint(p, 5, T["alpine"])
        paint(p, 4, T["mount1"])
        paint(p, 1, T["lava"])
for lon, lat in SWAMPS:
    p = feature_node(lon, lat, 4)
    for q in ring(p, 3) if p else ():
        if rng.random() < .3:
            paint(q, 1, T["swamp"], BUILD)
lakes = []
for lon, lat in LAKES + OASES:
    oasis = (lon, lat) in OASES
    p = feature_node(lon, lat, 5)
    if p:
        lakes.append(p)
        if oasis:
            for q in ring(p, 3):
                if rng.random() < .6:
                    paint(q, 1, T["steppe"])
            for q in ring(p, 2):
                if rng.random() < .55:
                    paint(q, 1, T["meadow1"])
        paint(p, 1, T["water"])
        for q in list(ring(p, 1)) if not oasis else ():
            if rng.random() < .45:
                paint(q, 1, T["water"])


# valleys in the large mountain ranges: a mine needs a place for a military building within reach
for _ in range(400):
    a = around(ter)
    rock = np.isin(a, MINE).all(0) & (home == 0) & ~ice.any(0)
    site = np.isin(a, BUILD).all(0)
    m, steps = site, np.where(site, 0, 99)
    for k in range(1, 9):
        m = grow(m, 1)
        steps[m & (steps == 99)] = k
    far = np.argwhere(rock & (steps > 6))
    if not len(far):
        break
    fy, fx = far[rng.integers(len(far))]
    paint((int(fx), int(fy)), 3, T["alpine"], MINE)


# ---------------------------------------------------------------- navigable rivers
def neighbours(p):
    x, y = p
    o = y & 1
    return [(c % W, r % H) for c, r in ((x - 1, y), (x + 1, y), (x + o, y + 1), (x + o - 1, y + 1), (x + o, y - 1), (x + o - 1, y - 1))]


def dig(port, mouth):
    """cheapest way for ships from the mouth to the port, following the river where there is one"""
    a = around(ter)
    is_sea = (a == T["water"]).all(0) & (sizes(label((a == T["water"]).all(0))) > 2000)
    near_river = around(river).any(0)
    cost = np.where(near_river, 1.0, 7.0) + np.where(np.isin(a, MINE).any(0), 10, 0)
    cost[is_sea] = 2
    away = np.hypot(wrap_d(NX, pos(*mouth)[0]), NY - pos(*mouth)[1]) > 14
    cost[is_sea & away] = 1e6
    cost[grow(is_sea, 3) & away & ~is_sea] += 60  # do not cut off a coast or dig a canal to another sea
    cost[(cap_n < 15) | grow(home > 0, 1) | (NY < ICE + 1) | (NY > H - ICE - 2) | (a == T["lava"]).any(0)] = 1e6
    start, goal = node_at(*pos(*mouth)), node_at(*pos(*port))
    best, prev, todo = {start: 0}, {}, [(0, start)]
    while todo:
        c, p = heapq.heappop(todo)
        if p == goal:
            break
        if c > best[p]:
            continue
        for q in neighbours(p):
            n = c + cost[q[1], q[0]]
            if n < best.get(q, 1e6):
                best[q], prev[q] = n, p
                heapq.heappush(todo, (n, q))
    else:
        return None
    way = [goal]
    while way[-1] != start:
        way.append(prev[way[-1]])
    return [p for p in way if not is_sea[p[1], p[0]]]


river_ports = []
for name, lon, lat, mlon, mlat in RIVER_PORTS:
    way = dig((lon, lat), (mlon, mlat))
    if not way:
        print(f"river port {name}: no way to the sea")
        continue
    river_ports.append((name, 2 * way[0][0] + (way[0][1] & 1), way[0][1]))
    for k, p in enumerate(way):
        for q in ring(p, 1 if k >= len(way) - 4 else 0):  # wider at the mouth
            if cap_n[q[1], q[0]] < 13:
                continue
            for t in tris_of(q):
                if not ice[t]:
                    ter[t] = T["water"]
    for p in way:
        for q in ring(p, 3):
            for t in tris_of(q):
                if ter[t] in (T["desert"], T["steppe"], T["savannah"]):
                    ter[t] = T["meadow1"]
                elif ter[t] == T["swamp"]:
                    ter[t] = T["meadow3"]


# ---------------------------------------------------------------- harbours
def seas():
    all_w = (around(ter) == T["water"]).all(0)
    lab = label(all_w)
    return all_w, lab, sizes(lab)


all_w, sea_lab, sea_size = seas()
ocean = Counter(sea_lab[all_w].tolist()).most_common(1)[0][0]
dist_ocean = np.where(sea_lab == ocean, 0, 99)
for k in range(1, 6):
    m = grow(dist_ocean < k, 1)
    dist_ocean[m & (dist_ocean == 99)] = k
harbors = []
dry_lab = label(~all_w)
for name, lon, lat, *_ in river_ports + HARBORS:
    at_river = (name, lon, lat) in river_ports  # these are map positions already
    hx, hy = (lon, lat) if at_river else pos(lon, lat)
    # two steps from the open sea, i.e. the node between can be the landing place
    score = np.hypot(wrap_d(NX, hx), NY - hy)
    score = score + np.where(np.isin(around(ter), MINE).any(0), 4, 0)
    score[(dist_ocean != 2) | (cap_n < 13)] = 1e9
    # the landing place must not be in the north west only: ask for sea on the other sides
    south = np.any([dist_ocean[nb] == 1 for i, nb in enumerate(NB) if i != 1], axis=0)
    score[~south] = 1e9
    for _, (ox, oy) in harbors:
        score[np.hypot(wrap_d(NX, 2 * ox + (oy & 1)), NY - oy) < 9] = 1e9
    i = np.unravel_index(np.argmin(score), score.shape)
    if score[i] > 16:
        print(f"harbour {name}: no coast within reach ({score[i]:.0f})")
        continue
    p = (int(i[1]), int(i[0]))
    harbors.append((name, p))
    for t in tris_of(p):
        if ter[t] not in BUILD:
            ter[t] = T["meadow2"]

# reefs: rocks in water where ships cannot go, only in the open sea
rocks = []
open_sea = ~grow(~all_w, 5)
for lon, lat in REEFS:
    fx, fy = pos(lon, lat)
    far = np.hypot(wrap_d(NX, fx), NY - fy) + np.where(open_sea, 0, 1e9)
    i = np.unravel_index(np.argmin(far), far.shape)
    if far[i] < 20:
        for q in ring((int(i[1]), int(i[0])), 2):
            if rng.random() < .4:
                rocks.append(q)
                for t in tris_of(q):
                    ter[t] = T["reef"]

# ---------------------------------------------------------------- altitude
A = around(ter)
is_water = np.isin(A, (T["water"], T["reef"])).any(0)
is_mine = np.isin(A, MINE).all(0)
any_mine = np.isin(A, MINE).any(0)
dw = np.where(is_water, 0, 99)
for k in range(1, 30):
    m = grow(dw < k, 1)
    dw[m & (dw == 99)] = k
dm = np.where(any_mine, 99, 0)
for k in range(1, 12):
    m = grow(dm < k, 1)
    dm[m & (dm == 99)] = k
alt = np.minimum(dw * .35, 4) + 1.3 * np.maximum(noise(8), -1)
mheight = np.minimum(dm, 9) * 1.7 * (1 + .25 * noise(3)) + (dm > 0) * noise(1.5)
alt = alt + mheight + np.where((A == T["alpine"]).any(0), 1.5, 0)
flat = np.zeros((H, W), bool)
level = {}
for x, y in cap_nodes:
    for q in ring((x, y), 4):
        flat[q[1], q[0]] = True
        level[q] = 2
for _, p in harbors:
    for q in ring(p, 2):
        flat[q[1], q[0]] = True
        level[q] = 1
for p in craters:
    for k in range(6, -1, -1):
        for q in ring(p, k):
            alt[q[1], q[0]] = max(alt[q[1], q[0]], (7, 10, 9, 7, 5, 3, 1)[k])
alt = np.clip(np.where(is_water, 0, alt), 0, 30)
for (x, y), v in level.items():
    alt[y, x] = 0 if is_water[y, x] else v
alt = np.rint(alt).astype(int)
limit = np.where(any_mine, 3, 1)
fixed = is_water | flat
for _ in range(80):  # limit the slopes, lowering only
    low = np.min([alt[nb] + np.maximum(limit, limit[nb]) for nb in NB], axis=0)
    new = np.where(fixed, alt, np.minimum(alt, low))
    if (new == alt).all():
        break
    alt = new
alt += 10

# ---------------------------------------------------------------- resources
COAL, IRON, GOLD, GRANITE = 0x40, 0x48, 0x50, 0x58
res = np.zeros((H, W), int)
res[~is_water] = 0x21
amount = np.clip(np.rint(5.5 + noise(3)), 3, 7).astype(int)
r1, r2 = noise(4), noise(4)
kind = np.where(r1 > .15, COAL, np.where(r2 > .35, IRON, np.where(r2 > -.6, GRANITE, GOLD)))
kind[(kind == GRANITE) & (r1 < -.7)] = IRON
res = np.where(is_mine, np.where(noise(5) > -1.0, kind + amount, 0), res)
# home mountains: the same sequence of ores for every capital, seen from the capital (the middle of the list is near)
SECTORS = [COAL, IRON, GRANITE, COAL, GOLD, COAL, IRON, COAL, GRANITE, IRON, COAL, GOLD]
for name, x, y, (dx, dy), number in mountains:
    s = np.hypot(dx, dy)
    mx, my = x + dx / s * HOME_DIST.get(name, 29), y + dy / s * HOME_DIST.get(name, 29)
    turn = np.arctan2(NY - my, wrap_d(NX, mx)) - np.arctan2(-dy, -dx)
    sector = ((turn / (2 * np.pi) + .5) % 1 * len(SECTORS)).astype(int) % len(SECTORS)
    here = (home == number) & is_mine
    res[here] = np.array(SECTORS)[sector][here] + 7
fish = all_w & (dw_land := grow(~all_w, 5)) & (noise(3) > -.2)
res[fish] = 0x87

# ---------------------------------------------------------------- objects
obj_t, obj_i, animals = (np.zeros((H, W), int) for _ in range(3))
free = ~is_water & ~np.isin(A, (T["snow"], T["swamp"], T["lava"])).any(0)
for x, y in cap_nodes:
    for q in ring((x, y), 4):
        free[q[1], q[0]] = False
for _, p in harbors:
    for q in ring(p, 3):
        free[q[1], q[0]] = False
PINE, BIRCH, OAK, PALM1, PALM2, PINEAPPLE, CYPRESS, CHERRY, FIR = range(9)


def tree(kind):
    return 0xC4 + kind // 4, 0x30 + 0x40 * (kind % 4) + rng.integers(0, 8)


def put(q, t, i):
    obj_t[q], obj_i[q] = t, i
    free[q] = False


def species(la, lo):
    a = abs(la)
    if a < 14 or a < 21 and (lo < -60 or lo > 90):
        return [PALM1, PALM2, PALM1, PALM2, PINEAPPLE, OAK]
    if a > 56:
        return [PINE, FIR, FIR, BIRCH]
    if 125 < lo < 146:
        return [CHERRY, CHERRY, PINE, BIRCH]
    if a < 38 or la > 34 and la < 44 and -10 < lo < 28:
        return [CYPRESS, OAK, OAK, PALM1] if a > 24 else [PALM2, OAK, CYPRESS]
    return [OAK, BIRCH, OAK, PINE]


# base density by terrain, clustered by noise
tn = noise(4) + .6 * noise(1.6)
dens = np.zeros((H, W))
major = A[4]
for k, v in dict(meadow1=.16, meadow2=.16, meadow3=.22, flowers=.1, savannah=.05, steppe=.05, alpine=.1, desert=.0).items():
    dens[major == T[k]] = v
nj = (abs(nlat) < 11) & (major == T["meadow3"]) | (nlat > 52) & (nlat < 66)
dens[nj] = .36
dens[any_mine] *= .3
dens[any_mine & (home == 0) & (abs(nlat) > 25)] += .08  # mountain forests
dens[(cap_n > 34) & ~any_mine] *= 1.9
want = rng.random((H, W)) < np.clip(dens * np.exp(1.1 * tn - .5), 0, .75)
for q in map(tuple, np.argwhere((want & (cap_n > 15) | (rng.random((H, W)) < .035) & (cap_n > 9) & (cap_n <= 15) & ~any_mine) & free)):
    sp = species(nlat[q], nlon[q])
    put(q, *tree(sp[rng.integers(len(sp))]))

def cluster(cx, cy, n, r, fn):
    d = np.hypot(wrap_d(NX, cx), NY - cy) + rng.random((H, W)) * 2.5
    d[~free | any_mine] = 1e9
    k = 0
    for i in np.argsort(d, axis=None)[: n]:
        q = np.unravel_index(i, d.shape)
        if d[q] > r:
            break
        fn(q)
        k += 1
    return k


def stone(q):
    put(q, rng.choice([0xCC, 0xCD]), rng.integers(3, 7))


# the same supplies for every capital: three quarries and four woods
report = {}
for i, (name, x, y, (dx, dy)) in enumerate(caps):
    base = np.arctan2(dy, dx)
    stones = wood = 0
    for k in range(1, 12):
        a = base + k * 2 * np.pi / 12
        cx, cy = x + 19 * np.cos(a), y + 19 * np.sin(a)
        if k in (2, 3, 4, 8, 9, 10, 6, 1) and stones < 24 and k % 2 == 0:
            stones += cluster(cx, cy, 9, 11, stone)
        else:
            sp = species(*reversed(source(x, y)))
            sp = [t for t in sp if t != PINEAPPLE]
            wood += cluster(cx, cy, 16, 7, lambda q: put(q, *tree(sp[rng.integers(len(sp))])))
    report[name] = [stones, wood]
# more quarries all over the world, near the mountains and elsewhere
spots = np.argwhere(free & (cap_n > 34) & (A != T["desert"]).all(0) & (dm < 1))
for q in spots[rng.choice(len(spots), 120, replace=False)]:
    cluster(NX[tuple(q)], NY[tuple(q)], rng.integers(4, 10), 5, stone)
# palms at the oases
for p in lakes[-len(OASES):]:
    for q in ring(p, 4):
        if free[q[1], q[0]] and major[q[1], q[0]] in (T["meadow1"], T["steppe"]) and rng.random() < .4:
            put((q[1], q[0]), *tree(int(rng.choice([PALM1, PALM2, PINEAPPLE]))))


# landmarks
def landmark(q, i):
    if i == CASTLE:  # covers three more nodes
        for nb in (W_, NW, NE):
            n = nb[0][q], nb[1][q]
            obj_t[n] = obj_i[n] = 0
            free[n] = False
    put(q, 0xC8, i)


free_near_home = free.copy()
free &= cap_n > 24
placed = 0
for lon, lat, ids in LANDMARKS:
    x, y = pos(lon, lat)
    for i in ids:  # not next to each other
        d = np.hypot(wrap_d(NX, x), NY - y) + rng.random((H, W)) * 3
        room = free & ~(grow(np.isin(obj_i, (CASTLE, RUIN, TOWER, GATE, TENT, WRECK)) & (obj_t == 0xC8), 2))
        d[~room] = 1e9
        if i in (WRECK, WHALE, WHALE2, VIKING):
            d[~grow(all_w, 2)] += 40
        q = np.unravel_index(np.argmin(d), d.shape)
        if d[q] < 22:
            landmark(q, i)
            placed += 1
for (ax, ay), (bx, by) in zip(positions(GREAT_WALL), positions(GREAT_WALL[1:])):
    n = max(1, int(np.hypot(bx - ax, by - ay) / 7))
    for k in range(n):
        d = np.hypot(wrap_d(NX, ax + (bx - ax) * k / n), NY - (ay + (by - ay) * k / n))
        d[~free] = 1e9
        q = np.unravel_index(np.argmin(d), d.shape)
        if d[q] < 5:
            landmark(q, int(rng.choice([TOWER, TOWER, RUIN])))
# single rocks, dead trees and caves; these block building places, so there are few
lone = rng.random((H, W))
for q in map(tuple, np.argwhere(free & (lone < .016))):
    if any_mine[q]:
        if home[q] == 0:
            put(q, 0xC8, int(rng.choice(STALAGMITES)) if lone[q] < .0145 else CAVE)
    elif major[q] in (T["desert"], T["steppe"], T["savannah"]) and lone[q] < .009:
        put(q, 0xC8, int(rng.choice([0x1F, 0x20])) if lone[q] < .008 else RIBS)
    elif abs(nlat[q]) > 45 and major[q] in BUILD and lone[q] < .0025:
        put(q, 0xC8, WOOD)
free |= free_near_home & (obj_t == 0)

# plants and pebbles: nothing here is in the way of buildings, so they can be everywhere
GRASS, BUSH, PLANT, SHROOM = [0x0E, 0x0F, 0x13, 0x14], [0x0A, 0x10, 0x11, 0x12], [0x28, 0x29, 0x2A], [0x00, 0x01, 0x22]
PEBBLES = [0x02, 0x03, 0x23, 0x24, 0x25, 0x26, 0x27]
DECOR = {  # share of the free nodes, choices
    "meadow": (.32, [FLOWERS] * 4 + GRASS * 2 + BUSH + PLANT * 2 + [0x03, 0x24]),
    "flowers": (.32, [FLOWERS] * 8 + GRASS + PLANT * 2),
    "jungle": (.34, GRASS * 2 + BUSH * 2 + PLANT * 3 + [FLOWERS] * 2),
    "savannah": (.25, GRASS * 4 + BUSH + [0x06, 0x05, 0x03, 0x04]),
    "steppe": (.24, GRASS * 3 + [0x29, 0x2A, 0x05, 0x12] + PEBBLES),
    "desert": (.12, [0x0C, 0x0D] * 3 + PEBBLES + [0x04, 0x08, 0x06]),
    "alpine": (.2, PEBBLES * 2 + GRASS + [0x04, 0x05, 0x2A, 0x12, FLOWERS]),
    "mountain": (.24, PEBBLES * 2 + [0x04] * 3 + [0x14, 0x2A]),
}
near_tree = grow((obj_t >= 0xC4) & (obj_t <= 0xC6), 1)
near_water = grow(is_water, 2) & (dw < 3)
patch = np.clip(np.exp(.7 * noise(3)), .3, 2.5)
decor = 0
for q in map(tuple, np.argwhere(free & (obj_t == 0))):
    m = major[q]
    kind_ = "mountain" if any_mine[q] else "jungle" if jungle[0][q] and m in (T["meadow1"], T["meadow3"]) else \
        {T["flowers"]: "flowers", T["savannah"]: "savannah", T["steppe"]: "steppe", T["desert"]: "desert", T["alpine"]: "alpine"}.get(m, "meadow")
    share, choice = DECOR[kind_]
    if near_water[q] and kind_ not in ("desert", "mountain", "alpine"):
        share, choice = share * 1.6, choice + GRASS * 4
    elif near_tree[q] and kind_ == "meadow":
        choice = choice + SHROOM * 3 + PLANT * 2
    if rng.random() < share * patch[q]:
        put(q, 0xC8, int(choice[rng.integers(len(choice))]))
        decor += 1
for x, y in rocks:
    obj_t[y, x], obj_i[y, x] = 0xC8, 0x0B if rng.random() < .93 else WRECK
decorative = (obj_t == 0xC8) & (obj_i <= 0x2B) & ~np.isin(obj_i, [0x0B, 0x15, 0x16, 0x17, *STALAGMITES, 0x1F, 0x20, 0x21])
walk = ~is_water & ~np.isin(A, (T["snow"], T["swamp"], T["lava"])).any(0) & ((obj_t == 0) | decorative)
land_animals = walk & (rng.random((H, W)) < .035)
for q in map(tuple, np.argwhere(land_animals)):
    animals[q] = rng.choice([1, 2] if major[q] in (T["desert"], T["steppe"]) else [1, 2, 3, 4, 4, 6])
animals[(is_water & ~all_w) & (rng.random((H, W)) < .06)] = 5
for i, (x, y) in enumerate(cap_nodes):
    obj_t[y, x], obj_i[y, x] = 0x80, i

# the map format has no polar bears: places for the Lua file
bears = [tuple(map(int, q[::-1])) for q in np.argwhere(walk & (nlat > 66) & (major == T["alpine"]))]
bears = [bears[i] for i in sorted(rng.choice(len(bears), 24, replace=False))]

# ---------------------------------------------------------------- write
t1 = ter[0].copy()
for _, (x, y) in harbors:
    t1[y, x] |= 0x40
layers = [alt, t1, ter[1], None, obj_i, obj_t, animals, None, None, None, None, res, np.full((H, W), 0x40), None]
seas_ = sorted(Counter(sea_lab[all_w].tolist()).values(), reverse=True)
head = b"WORLD_V1.0" + b"World Capitals".ljust(20, b"\0") + struct.pack("<HHBB", W, H, 0, len(caps)) + b"Settlers Freaks".ljust(20, b"\0")
head += struct.pack("<7H", *[x for x, _ in cap_nodes][:7]) + struct.pack("<7H", *[y for _, y in cap_nodes][:7])
head += bytes([0]) + bytes(range(7)) + bytes(2250) + struct.pack("<HIHH", 0x2711, 0, W, H)
body = b"".join(struct.pack("<HIHHHI", 0x2710, 0, W, H, 1, W * H) + (np.zeros((H, W), int) if l is None else l).astype(np.uint8).tobytes() for l in layers)
out.mkdir(parents=True, exist_ok=True)
(out / "WorldCapitals.swd").write_bytes(head + body + b"\xff")
print("polar bears for the Lua file:", ", ".join(f"{{{x}, {y}}}" for x, y in bears))
print("river ports:", ", ".join(f"{n} {p}" for n, p in harbors if n in {r[0] for r in river_ports}))


# ---------------------------------------------------------------- report and preview
def bq():
    """castle/house, hut and mine places by terrain and slope only"""
    build = np.isin(A, BUILD).all(0) & ((obj_t == 0) | decorative)
    d1 = np.max([abs(alt - alt[nb]) for nb in NB], axis=0)
    ok = build & (d1 <= 3) & (alt[SE] <= alt + 1)
    far = np.max([abs(alt - alt[a][b]) for a in NB for b in NB], axis=0)
    return ok & (far <= 2), ok, is_mine & (alt[SE] <= alt + 3)


big, hut, mines = bq()
walkable = (~np.isin(A, (T["water"], T["swamp"]))).any(0) & ~np.isin(A, (T["snow"], T["lava"])).any(0)
cont = label(walkable)
print(f"land {100 * (~all_w).mean():.0f}%  seas {seas_[:8]}  harbours {len(harbors)}  rivers {len(seen_rivers)}  river ports {sum(n in {r[0] for r in river_ports} for n, _ in harbors)}"
      f"  volcanoes {len(craters)}  lakes {len(lakes)}  landmarks {placed}  plants {decor}  trees {int(((obj_t >= 0xC4) & (obj_t <= 0xC6)).sum())}  animals {int((animals > 0).sum())}")
for i, ((name, x, y, _), (cx, cy)) in enumerate(zip(caps, cap_nodes)):
    d = np.hypot(wrap_d(NX, x), NY - y) / 2
    r = lambda lo: int((((res & 0xF8) == lo) & mines & (d < 24)).sum())
    near = min(harbors, key=lambda h: d[h[1][1], h[1][0]])
    print(f"{i} {name:10} {cx, cy} land {int((cont == cont[cy, cx]).sum()):6} big/hut<24: {int((big & (d < 24)).sum())}/{int((hut & (d < 24)).sum())}"
          f" coal {r(COAL)} iron {r(IRON)} gold {r(GOLD)} granite {r(GRANITE)} stones/trees {report[name]} harbour {near[0]} {d[near[1][1], near[1][0]]:.0f}")
im = np.zeros((H, W * 2, 3), np.uint8)
lut = np.zeros((256, 3), np.uint8)
for k, v in COLORS.items():
    lut[k] = v
for r in range(H):
    c = lut[np.stack([ter[0][r], ter[1][r]], 1).ravel()].astype(float)
    shade = np.repeat((alt[r] - alt[(r + 1) % H]), 2)[:, None] * 9 + np.repeat(alt[r] - 10, 2)[:, None] * 1.5
    o = np.repeat(obj_t[r], 2)
    c[(o >= 0xC4) & (o <= 0xC6)] *= .7
    c[(o == 0xCC) | (o == 0xCD)] = (120, 120, 130)
    im[r] = np.roll(np.clip(c + shade, 0, 255), r & 1, axis=0)
pic = Image.fromarray(im).resize((W * 4, H * 2), 0)
dr = ImageDraw.Draw(pic)
for name, (x, y) in harbors:
    dr.ellipse((x * 4 - 3, y * 2 - 3, x * 4 + 3, y * 2 + 3), fill=(255, 220, 0) if name in {r[0] for r in river_ports} else (0, 255, 255))
for (name, *_), (x, y) in zip(caps, cap_nodes):
    dr.ellipse((x * 4 - 7, y * 2 - 7, x * 4 + 7, y * 2 + 7), fill=(230, 20, 20), outline="white")
    dr.text((x * 4 + 10, y * 2 - 6), name, fill="white", stroke_width=2, stroke_fill="black")
pic.save(out / "preview.png")
