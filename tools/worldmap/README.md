# World map

`data/maps/WorldCapitals.swd` (384x320, 8 players) and `WorldCapitals.lua`: every nation starts at its capital.
Both are installed with the game and can be found under "RTTR" in the map selection.

## Generator

The map is generated from [Natural Earth](https://www.naturalearthdata.com/) data (public domain):

    python3 gen_world_map.py <dir with the .geojson files> <output dir>

Needs numpy, scipy and pillow. The input files are listed in the script and come from the `geojson` folder of
<https://github.com/nvkelso/natural-earth-vector>. A `preview.png` is written next to the map. Capitals, harbours,
river ports, volcanoes, lakes, landmarks, enlarged regions, straits and land bridges are the tables at the top of the
script. The order of `CAPITALS` has to match `places` in the Lua file.
The script prints the places of the polar bears, which the map format does not know: copy them to `polarBears` in the
Lua file after a change.

A navigable river is water that people cannot walk through. It ends at its port, so that the land stays connected; the
script prints the size of the land around every capital to check this.

## Checks

`check_map.py <map.swd> [x,y ...]` works for any map in the `.swd` format. It shows whether all ore can be reached and
mined and draws the surroundings of the given places as text.

`balance.py <ai-battle> <map.swd> <out dir>` lets AIs play the map in all rotations of the start places and compares the
places. 40 games take a while. `ai-battle` gives the Romans to every player. `ai-battle.patch` (for
`git apply`, not part of the game) gives every player another nation and prints all buildings every 4000 game frames.
The Lua script of the map is not used there, so sea attacks keep their default setting.

What had the most influence on the balance was not the amount of ore but whether coal lies on the slope of the home
mountains which faces the capital.
