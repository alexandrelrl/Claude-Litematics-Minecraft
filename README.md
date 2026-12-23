# Claude Litematics for Minecraft

An **AI schematic generator for Minecraft**: describe a build in the in-game chat, and Claude turns it into a **litematic** that the [Litematica](https://github.com/maruohon/litematica) mod shows as a hologram in your world. It goes from text to litematic, and also from a picture or a 3D model (OBJ, STL, GLB) to litematic. A litematic (`.litematic` file) is also called a Litematica schematic.

**[Download the mod](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/releases/latest)** · [Install it](#installing-the-mod) · [Use the plugin without the mod](#installing-the-plugin)

**You need**: Windows 10 or 11, Minecraft Java 1.20 to 26.4 with Fabric, and Claude Code with a paid Claude plan or an API account. Free and open source (MIT).

[![Demo: a dragon is asked for in the chat, previewed in 3D, shown as a hologram, then built block by block](docs/media/demo.webp)](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/raw/main/docs/media/demo.mp4)

| | | | |
|---|---|---|---|
| ![Dragon coiled around a ruined castle on a floating island](docs/media/dragon.jpg) | ![Shibuya crossing at night](docs/media/shibuya.jpg) | ![Statue of Liberty at sunset](docs/media/statue-of-liberty.jpg) | ![Giant Christmas tree made from a picture](docs/media/christmas-tree.jpg) |
| Dragon from one sentence, 520,310 blocks | Shibuya crossing, 248,514 blocks | Statue of Liberty, 67,648 blocks | Christmas tree from a picture, 197,161 blocks |

This repository contains two projects, each usable without the other:

| Folder | What | Where it is used |
|---|---|---|
| [`litematica-ai-builder`](litematica-ai-builder) | **Litematica AI Builder 1.11.0**, a client-side Fabric mod for Minecraft Java 1.20 to 26.4 | in game, with `/claude` or the chat menu |
| [`litematica-studio`](litematica-studio) | **Litematica Studio 1.6.0**, a Claude plugin with the building engine | in the Claude app |

The mod has its own version number, and one file per version of Minecraft: see [which file to take](#which-file-to-take).

## What it does

- **Builds as holograms**: Claude writes the build, looks at images of the result and corrects it before delivering. It does not place or break any block.
- **Chat menu** (J key, can be changed): long messages, pictures and 3D models to reproduce, and a 3D preview you can turn before anything is created.
- **Farms, circuits and duplications**: Claude works out the mechanism, tries the machine in a private test server if you allow it, measures its rate and improves it, as far as the game allows.
- **Dashboard**: in the menu, the step, the time and the best rate, with the machine turning in 3D.
- **Several conversations**: one tab each in the menu, to create, reopen and delete them. They are kept when the game closes.
- **Adapted to the place**: it looks for the spot you mention among the loaded blocks and builds around it.
- **Versions**: a change replaces the old hologram, and you can go back.
- **Litematic management**: load, move, unload, delete. Each deletion asks for your confirmation in a popup and goes through a trash.
- **Model**: chosen automatically for each request, or imposed by you. The effort is yours to set.
- **Pictures and 3D models**: pixel art, and conversion of OBJ, STL or GLB files into blocks.

Claude answers in the language you write in.

## Installing the mod

You need:

- Windows 10 or 11, and Minecraft Java 1.20 to 26.4 with Fabric Loader 0.18 or newer
- Claude Code, signed in to your account (paid Claude plan or API account)
- Litematica and MaLiLib for the same version of Minecraft, to see the holograms

Python, used for detailed builds and 3D models, does not have to be installed first: if your PC does not have it, `/claude setup` downloads it in one click (13 MB, in the mod's folder only).

1. Download [the file of your version of Minecraft](#which-file-to-take) from the [latest release](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/releases/latest), or compile it (see below).
2. Put it in the `mods` folder of your profile, in place of any older version.
3. In game, type `/claude setup`, then `/claude hello`.

The [full guide](litematica-ai-builder/src/main/resources/ai-builder-guide.md) covers the steps, the commands, the settings and privacy.

### Which file to take

The end of the name gives the version of Minecraft.

| Minecraft | File |
|---|---|
| 26.4, 26.4.1 | `litematica-ai-builder-1.11.0+mc26.4.1.jar` |
| 26.3 | `litematica-ai-builder-1.11.0+mc26.3.jar` |
| 26.2 | `litematica-ai-builder-1.11.0+mc26.2.jar` |
| 26.1 to 26.1.2 | `litematica-ai-builder-1.11.0+mc26.1.2.jar` |
| 1.21.11 | `litematica-ai-builder-1.11.0+mc1.21.11.jar` |
| 1.21.9, 1.21.10 | `litematica-ai-builder-1.11.0+mc1.21.10.jar` |
| 1.21.6 to 1.21.8 | `litematica-ai-builder-1.11.0+mc1.21.8.jar` |
| 1.21.5 | `litematica-ai-builder-1.11.0+mc1.21.5.jar` |
| 1.21.4 | `litematica-ai-builder-1.11.0+mc1.21.4.jar` |
| 1.21.2, 1.21.3 | `litematica-ai-builder-1.11.0+mc1.21.3.jar` |
| 1.21, 1.21.1 | `litematica-ai-builder-1.11.0+mc1.21.1.jar` |
| 1.20.5, 1.20.6 | `litematica-ai-builder-1.11.0+mc1.20.6.jar` |
| 1.20.3, 1.20.4 | `litematica-ai-builder-1.11.0+mc1.20.4.jar` |
| 1.20.2 | `litematica-ai-builder-1.11.0+mc1.20.2.jar` |
| 1.20, 1.20.1 | `litematica-ai-builder-1.11.0+mc1.20.1.jar` |

Versions before 1.20 are not supported.

## Installing the plugin

The plugin creates `.litematic` files without the mod and without opening the game. It needs Python 3.9 or newer. In Claude Code, type these two commands:

```
/plugin marketplace add alexandrelrl/Claude-Litematics-Minecraft
/plugin install litematica-studio@claude-litematics
```

Then ask for a build, for example "Make me a medieval inn, 21 by 15, with a stable, for 1.21.11".

See also [its presentation](litematica-studio/README.md).

## Compiling the mod

The script needs a Java 17 or newer to start: the one of the Minecraft launcher is enough. Gradle then downloads the rest by itself, about 5 GB the first time.

```powershell
powershell -ExecutionPolicy Bypass -File litematica-ai-builder\build.ps1
```

This makes the files of every version in `litematica-ai-builder\build\jars`. For only one, add it at the end: `build.ps1 1.21.11`. The shared engine is edited in `litematica-studio`: it is added to the mod at each compilation.

[Adding a version of Minecraft](litematica-ai-builder/UPDATING.md) explains what to do when a new one comes out.

## License

[MIT](LICENSE). Independent project, not affiliated with Anthropic, Mojang or Microsoft.
