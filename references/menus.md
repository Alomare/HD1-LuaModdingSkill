# Menus: new tabs, new slots and redrawn screens

Learned with Freedom Reloaded, which adds two tabs to the Armory and redraws the cards of the Loadout screen. Seen in the game unless a line says otherwise.

## Contents

1. Which gui a screen draws with
2. A new tab in the Armory
3. New slots on the Loadout screen
4. Running a screen without opening it
5. Icons
6. Checking the result
7. A window and a prompt on the ship
8. Questions, typing and the clipboard in a menu

## 1. Which gui a screen draws with

| | `GuiManager` (`self.parent.gui_manager`) | `HdGui` (`self.hd_gui[i]`) |
|---|---|---|
| Used by | Armory, title bars, most menus | Loadout cards, HUD, news |
| Picture | `draw_texture(name, pos, size, "color", c, "uv", { a, b })` | `image(name, pos, size, c, uv0, uv1)` |
| Text | `draw_text(s, pos, "color", c, "font_size", n, "font_name", class)` | `set_current_font(name)`, then `text(s, pos, c)` |
| A rectangle is placed by | its middle, inside a centred layout | its lower left corner |

- Both load `menu/menu`, `hud/hud` and `fonts/fonts` on the ship, so an icon of the Loadout screen can be drawn in the Armory and the other way round. `StateMenu` lists what `GuiManager` gets.
- A name that is in none of the listed materials can end the game past any `pcall`.
- Only materials given to `set_clippable_materials` are cut by a clip region. Add yours to that list, or cut the picture by its `uv`.
- `selectionbox_outline_01` is a filled picture with a bright edge. Draw it behind the tile, or it covers what is on it. `selectionbox_01` is made to lie under words and icons.
- `listbox_01` is the box the game has behind the rows of lists and most tiles. The Armory draws it at full strength or with an alpha of 120. A rectangle in a color of your choice next to it looks foreign.
- Positions are rounded to whole pixels, so rows that touch, or lie 2 units apart, get dark lines of uneven thickness between them. Draw one box behind the whole list and only the selection per row, or leave gaps of 4 units and more.
- To change one call of the game for a while, such as `draw_texture`, pass the arguments on with `...`. The game calls it with 3 arguments in places, and a `nil` in place of a missing one stops the draw with an error.
- The blink comes from the parent: `self.parent.selection_blink` and `selection_outline_blink`. Use both as the game does: `Color(200 - 80 * blink, ...)` and `Color(255 - 120 * outline_blink, ...)`.
- The Loadout screen has two selection styles. The loadout buttons and the stratagem icons get the pulsing outline, everything else (weapons, perks, rows of a list, Confirm) gets the pulsing tint of `selectionbox_01`. Under the mouse it is `selectionbox_mouseover_01` with an alpha of `100 - 40 * blink`.
- The icons of that screen are not one color: weapons are a flat 198 grey, helmets, armor and capes are 255 white, sidearms and perks of the DLC lie between 206 and 255. Side by side the difference shows. Tint the lighter ones by 198 divided by the brightness of the picture.

## 2. A new tab in the Armory

`MenuScreenArmory.on_enter` gives its list of tabs to `MenuScreenBase.register_substates`. Wrap that, test `self.name == "menu_screen_armory"`, and insert `{ id =, name = <localization key>, state = <object> }`.

- The object is of a class made with `class("MyTab", "MenuScreenBase")`, with `init(self, parent)`, `on_enter(params)`, `update(dt, z)`, `on_exit(to)` and `handle_input(input)`.
- The Armory opens on the first tab of the list. A tab at index 1 is what every player sees first, so it has to be quick to open and safe to fail.
- Run the drawing and the input in `pcall`. After an error leave the tab empty with Back working, and stop adding it after a few failures.
- `on_exit(to)` followed by `on_enter` also happens when the open tab is clicked again. Keep the preview in that case.
- The list screens of the game scroll by `scroll_index` only with the mouse. On a controller the chosen row decides what is in view, so anything that hides rows outside the view has to go by that.
- `params.user_pad_number` says whose Armory it is. With a second player on the computer it is not the main one.
- The Armory writes the save when it closes only if the look or the research samples changed. For anything else call `SaveDataHelper:user_save(user_id)`.
- Two tabs can share one class body: copy the methods of the first class to the second, and keep what is particular to each in a few functions.

## 3. New slots on the Loadout screen

`MenuScreenLoadout.setup_loadout(self, i)` makes `self.option_menus[i]`, the table `m` of a card. `m.loadout_menu` is a list: perk, primary weapon, four stratagems, the button. `m.available_items[type].groups` holds what each type offers.

- Give new entries keys with a fraction, such as `m.loadout_menu[2.5]`. The loops of the game use `ipairs`, so they never reach them, while selection, picks and lists work by key and take them as they are.
- Set `up_index`, `down_index`, `left_index` and `right_index` on every entry, also on those of the game next to a new one.
- `m.current_selection_index` goes over the network as a whole number. Put a whole number there before `update` sends it, and yours back after.
- A list opened with the mouse keeps the old cursor index, which has no row in the new list. Clear `m.current_selection_index_cursor` when a list opens.
- `handle_input` of the game goes to entry 1 after some actions. With tabs on the card, bring the selection back to the open tab after each frame of input.
- The random loadout is number 4 and locks the selection on the button.
- Another machine only sends the picks the game knows. Share the rest through `api.lobby.share`, and have a default for players without the mod.
- The game always opens on loadout 1.
- The items of the game have a numeric `id` for stratagems. Compare and save them by `name`.
- For more than three loadouts, keep them in a save of the mod and hand the one in use to the game as loadout 1.

Things a card can show can change per loadout too. A look per loadout means writing `customization` in the save and sending `set_customization` to the avatar on the ship. Other players see that as an ordinary change of clothes, with or without the mod.

## 4. Running a screen without opening it

The Armory tab needs the same data as the Loadout screen. Call the functions of that screen on a stand-in:

```lua
local screen = setmetatable({ of_my_mod = true, option_menus = {}, parent = { players = { player } } }, { __index = MenuScreenLoadout })
MenuScreenLoadout.setup_loadout(screen, 1)
```

- `player` is `{ pad_number =, player_go = }`, with a `player_go` whose `get` reads the real one and whose `set` does nothing. `setup_loadout` resets `loadout_done` through it.
- Hooks on that class run too. Mark the stand-in with a field, and let your hooks check it.
- `new_unlocks` and `loadouts` are the tables of the save, not copies.

## 5. Icons

- Weapons are drawn 128 x 56 and perks 232 x 60. Stratagems are square and fill their picture.
- The drawing inside an icon is off its middle: by a tenth of the width for the pistol and several shotguns. Centre by the drawing: find the box of the pixels with alpha in the texture, once, offline, and move the picture by the difference. Freedom Reloaded has a script that writes the table (`tools/build_icon_boxes.py`).
- Perks that stand for a sidearm have an icon that fills more of its picture than a weapon icon. At 65 percent they match the pistol.
- An icon from an SVG: render it at 512, keep only the alpha, crop it to the drawing, fit it in 128 x 128 and fill it with 198 grey. Look at it at 28 to 34 pixels before the game does: shapes with several small parts turn to dots, two or three large ones read. Keep the author and the license of the icon in a file that ships with the mod.
- `hud/hud` and `menu/menu` are material files with one record per icon: the first 32 bits are the upper half of the murmur64 of its name, and words 6 and 7 the hash of its texture.

## 6. Checking the result

- Keep the layout in one table and test it offline: no tile over another, all inside the panel, every tile reached with the arrows.
- Compare a screenshot with one of the game taken at the same UI scale.
- A screenshot can catch a frame before the gui is drawn: the ship without a menu, or half of one. Take it again before looking for a bug.
- To make room for words under the model of a `PreviewWindow`, shrink the picture towards the top with the camera. With `share` the part of the height that stays and `half = math.tan(fov / 2)`: set the field of view to `2 * math.atan(half / share)`, and move the camera down by `(1 - share) / share * half` times the distance to the model. It works for every angle and zoom.
- For a full body in a preview use a stance with the weapon held low. Aimed at the camera, a rifle hides the chest and leaves the frame.

## 7. A window and a prompt on the ship

Checked with a second player on a controller, for a window that opens beside one of the crew.

**The window.** A class made with `class("my_window", "MenuScreenBase")` opens like a menu of the game: put an instance in `StateMenu.screens[name]`, call `state_menu:show_menu(name, { user_pad_number = pad })`, and close it with `self.parent:pop_menu()`. Keys, mouse, controller, sounds and the frozen Helldiver come with it.

**The prompt.** Draw it with the function the game uses for people and terminals, from any place that has the HUD: `hud:draw_interactable_final(state, gui, text, alpha, position, 0, nil, nil, highlighted, nil, nil, dt, "pad" .. n)`.

- It shows the icon of the right key or button without further work.
- Set `hud.cross_string = nil` before and after the call, or text of the prompt before it stays.
- Keep one `state` table per prompt.
- Read the key itself from the masters of the `InputComponent`: `state.output_table.interact`, with `state.pad_number` for who pressed it.
- Stay away while the player has something else to interact with (`interactor` state, `interactable_unit`), and put the spot a step away from the crew member, or one key press starts both.

**Tabs on a terminal of the ship.** The encyclopedia terminal opens `screens.encyclopedia` of the ship's state. Put a screen of the mod there, with tabs like the Armory, and make the screen of the game its first tab. Do it from a hook on `StateMenu.show_menu`, and keep the screen of the game if anything fails. The label over the terminal is drawn by `InteractableMenuScreenComponent.draw_ui`.

**Fonts.** The game only has bitmap fonts: Insignia for titles (96 px) and Handel Gothic for text (33 px). Outlines can be traced from the title font cleanly. The text font is too small for clean large letters.

## 8. Questions, typing and the clipboard in a menu

Checked in a tab of the Armory.

**A yes or no question.** `self.dialog = MenuScreenConfirmationDialog(parent)`, then `self.dialog:on_enter({ confirmation_text =, callback_object = self, callback_params =, selected_option = 2, background_alpha = 0.9 })`. The answer comes to `self:on_dialog_confirmation(yes, params)`. Option 2 is No, the safe one to start on.

**Typing.** `Keyboard.keystrokes()` lists what was typed since the last frame, as text, with `Keyboard.ENTER`, `ESCAPE` and `BACKSPACE` as numbers. Read it once per frame in `handle_input`, and return true from there while the player types, or letters such as Q and E change the tab.

- Backspace has to take a whole UTF-8 character: `text:gsub("[^\128-\191][\128-\191]*$", "")`.
- Leave out control characters and `|`, which starts a format code in the text of the game.
- The game has no keyboard on the screen, so a controller alone can't type. `api.ui.keyboard` of the Obsidian API (after 1.65.0) draws one and takes the buttons of the controller. Without it, let the buttons end the typing.

**Clipboard.** `Application.set_clipboard_text(text)` and `Application.clipboard_text()` work in the retail game. Wrap both in `pcall`: the clipboard may hold a picture or be in use.

**Codes to share.** Give the items a fixed list with numbers in the code and never change the order after a release. Put items of other mods in by a hash of the id, and a check character at the end, so a typing mistake is not taken for another loadout.
