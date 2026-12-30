# Custom armors, helmets, capes and accessories

How to model, pack and register a wearable piece for HELLDIVERS (2015), from two armors, a cape and a chest accessory made for Freedom Reloaded, a warbond and cosmetics library (not public yet). Build 6001293. Facts were seen in the game unless marked **(inferred)** or **(offline)**, which means checked with renders and measurements only.

## Contents

1. What a wearable piece is made of
2. From a model to the game
3. Registering the piece
4. Body shape and proportions
5. The look of the game
6. Textures and materials
7. Liveries: zones on a custom piece
8. Accessories and fitting to every armor
9. Working order and previews
10. Checks before a build

## 1. What a wearable piece is made of

A Helldiver is a skeleton unit with pieces linked on top. `CustomizationComponent` spawns each piece as a separate unit (`body_unit`, `helmet_unit`, `cape_unit`, and `heavy_armor_unit` or `all_terrain_boots_unit` from perks), and `UnitAux.skin_item` links the bones of the piece to the bones of the same name on the Helldiver. A piece needs:

| Resource | Notes |
| --- | --- |
| `unit` | Geometry, skin, scene graph. Start from a unit of the game with the bones the piece needs, and replace the meshes |
| `bones` | A copy of the `bones` resource of the base, **under the name of the new unit**. `skin_item` reads it to link the piece. Without it the piece doesn't follow the Helldiver |
| `material` | A copy of the material of the base, with the texture names swapped for the new ones |
| `texture` | Color and normal maps, and a livery mask if the piece takes liveries |

- Put everything in the boot bundle `9cf71054ea26dddf`. A piece listed only for the mission bundles is missing in the Arsenal and on the ship.
- Male and female bodies are separate units on one shared skeleton. Some armors of the game have one unit for both.
- The base decides which bones are there. A cape unit has only the bones of the cloth, so a rigid piece made from a cape can't hang on the chest. Start from the default body for anything on the torso.
- The material name sits in the last 16 bytes of the unit: 8 bytes, 16 from the end. That holds for the units of the game and for repacked ones. Swap it for the hash (murmur64) of the new material.

The default body (`characters/helldiver_private_01/helldiver_default_male_01`) has three meshes:

| Triangles | What | Bones |
| --- | --- | --- |
| 564 | The plates: chest, shoulders, forearms, shins | 7 |
| 2492 | The body under them | 49 |
| 90 | A small part at the hips | 3 |

The skin of the 2492 mesh has no `spine4`. Weights copied from another armor that use `spine4` have to move to `spine3`, or the packer refuses the bone.

The default helmet has 604 triangles and a helper mesh of 12. The default cape has 336 triangles and 16 bones.

## 2. From a model to the game

1. Export the base as GLB with [Minediver](https://github.com/Alomare/Minediver) or another tool that keeps bone names and weights.
2. Model against the base. Keep the skeleton and the bone names. Copy weights from the nearest points of the body of the base, then correct them.
3. Replace the meshes in the GLB. A mesh of the base that isn't needed can't simply go: give it one tiny triangle hidden inside the body, so the mesh table stays complete.
4. Pack with Minediver: a project entry with `"type": "unit"`, a new `name` and `base` set to the unit of the game. The packer matches joints by name.
5. Add what the packer leaves out: the `bones` copy, the material, the textures, and the boot bundle for every resource.
6. Script all of it. A build script that reads the installed game and writes `res/` and the resource list of `obsidian.json` makes a change of shape a one-minute step, and keeps game files out of the repository sources.

What worked for a full armor from scratch:

- **Second body**: bend the male mesh to the female measures (scale around the axis of torso, legs and arms, blended by bone weight). Both bodies then share triangles, UVs, weights and one texture.
- **Mirrored halves share their place in the texture.** It nearly halves the space needed. Bake ambient light without the parts worn on one side, or the shadow of a holster shows on both legs.
- **Unwrapping a creased low-poly mesh** in Blender (`smart_project`) can run for minutes without an end. Grouping connected triangles by normal and packing the groups on a coarse grid takes seconds.
- **The neck**: weight the lower half to the body and give the helmet the upper half, from `neck` to `head`. A neck that belongs only to the body leaves a hole when the head tilts.
- **Pouches, radios and holsters** get one averaged set of weights each, so they don't bend. Zero the weights of the other leg on each thigh.
- **Stripes, marks and trim on a plate** take the weights of the point of the plate right under them. With weights of their own they sink into the plate when the body bends, first in the resting pose without a weapon, where the abdomen contracts. Bake that pose offline and measure how much of each piece lies under its plate: from 13 to 28% before, 3% after.
- **The game leaves out faces that look away**, and Blender shows them, so pinholes only appear in the game. When code builds the mesh, make neighbouring triangles agree on a side and let each connected part vote on which side is out. A test for each triangle alone fails on rims and flat ends. To find the rest, cast rays from around the model and list hits on back faces.
- **Pose the finished GLB in Blender** (thigh 75 degrees, knee 95, elbow 75, shoulder up) before a run of the game. Wrong weights show at once.

Prove the path first with a change nobody can miss, such as wider shoulders on the default body. Then add one thing at a time: the unit with the material of the game, the new material, the new textures. When the game closes, the last step is the cause.

### When the game closes or freezes

- **Mesh table ids.** The table has, for each mesh, five u32: name hash, node, geometry id, skin id (0 for none), flags. Ids start at 1 and are shared: geometries first, then skins. Removing a geometry without renumbering makes a mesh use a skin as geometry, and `World.spawn_unit` crashes at `helldivers.exe` RVA `0x288bf2`, `0x288efc` or `0x288f00`.
- **Materials split over more batches than the game's model has.** Drawing it crashes at RVA `0x28945c`, seen with a remodeled boss of two materials. Keep the bone sets of the game's model when converting, so each material stays in as many batches as it had.
- **A model that isn't loaded** crashes at RVA `0x35002` when selected. `Application.can_get` doesn't exist in the retail game, so Lua can't ask first.
- **A texture without four zero bytes after the DDS** freezes the game on a black screen at start, even when nothing uses the texture.
- There is no small limit on the number of pieces: 12 extra helmets, bodies and capes at once all drew.

## 3. Registering the piece

`api.cosmetics.define` of Obsidian API takes a base from the game, so players without the mod see the base:

```lua
api.cosmetics.define({
  name = "mymod_scout", title = "M17l 'Scout'", base = "cus_body_default",
  model = { male = "mymod/scout_male", female = "mymod/scout_female" },
  unlock = "manual",
})
```

- The base goes over the network and into the save, so removing the mod leaves a valid save. Pick a base every player owns and every mission has loaded, not one from a DLC pack.
- Names of the game: armors are `M<number>`, helmets `Mk<number>`, then the nickname in quotes. A letter marks a variant (`M10l 'Pilot'` is light, `M4h 'Defender'` heavy).
- Some capes and helmets of the game aren't loaded in missions. To offer one, ship a copy of the unit and textures in the boot bundle.
- A "no cape" item can be a cape unit reduced to a few specks hidden inside the chest.
- A mod with cosmetics and a stratagem or passive is a session mod with two parts. Give every file of the cosmetics the `client` part through `secondary_scope`: files without a part count as session content and keep players without Obsidian out of a public lobby (`obsidian-mods.md` section 5).

## 4. Body shape and proportions

Wrong proportions are the first thing a player notices. Measure, don't guess.

- **Measure the body mesh, not the plates.** A tight suit modeled around the silhouette of the default armor comes out bulky, because the shoulders and chest of that silhouette are plates. Use the 2492 mesh alone.
- **Take the head from a helmet of the game.** Heads made from memory came out too large, egg shaped, or without a neck. Cut the default helmet into horizontal slices, take width, front and back for each height, and build on those numbers. Compare the head without the jaw and cheek plates: the shell under them is narrower than the outline.
- Keep the neck visible, the eyes at the height of the original visor, the chin slightly behind the nose, and enough volume at the back of the head for a skull.
- Draw the new piece beside the default Helldiver at the same scale in every review picture, from the front, the side and the back. Side views show the chin and the back of the head, which front views hide.
- Where body parts meet (shirt and sleeve, hip and leg), model one continuous surface. Separate tubes pushed into each other show steps and seams.
- Drape straps and belts over the finished surface below them (project to the surface, add an offset), instead of placing them by hand.

## 5. The look of the game

A smooth, detailed model looks foreign beside the armors of the game, even with the right colors. What makes the vanilla look:

- **Few, large facets.** About 3100 triangles for armor and helmet together. A custom set of about 9400 still reads as native when the facets are large and the edges hard. Triangle count matters less than how visible the shapes are.
- **Plates are slabs with cut (chamfered) edges**, not rounded shells. Cylinders are the exception: 8 sides look blocky and 16 look right.
- **Cloth has sharp creases**: zigzag folds with hard crests, at elbows, waist and knees. Soft noise reads as rubber.
- **Light is painted.** Edges that stand out are lighter, edges that go in are darker, and plates get a thin accent outline.
- **Soft, small textures.** The body map is 256x256. 512x512 is a fair step up. Sharper detail than that looks pasted on.
- Colors: black, grey and steel with a yellow accent. Other dark colors only on the fabric.
- Leave out small parts: writing, screws, fine patterns, many pouches. They turn to noise at the distance of a mission. Two large pouches read better than six small ones.

Building it from code works well: distance functions for cloth and body, turned into triangles and reduced with the Decimate modifier of Blender run from the command line, and slabs built from outlines. Shade by angle (hard above about 30 degrees), paint finely, then average the paint to the resolution of the texture.

## 6. Textures and materials

- The body material (`m_helldiver`) reads a color map (`1caeba1e7d785bc0`) and a normal map (`c348b44a6820764a`, two channels, ATI2). It has no map for metal or gloss, so shine on metal is painted into the color map. Alpha of the color map is 232 everywhere.
- **Textures are dark and lights are strong.** Of 255, cloth at about 18 looks black and plates at about 70 look like steel. Colors that look right in Blender come out white in the game. Set up a curve from render to game values once, against a screenshot, and use it for every piece.
- Paint large (2048) and scale down. Bake ambient occlusion in Blender and multiply it in.
- Write every mip level down to 1x1 in the format of the original (DXT1, DXT5, ATI2), then the four zero bytes.
- To replace an emblem on a vanilla cape: fill the cloth under the old emblem from the texels around it, continue the folds through the hole, then paint the new emblem with the edge, stains and fold light of the old one. Copy the gloss and normal maps unchanged. The cape uses only part of the picture (about 0.04 to 0.82 of the height hangs), so place the emblem by what shows.
- **The shape of a cape's lower edge is in the picture, not in the mesh.** The default capes share one mesh, and the alpha of the color map cuts the edge. A point, a swallowtail or a round edge is a new alpha. If the shape hangs lower than the old one, start from a cape with longer folds, and paint a border along the edge in the zone mask as trim so a livery colors it.
- Pillow's `resize` on an RGBA picture blackens the color where alpha is 0. That shows as dark patches along the cut. Resize color and alpha apart.

## 7. Liveries: zones on a custom piece

Freedom Reloaded recolors items by zone: plates, trim, cloth, gear. A custom piece takes part with a mask texture:

- DXT5, the same layout as the color map: plates in red, trim in green, cloth in blue, gear in alpha. Glass, emblems, lamps and bare metal stay out of every zone.
- The material also stores how bright each zone is painted, so a new color keeps the painted light. Use the median of the brightest channel per zone.
- **Mark the zone where the color is painted**, in the build script. Guessing zones from the finished colors put seams in the gear and dark plates in the cloth.
- Without a mask the shader tells zones from color: strong colors are trim, light parts plates, dark parts cloth. That is rough, and dirt in the color of the trim counts as trim.

How the shaders were extended is in `rendering.md` section 7.

## 8. Accessories and fitting to every armor

An accessory is a separate piece worn beside the cape. `CustomizationComponent` has no slot for one; Freedom Reloaded hooks `update_unit`, spawns the unit and stores it as `accessory_unit` in the same state table the pieces of the game use. Kept there, it shows, fades, gets the outline and leaves with the Helldiver. The hooks also have to cover `remove_slave` and the `decay` command, and hide a decorative pack while the Helldiver carries a stratagem backpack.

- **Views for a preview.** The Helldiver in the Armory stands a little turned: a cape is straight on at 160 degrees, not 180. A helmet fills the column at a zoom of 4.4 over the framing of the Profile tab. Long guns only fit with the whole body in view, seen from 40 degrees to the right, with the camera moved 0.4 m so the barrel has room.
- **Bones decide the motion.** Chest plates hang mostly on `spine2`, some on `spine1` or `spine3`. An accessory on `spine3` slides over the plate as the Helldiver breathes. Copy the weights of the plate under it.
- **Armors reach from 0.22 to 0.39 m to the front of the spine.** One position either clips or floats. Offer a model per armor (`fits = { cus_body_pilot = "..." }` in `accessories.add`), generated by a script that measures every armor (**offline** for all 22, seen in the game on 19).
- **A strap around the body**: cut the armor with the plane of the strap, take the convex outline of the cut for man and woman together, and add an offset (11 mm in front, 4.5 mm behind so a cape covers it). Measure several cuts across the width, and let each edge of the strap take the largest of the cuts beside it, or shoulder plates poke through. Ignore the pouches of the belt. Each point follows the bones of the armor under it, smoothed along the strap.
- **A rigid part on the chest**: take the furthest point of the armor under its outline, and lean the part back with the chest as long as leaning brings the part closer.
- **Glass and liquid without a see-through material.** Draw the wall of the jar turned inward, normals too. The game leaves out faces that look away, so from every side only the far half shows, with the contents in front of it. A flat disc at the level of the liquid and one pale strip along the glass finish it. The liquid has a zone of its paint to itself, which takes the accent color of the livery with the hue turned, so the two never match. The additive shaders of the game (holograms, shields; variables `color` and `intensity`) made no difference on the Helldiver of the Armory, at any intensity.
- **Contents from the game**: the bug sample is `gameobjects_spec/gameobject_bug_research_object`. Its slot `m_outline` is the highlight; use only `m_baby_bug`. Under an armor's shader its picture needs about half the brightness, or it bleaches.
- Only the largest mesh of the default body has all the bones of the chest (`spine3`). A part that must move with the chest goes into that mesh, not into the small ones.
- A cape hangs about 0.3 m behind the middle of the body. A backpack that reaches 0.35 m back has the cape inside it, as the packs of the game do.
- The fit is made at build time. An armor of another mod gets the default model, and needs a separate fit.

## 9. Working order and previews

1. Collect pictures and agree on the silhouette. Then a blockout in plain colors: front, side, back, three-quarter, beside the default Helldiver.
2. Give head and helmet a separate round. They take the most corrections.
3. Compare with a render of a vanilla armor in the same light, textured and as wireframe, before adding detail. The style check comes first, since it changes the geometry.
4. Detail, texture, livery zones. Look at close pictures of every joint: neck, shoulder, wrist, waist, knee.
5. Weights, second body, packing. Then the game.

- Keep a quick draft render (a coarser sampling step) and a final one. Most rounds need only the draft.
- An offline sheet with the piece on every armor, front and back, replaces most game runs for fitting.
- Set up renders with the camera of the Arsenal and one far above as in a mission. Both have to work.
- Don't take meshes or textures from other games, and don't put logos on a piece unless the design asks for them.

To switch armor or cape in the Arsenal preview from a probe, set `body` or `cape` on the Profile substate and call `CustomizationComponent.update_unit(s, s, s.character)`. Setting the field alone changes nothing. `s.preview_window.camera_rotation = 0.5` shows the front.

## 10. Checks before a build

- Every texture ends in four zero bytes and has every mip.
- Every new unit has a `bones` resource under the same name.
- Every resource is in the boot bundle, and `obsidian.json` lists each one.
- Male and female models exist, or one unit is given for both.
- Mesh table ids are valid (Minediver 0.2.0 refuses a broken unit).
- In the game, for a person: Arsenal close up, run, dive, prone, melee, with a cape, with a backpack, on both bodies, and seen by a second player.
