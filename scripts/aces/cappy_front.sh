#!/bin/sh
# Draws cappy's front, no man's land, and paints it into the map again: the front's mask, the terrain map
# without the woods the front has shelled, the grass mask without the grass, and the ground texture with its
# normal and specular maps, summer's as cappy-ground and each other season's as cappy-ground_<season>, with _norm
# and _spec after the season: the engine looks for the season's first, and falls back to summer's.
#
#   cappy_front.sh
#
# It runs `terrainfu` (or the command in TERRAINFU) from anywhere. The front's points are the one place the line
# is set, so edit them here and run it again.
#
# The front runs north to south through the middle of the map, between the teams' places: the Entente's in the
# west (Bertangles at -6800, 3300; the air start near Chuignes at -6530, 0), and the Central Powers' in the east
# (Cappy at 6640, 1290; the air start near Dompierre at 6530, 0). It kinks to follow the ground as real lines did,
# crosses rivers and roads, and is 300 to 600 metres across between the trenches. The nearest place is over 5 km away.
#
# The terrain map's woods are cleared in the front so that misc_vegetation, which plants trees by its green, plants
# none there. The shipped terrain map is therefore the source's with the front's woods cleared: if the source map is
# drawn again with `terrainfu map`, run this again.
set -e
root=$(cd "$(dirname "$0")/../.." && pwd)
terrainfu=${TERRAINFU:-terrainfu}
maps=$root/src/aces/maps
shipped=$root/target/aces/maps
textures=$root/target/aces/textures/aces
size=16224

$terrainfu front "$maps/cappy-front.png" --size $size --pixels 2048 \
  --point 150 8300 200 --point -420 6500 230 --point -150 4800 260 --point 350 3200 220 \
  --point -80 1500 280 --point -380 0 240 --point 200 -1700 170 --point 520 -3300 250 \
  --point -100 -5000 300 --point -480 -6600 220 --point 0 -8300 200 \
  --terrain "$maps/cappy-terrain.png" --clear-woods "$shipped/cappy-terrain.png"
$terrainfu mask "$shipped/cappy-terrain.png" "$shipped/cappy-grass.png" --front "$maps/cappy-front.png"
$terrainfu ground "$maps/cappy-heightmap.png" "$textures/cappy-ground.jpg" --size $size $size --z-range 0 800 \
  --terrain "$maps/cappy-terrain.png" --front "$maps/cappy-front.png" --pixels 4096 --cell 184 \
  --normalmap "$textures/cappy-ground_norm.jpg" --specularmap "$textures/cappy-ground_spec.jpg"
for season in autumn winter spring; do
  $terrainfu ground "$maps/cappy-heightmap.png" "$textures/cappy-ground_$season.jpg" --size $size $size --z-range 0 800 \
    --terrain "$maps/cappy-terrain.png" --front "$maps/cappy-front.png" --pixels 4096 --cell 184 --season $season \
    --normalmap "$textures/cappy-ground_${season}_norm.jpg" --specularmap "$textures/cappy-ground_${season}_spec.jpg"
done
