# Builds the aces maps from their sources, a heightmap and a hand-made layer, through quetoo's map
# tools. Run it in this directory:
#
#   make            writes the maps into $(GAME)/maps
#   make bsp        compiles them with quemap into the user directory, where the game finds them first
#   make heightmap  makes aces-box-heightmap.png again with heightfu
#
# The tools are in the quetoo repository beside this one. They need Python 3 and Pillow; `make
# install-tools` in quetoo/src/tools makes a virtual environment with both, which is used if it is there.

TOOLS ?= ../../../../quetoo/src/tools
PYTHON ?= $(if $(wildcard $(TOOLS)/.venv/bin/python3),$(TOOLS)/.venv/bin/python3,python3)
GAME ?= ../../../target/aces
QUEMAP ?= quemap

TERRAINFU = $(PYTHON) $(TOOLS)/terrainfu.py
SCENERYFU = $(PYTHON) $(TOOLS)/sceneryfu.py
HEIGHTFU = $(PYTHON) $(TOOLS)/heightfu.py
DEPENDS = Makefile $(TOOLS)/mapfile.py $(TOOLS)/terrainfu.py $(TOOLS)/sceneryfu.py

# each map is a pipeline, which must stop at its first failure
SHELL = /bin/bash

MAPS = aces-box

.PHONY: all bsp heightmap
all: $(MAPS:%=$(GAME)/maps/%.map)

bsp: all
	for map in $(MAPS); do $(QUEMAP) -g aces -p $(abspath $(GAME)/..) -bsp maps/$$map.map || exit 1; done

# aces-box: rolling farmland 16 km across, from 0 to 800 m, inside a box of sky 6 km high, to judge the
# scale of a world where a unit is a metre.
#
# The terrain fills the box inside its walls, which stop short of +/- 8192 by more than quemap pads the
# root volume with, so that it still halves evenly into blocks. Each cell is two brushes of eight sides,
# five faces and three axial bevels, so 88 cells across use 94% of MAX_BSP_BRUSH_SIDES (0x20000). The
# ground texture is 8192 pixels across 15 metres. The fog hides everything 4096 m away, where
# cg_entityDistance stops drawing the trees, and the nearest wall is 4.6 km from the spawn points.
#
# Six thousand trees of five species stand in thirty woods of one species each, a few hundred metres
# across, and about 360 of each species stand alone. They keep clear of the walls, and of the spawn
# points and the Camel box beside them. The spawn points face a wood of pine2 600 m away, so that the
# size of the trees, and their shadows, can be judged at once.
#
# aces-box-hand.map holds what is placed by hand: the spawn points, the sun, and the Camel box.
BOX_TERRAIN = --size 16224 16224 --cell 184 --z-range 0 800 --base -64 --sky-box 6000 \
	--texture aces/aerial_grass_rock --texture-scale 0.0018310546875
BOX_KEYS = --key _tb_textures "textures/aces;textures/common;textures/quake2" --key message "Aces Box" \
	--key games aces --key sky miramar --key ambient 0.05 --key fog_color "0.72 0.76 0.82" \
	--key fog_near 1500 --key fog_far 4096 --key fog_haze 8 --key voxels 0
BOX_TREES = --game $(GAME) --cluster-radius 100 400 --margin 50 --keep-out 3600 -300 80
TREE = --scatter models/mapobjects/$(1)/$(1).obj

$(GAME)/maps/aces-box.map: aces-box-heightmap.png aces-box-hand.map $(DEPENDS)
	set -o pipefail; \
	$(TERRAINFU) $< $(BOX_TERRAIN) $(BOX_KEYS) \
	| $(SCENERYFU) $(call TREE,pine) $(BOX_TREES) --height 15 25 --count 2061 --clusters 12 --cluster-share 0.83 --seed 1 \
	| $(SCENERYFU) $(call TREE,pine2) $(BOX_TREES) --height 15 25 --count 1305 --clusters 6 --cluster-share 0.72 --seed 2 \
		--cluster-at 4079 61 400 \
	| $(SCENERYFU) $(call TREE,oak2) $(BOX_TREES) --height 15 22 --count 808 --clusters 3 --cluster-share 0.55 --seed 3 \
	| $(SCENERYFU) $(call TREE,beech) $(BOX_TREES) --height 15 25 --count 1022 --clusters 5 --cluster-share 0.65 --seed 4 \
	| $(SCENERYFU) $(call TREE,broadleaf) $(BOX_TREES) --height 10 16 --count 804 --clusters 3 --cluster-share 0.55 --seed 5 \
	| $(SCENERYFU) --include aces-box-hand.map -o $@

# the committed heightmap is heightfu's farmland, as it was first made
heightmap:
	$(HEIGHTFU) --preset farmland --size 16224 --pixels 1024 aces-box-heightmap.png
