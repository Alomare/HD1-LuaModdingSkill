# Testing in the running game

Offline tests settle logic. Hooks, frame order, drawing and engine behaviour need the game. For a question about data (a value, an argument, which unit is which, the order of calls), ask the running game through the Memory Bridge first (`memory-bridge.md`): no build, no restart. This is the harness pattern used for Heroic UI, Helldivers Arcade, Enhanced Visuals and a backend probe, and the checklist habits that came with it. Build the harness once per project, outside git (an `internal/testing` folder), and keep it out of the release.

## Contents

1. Protect the save and the mod library
2. A test mod that takes commands
3. Driving the game
4. Probes
5. Checklists for a person

## 1. Protect the save and the mod library

- Before a run: record hashes of the save files (local and Steam Cloud), then purge the mods the player has deployed.
- Deploy a throwaway library: the mod under test, Obsidian API, Obsidian Patches (skip intro and login make runs shorter) and the test mod.
- Mod save data and purchases from a run land in the `.obsidian` file beside the save of the player. Copy it before the run and put it back after.
- A stopped run leaves the lock, the test mods and the game behind. Give the harness a separate cleanup command, and check with a status call that the library of the player is deployed again.
- After a run: purge the throwaway library, redeploy the library the player had, and compare the save hashes. Every run should end with the saves identical.
- **Make the test mod a session mod that skips every save call.** Session scope makes Obsidian hold back Galactic War and leaderboard uploads while it runs, so a test mission sends nothing to the shared war.
- If a test needs the opposite (uploads to a local stub server), redirect the save too: `SaveManager.setup` can be pointed at a separate save name, which the game then writes instead of the real one.

## 2. A test mod that takes commands

The game loads no new code at runtime (`loadstring` of source or bytecode answers nothing), so a test mod can't take code by itself. The Memory Bridge of Obsidian API gets around that with an interpreter written in Lua (`memory-bridge.md`): use it for questions, and a test mod for scripted runs that drive the game. A test mod:

- The test mod reads a command file in the logs folder each frame and runs named commands: open a menu, win, start a mission, set god mode, run a probe.
- The mod is inert unless a config file written by the run script exists, and the script deletes it at the end. A forgotten test mod then does nothing.
- Log lines with fixed prefixes (`STATE`, `MISSION READY`) let the driver wait for a state instead of sleeping.
- A file such as `tour.god` in the logs folder can switch on invulnerability once a mission is ready.

## 3. Driving the game

- A small driver script launches the game, waits for log lines, sends keys and clicks, writes tour commands and takes screenshots. Steps read like `"wait:MISSION READY:90" cmd:win sleep:20 shot:score key:E`.
- Pass a mission seed in the environment to drop straight into a known mission (difficulty, faction and planet type are in the seed; see `game-modes.md` section 2).
- Take mouse coordinates in the 1920x1080 layout space and scale them by the UI scale setting.
- For visual changes, pause the mission and compare frames pixel by pixel ("2.7% of the picture changed by more than 8 levels"). Enhanced Visuals settled why an effect didn't show this way.
- Screenshots: the game has no screenshot call. Copy the window through the OS; exclusive fullscreen can return black, borderless works.
- Ending `helldivers.exe` between steps is fine; deploy needs the game closed.
- **Hold keys inside one step.** A driver that brings the game to the front between steps taps Alt, and that ends a sprint or a drag. Press, wait and release in one step, and log values each frame from a probe instead of taking a picture per step.
- Hover before clicking: a click right after the cursor jumps lands before the hover registers.
- The game stops updating when the window isn't in front. Wait for a log line, never for a fixed time.
- Practice missions (`api.mission.practice`) need no war and pay nothing. `api.effects.set("no_spawns", true)` and `("freeze", true)` keep them quiet. Objectives are random: look the wanted one up through `api.game.slaves("objective_carry_object")` and teleport there. Don't spawn objective objects by guessed names; that ended the game.
- Training missions have `is_training` set. Set it to false to test rewards, and back to true before the end screens, which save XP.

### Scenarios

For a mod with many screens, a scenario per topic (a script of 20 to 40 lines, one launch each) covers most of what a person would click through. Freedom Reloaded has eight of them. What made them reliable:

- Read the state through the Memory Bridge and compare it with what is wanted, then take a picture for the look. The bridge cuts an answer at 700 bytes: split long ones.
- Put the chosen entry of a menu where the test needs it through the bridge, then press the real key. That skips the walk through the menu and still runs the code of the key.
- Start from empty mod save data, and put the file of the player back at the end. Test the first launch too: nothing owned, no DLC (answer `{}` from `DlcSettings.get_combined_entitlements`), no other mod installed.
- `api.mission.abort()` goes to the end screens, and those wait for a key each. Press the select key until `api.game.on_ship()` is true. Without that the next step runs on a score screen.
- A harness with a flag such as "mission is ready" has to clear it when the mission ends. Otherwise the second mission of a session looks as if it never started, and the idle Helldiver dies.
- **Split screen without a second person:** the ViGEmBus driver gives Windows a virtual Xbox controller, and a small script can press its buttons. On the ship a new pad joins with A. `api.ui.open(name, { pad = n })` opens a menu for that pad. It gives the focus to that one pad only. For a screen all players share, such as the Loadout screen, call `api.game.state():show_menu("loadout", { mission_seed = seed })` without a pad, as the game does. Otherwise the second pad looks dead.
- **Friends without a second machine:** on the Loadout screen, give the screen a stand-in `parent` whose `players` hold made-up entries (`player_go` with `exists`, `owned`, `get`, `set`, `owner`), call `setup_loadout(i)` for them, and answer `api.lobby.shared` with what a friend would send. Send nonsense from one of them as well: a friend may have mods this machine lacks.
- The words of a mod in other languages: set `LocalizationManager.current_language` to `fr`, `es`, `bp`, `ru` or `chs`, and `obsidian.text` and `game_text` follow, while the texts of the game stay as they are. Don't call `LocalizationManager:switch_language(code)` in a running game: it unloads the texts in use and the game closes (0xC0000005 at 0x15d379). The game chooses its language at launch only. The UI scale is `SaveManager:set("ui_scale", 0.7)`, read when a menu opens.
- **Give every wait a deadline.** A timer in the harness closes the game after five minutes whatever the scenario waits for, and the clean-up still runs. Queue several scenarios in one script with the input from `/dev/null` and a line of output per finished run. A queue without that once stood still for an hour.
- Run the mod together with every other mod of the author, and read the loader log for errors and `obsidian.profiler` for the cost on each screen.

## 4. Probes

- A probe is a named function shipped inside the test mod and run with a command (`cmd:probe orbs`). It answers one question: spawn candidate units, read a value, call an engine function once.
- Probe a risky engine call alone before building on it. Several probes stopped the game (an unloaded unit, an objective spawned on the wrong biome, an engine call with wrong arguments); finding that in a probe costs one restart.
- Compare with the vanilla case in the same run (the same sprint with free hands, the same frame without the mod). A number alone doesn't show whether an oddity comes from the mod or from the test.
- Functions made through the Memory Bridge aren't real functions of the game VM. Code that checks `type(fn)` or stores listeners needs an offline test instead.
- `inventory` is a component: read it with `EntityAux.state_master(unit, "inventory")`. `state_master_interface` fails for it.
- Write down what each probe found, with the date and build, and mark it checked. Facts from reading the scripts alone stay **(inferred)** until a probe or a person confirms them.

## 5. Checklists for a person

Scripts can't judge feel, sound, timing with a second player, or how a change looks. A test that needs a certain objective, several held keys and a clear path is also faster by hand: a person does in a minute what takes a script several launches. Hand those over with a short list:

- Most likely failures first.
- One line per check, with what to look for ("a pod with 0.01 still lands").
- Separate solo checks from checks that need a second player or a second controller.
- Ask them to note what was just pressed if the game drops off the network mid-mission: that is the tamper check, and a code path wrote a protected value.
- Record each result under the item (PASS, or what happened), and list what is still untested in the testing doc for the mod: gamepads, other aspect ratios, other languages, a lobby.
