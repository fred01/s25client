#!/usr/bin/env python3
# Copyright (C) 2005 - 2026 Settlers Freaks (sf-team at siedler25.org)
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Add a new nation to all tables of the C++ code.

usage: add_tables.py <nation dir> <consts.txt of build_nation.py> [repository]
Coordinates come from "offsets" in nation.json, the rest from nation.json and consts.txt. The nation must be the next
one after the last nation of the enum and must not be in the code yet. Run clang-format afterwards.
"""
import json, re, sys
from pathlib import Path

nation_dir, consts_file = Path(sys.argv[1]), Path(sys.argv[2])
ROOT = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parents[2]
SRC = ROOT / "libs/s25main"
cfg = json.loads((nation_dir / "nation.json").read_text())
name, off = cfg["name"], cfg["offsets"]
low, nat = name.lower(), f"Nation::{name}"
consts = dict(l.split(": ", 1) for l in consts_file.read_text().splitlines())
files = {}  # Everything is written at the end, so an error leaves the code untouched


def get(f):
    return files.get(f) or f.read_text()


def sub(f, old, new):
    s = get(f)
    assert s.count(old) == 1, f"{f}: {s.count(old)} times {old!r}"
    files[f] = s.replace(old, new)


def append(f, var, item):
    """Append an entry to the array `var`, with single or double outer braces"""
    s = get(f)
    code = re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: " " * len(m[0]), s, flags=re.S)
    found = list(re.finditer(rf"\b{var}\s*=?\s*\{{", code))
    assert len(found) == 1, f"{f}: {len(found)} times {var}"

    def closing(pos):
        depth = 1
        while depth:
            depth += (code[pos] == "{") - (code[pos] == "}")
            pos += 1
        return pos - 1

    start = found[0].end()
    end = closing(start)
    first = start + len(code[start:]) - len(code[start:].lstrip())
    if code[first] == "{":
        inner = closing(first + 1)
        if code[inner + 1:end].strip() in ("", ","):
            start, end = first + 1, inner
    body = code[start:end].rstrip()
    pos = start + len(body)
    comma = body.endswith(",")
    comment = re.match(r" *//[^\n]*\n", s[pos:])  # belongs to the previous entry
    sep = ("" if comma else ",") + (comment[0] if comment else " ")
    files[f] = s[:pos] + sep + item + ("," if comma else "") + s[pos + (len(comment[0]) if comment else 0):]


def pt(v):
    return "{%d, %d}" % tuple(v)


def pts(v):
    return "{{" + ", ".join(map(pt, v)) + "}}"


# ---- Nation ----
f = SRC / "gameTypes/Nation.h"
nations = re.findall(r"\w+", re.search(r"enum class Nation : uint8_t\s*\{(.*?)\}", get(f), re.S)[1])
prev = nations[-1]
assert name not in nations and len(nations) == cfg["nation_index"], f"wrong nation_index or already added: {nations}"
sub(f, f"    {prev}\n", f"    {prev},\n    {name}\n")
sub(f, f"return Nation::{prev}", f"return {nat}")

G = SRC / "gameData"
append(G / "NationConsts.h", "NationNames", f'gettext_noop("{name}")')
append(G / "NationConsts.h", "HAS_COMPLETE_SOLDIER_SPRITES", "true")
append(G / "NationConsts.h", "NATION_RTTR_TO_S2", "0")
append(G / "DoorConsts.h", "DOOR_CONSTS", f"\n// {name}\n" + consts["DOOR_CONSTS"])
append(G / "BuildingConsts.h", "BUILDING_SIGN_CONSTS", f"\n// {name}\n" + consts["BUILDING_SIGN_CONSTS"])
append(G / "ShieldConsts.h", "SHIELD_TYPES", f"GoodType::Shield{off['shield']}")

# The functions in this file end with "return result;"
f = G / "BuildingConsts.cpp"
s = get(f)
for var, lines in (("BUILDING_SMOKE_CONSTS", [f"{low}[BuildingType::{b}] = SmokeConst({t}, {pt((x, y))});" for b, (t, x, y) in off["smoke"].items()]),
                   ("BUILDING_ARMOR_SIGN_CONSTS", [f"{low}[BuildingType::{b}] = DrawPoint({x}, {y});" for b, (x, y) in off["armor_sign"].items()])):
    pos = s.index("    return result;", re.search(rf"{var} = \[\]", s).start())
    s = s[:pos] + "".join(f"    {l}\n" for l in [f"auto& {low} = result[{nat}];"] + lines) + s[pos:]
files[f] = s

f = G / "MilitaryConsts.h"
for var, val in (("NUM_TROOPS", "{2, 3, 6, 9}"), ("NUM_GOLDS", "{1, 2, 4, 6}"), ("NUM_ARMOR", "{1, 2, 4, 6}"),
                 ("TROOPS_FLAG_OFFSET", pts(off["troops_flag"])), ("TROOPS_FLAG_HQ_OFFSET", pt(off["troops_flag_hq"])),
                 ("BORDER_FLAG_OFFSET", pts(off["border_flag"]))):
    append(f, var, val)

f = G / "MilitaryConsts.cpp"
first = f"FIRST_{name.upper()}_FIGHT_IMG"
s = get(f)
pos = s.index("\n", [m for m in re.finditer(r"constexpr uint16_t FIRST_\w+_FIGHT_IMG = \d+;", s)][-1].start()) + 1
s = s[:pos] + f"/// First image of the soldiers of the {name} in rom_bobs\nconstexpr uint16_t {first} = {cfg['first_fight_id']};\n" + s[pos:]
pos = s.index("    return result;", s.index("FIGHT_ANIMATIONS = []"))
files[f] = s[:pos] + f"    result[{nat}] = makeConsecutiveFightAnimations({first});\n" + s[pos:]
append(f, "HIT_SOLDIERS", f"makeConsecutiveHitImages({first})")

ships = cfg["ship_names"]
assert len(ships) == 55 == len(set(ships))
append(G / "ShipNames.h", "ship_names", f"\n/* {name} */\n{{" + ", ".join(f'"{n}"' for n in ships) + "}")

img, leaders = cfg["portraits"]["first_image"], list(cfg["portraits"]["leaders"])
assert len(leaders) <= 3
for i, leader in enumerate(leaders):
    append(G / "PortraitConsts.h", "Portraits", f'PortraitInfo{{gettext_noop("{leader}"), ResourceId("io_new"), {img + i}}}')
sub(SRC / "Loader.cpp", f"helpers::range({img}u)", f"helpers::range({img + len(leaders)}u)")

# ---- Buildings ----
f = SRC / "buildings/nobHarborBuilding.cpp"
for var, key in (("BUILDER_POS", "builder"), ("BOARDS_POS", "boards"), ("STONES_POS", "stones"), ("FIRE_POS", "fire")):
    append(f, var, "Position(%d, %d)" % tuple(off["harbor"][key]))
append(f, "EXTRAFIRE_POS", "Position(0, 0)")
sub(f, f"nation == Nation::{prev})", f"nation == Nation::{prev} || nation == {nat})")
append(SRC / "buildings/nobUsual.cpp", "DONKEY_OFFSETS", pts(off["donkeys"]))
append(SRC / "buildings/nobUsual.cpp", "PIG_POSITIONS", pts(off["pigs"]))

# ---- Figures ----


def figure(job, var, val):
    append(SRC / f"figures/nof{job}.cpp", var, val)


def work(building):
    return consts["work offset " + building]


for job, building in (("Armorer", "Armory"), ("Butcher", "Slaughterhouse"), ("Ironfounder", "Ironsmelter"), ("LeatherWorker", "LeatherWorks"),
                      ("Metalworker", "Metalworks"), ("Minter", "Mint"), ("Tanner", "Tannery"), ("TempleServant", "Temple"), ("Vintner", "Winery")):
    figure(job, "offsets", work(building))
x, y = map(int, re.findall(r"-?\d+", work("Sawmill")))
figure("Carpenter", "offsets", pt((x + 4, y)))  # the size of the animation includes flying chips
figure("Miner", "offsets", "{{" + ", ".join(work(m) for m in ("GraniteMine", "CoalMine", "IronMine", "GoldMine")) + "}}")
figure("Brewer", "offsets", pt(off["brewer"]))
figure("Miller", "offsets", "{20, 8}")
figure("Miller", "offsets_sitdown", "{23, 8}")
figure("Pigbreeder", "offsets", pt(off["pigbreeder"]))
figure("Pigbreeder", "walkstart", pt(off["pigbreeder_start"]))
figure("Donkeybreeder", "walk_start", pt(off["donkeybreeder_start"]))
figure("Donkeybreeder", "walk_length", "19")
figure("Baker", "workOffset", pt(off["baker"]))
figure("Baker", "walkOffsets", pts(off["baker_walk"]))
D = "{" + ", ".join("Direction::" + d for d in ("SouthEast", "SouthWest", "West", "East", "NorthEast", "NorthWest")) + "}"
figure("Baker", "walkdirection", D)
figure("Wellguy", "offsets", pt(off["well"]))
figure("Wellguy", "walkoffsets", pts(off["well_walk"]))
D = "{" + ", ".join("Direction::" + d for d in ("SouthEast", "East", "NorthEast", "SouthWest", "West", "NorthWest")) + "}"
figure("Wellguy", "walkdirection", D)
f = SRC / "figures/nofArmorer.cpp"
s = get(f)
known = dict((g, int(i)) for g, i in re.findall(r"case Nation::(\w+): return (\d+);", s))
image = known[off["shield"]]
line = re.search(rf"            case Nation::{prev}: return \d+;[^\n]*\n", s)
files[f] = s[:line.end()] + f"            case {nat}: return {image}; // same shield as the {off['shield']}\n" + s[line.end():]

# ---- Lobby, Lua, tests ----
f = SRC / "desktops/dskGameLobby.cpp"
s = get(f)
pos = s.index(f"Nation::{prev},") + len(f"Nation::{prev},")
files[f] = s[:pos] + f" {nat}," + s[pos:]
sub(SRC / "lua/LuaPlayerBase.cpp", f", {prev})", f", {prev}, {name})")
sub(ROOT / "doc/lua/functions.md", f"NAT_{prev.upper()}`", f"NAT_{prev.upper()}, NAT_{name.upper()}`")
last = f"               < JOB_SPRITE_CONSTS[Job::Private].getBobId(Nation::{prev}));\n"
sub(ROOT / "tests/s25Main/simple/testGameData.cpp", last, last
    + f"    BOOST_TEST(JOB_SPRITE_CONSTS[Job::Scout].getBobId(Nation::{prev})\n               < JOB_SPRITE_CONSTS[Job::Private].getBobId({nat}));\n")

for f, s in files.items():
    f.write_text(s)
print(f"{len(files)} files changed")
