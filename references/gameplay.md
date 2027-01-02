# Weapons, enemies and the camera

Gameplay rules that camera mods and balance mods run into. The facts come from the game scripts (Steam build 6001293). The examples come from Eyes of Liberty (github.com/Alomare/HD1-EyesOfLiberty), a third person camera built from hooks alone, with no game script replaced. Approaches marked **(unproven in game)** come from that mod and haven't run in the game yet.

## Contents

1. The camera frustum is gameplay
2. A third person camera
3. Weapon range and aim
4. Enemy detection and patrols
5. A change for one call only
6. An enemy of your own
7. Sounds made from the game's
8. Factors on a Helldiver: damage, slows, healing, reloads, grenades

## 1. The camera frustum is gameplay

`CameraManager:is_position_inside_frustum(position)` asks whether a point is on the screen of the top-down camera. Gameplay code asks it in many places:

- Patrol alarms: `EnemyUtility.check_alert` raises the alarm only while the enemy is inside the frustum (section 4).
- Patrol spawn and the despawn of patrols off screen (`patrol_manager`). Enemy spawns placed off screen (`spawn_manager`, with `get_closest_position_outside_frustum`).
- Escort NPCs left off screen die (`npc_escort_component`).
- The squad leash and `mover_state.is_inside_screen` (`mover_component`). The timer that kills a downed player off screen reads that flag (`character_component`), and so does getting up after being downed.
- The respawn wait (`state_game`), several enemy states, and the HUD markers (`Hud.draw_plugins` in `hud.lua`).

A mod that moves the drawn camera moves all of these with it, unless the frustum keeps answering for the top-down view. Eyes of Liberty lets `CameraManager.update` run every frame, so `CameraManager.position`, `.rotation` and `.fov` keep the top-down pose, and sets the shoulder view on the drawn camera after that update. The frustum calls, `ViewportProxy.world_to_viewport` and `ViewportProxy.screen_to_world` then answer for the top-down pose, worked out in Lua from those three fields. Only `Hud.draw_plugins` gets the drawn view, so markers follow what the player sees **(unproven in game)**.

Code that reads `CameraManager.position` keeps working the same way: `get_position` (respawn, spawn info) and `get_ground_position` (NPCs, the UAV drone).

## 2. A third person camera

- Set the drawn camera after `CameraManager.update`: `Camera.set_local_position`, `Camera.set_local_rotation`, `Camera.set_vertical_fov`, and `Camera.set_near_range` (0.05 for a close shoulder view), then `World.update_unit` on the camera unit. Move the scatter observer (`ScatterSystem.move_observer`) and the sound listener (`TimpaniWorld.set_listener` with `Matrix4x4.from_quaternion_position`) along with it.
- `CameraManager.follow_spin` turns the movement input of the top-down view. Obsidian API bots and the squad leash read it in the same update, so leave the value alone and turn the input of the local player instead: `mover`/`set_movement` and `character`/`input` in `InputComponent.queue_command_master`. Vehicles read movement back through `follow_spin` (`vehicle_component`), so give the value the view direction only while `VehicleComponent.update_masters` runs, and only when the vehicle of the local player is the only vehicle master on this machine.
- `CameraManager:world_to_screen` projects a point behind the camera onto the screen, mirrored. Answer an off-screen position for a point at depth 0 or less, or names and markers show in front.
- The game adds camera shake to the top-down pose only.
- `Mouse.axis(Mouse.axis_index("mouse"))` is the mouse movement in the frame. Photo Mode steers a free camera with it.
- A longer view: `Camera.set_far_range`, the fog of the planet pushed out with `api.world.shading("fog_depth_range", "vector2", ...)`, and model detail through `api.world.detail` (`rendering.md` section 1). Past the level the game draws nothing; the sky fix is in `rendering.md` section 2.
- Posing a Helldiver by hand (a spine bent toward the aim, as Eyes of Liberty does): turn the bones in a hook on `World.update_scene`, before it runs, for the world of the Helldiver. Bones turned in `StateGame.post_update` aren't drawn. Before that scene update the animation has set the local rotations for the frame, but `Unit.world_rotation` still answers the transforms of the last scene update: call `World.update_unit` on the unit before measuring a bone. Keep the rotation each bone had before the bend (`Quaternion.to_elements`), and put it back next frame where the bone still holds the bend, or the bend piles up (checked through the Memory Bridge, 2026-11-20).
- Step aside when another camera takes over: `api.world.camera.taken()` (Photo Mode, the Trainer), a camera state other than `follow` or `follow_menu`, a dead player (the game then shows the squad from above), or a second local player on a controller, who shares the screen.

## 3. Weapon range and aim

- Weapon components copy `weapon_info.range` into `state.range` at setup. Firearms take 20 when the settings have none. A write to the settings after setup doesn't reach a weapon already set up.
- **Firearms cast a fixed 100 m ray for every shot.** `state.range` only sets a dip: `WeaponUtility.get_random_spread` takes muzzle height / (range x `range_multiplier`) off the z of the shot direction, so a shot from the muzzle meets the ground at the range. The dip doesn't show from above. From behind the shoulder, shots at a target past the range fall short.
- Firearms take the commands `set_range_multiplier` and `reset_range_multiplier` (`FirearmComponent.command_master`).
- Beams cast a ray exactly `state.range` long. Launchers copy `range` and `z_direction` from the settings at setup and dip like firearms. A laser sight draws to `state.range`, lowered by 1.5 / range. Flame and arc weapons have separate reach settings.
- Weapon direction: the weapon updates ask `Quaternion.forward(Unit.world_rotation(wielder, attach_node))`. Eyes of Liberty swaps `Quaternion.forward` with `rawset` while the weapon update of the local player runs, and answers the crosshair direction for that one rotation, matched by value **(unproven in game)**.
- Throws: the grenade and stratagem throw states measure the charge from `CameraManager:screen_to_world` at the cursor (distance squared x 0.015, full at about 8 m). Answer the aim point there and throws land at the crosshair **(unproven in game)**.

## 4. Enemy detection and patrols

- `EnemyComponent.update_target` keeps the players inside `enemy_info.aggro_range` in the aggro table: 80 m for most enemies, 90 m for a few. An enemy that isn't on patrol chases the strongest target there.
- A patrol looks only within `enemy_info.patrol_range`: 10 to 16 m, mostly 12 or 13, and half of that while the target dodges. `EnemyUtility.check_alert` raises the alarm, which calls reinforcements, when the closest player is inside that range, in sight, and the patrol is inside the camera frustum. Otherwise it casts the sight ray `state.can_see_closest_target_raycast` as long as `patrol_range` and sets `state.waiting_for_see_closest_target_raycast` until the answer comes.
- `EnemyUtility.wander` walks a patrol toward `state.closest_target_unit` while `state.can_see_closest_target` is set.
- A longer sight ray cast before `wander` therefore makes a patrol walk toward a player farther away, while the alarm still needs the player inside `patrol_range`. Eyes of Liberty casts the same ray out to 80 m, at most every 0.25 s per patrol **(unproven in game)**.

## 5. A change for one call only

A value changed only while one game call runs, and put back right after, leaves nothing behind: the game never keeps the changed value, and when the hook of a session mod stops, nothing needs undoing in `obsidian.on_session`.

```lua
local function with_range(state, fn, ...)
  local range = state.range
  state.range = 100
  local results = { pcall(fn, ...) }
  state.range = range
  if not results[1] then error(results[2], 0) end
  return unpack(results, 2, table.maxn(results))
end

obsidian.hook("LauncherComponent", "do_fire", function(original, self, unit, state, ...)
  return with_range(state, original, self, unit, state, ...)
end)
```

- Put the value back when the call fails too, then raise the error again. The loader sees that the original already ran and doesn't run the original a second time.
- A settings table shared by every enemy of a type can't change for one enemy. Hand the call a shadow table instead: `setmetatable({ enemy_info = setmetatable({ aggro_range = 150 }, { __index = info }) }, { __index = settings })`, set in `context.settings` for the call and taken out after. Keep one shadow per settings table in a weak-keyed cache, so a frame makes no new tables.
- Engine functions can be swapped the same way, with `rawset` on the table for the length of the call: `Quaternion.forward` for aim (section 3), `Gui.bitmap_uv` to drop one image the game draws (`ui.md` section 6).
- `stratagems.md` section 7 uses the same pattern for payloads.

## 6. An enemy of your own

Checked in game with small versions of the three bosses in Freedom Reloaded, on one machine **(a second player is untested)**.

**The carrier.** Every machine makes the unit it is told of by path, so an enemy with a new path breaks the game of a player without the mod. Let the enemy travel as one of the game's, its carrier: `Unit.set_data(unit, "unit_path", carrier)` before `EntitySpawner:create_entity`. Players without the mod then see and fight the carrier. Machines with the mod need a sign: a network field of the carrier that it never changes (`turret_rotation` on most), set in a hook on `EntityManager.create_game_object_fields` and read in `EntitySpawner.mirror_entity`.

- `EntityAux.component_list` reads the parts of an entity once for each `unit_path`, from the first unit of it. Spawn and destroy a real carrier first when the cache has none, or the model's data decides for both.
- Settings come from `settings_path` in the unit's data. Put a table of your own in `LuaSettingsManager.settings_path_to_settings` under a new path, and pass that path to `add_masters` and `add_slaves`.
- What the enemy does has to fit the carrier's parts and RPCs. A weapon that is an entity of its own (the guns of the cyborg boss) can't come along. The shooting in `EnemyComponent` can: give the settings `weapon_info`, `shoot_events` and `shoot_effect`, and send `rpc_enemy_shoot_event`.
- `health` travels as a number up to 32767.
- `rpc_animation_state` tells a joining machine an animation by number, which means another one on the carrier. Leave it out for these units.

**Size.** `Unit.set_local_scale` changes the picture and leaves the hit boxes. Spawn with a scaled pose instead: `Matrix4x4.set_scale(pose, scale)`, then `World.spawn_unit(world, path, pose)`. `EnemyComponent` then scales each enemy between `scale.min` and `scale.max` of the unit's data, so set both.

**States.** `EnemyComponent.initial_states[enemy_type]` has `setup`, `spawned`, `migrated` and `remove_slave`. A state is a table with `name`, `on_enter`, `update` and `on_exit`, and `EntityStateMachine.change_state` puts the next one in `context.state.new_state`. So the states of a game enemy can be reused in shells that swap the next state for one of yours.

**Packages.** The game loads one enemy package a mission. The bosses are in `resource_packages/race_<enemy>_boss`. Load it in a hook on `GeneratedLevel.load_resources`, hold `has_loaded_resources` until it is online, and unload it in `release_enemy_package`. It took 0.3 s.

**Waves.** An alarm buys waves by cost from `EncounterSettings[enemy]`, which `EncounterManager.init_host` sorts by difficulty. Add yours to the list for the length of that call (section 5), and their groups to `EnemyGroupSettings`.
- **Some damage is in the model, not the settings.** A unit's flow can call `FlowCallbacks.do_damage` with a power of its own: the Hive Lord deals 2000 and 4000 to who stands where it comes up. The number is a float in the flow data at the end of the `.unit`, and can be replaced in place. To find who dealt a hit, wrap `command_master` of the `health` component and log `power`, `damage_type` and `attacker_unit` of `do_damage`: a hit without a `damage_type` that no setting explains comes from a flow.
- A boss's `melee_info` may hold an `explosive_info`, which wins over `power` and `radius`. Take it out when the blow should be a plain one.

**A shrunken boss isn't a new enemy.** Seen from the camera of the game, a boss at half the size reads as a boss far away. Build the smaller one from the pieces of the boss: fewer plates, no small limbs, a larger head, the same bones, so every clip still plays. Keep the proportions believable (a body as wide as the mouth) and mix states of the boss with states of your own.

- `Unit.set_local_scale` after the spawn leaves the hit boxes, so the two sizes can differ on purpose: spawn with a larger pose where the model became wider than the hit box, then set the size of the picture. The Hive Lord has one column around the root as a hit box, and none while underground.
- `turn_speed` is the part of a turn that is left after a second: 0.01 is fast, 1 doesn't turn. `EnemyUtility.walk_towards_target(unit, context, dt, component, 0)` steers toward the target.

**Armor by side.** `damage_zones` of the settings is a list of up to 8 sides: `{ dir = 0, size = 90, event = "damage_front", armor_min =, armor_max = }`, in degrees, 0 at the front. The angle is the place that was hit, seen from the root of the unit. A side without armor of its own takes the one of `health_info`. The armor goes from `armor_min` for a straight hit to `armor_max` for a flat one, and is taken off the power of the shot, less 15 with `armorpiercing`. A Tank has 1000 to 1500 and 45 at the back: rifles have 60 to 120 of power, a railgun 300, anti-tank weapons 2800 or more.

**A pool of acid.** `gameobjects/gameobject_toxic_area` hurts who stands in it, on every machine, but shows little. `SpawnAreaEffectComponent` has `field_active` and `time_until_end` for a picture on it: `rendering.md` section 10.

**Encyclopedia.** Obsidian API 1.63 makes entries: `api.encyclopedia.define({ name, group, title, description, facts, picture, picture_material, locked })`, then `discover(name)` once the player met it. The mod keeps nothing: the API remembers what was found, marks it new and answers for it in the menu. Guide: "Entries in the Encyclopedia" in `REFERENCE.md` of the API.

- Leave `enemy_name` out of the settings of a new enemy, or meeting it unlocks the entry of another.
- The game draws its pictures as on an old screen, with pale lines and a band that rolls down. `python tools/encyclopedia.py --material mymod/encyclopedia --out res beast.png` makes the texture and the material that look the same, and prints the lines for `resources`.
- In the game data an entry is a table in `EncyclopediaSettings.information`, in a group (`enc_bug` and so on), with `name`, `description`, `image`, `image_size = { 256, 360 }`, `layout = "vertical"`, `unlock_key` and four `attributes`; the pictures are 384 by 540. The game marks an enemy as met by `enemy_info.enemy_name`, in the save of the player: a mod that writes a key of its own there leaves it behind when it is removed.
- About 300 characters of description fit without scrolling.
- `obsidian.save_data` holds strings, numbers and booleans, no tables: use one key for each enemy.

## 7. Sounds made from the game's

`timpani_master` (`#0e1c043ca11ea790` in the boot bundle `9e13b2414b41b842`, 570 KB) is the game's one list of sounds. A mod can ship a changed copy with more events in it. Only one mod's copy is used, but the Launcher puts the clips that other mods replace (`clips`) into that one. An event plays only while the bank of its clips is loaded.

The file is little-endian words: a magic number, then the offsets of 7 parts.

- The third part has the sounds: a count, that many offsets from the start of the part, then the records. A record starts with its kind and a hash of its own. Kind 0 is a clip, 72 bytes: the clip's id at 16, volume from and to at 24 and 28, pitch from and to at 32 and 36 (1.0 is the clip as recorded, 2.0 an octave up), distance at 48. Kind 1 picks at random: a count at 8, then number and weight of each from 24. Kind 2 is silence. Kind 3 picks by a parameter: a count at 8, the numbers at 12, 20 and so on. Kind 4 is a loop, with the numbers of its start, loop and end at 8, 12 and 16, or -1.
- The fourth part has the events: a count, then a hash and an offset for each, sorted by hash. The hash is the upper half of the 64-bit hash of the name. An event has a count at 12, then offsets of its entries. An entry is a type (0 plays, 1 and 2 stop), a delay in seconds and the number of a sound.
- Sounds go by number, so new ones go at the end. The stop entry of a new event has to name the new copy of the loop.

A unit's flow names an event by its full 64-bit hash, so a copy of a unit can be pointed at new events in place. `TimpaniWorld.has_event(world, name)` tells whether an event is there.

## 8. Factors on a Helldiver: damage, slows, healing, reloads, grenades

What passives, perks and balance mods change most. Obsidian API 1.64.0 has a call for each, and the factors of all mods count together, so prefer the call to writing the value. A value on the body (`velocity_scale`, `hitpoints_decay`) holds the number of one writer, and the last one wins.

| To change | Call | Where the game does it |
|---|---|---|
| Movement | `api.player.scale_speed(fn)` | `MoverComponent.update_masters` reads `velocity_scale` |
| Damage taken | `api.player.scale_damage(fn(unit, hit))` | the health command `do_damage` |
| Damage dealt | `api.combat.scale_hits(fn)` | `multiplayer.md`, "Who decides what a hit costs" |
| Slows | `api.player.scale_slow(fn(unit, element))` | the slow function of `StatusSettings`, `template.amount` |
| Healing each second | `api.player.add_regen(fn)` | `HealthComponent.update_masters`, `hitpoints_decay` (below 0 it heals) |
| Patrol alarm range | `api.player.scale_detection(fn)` | the range given to `EnemyUtility.check_alert` (section 4) |
| Reload time | `api.gear.scale_reload(fn(unit, slot, weapon))` | the weapon command `reload` |
| Weapon change | `api.gear.scale_swap(fn)` | the inventory command `wield`, `switch_weapon_time` |
| Cooldowns | `api.stratagems.scale_cooldown(fn)` | the inventory command `throw_stratagem`, `stratagem_cooldown_multiplier` |
| A shield for some seconds | `api.player.bubble(points, seconds, unit)` | the shield commands `set_shield_info`, `set_shieldpoints`, `set_shield_activated` |

- **What a hit is.** `scale_damage` tells the function who is behind the hit, its kind (`melee`, `explosion`, `flame`, `status`, nil for bullets, beams and arcs) and its element. The tick of a burn or a poison queues `do_damage` with no word on what it is, so the API writes the element on it while the status function runs.
- **Reload lengths are shared.** Weapons with magazines read `reload_duration` and `reload_duration_fast` from `weapon_info`, one table for every weapon of that kind. Give the command a view of the table with other lengths and put the table back after the call. A beam weapon keeps `reload_duration` in its state instead.
- **A reload throws the rounds left away** as it starts: compare `state.rounds` before and after the command to know how many.
- **Grenades stop at 2.** Supply boxes and the loadout fill up to 2, `InventoryComponent.has_full_ammo(state)` (no self) compares with 2, and the HUD has two icons (`Hud.draw_inventory`, placed by `equipment_info.grenade_icon`). A third column doesn't fit the panel: show one icon and a number, by giving the game's function an icon spot with `y_offset = 0` for that call. More of them takes a change in all three places. `num_grenades` is a protected key (`engine.md` section 10).
- **Not everything is known everywhere.** Crawling and aiming aren't sent to other machines as such. A factor every machine has to answer the same needs that state shared (`api.lobby.share`), as well as what the player wears.
- Ask what a player wears when the function runs, and keep a cached answer per unit: speed and healing are asked every frame.
- **Mines of a field are paused** until somebody walks into it (`MineComponent.groups`). Paused entities are in no list of `get_slave_entities`; find them in `entity_manager.paused_contexts.mine[unit].slave_context`, on the machine that runs them.

## 9. Models of weapons: keep what moves apart

Every weapon of the game has its moving parts (magazine, bolt, slide, pump, cover, drum) as meshes of their own on nodes of their own, with the origin at the root of the weapon. The game itself hardly moves them, but a first person view, a reload animation or a photo pose does.

- Build a custom weapon from a base with the same moving parts, and put each part in the slot the base has for it: the magazine in the magazine mesh, the slide or cocking handle in the slide mesh. Everything else goes in the frame.
- Never leave the grip in the magazine mesh: the grip would leave with the magazine. The magazine reaches up inside the grip, so the well is not empty while it slides out.
- **The order of the meshes in an exported `.glb` is not the order of the nodes.** On the standard pistol it is magazine, frame, slide, for the nodes 6, 5, 4. Compare the bounds of each mesh before you replace it.
- A node keeps the local position a script gives it (`Unit.set_local_position`), so a part put back at its rest pose needs no other cleanup. Parts can hang under other parts: the drum of the revolver is under its barrel.
- Say how first person holds it with the `first_person` table of `api.weapons.define` (Obsidian API keeps it; the README of Eyes of Liberty has the format). Without one, the weapon is held as its base.
- The sight of the Laser sight perk is a unit of its own, linked to the node `j_attach1` of the weapon in hand. Support weapons are skipped and weapons without the node are ignored, so the sight stays on the gun on the back, or in the air where it was.
