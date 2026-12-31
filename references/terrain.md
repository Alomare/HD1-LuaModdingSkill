# Maps, own models with collision, and levels

Everything here comes from Expanded Worldgen, which replaces the flat ground of the planets with cliffs, dunes and city blocks. The tools are in the public repository of that mod, under `tools/terrain`: `unitw.py` (units), `cook.py` (collision), `levelw.py` (levels), `gamefiles.py` (reads the shape of a unit of the game).

## Contents

1. How a planet map is made
2. A `.unit` of your own
3. Collision
4. A `.level` of your own
5. Materials of the ground and of buildings
6. Enemies and height
7. The camera and height
8. Limits and traps

## 1. How a planet map is made

`GeneratedLevel` builds a list of pieces (`spawn_list`) on a grid of cells of 24 m, in steps: unique objectives, special pieces, common pieces, edge. Each entry names a level of the planet bundle, a cell, a turn in quarters and a size in cells. Every machine runs the same steps from the mission seed, so a rule that changes them must be deterministic and every player needs it. Wrap the steps, not the result: the list is read by the minimap, the spawners and the objectives.

`WorldProxy.load_level_with_object_sets` takes a position and a rotation, so a piece can stand at any height. Props, spawners and objectives inside it follow. Pieces of the game are flat with borders at height 0, so each one needs a level place to stand.

## 2. A `.unit` of your own

A static model needs one node, one mesh, one static actor and an empty animation block. The layout that loads:

1. Version 144 and the geometry: vertices (interleaved floats), channels, 16-bit indices, batches, the box, and a name for each material slot. Channel order for ground: color (4 floats), position, normal, binormal against v, tangent, texture coordinates. Buildings leave the color out.
2. Animation block, nodes, meshes, actors.
3. Script data. The key `0xAD2D3FA3` holds the four surface names (sound and effects of steps and hits), one for each layer of the vertex color.
4. A look-up tree over the triangles, which the game walks to find the color where something touched. In an inner node the last number is minus the ABSOLUTE index of the node to go on with when the box is missed. A relative number makes a loop: the game freezes at the first footstep or bullet, not at loading.
5. The material library as a 64-bit name hash.

A unit without collision has a shorter block behind its meshes: 33 zero bytes where a unit with an actor has 62 bytes. With the longer block in a unit that has no actor, the game reads on past the end and fills the memory at mission load, without an error. Close the game from outside at a memory limit when trying a new unit layout.

The game draws a face from one side only, while a 3D editor shows both. A face wound the wrong way looks right in a preview and is a hole in the game. Test it with rays from where a player stands: the first face each ray meets has to look at the start of the ray.

The node names are free: scripts can tell own units apart with `Unit.has_node(unit, "my_name")`.

One unit has one material library. A model that needs slots of two libraries is two units in one level.

## 3. Collision

The actor carries a cooked PhysX 3.2 mesh (`NXS` `MESH`, version 9, a quantized tree). It can be written from scratch. Boxes in the tree are rounded outward: a box rounded inward lets bullets through at random places. A drawn mesh and the collision may differ: stairs walk well on a smooth ramp, and a rock can hold a simple steep surface.

Upright walls need triangles facing both ways if anything can touch them from behind.

## 4. A `.level` of your own

A level is a table of units (name hash, unit hash, material override, position, rotation, scale for each axis) with tables for each unit behind it. The unit with the highest name hash is left out by the game, so a spare unit goes there. Too few entries in the tables behind hang the loading.

Units of the game can be placed in own levels at any scale and with uneven scale, and keep working collision. A rock at three times the size looks right, since the textures are drawn for a camera close to the ground.

## 5. Materials of the ground and of buildings

- The ground of each planet type is one material with layers mixed by vertex color: red and green pick the other layers (for example rock on cliffs). The texture spans one cell, so texture coordinates that run on over the border keep neighbours seamless.
- The city has a road slot (`m_city_roads`; red is paving, green is cracks), the same without cracks, and a paint slot (`m_lines_01`) tinted by vertex color.
- The library of the city buildings (`eff9de40fde15f98`) has `m_darkmetal`, `m_brightmetal`, `m_pavement` and `m_glass`. These are trim sheets: each strip of the texture is one part of a front (a band, a ledge, the foot of a wall), so measure which strip the game puts where and copy the texture coordinates. `TRIM` in `buildings.py` has the ones measured.
- What makes a building look like the city of the game: a plan with the corners cut off, light metal bands over strips of dark glass, dark ledges round terraces, a ground floor that stands back under the first floor, plant and railings on the roofs, the signs of the game on the fronts. Its windows are never lit.
- The park has a library of its own (`9c5478e6b25037de`, slot `m_parkgrass`).
- A texture laid straight over a dune or a hill repeats every cell and shows it. Push the texture coordinates aside by a smooth field inside the piece, down to nothing at the border, and keep the stretch under one half.
- A cliff made of the rocks of the game needs nearly all of the face covered (97%), with rocks rather than with a bare face behind a few of them. Rocks that hang on a bare face look glued on.
- Rocks on a cliff should stand on the ground at its foot, or on one another. A boulder that narrows at both ends and is sunk half into the slope looks like a pod hanging in the air (`Site.column` in `formations.py`).
- Lava: the material library `f7f2c3466fa2fe87` has `m_lava` (lakes), `m_lava_scrolling` (rivers) and `m_lava_fog`. Give the vertices white and one repeat to 8 m. The slot of the same name in `19da300c17d3bcf0` is twice as bright and looks yellow beside the lakes of the game. Both are in the bundles of every faction of the lava planets.
- Two biomes side by side meet along a line as straight as the lattice of the cells. Thin sheets in the ground material of one of them, laid over the border and out over the other, hide it: 11 cm thick, drawn only, with a torn outline that dives 17 cm under the ground, so the edge seen is where the sheet crosses the ground. Flatten the normals (a third of the slope), or the rims show where sheets of the same ground overlap. One sheet of 27 m covers a level border of a cell and runs on into the next; on slopes round patches of 1 to 3.5 m lie tilted to the ground (`tools/terrain/fringe.py`, `src/fringe.lua`).
- Leaf crowns are drawn from above only. From below they need a second crown upside down.

## 6. Enemies and height

The game has no navigation mesh. Enemies walk straight at a target, with short rays for walls. Over height differences they stop at the foot of a cliff, so a mod that adds cliffs has to send them round by the ramps (`src/walkers.lua`). Spawners and drops take the height of the ground from a ray, which has to start above the highest ground.

Burning ground of the game sends a status to whoever steps in: `EntityAux.queue_command_master(unit, "status", "add_status", "regular_burn")`, after `EntityAux.has_component_master(unit, "status")`. `StatusComponent.is_status_enabled(unit, "burn")` tells whether it burns already. The `god` effect of the Obsidian API makes players immune to statuses, so switch it off to test one.

## 7. The camera and height

The camera stands about 15 m over the player and 7 m to the south, looking down at 65 degrees. Anything tall south of a player covers the view. `src/sight.lua` hides units between the camera and the Helldivers and leaves the collision on. A unit in a level can have parts that hide together only if the boxes agree, so give both the same box.

## 8. Limits and traps

- 65,536 units in a world. A planet map uses 3,000 to 5,000, and more on large ones.
- A unit whose material library is not in the bundles of the current planet type ends the game at loading.
- Shading environments: every environment of a planet (`env_<type>/shading_environment_01` to `_03`) has the settings `default`, `dawn`, `day`, `dusk` and `night`. Those of forests also have `swamp_dawn` to `swamp_night`, which the game turns on while Helldivers stand in a swamp, and `lightning`, which storms flash. A setting the current environment lacks makes `ShadingEnvironment.blend` read past its table and ends the game (`helldivers.exe+0x239ad`), even at weight 0. Forest pieces on another planet, or another light on a forest planet, need `ViewportProxy.set_shading_environment_setting` hooked to drop those names.
- Several maps differ from the rest of the planet types: test the smallest and the largest map of each one.
- A resource that a mod adds goes into the bundle of each faction (`env_<planet>/bugs`, `cyborgs`, `illuminates`).
