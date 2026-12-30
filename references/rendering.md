# Rendering, shaders and textures

What a mod can change in how HELLDIVERS (2015) draws a frame, from the work on Enhanced Visuals, Upscaled Textures and Photo Mode (github.com/Alomare/HD1-EnhancedVisuals, HD1-UpscaledTextures, HD1-PhotoMode). These mods ship data resources, not only Lua. Facts were seen in game runs (paused frames compared pixel by pixel) unless marked **(inferred)**; build 6001293.

## Contents

1. Live values, no files
2. The render config
3. Shader libraries
4. Textures
5. Lights
6. Limits and risks
7. Adding a step to the item shaders
8. Particles in another color
9. Particles in another size
10. A picture painted on the ground
11. Material files

## 1. Live values, no files

Try these first. They need no resources and apply at once.

- **Shading environment values** per planet, through `api.world.shading`: `exposure` (planets 0.5 to 1.6), `bloom_threshold_offset` (threshold, knee), `vignette`, `vignette_opacity`, `color_grading_enabled`, fog (`fog_depth_range`, `fog_color`, `fog_sun_blend`), depth of field (`dof_amount`, near and far ranges), sun and ambient. The Look tab in Photo Mode drives these.
- **Renderer settings**: `Application.set_renderer_setting(name, value)` flips the dynamic branches of the render config at once. Settings the engine reads that no menu sets: `lod_object_multiplier` (model LOD distance; `api.world.detail` drives it), `particles_cast_shadows`. `lod_scatter_density` and `lod_decoration_density` are read by the executable with unknown ranges **(inferred)**. The tessellation settings reach the shaders but no shader reads them.
- The Graphics menu offers only brightness, shadow quality (512, 1024, 2048: `menu_screen_graphics.lua`), FXAA and depth of field.
- **Values by mission.** `api.mission.params()` names the planet type in `environment` (`desert`, `forest`, `snow`, `lava`, `city`) and the light in `time_of_day` (`dawn`, `day`, `dusk`, `night`), from `DifficultySettings.get_lookup_mission_params`. Enhanced Visuals reads them on each screen change and switches ambient light off in desert missions by dawn, day and dusk, where the bright ground washes the image out.

## 2. The render config

The whole pipeline is one data resource, `core/rendering/renderer` in bundle `1a9c33dcd0301dfd` (28 KB), a compiled data tree. Enhanced Visuals reads and writes it byte for byte with a tree codec.

PC frame order: clear; G-buffer (albedo, normal, mask, all RGBA8, plus depth) and decals; linearized depth (R32F, metres); deferred shading (the sun shadow map, one cascade per entry of `shadow_slice_depth_ranges`, shadow mask, global lighting, point and spot lights); sky, reflections, fog, water, transparents; tone mapping at the fixed exposure of the planet; a four-level bloom pyramid, depth of field, colour grading (two 16x16x16 LUTs per planet); FXAA; world-space transparents and the HUD.

What has been done with it:

- **Unused chains wired in.** The game ships a full SSAO chain (`vo_ssao`, a depth-aware blur, `ssao_upscale`) and never runs it. Enhanced Visuals adds it to the deferred shading generator behind a dynamic branch. Also shipped and unused: an auto exposure chain (`filter:log_luminance`, `luminance_adaption`).
- **Fixed shadow map size** of 4096 or 8192 (the menu stops at 2048), and the point light cube raised from 1024 to 2048. The sun cascade ends at 14 to 21 m in the shading environments; the far end can be rewritten in place in the 220 shading environments.

**A shading environment holds several settings sets.** After the variable records comes a u32 set count, then for each set: a u32 name (murmur32 of `day`, `dawn`, `dusk`, `night`, `default`, `swamp` and others), a u32 size, the values, and a u32 count followed by that many float weights. An index section follows the sets. A mission picks one set by time of day: `GeneratedLevel` calls `set_shading_environment_settings(time_of_day, 1)`, and environment areas blend in others. A forest environment has 12 sets with `day` third, so a patch of the first set alone misses most missions. Enhanced Visuals 1.0 did exactly that, and the shadow distance option changed nothing on forest days. Patch every set, and check each set size against the values read.
- **Sky fix.** Past the level the game draws nothing, and old frames smear there under a free camera. Clearing albedo and normal in the clear pass, plus a sky dome, fixes it (found first by the Third Person Camera mod, used by Photo Mode and Enhanced Visuals).
- **Render scale** (scene targets at 1.5x or 2x the back buffer) is possible because every scene target follows `albedo`, but passes that draw into the back buffer need a separate depth buffer at the back buffer size, and 33 pixel shaders divide by `back_buffer_size`. A named piece of work, unproven in game at the time of writing.

Material passes versus shader passes: a plain `"shader"` pass gets no shading environment values; the constants of the pass stay 0. Run the pass as a `"material"` pass through the planet shading material of the same name, and the values arrive. This cost Enhanced Visuals a release.

Only one mod can own the render config. Obsidian lets the last mod in the load order win a resource, so a mod that ships it sets `load_after` (Enhanced Visuals loads after Photo Mode and includes the sky fix so both agree).

## 3. Shader libraries

- One `shader_library` resource per shader permutation, named by murmur64 of the lowercase name (`omni_light:shadow_mapping`). It holds a packed header (constant buffers, variables by murmur32 name and offset, textures, render state, samplers), then each stage as a u32 size, a DXBC container and a binding table.
- **A replacement pixel shader that keeps the same bindings and variable offsets loads and runs.** Four replaced entries ran in game. Compile with `D3DCompile` from `d3dcompiler_47.dll` at `ps_4_0` or `vs_4_0`, as most game shaders are; the game also ships shader model 5 stages.
- Entries the PC game never runs, free to borrow for new passes: the `color_blind:*` set, `copy:maintain_aspect_ratio`, `copy:encode_as_rgbm`, `filter:log_luminance`, `tone_mapping:luminance_adaption`, `filter:gaussian_blur_13tap`, the `gbuffer_debug:*` set.
- A `shader_library_group` is `u32 0x35, u32 count, count x u64 name`. A copied library under a new name, added to the group in every bundle that has it, is loaded and drawn with (seen in game on 2026-12-21). The copy needs new ids: the shader id materials name (once, near the end of the header) and the id of each context (twice each: before the context, and in the table after the shader id).
- New bindings (more textures, camera matrices) mean writing header records, which are only partly decoded. A fullscreen pass hands the `input` list over as `input_texture0..n`, so pick an entry with enough texture slots.
- A texture can be added to a material shader: one more resource in the context, one more line in the table of the stage, and the texture in the material. A material that doesn't name it reads 0. **Don't add a sampler**: one the library has no state for is an empty pointer, and the game ends as it draws (null read at RVA 0x15e4a4, where it binds the pixel samplers). Read the new texture through a sampler the shader already has.
- Run a new shader offline first: Enhanced Visuals runs the pixel shaders of both the game and the mod on WARP over a test scene before any game run.
- A header that doesn't match the bytecode can crash at shader creation; a wrong binding draws garbage. Both show on the first frame.

## 4. Textures

- 13,072 texture entries but only 2,045 distinct textures: level bundles carry copies (median 2, up to 60). **Replace every copy**, or the old texture shows wherever one was left.
- Nothing is streamed. Every texture is whole inside the bundles, so a replacement is a plain resource, and a texture at double size loads with no crash (proven with a probe that striped each replaced texture magenta).
- Formats: DXT5, DXT1, ATI2/BC5 normal maps (two channels; the shader rebuilds the third), uncompressed 32-bit, a few DXT3. A resource is a plain DDS with every mip, then a 4-byte tail. **The tail is required**: a texture without those four bytes freezes the game on a black screen at start, even when nothing uses it.
- Upscaling pipeline lessons from Upscaled Textures: upscale packed mask channels one at a time so maps don't bleed; pad tiling textures by wrapping the opposite edge; resize channel by channel (Pillow weights colour by alpha on RGBA and darkens it); skip cube maps and volume textures; compare each packed texture with the original (format, mip count, PSNR) before shipping. Interface textures gained too little to be worth it.
- A full replacement set is large (hundreds of MB zipped), so ship it as a separate mod or optional download.

## 5. Lights

- Unit lights (flashlights on night armour, stratagem beacons, level lamps) can cast shadows: `Light.set_casts_shadows`, found with `Unit.num_lights` and `Unit.light`. Each shadowed spot light redraws the sun shadow map, so frame time grows with the count. Enhanced Visuals removed the option before release.
- Photo Mode places lights with `api.world.light(pos, { shadows = true })`, a hidden stratagem beacon with the light taken over. Unseen shapes in levels block those lights.
- Muzzle flashes, explosions and fire are particle lights, out of reach from Lua.

## 6. Limits and risks

- Everything here draws on one machine only. A client mod is enough.
- A bad render config or shader header stops the game at boot or on the first frame. Switching the mod off in Obsidian recovers.
- An engine call with wrong arguments can crash past `pcall`. Probe a new engine call alone before building on it (for example `ShadingEnvironment.set_array_vector2`, with an unproven argument order).
- Render config and shadow options apply at the next launch; dynamic-branch options apply live.
- Out of reach: TAA (no motion vectors), MSAA (deferred RGBA8 G-buffer), new light types or G-buffer channels (need the executable). Anisotropic filtering works from the GPU driver; the sampler records aren't decoded.
- Judge performance on a mid-range card, not a laptop GPU.

## 7. Adding a step to the item shaders

Freedom Reloaded recolors armors, weapons and vehicles by zone (liveries), with a glow, by putting a step into 56 compiled item shaders. The method fits any change to how items are shaded.

- **Inject, don't rewrite.** The step is written in HLSL, compiled alone with `fxc`, and its instructions are moved into the compiled shader of the game right after the color texture is read. The inputs of the step become the registers the shader already has, the temporaries go after those of the shader, and the declarations (`dcl_temps`, `dcl_constantbuffer`, `dcl_resource`) grow to match. The container hash (DXBC) has to be computed again.
- **Per-unit values** come from a new variable at the end of the constant buffer of the material, set from Lua per unit. **Per-item values** (a mask texture, the brightness of each zone) come from the material.
- Setting a variable the material doesn't declare does nothing and gives no error. Check the material first when a color doesn't show.
- Write the materials and textures into every bundle that has them, as the game does with textures.
- **A mask per texture beats color rules.** Zones come from three things together: the color of the texel, the UV island, and the bones that hold the island (hands and feet are gear). Judge a whole island at a time, or a plate that fades from light to dark falls into two zones. Keep a file of corrections by texture hash; about any rule fails on some items.
- Item textures are dark (trim about 0.4), so full-strength paint glows. Half strength looks right.
- **Glow.** The lit pass has a fourth target that lamps use: color over the largest part, and that part over 6 in alpha. The pass must draw in the layer `gbuffer_self_illumination`; the layer `gbuffer` has three targets and drops the light without an error.
- **Bloom goes by luminance after tone mapping**, so deep colors never get a halo. A step in the three tone mapping shaders that reads `self_illumination` and adds to the bloom image fixes that. Mark the light of the mod with a value the lamps of the game don't use (0.7 where the game writes 1), with a narrow window (0.68 to 0.72): a wide one made holograms brighter.
- Pale glowing parts burn out to white. Scale the glow by how bright the color is.
- Cost in a mission: none measurable (2.27 ms with, 2.42 ms without, which is noise).

Checks before a game run, in this order:

1. Read every library header back and compare the container hashes.
2. Create every pixel shader on the software device of Direct3D (WARP).
3. Check that every register is declared and in range, and that blocks close. WARP takes shaders a real card may hang on.
4. Run the shader over a test picture, then start the game.

The preview level of the Arsenal has three warm lights (orange, key, left). A mod that shows colors there should make them neutral, or every color looks wrong.

## 8. Particles in another color

The colors of an effect are inside its `.particles` file: 10 colors per layer, as 30 little-endian floats in 0 to 255 (red, green, blue). For grey smoke, search for 30 equal floats, write the new color over them, and ship the file under a new name with a copy of the material. Checked with the smoke of the smoke grenade in green. Loaded from the boot bundle, the copy works on every biome.

## 9. Particles in another size

From Lua, `World.create_particles(world, effect, position, rotation, scale)` takes a scale (a Vector3). Effects that a unit's flow plays have none: they come at full size whatever the scale of the unit. Ship a shrunken copy of the `.particles` file and point the flow at it.

The flow names an effect by the 64-bit hash of its path, near the end of the `.unit` file, so the hash can be replaced in place.

Every effect has a material of the same name. Ship a copy of that too: playing an effect without it crashes the game at RVA `0x7fceb`.

The file is little-endian words. Each layer starts with 8 of them, the second always 196: where its starting values begin, counted from 28 bytes after the start of the layer. The fourth is where they end. A starting value is a type and its words:

| Type | Words after it |
|---|---|
| 0, 7 | cleared channels: 2 and 3 words |
| 1 | channel, min, max: a size, an angle or a lifetime |
| 2 | channel, min, max, 5 more: a speed in a cone |
| 3 | x, y, z: a place |
| 4 | 0, two corners: a place in a box |
| 5 | channel, 3 words: a frame of the picture |
| 6 | channel: no speed |
| 8 | channel, two corners: a speed in a box |
| 9, 10 | a turn (8 words) and a direction (7 words) |
| 11 | 0, 2 radii, 2 heights, 2 angles, 3 words: a place in a ring |
| 12 | 0, channel, 0, 3 speeds, 2 words: a speed away from the middle |
| 13 | 5 words, a count, then a place and a direction for each: places on a model |

A channel of type 1 is a size when the drawing part has a curve for it: `3, channel, age channel, lifetime channel, 16`. Gravity is `3, speed channel, x, y, z` after the starting values. Multiply the sizes, places, speeds and gravity by one number, and the effect looks the same from closer, with the same timing. This reads 429 of the 461 effects of the game in full. The rest are mostly flamethrowers (type 15).

## 10. A picture painted on the ground

A decal of the game follows the terrain. `gameobjects/gameobject_hellpod_shadowdecal` is a box unit, 2.6 m wide, that paints what is inside it from above, with the material slot `m_decalprojector`. The burn mark of a hellpod uses the same box with a material that has colors and an `alpha` variable.

- Ship a copy of the unit under a new name (the hash of the old name is near the end of the file, once) with a copy of the burn mark material that names a texture of the mod. Spawn it, scale it, fade it with `Material.set_scalar(material, "alpha", v)`.
- Colors come out much brighter in the sun than in the file. Freedom Reloaded paints acid at about half of the wanted tone.

## 11. Material files

Little-endian words: version 10, a count of materials, then for each: the slot (upper half of the 64-bit hash of its name), the shader, two zeros, a count of textures and for each a channel and a 64-bit name, a count of options with two words each, a count of variables with four words each (type 0 to 3 for one to four numbers, 0, the name, the offset), then the size of the block of numbers and the block.
