# Animation, poses and emotes

Playing, holding and shipping animations on a Helldiver in HELLDIVERS (2015). Learned from the emotes of Freedom Reloaded (not public yet) and the Pose tab of Photo Mode (github.com/Alomare/HD1-PhotoMode). Build 6001293, seen in the game unless marked **(inferred)**.

## Contents

1. Animation events
2. Emotes inside the character states
3. Playing a clip that isn't in the state machine
4. Clips a mod ships
5. Movement, speed and facing
6. Other players
7. Traps

## 1. Animation events

- `Unit.animation_event(unit, name)` sends an event to the state machine of the Helldiver, on this machine only. `CharacterStateMachine.animation_event` also sends `rpc_animation_event` to every peer.
- A Helldiver has 167 events. Usable alone as poses: `salute`, `at_ease`, `com_yes`, `com_no`, `com_move`, `com_stay`, `sit` and `stand`, `map_open` and `map_close`, `radio_activate` and `radio_deactivate`, `shield_activate`, `jumppack_charge`.
- Not usable: `death_bleed` (the Helldiver stays down), `intro_land` and `cutscene_season_won` (they move the body off the position), `lean_left` (does nothing), `wep_*` (they change the weapon layer).
- To clear a full-body animation: `no_animation_fullbody`, then `idle_upper`.
- In menu previews `wep_pistol` keeps the aiming arms. `idle_upper`, `no_animation` or `wep_unarmed` lets them go.

## 2. Emotes inside the character states

- States are tables `{ name, on_enter, update, on_exit }`. `change_state` asserts on two changes in one frame, so switch from inside the `update` of a state: hook `CharacterStateIdle.update` and `CharacterStateWalk.update`.
- `wanted_move_speed = 0` stops the Helldiver. `forced_rotation_speed = 1` holds the facing, and has to be set again every frame.
- Call `comp:handle_health_status_change(unit, ext)` while an emote runs. It switches to the downed, dead and knockdown states and returns true, and the emote then has to end.
- Start only from idle or walk, and let movement cancel after a short lock, so an emote never costs a life.
- `InputComponent.update_masters` writes the character input to `ext.state.output_table`. Zero aim and fire there while a wheel is open.

## 3. Playing a clip that isn't in the state machine

`Unit.crossfade_animation(unit, clip, layer, blend, loop)` starts a clip by resource name.

- A clip started this way doesn't move by itself, not even a clip of the game. Only the **first** `crossfade_animation_set_time` of an id counts. The way that works: blend into the place the clip will have reached, then start the clip again every frame with blend 0, one step further.
- An animation of the game that is ending covers a clip started with it. Start the clip again 0.12 s later.
- `no_animation_fullbody` ends the clip.
- A clip that doesn't exist closes the game, past `pcall`, with a crash at RVA `0x2bf974`.
- To freeze an emote, hold the pose of the bones. Setting the state of the animation each frame starts the clip again.
- Bones turned by hand: see `gameplay.md` section 2 for the order of updates.

## 4. Clips a mod ships

The `.animation` resource is decoded (all 1,236 of the game parse to the last byte), so a Blender action can become a clip:

- Header: u32 0, u32 bones, f32 seconds, u32 file size, u32 0. Then a stream of u16 words whose two top bits tell a tag, a packed position key or a packed rotation key.
- Bones are numbered as in the `bones` resource of the unit. Positions are in metres, local to the parent.
- A packed position covers -10 to 10 m. A packed quaternion drops the largest part.
- The stream is sorted by when the player needs each key, not by the time of the key: cubic interpolation needs one key ahead, so a key is stored when the player passes the key two before on the same track.
- Match bones by name, and let bones the file lacks keep the rest pose. Read the baked result from a GLB, so IK and constraints of Blender come along.
- Keep `root` still. The mover moves the body, not the animation.

## 5. Movement, speed and facing

- Speeds: walk and jog up to 4 m/s, sprint from 7 (full stamina) to 5 (none), 5 s of stamina. `CharacterSubstateSprint.update_sprint` computes `sprint_min + stamina_left * (sprint_max - sprint_min)`.
- `character_component` picks idle, walk, jog or run by the measured speed, with no answer above 7.1 m/s **(inferred)**. A faster Helldiver can keep the jog animation. Use a factor on the movement (`api.player.scale_speed`) instead of raising the sprint speed: the animation then stays in step.
- **State and substate.** A character has a state (what it does) and a substate (how it moves). The substate updates after the state, so the speed of the substate wins. The carrying state (`CharacterStateCarry`) sets a jog and never asks for the sprint. A passive can make a Helldiver sprint with a briefcase by asking for the substate after the state updates:

```lua
obsidian.hook("CharacterStateCarry", "update", function(original, unit, ctx, ...)
  original(unit, ctx, ...)
  local state = ctx.state
  if state.new_state or state.new_substate then return end        -- already on the way elsewhere
  if state.input.sprint and wants_to_run(state) then
    CharacterSubstateMachine.change_state(unit, ctx, CharacterSubstateSprint)
  end
end)
```

  Go back to `CharacterSubstateIdle` when `state.sprint_state == "done"`, and while dropping, aiming, firing, reloading or changing weapon. Measured with a black box in a mission: the same speed (6.04 and 6.05 m/s), stride rate and stamina use as a sprint with free hands. Seen on the machine of the player only.
- The body turns to `mover_state.movement` without an aim, but the input component overwrites that before the character reads it. To turn a Helldiver, write it into the state of the mover during the update of the state. The `set_movement` command moves only the feet.

## 6. Other players

- `handle_animation_updates` sends turning and speed events for a remote Helldiver only when they change, so a remote Helldiver who stands still keeps an emote played locally.
- Share the emote as short text through `api.lobby.share`, led by the mission seed (or `ship`), so a value from the last mission is ignored. Never send an event to a downed Helldiver.
- For an emote two players join: a prompt from the interactable system reaches about 1.35 m and doesn't show for someone behind the back of the player. The fire button also sets `input.aim`.

## 7. Traps

- Plain tables passed where the engine expects a vector crash the game with no report (`Quaternion.rotate`, positions from `api.world.placement`). Build a `Vector3` first.
- An access violation in the animation blender at RVA `0x2bf974` means a clip that isn't deployed was played, such as the clip of a mod that is off. Seen three times out of three. Check clip names when the mod is built.
- The extraction shuttle runs the landing from its unit script wherever it spawns, with an explosion that ends the game in menus. Skip `FlowCallbacks.explosion` there.
