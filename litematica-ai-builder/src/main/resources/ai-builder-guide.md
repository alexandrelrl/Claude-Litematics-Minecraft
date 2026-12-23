# Litematica AI Builder

Talk to Claude from the Minecraft chat with `/claude`, and have it generate litematics. The engine of the Litematica Studio plugin is built in: Claude looks at the render of its build and corrects it before giving it to you.

Claude answers in the language you write in.

## What you need

- Windows 10 or 11
- Minecraft Java **1.20 to 26.4** with Fabric Loader 0.18 or newer
- Claude Code, with a paid Claude plan or an API account
- Litematica and MaLiLib for the same version of Minecraft (optional, but required to see builds as holograms)
- Python 3.9 or newer (optional, but required for detailed builds). The mod can download it for you

Fabric API is not required. The plugin does not have to be installed in Claude.

## Installation

### 1. The mod

Put the `litematica-ai-builder` file made for your version of Minecraft in the `mods` folder of your profile, with Litematica and MaLiLib. Remove the old version if there is one: your constructions and their history are kept.

The mod has its own version number. The end of the file's name gives the version of Minecraft it is made for.

### 2. Claude Code

Open PowerShell (Start menu, type "PowerShell") and run:

```powershell
irm https://claude.ai/install.ps1 | iex
```

The download is larger than 300 MB. The window may seem frozen: leave it open until the final message.

### 3. Signing in

In PowerShell, run:

```powershell
& "$env:USERPROFILE\.local\bin\claude.exe"
```

Follow the instructions to sign in to your Claude account. You only do this once.

### 4. Python

If Python is not already installed, type `/claude setup` in game and click "Install Python (13 MB)", or type `/claude setup python`. The mod downloads the official portable version from python.org, checks it and puts it in `config/claudecraft/python`. It installs nothing else on your PC: to remove it, delete this folder.

If you prefer to install Python yourself, run in PowerShell:

```powershell
winget install Python.Python.3.13 --scope user
```

The mod uses the Python of your PC when there is one, and its own otherwise.

Without Python, the mod works in simple mode: Claude describes the build without seeing it.

### 5. The test

In game, type `/claude hello`. You do not need to restart Minecraft after installing Claude Code or Python.

## The chat menu

Press **J** in game, or type `/claude menu`. It is the same conversation as with `/claude`, in a window:

- **Long messages**: no length limit. Enter sends, Shift+Enter starts a new line. A message being written is kept when you close the menu.
- **Pictures and 3D models**: click "Add files..." or drop them on the window, up to 8 per message. Pictures: PNG, JPG, GIF, BMP. 3D models: OBJ, STL, GLB, glTF (they need Python). Claude looks at them, analyzes them and can reproduce them in blocks. Without a text, the message asks to reproduce them.
- **3D previews**: Claude shows its build in 3D, with the textures of the game. Drag to turn it, click it to enlarge it. In large: right-drag to move, wheel to zoom.
- **Conversations**: each one has its tab on the left. "+ New conversation" starts one, a click on a tab goes back to it, and its "x", clicked twice, deletes it for good. In a small window, the "Chats" button shows this list over the messages. You can leave a conversation while Claude is working in it, for a new one or an old one: Claude goes on, its answer is waiting in its tab, marked "new". It answers one request at a time, and the conversation where it works can only be deleted once it has finished, or after "Stop". They are kept when you close the game, without their pictures and 3D previews. Deleting one also deletes what Claude Code kept of it on your PC, but not your constructions.
- **Progress**: what Claude is doing stays on one line under the messages, and goes away when the preview or the litematic is ready. The dashboard gives the details.
- **Preview first**: when it is on, Claude shows each build and creates nothing until you click "Create the hologram" or approve it in words. It also applies to `/claude`: the "Open" button in the chat shows the preview. When it is off, the hologram appears straight away.

To change the key: Options, Controls, Key Binds, "Claude chat menu" in the Miscellaneous category.

In the previews, chests, beds, signs, banners and heads are drawn as plain boxes.

## Commands

| Command | Effect |
|---|---|
| `/claude <request>` | talk to Claude or ask for a build |
| `/claude help` | list of commands |
| `/claude menu` | open the chat menu |
| `/claude preview [name]` | see a construction in 3D |
| `/claude setup` | installation steps, with commands to copy in one click |
| `/claude setup python` | download Python into the mod's folder, if your PC does not have it |
| `/claude new` | start a new conversation; the others stay in the chat menu |
| `/claude stop` | cancel the request in progress |
| `/claude settings` | choose the model, the effort and the world access in one click |
| `/claude model <name>` | change the model: `auto`, `fable`, `opus`, `sonnet`, `haiku`, `default` or a full name. Depending on your plan, `fable` may require usage credits |
| `/claude effort <level>` | change the effort: `low`, `medium`, `high`, `xhigh`, `max` or `default` |
| `/claude world <yes or no>` | let Claude see the blocks loaded around you, or not |
| `/claude popup <mode>` | progress over the game: `detailed`, `compact`, `bar` or `off` |
| `/claude trials` | let Claude try its farms and circuits in a test server, or not |
| `/claude versions [name]` | versions of a construction, with a button to go back to each |
| `/claude revert [name] [number]` | put back the previous version, or another one |
| `/claude recover [number]` | undo the last deletion of files, or another one |

The French commands of the first versions (`/claude reglages`, `/claude revenir`...) still work.

Examples:

- `/claude build a medieval tower 20 blocks high`
- `/claude create a cyberpunk tower around the cactus farm`
- `/claude add a bridge between here and the house`
- `/claude redo the roof in spruce`
- `/claude put the previous version back`
- `/claude improve the facades of my file inn.litematic`
- `/claude turn logo.png into pixel art 64 blocks wide`
- `/claude how do I brew a potion of strength?`

## Builds

- Each construction has a single file, `claude_<name>.litematic`, in Litematica's `schematics` folder.
- When you mention a place, Claude looks for it among the loaded blocks, studies the terrain and puts the hologram exactly there. Stay close enough: it cannot see what your game has not loaded.
- Otherwise, the hologram appears in front of you. To move or remove it, ask Claude or open the Litematica menu (M key).
- Claude does not place or break any block: it only creates holograms. On a server, ores are hidden from it.
- Before delivering, Claude checks its blocks, your dimensions and the requested elements, then examines images of the result.
- It can start from a litematic of your `schematics` folder. The original is not changed.
- To convert a picture or a 3D model (PNG, JPG, OBJ, STL, GLB), add it to a message in the chat menu, or drop the file into `config/claudecraft/images`.
- Its scripts and check images stay in `config/claudecraft/workshop`.
- For redstone, farms and duplications, Claude works out the mechanism, searches the Internet for what it is not sure of, designs the machine and computes its ceiling. If you turn trials on, it then runs it in a test server, looks for what fails and improves it: see below. Otherwise, try the machine in a creative world before building it in survival.

## Dashboard

While Claude works on a build, the menu (J) shows a dashboard beside the conversation: the progress, the current step, the time, the model turning in 3D, its size, the best rate measured, the number of trials, versions and web pages, and the share of your Claude plan already used over 5 hours and over the week.

- The "Dashboard" button of the menu hides or shows it, even before the first build. In a narrow window, the progress stays in the title bar only.
- `/claude popup detailed`, `compact` or `bar` also shows the progress over the game, outside the menu. With the game's chat open, the minus and plus buttons reduce and open it.
- `/claude popup off`, the default, hides it.

## Trials in game

`/claude trials` lets Claude run its farms and circuits before delivering them. It starts the official Minecraft server on your PC, in an empty world that is thrown away, with a simulated player if needed. Only your PC can reach it, and your own worlds are never touched.

- You must accept the Minecraft EULA, with the button of `/claude trials`. `/claude trials off` turns trials off.
- Trials always run in Minecraft 1.21.11, whatever version you play: Claude tells you when yours may behave differently. Before 1.20.5, the game comes with a Java that is too old to run them.
- The first trial downloads the server from Mojang (about 60 MB) into `config/claudecraft/trials`.
- Each trial lasts one to three minutes at most and uses the processor. Up to three variants run together, with up to 1 GB of memory each.
- The measured rate is that of an empty world: with unlit caves around, a mob farm gives less.
- A new farm can take 10 to 50 minutes, and uses more of your Claude plan than a building.

## Choice of model and effort

- By default (`auto`), Claude chooses the model for each creation, and the chat shows its choice:

| Request | Model |
|---|---|
| replacing a block, basic shape, return to a version | `haiku` |
| small build, touch-up, pixel art | `sonnet` |
| detailed building, build adapted to your world, very large project, farm or circuit | `opus` |

- Claude never chooses the effort: it is `medium` until you change it, for every request.
- To impose them once, say so in the request: `/claude build a well with opus, effort high`. You can impose one without the other.
- To impose them on every request: `/claude model opus`, `/claude effort high`. `/claude model auto` gives the choice of the model back to Claude.
- An imposed model is never replaced. If a model chosen automatically is not available on your account, Claude carries on with your account's model.
- `fable` is never chosen automatically. A plain question uses your account's model.
- This choice is one more short request to Claude (`haiku`), which adds a few seconds. It does not happen if you impose the model.

## Files and holograms

Claude also manages your litematics, its own as well as yours. For example:

- `/claude load inn` or `/claude show the inn where I am looking`
- `/claude rotate the tower by 90 degrees`
- `/claude unload everything`
- `/claude delete house.litematic`

Before any deletion, the game shows a popup with the list of files and two buttons, Yes and No. Escape, or no answer within about two minutes, means No. If you are in a chest or typing, the popup waits for you to close the screen.

A deleted file leaves Litematica and goes to `config/claudecraft/trash`. The "Undo" button in the chat, `/claude recover` or a simple request brings it back, with its hologram if the game has not been closed. The mod never empties this trash: do it yourself if you want to free some space. Claude touches nothing outside the `schematics` folder.

## Versions

- When a construction changes, its old hologram is removed, its file is replaced, and the new one takes the same place, rotation and mirror.
- The old version goes to the history, in `config/claudecraft/workshop/<name>/versions`, outside Litematica's list.
- `/claude revert` puts it back, with its script: the next requests start from it. More recent versions remain available.
- If you edit the file `claude_<name>.litematic` yourself, your edits become a separate version, and Claude starts from them.
- The numbered files of the first versions of the mod (`claude_house_2.litematic`...) join the history at the next change of their construction.

## Settings

In game: `/claude settings`. A change applies from the next request on. Everything is also in `config/claudecraft.json`, read when the game starts:

| Setting | Role |
|---|---|
| `claudePath` | path of `claude.exe`; empty = automatic search |
| `pythonPath` | path of `python.exe` to use first; empty = automatic search |
| `model` | `auto` or empty = chosen for each creation; `default` = your account's; otherwise, the model to always use |
| `effort` | effort of every request, `medium` at first; `default` = the default one of Claude Code |
| `worldAccess` | `true` = Claude can see the loaded blocks and your position |
| `popup` | progress over the game: `detailed`, `compact`, `bar` or `off` |
| `autoPlace` | `true` = show the hologram automatically |
| `previewFirst` | `true` = show a 3D preview and wait for your approval |

## Common problems

**"Claude Code was not found"**
The installation is not finished. Do step 2 again and leave the window open until the end. If Claude Code is installed elsewhere, give its path in `claudePath`, with `/` instead of `\`.

**"Claude Code is not signed in"**
Do step 3 again.

**The answer takes a long time**
Claude makes several attempts: a build can take several minutes, and the chat tells you what it is doing. After 60 minutes, the request is abandoned. `/claude stop` cancels it earlier.

**"Python was not found"**
Do step 4 again: `/claude setup python` is enough. If Python is installed elsewhere, give its path in `pythonPath`, with `/` instead of `\`.

**"Unknown elements ignored"** (simple mode)
Claude used a block or a property that does not exist in your version of Minecraft. The rest of the build is generated normally.

**`/claude` is an unknown command**
The mod is not loaded. Check that it is in the `mods` folder of the right profile and that the end of its name is your version of Minecraft, and that the game runs with Fabric.

## Privacy and usage

- Claude receives the text you write after `/claude` or in the menu, and the files you add to it, not the rest of the chat. The mod keeps a copy of these files in `config/claudecraft/images`; delete them whenever you want. The text of your conversations is saved in `config/claudecraft/conversations`, and Claude Code keeps its own copy in `.claude/projects`, in your user folder: deleting a conversation from the menu removes both. If world access is on, it also receives your position, the block you are aiming at and, when it needs them, the blocks of the place concerned. Not the content of chests, nor signs, nor other players. `/claude world no` turns all of this off. Other players see neither your requests nor the answers.
- From the game, Claude only has the mod's building tools. It can read, load, unload and delete your litematics (with a trash), read the files of `config/claudecraft/images`, and write to `config/claudecraft/workshop`. It has no terminal and no access to your other files. It can also search and read pages on the Internet.
- To read the world and manage your litematics, the mod opens an access reserved for your PC and protected by a token (`config/claudecraft/bridge.json`). It cannot be used to change the world and disappears when the game closes.
- To build, Claude writes small Python scripts that the mod runs on your PC. They are checked before running and have no access to the Internet, to other programs or to other folders. This protection is serious, but it is not complete isolation.
- Each request counts towards the usage of your Claude account. A detailed build uses much more than a plain question.
