# Builds the aces maps and their ground textures from their sources, a heightmap, a scenery map and a
# hand-made layer, through quetoo's map tools. Run it in this directory:
#
#   make            writes the maps into $(GAME)/maps, and their ground textures into $(GAME)/textures
#   make bsp        compiles the maps with quemap into the user directory, where the game finds them first
#   make heightmap  makes aces-box-heightmap.png again with heightfu
#   make scenery    makes aces-box-scenery.png again with overlayfu, from the heightmap
#
# The heightmap and the scenery map are sources, to be painted over by hand as well as made again.
#
# The tools are in the quetoo repository beside this one. They need Python 3, Pillow and numpy; `make
# install-tools` in quetoo/src/tools makes a virtual environment with them, which is used if it is there.

TOOLS ?= ../../../../quetoo/src/tools
PYTHON ?= $(if $(wildcard $(TOOLS)/.venv/bin/python3),$(TOOLS)/.venv/bin/python3,python3)
GAME ?= ../../../target/aces
QUEMAP ?= quemap

# a ground texture is a material: four layers of its size, uncompressed, about 340 MB at 4096
GROUND_PIXELS ?= 4096

TERRAINFU = $(PYTHON) $(TOOLS)/terrainfu.py
SCENERYFU = $(PYTHON) $(TOOLS)/sceneryfu.py
GROUNDFU = $(PYTHON) $(TOOLS)/groundfu.py
OVERLAYFU = $(PYTHON) $(TOOLS)/overlayfu.py
HEIGHTFU = $(PYTHON) $(TOOLS)/heightfu.py
DEPENDS = Makefile $(TOOLS)/mapfile.py $(TOOLS)/terrainfu.py $(TOOLS)/sceneryfu.py

# each map is a pipeline, which must stop at its first failure
SHELL = /bin/bash

MAPS = aces-box

.PHONY: all bsp heightmap scenery
all: $(MAPS:%=$(GAME)/maps/%.map) $(MAPS:%=$(GAME)/textures/aces/%-ground.jpg)

bsp: all
	for map in $(MAPS); do $(QUEMAP) -g aces -p $(abspath $(GAME)/..) -bsp maps/$$map.map || exit 1; done

# aces-box: rolling farmland 16 km across, from 0 to 800 m, inside a box of sky 6 km high, to judge the
# scale of a world where a unit is a metre.
#
# The terrain fills the box inside its walls, which stop short of +/- 8192 by more than quemap pads the
# root volume with, so that it still halves evenly into blocks. Each cell is two brushes of eight sides,
# five faces and three axial bevels, so 88 cells across use 94% of MAX_BSP_BRUSH_SIDES (0x20000). The
# fog hides everything 4096 m away, where cg_entityDistance stops drawing the trees, and the nearest
# wall is 4.6 km from the spawn points.
#
# The ground is one texture over the whole terrain, painted from the heightmap and the scenery map:
# fields, woods, roads and rivers. Its material lays the grain of grass over it, every 15 m.
#
# Six thousand trees of five species stand in the scenery map's thirty woods, a few hundred metres
# across, and about a third of them stand alone in the fields. They keep clear of the walls, and of the
# spawn points and the Camel box beside them. The spawn points face a wood 600 m away, so that the size
# of the trees, and their shadows, can be judged at once.
#
# aces-box-hand.map holds what is placed by hand: the spawn points, the sun, and the Camel box.
BOX_SIZE = 16224 16224
BOX_Z = 0 800
BOX_TERRAIN = --size $(BOX_SIZE) --cell 184 --z-range $(BOX_Z) --base -64 --sky-box 6000 \
	--texture aces/aces-box-ground --texture-span $(GROUND_PIXELS) $(GROUND_PIXELS)
BOX_KEYS = --key _tb_textures "textures/aces;textures/common;textures/quake2" --key message "Aces Box" \
	--key games aces --key sky miramar --key ambient 0.05 --key fog_color "0.72 0.76 0.82" \
	--key fog_near 1500 --key fog_far 4096 --key fog_haze 8 --key voxels 0
BOX_TREES = --game $(GAME) --margin 50 --keep-out 3600 -300 80 --mask aces-box-scenery.png --channel G
TREE = --scatter models/mapobjects/$(1)/$(1).obj

$(GAME)/maps/aces-box.map: aces-box-heightmap.png aces-box-scenery.png aces-box-hand.map $(DEPENDS)
	set -o pipefail; \
	$(TERRAINFU) $< $(BOX_TERRAIN) $(BOX_KEYS) \
	| $(SCENERYFU) $(call TREE,pine) $(BOX_TREES) --height 15 25 --count 2061 --seed 1 \
	| $(SCENERYFU) $(call TREE,pine2) $(BOX_TREES) --height 15 25 --count 1305 --seed 2 \
	| $(SCENERYFU) $(call TREE,oak2) $(BOX_TREES) --height 15 22 --count 808 --seed 3 \
	| $(SCENERYFU) $(call TREE,beech) $(BOX_TREES) --height 15 25 --count 1022 --seed 4 \
	| $(SCENERYFU) $(call TREE,broadleaf) $(BOX_TREES) --height 10 16 --count 804 --seed 5 \
	| $(SCENERYFU) --include aces-box-hand.map -o $@

$(GAME)/textures/aces/aces-box-ground.jpg: aces-box-heightmap.png aces-box-scenery.png Makefile $(TOOLS)/groundfu.py
	$(GROUNDFU) $< $@ --size $(BOX_SIZE) --z-range $(BOX_Z) --scenery aces-box-scenery.png --pixels $(GROUND_PIXELS)

# the committed heightmap is heightfu's farmland, as it was first made
heightmap:
	$(HEIGHTFU) --preset farmland --size 16224 --pixels 1024 aces-box-heightmap.png

# the committed scenery map is overlayfu's farmland for the heightmap, with the wood the spawn points face
scenery:
	$(OVERLAYFU) aces-box-heightmap.png aces-box-scenery.png --size $(BOX_SIZE) --z-range $(BOX_Z) --wood 4079 61 400
