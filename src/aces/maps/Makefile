# Builds the aces maps, and their ground textures and charts, from their sources, a heightmap, a terrain map and a
# map of hand-placed entities, through quetoo's map tools. Run it in this directory:
#
#   make            writes the maps and their charts into $(GAME)/maps, and their ground textures into $(GAME)/textures
#   make bsp        compiles the maps with quemap into the user directory, where the game finds them first
#   make heightmap  makes cappy-heightmap.png again with terrainfu heights
#   make terrain    makes cappy-terrain.png again with terrainfu map, from the heightmap
#
# The heightmap and the terrain map are sources, to be painted over by hand as well as made again.
#
# The tools are in the quetoo repository beside this one. They need Python 3, Pillow and numpy; `make
# install-tools` in quetoo/src/tools makes a virtual environment with them, which is used if it is there.

TOOLS ?= ../../../../quetoo/src/tools
PYTHON ?= $(if $(wildcard $(TOOLS)/.venv/bin/python3),$(TOOLS)/.venv/bin/python3,python3)
GAME ?= ../../../target/aces
QUEMAP ?= quemap

# a ground texture is a material: four layers of its size, uncompressed, about 340 MB at 4096
GROUND_PIXELS ?= 4096

# the chart is an image of the whole terrain, 16224 m across
CHART_PIXELS ?= 4096

# terrainfu is a package in the tools directory, which PYTHONPATH puts first so that it finds mapfile there too
TERRAINFU = PYTHONPATH=$(TOOLS) $(PYTHON) -m terrainfu
SCENERYFU = $(PYTHON) $(TOOLS)/sceneryfu.py
DEPENDS = Makefile $(TOOLS)/mapfile.py $(TOOLS)/terrainfu/brushes.py $(TOOLS)/terrainfu/water.py $(TOOLS)/sceneryfu.py

# each map is a pipeline, which must stop at its first failure
SHELL = /bin/bash

MAPS = cappy

.PHONY: all bsp heightmap terrain
all: $(MAPS:%=$(GAME)/maps/%.map) $(MAPS:%=$(GAME)/maps/%-terrain.png) $(MAPS:%=$(GAME)/maps/%-grass.png) $(MAPS:%=$(GAME)/maps/%-chart.jpg) $(MAPS:%=$(GAME)/textures/aces/%-ground.jpg) \
	$(MAPS:%=$(GAME)/textures/aces/%-ground_norm.jpg) $(MAPS:%=$(GAME)/textures/aces/%-ground_spec.jpg)

bsp: all
	for map in $(MAPS); do $(QUEMAP) -g aces -p $(abspath $(GAME)/..) -bsp maps/$$map.map || exit 1; done

# cappy: rolling chalk farmland on the Somme, 16 km across, from 0 to 800 m, inside a box of sky 6 km
# high, where a unit is a metre. It is named for the village whose field Richthofen's JG I flew from
# in 1918.
#
# The terrain fills the box inside its walls, which stop short of +/- 8192 by more than quemap pads the
# root volume with, so that it still halves evenly into blocks. Each cell is two brushes of eight sides,
# five faces and three axial bevels, so 88 cells across use 24% of MAX_BSP_BRUSH_SIDES, which the water
# raised from 0x20000 to 0x80000 in quemap, and MAX_BSP_BRUSHES to 0x10000. The water, the cells refined
# for it and the buildings' hulls bring the brushes to 63% and their sides to 65%, and the planes, nearest
# their limit, to 80% of MAX_BSP_PLANES.
#
# There is no distance fog: the trees and buildings dissolve where r_entityDistance stops drawing them,
# 4096 m away. From there the land fades into the sky behind it with its distance from the eye,
# fog_horizon, until it is lost in it at 8192 m. So what the scenery is drawn for stays clear, as does
# an aircraft or an aerodrome within 4 km, and the bare land beyond the scenery melts away. From the
# middle of the map the nearest wall, 8112 m off, is lost in the haze at any height, so the square of
# the land does not show; and the two sides' ranks, 13 km apart, begin lost to each other, and come out
# of the haze as they close, clear within 4 km of each other. Toward the walls the land also fades into
# the sky over its last 900 m, fog_edge, rather than end, which hides the wall 1.6 km behind the ranks,
# where the haze has not begun. The fade gathers along the line of sight, so the edge melts away from
# anywhere; and the band stops short of the aerodromes, the nearer of whose ends is 900 m from a wall,
# so that they stay clear. Where the two meet, the stronger shows.
#
# The rivers run down the floors of the heightmap's ravines, from the foot of each head to the edge, and
# the south ravine's into the hollow 174 m deep where it meets the west one. The long ravine's two halves
# drain to opposite edges, and their rivers rise 146 m apart, either side of the divide between them: one
# body of water could not fall both ways from it. The south ravine's rises just below the road across its
# head. They are carved into the terrain where the terrain map's blue is, and filled with water.
# terrainfu brushes plans each one relative to the ground it runs on, its water a little below its banks,
# falling down its course and never rising; the heightmap stays the land's shape. It splits the cells that
# the water touches, and a cell more about them, into four by four, 46 m across, and moves the vertices
# nearest each river onto its middle, so that it runs along their edges. The ground at the vertices in the
# river, and the water at those on its banks, are set so that the shore falls on the river's edge as the
# ground texture paints it: a median 0.8 m from it, and within 3 m of it nine times in ten. Where a narrow
# river runs between two rows of vertices, or two meet, the water still reaches a vertex beside it. The
# water is one surface through a height at each vertex, sloping with the river and tilting a little toward
# its banks, so aces/water is Quake 2's water2 without its reflection: each sloped triangle of it is a
# plane of its own, far more than the 64 that MAX_BSP_REFLECTIONS holds.
#
# The ground is one texture over the whole terrain, painted from the heightmap and the terrain map:
# fields, woods, roads and rivers, with its normal map and specular map beside it. Its material lays the
# grain of grass over it, every 15 m.
#
# Six thousand trees of five species stand in the terrain map's thirty woods, a few hundred metres
# across, and about a third of them stand alone in the fields. They are not in the map: cappy-entities.map
# holds a misc_vegetation for each species, which the client game scatters as the level loads, from
# the terrain map beside the map, as many as each player's cg_vegetationDensity asks. They keep clear of the
# spawn points and the Camel box beside them, and of the buildings. The spawn points face a wood 600 m
# away, so that the size of the trees, and their shadows, can be judged at once.
#
# Grass grows in the fields, in tufts a pilot judges height by in a landing. cappy-entities.map holds one
# misc_grass, which the client game builds around the camera as it moves, from cappy-grass.png, a mask
# of the fields that terrainfu mask makes from the terrain map, and tinted by the ground texture beneath each
# clump (colormap). Its models are grassfu's, from Nobiax's Grass
# Pack #01, in target/aces/models/mapobjects/grass.
#
# Buildings line the roads: houses, and a church or a mill, in the terrain map's six villages, and farms
# and barns thinly between them. Each stands in a hull of
# clip that aircraft strike, of ten brush sides when it is turned off the axes. The pass runs once the
# buildings' manifest is there.
#
# Four hangars stand at the back of each aerodrome, which the roads' pass never draws: sceneryfu finds the
# back of a field behind its ground spawn points, and arcs them there, 180 m about a point on the field's
# middle line, over 140 degrees, their doors toward that point. The arc is as far forward as keeps them 8 m
# apart and 15 m from the spawn points and from the strip the aircraft taxi out along, so the two in the middle
# stand across the back of the field, and the two at the ends beside it, on the levelled ground to within
# 0.8 m. A fifth would stand at the arc's middle, up the slope behind the field's back. For this the pass
# merges cappy-entities.map itself, to find the aerodromes, rather than the last pass in the pipeline.
#
# A windsock stands at each aerodrome, a misc_windsock, which the client game draws and the wind at it turns
# and fills. The last pass stands it, after the hangars: sceneryfu finds each field's take-off run from its
# ground spawn points, and stands the windsock 12 m beyond the field's edge on the left of it, 200 m down the
# field from them, where a pilot waiting to take off sees it ahead of the left wing, 130 m from the nearest
# hangar, on the levelled ground at the field's level: Bertangles' on its north edge, Cappy's on its south.
#
# cappy-entities.map holds the entities placed by hand: the spawn points, the sun, the Camel box, and the trees'
# misc_vegetations. Each side's team spawns in the air at its own end, 13 km apart, in two ranks of four
# at 1400 m, above the highest ground: the Entente's, team 1, in the west, facing east, and the Central
# Powers', team 2, in the east, facing west. Each also starts eight on the ground, lined up 35 m apart at
# the far end of its aerodrome, a func_aerodrome_team1 or _team2 over its levelled field, facing down its 737 m: the
# Entente at Bertangles, the Central Powers at Cappy. Trees and buildings keep 600 m from each field, but
# for the hangars at its back.
CAPPY_SIZE = 16224 16224
CAPPY_Z = 0 800
CAPPY_CELL = 184
CAPPY_TERRAIN = --size $(CAPPY_SIZE) --cell $(CAPPY_CELL) --z-range $(CAPPY_Z) --base -64 --sky-box 6000 \
	--texture aces/cappy-ground --texture-span $(GROUND_PIXELS) $(GROUND_PIXELS) \
	--water cappy-terrain.png --water-texture aces/water
# the terrain is centered on the origin, from -8112 to 8112, which is what terrainfu brushes' grid lines come to for a
# size of 16224; the chart covers exactly that, and chart_bounds tells the client game where it lies: min x, min y, max x, max y
CAPPY_CHART_BOUNDS = -8112 -8112 8112 8112
# _tb_def points TrenchBroom at aces' own entity definitions, ../scripts/Aces.fgd beside the maps, rather than at
# the Quetoo game config's Quetoo.fgd; TrenchBroom resolves a relative path from the map's own directory
CAPPY_KEYS = --key _tb_textures "textures/aces;textures/common;textures/quake2" --key _tb_def "external:../scripts/Aces.fgd" \
	--key message "Cappy" \
	--key games aces --key sky miramar --key ambient 0.05 --key fog_edge 900 --key fog_horizon "4096 8192" \
	--key trace_epsilon 0.01 --key voxels 0 --key chart_bounds "$(CAPPY_CHART_BOUNDS)"
BUILDINGS = $(wildcard $(GAME)/models/mapobjects/buildings/buildings.json)
CAPPY_BUILDINGS = $(if $(BUILDINGS),| $(SCENERYFU) --include cappy-entities.map --buildings $(BUILDINGS) \
	--terrain cappy-terrain.png --max-slope 15 --margin 50 --keep-out 3600 -300 80 --keep-out -6821.5 3318.5 600 \
	--keep-out 6637.1 1290.5 600 --aerodrome-buildings 4 --seed 6)

$(GAME)/maps/cappy.map: cappy-heightmap.png cappy-terrain.png cappy-entities.map $(BUILDINGS) $(DEPENDS)
	set -o pipefail; \
	$(TERRAINFU) brushes $< $(CAPPY_TERRAIN) $(CAPPY_KEYS) \
	$(CAPPY_BUILDINGS) \
	| $(SCENERYFU) $(if $(BUILDINGS),,--include cappy-entities.map) --aerodrome-windsocks -o $@

# the client game scatters the trees from the terrain map, which ships beside the map
$(GAME)/maps/%-terrain.png: %-terrain.png
	cp $< $@

# the client game draws the map from this chart: the whole terrain, north up, as a hand-drawn trench map of paper, relief,
# contours, woods, rivers, roads, buildings and a kilometre grid, which terrainfu chart paints from the heightmap, the
# terrain map and the buildings the generated map stands. The names, marks and letters are not in it; the game draws them
# over it, live, by the map's chart_bounds and info_landmarks. It is committed, as the ground texture is
$(GAME)/maps/cappy-chart.jpg: cappy-heightmap.png cappy-terrain.png $(GAME)/maps/cappy.map $(GAME)/models/mapobjects/buildings/buildings.json \
		Makefile $(TOOLS)/terrainfu/chart.py
	$(TERRAINFU) chart $< $@ --size $(CAPPY_SIZE) --z-range $(CAPPY_Z) --terrain cappy-terrain.png --map $(GAME)/maps/cappy.map \
	--buildings $(GAME)/models/mapobjects/buildings/buildings.json --pixels $(CHART_PIXELS)

# the client game grows the grass where this says, which is the fields: what the terrain map leaves
# once its roads, villages, woods and rivers are taken, which it has no channel of its own for
$(GAME)/maps/%-grass.png: %-terrain.png $(TOOLS)/terrainfu/mask.py
	$(TERRAINFU) mask $< $@

$(GAME)/textures/aces/cappy-ground.jpg: cappy-heightmap.png cappy-terrain.png Makefile $(TOOLS)/terrainfu/ground.py
	$(TERRAINFU) ground $< $@ --size $(CAPPY_SIZE) --z-range $(CAPPY_Z) --terrain cappy-terrain.png --pixels $(GROUND_PIXELS) \
	--cell $(CAPPY_CELL) --normalmap $(@:.jpg=_norm.jpg) --specularmap $(@:.jpg=_spec.jpg)

# terrainfu ground writes a ground's normal map and specular map with it. The normal map is a JPEG, which
# holds no height: parallax on the ground, which a PNG would give, looked wrong over terrain this coarse
$(GAME)/textures/aces/%-ground_norm.jpg $(GAME)/textures/aces/%-ground_spec.jpg: $(GAME)/textures/aces/%-ground.jpg ;

# the committed heightmap is the farmland of terrainfu heights, with the two aerodromes' fields levelled: Bertangles,
# the Entente's, in the west, and Cappy, the Central Powers', in the east, where the land was gentlest
# and clear of woods, roads, rivers and buildings. Each is four terrain cells by two, 737 m by 369 m,
# levelled 20 m beyond them so that the cells' corners are all level: the terrain samples the heightmap
# only at its cells' corners, and a cell is flat only where all four are
CAPPY_AERODROMES = --flatten -6821.5 3318.5 777.4 408.7 --flatten 6637.1 1290.5 777.4 408.7
heightmap:
	$(TERRAINFU) heights --preset farmland --size 16224 --pixels 1024 $(CAPPY_AERODROMES) cappy-heightmap.png

# the committed terrain map's roads and woods are the farmland of terrainfu map for the heightmap before its
# aerodromes were levelled, with the wood the spawn points face. Its rivers were drawn again alone, by terrainfu
# map for the heightmap as it is, with the woods filled in where the old ones ran, and the south ravine's
# stopped short of the road across its head, which was laid for the rivers before. This makes the whole map anew
terrain:
	$(TERRAINFU) map cappy-heightmap.png cappy-terrain.png --size $(CAPPY_SIZE) --z-range $(CAPPY_Z) --wood 4079 61 400
