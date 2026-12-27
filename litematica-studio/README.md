# Litematica Studio

Claude plugin to create, touch up and check `.litematic` files (Minecraft Java, Litematica mod).

## Installation
In Claude Code:

```
/plugin marketplace add alexandrelrl/Claude-Litematics-Minecraft
/plugin install litematica-studio@claude-litematics
```

## What it changes
- **Claude sees what it builds.** Each version produces a sheet of images (two angles, facades, plan, night) that it examines before correcting, with the textures of the Minecraft installed on your PC (plain colors if there is none).
- **Your request becomes a check.** Dimensions, required elements, forbidden blocks and symmetry are verified by the code at every save.
- **No invented block.** Names and properties come from the official registries of Minecraft 1.21.3 to 26.3.
- **It sees your world.** With Minecraft open and the Litematica AI Builder mod installed, Claude looks for a place ("my cactus farm"), copies the terrain and builds around it, at the right coordinates.
- **A single file, every version.** A new version replaces the old one in Litematica; the old one can be recovered.
- **Changes without damage.** A comparison reports every block changed outside the requested area.

## Usage
Just ask, for example:
- "Make me a medieval inn, 21 by 15, with a stable, for 1.21.11"
- "Improve this tower: keep the interior, redo the facades" (with the `.litematic` file)
- "Create a cyberpunk tower around my cactus farm" (game open, with Litematica AI Builder)
- "Go back to the previous version"
- "Unload everything and show the inn" or "delete house.litematic" (game open, with Litematica AI Builder)
- "Turn this logo into pixel art 64 blocks wide, concrete only"
- "Convert this GLB model into a statue 60 blocks high"

To call it explicitly in the Code tab: `/litematica-studio:litematica`.

## Requirements
Python 3.9 or newer, nothing else to install. The Claude chat must have code execution enabled.

## Limits
The plugin checks the file, the blocks and their connections, but does not run the game. Redstone mechanisms have to be tested in a world.
