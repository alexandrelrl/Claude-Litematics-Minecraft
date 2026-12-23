# Claude Litematics for Minecraft

An **AI schematic generator for Minecraft**: describe a build in the in-game chat, and Claude turns it into a **litematic** that the [Litematica](https://github.com/maruohon/litematica) mod shows as a hologram in your world. It goes from text to litematic, and also from a picture or a 3D model (OBJ, STL, GLB) to litematic. A litematic (`.litematic` file) is also called a Litematica schematic.

**[Download the mod](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/releases/latest)** · [Install it](#installing-the-mod) · [Use the plugin without the mod](#installing-the-plugin)

**You need**: Windows 10 or 11, Minecraft Java 1.21.11 with Fabric, and Claude Code with a paid Claude plan or an API account. Free and open source (MIT).

> `/claude create a cyberpunk tower around the cactus farm`

[![Demo: a dragon is asked for in the chat, previewed in 3D, shown as a hologram, then built block by block](docs/media/demo.webp)](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/raw/main/docs/media/demo.mp4)

[Download the full video](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/raw/main/docs/media/demo.mp4) (47 s, 60 fps). The mod makes the holograms; the blocks were placed separately for the video.

| | | | |
|---|---|---|---|
| ![Dragon coiled around a ruined castle on a floating island](docs/media/dragon.jpg) | ![Shibuya crossing at night](docs/media/shibuya.jpg) | ![Statue of Liberty at sunset](docs/media/statue-of-liberty.jpg) | ![Giant Christmas tree made from a picture](docs/media/christmas-tree.jpg) |
| Dragon from one sentence, 520,310 blocks | Shibuya crossing, 248,514 blocks | Statue of Liberty, 67,648 blocks | Christmas tree from a picture, 197,161 blocks |

This repository contains two projects, each usable without the other:

| Folder | What | Where it is used |
|---|---|---|
| [`litematica-ai-builder`](litematica-ai-builder) | **Litematica AI Builder 1.9.1**, a client-side Fabric mod for Minecraft Java 1.21.11 | in game, with `/claude` or the chat menu |
| [`litematica-studio`](litematica-studio) | **Litematica Studio 1.5.1**, a Claude plugin with the building engine | in the Claude app |

The mod has its own version number. This one is made for Minecraft 1.21.11.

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

You need Fabric Loader 0.18 or newer, Claude Code signed in to your account, and Python 3.9 or newer for detailed builds and 3D models. Litematica and MaLiLib are used to see the holograms.

1. Download `litematica-ai-builder-1.9.1.jar` from the [latest release](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/releases/latest), or compile it (see below).
2. Put `litematica-ai-builder-1.9.1.jar` in the `mods` folder of your profile, in place of any older version.
3. In game, type `/claude setup`, then `/claude hello`.

The [full guide](litematica-ai-builder/resources/ai-builder-guide.md) covers the steps, the commands, the settings and privacy.

## Installing the plugin

The plugin creates `.litematic` files without the mod and without opening the game. It needs Python 3.9 or newer. In Claude Code, type these two commands:

```
/plugin marketplace add alexandrelrl/Claude-Litematics-Minecraft
/plugin install litematica-studio@claude-litematics
```

Then ask for a build, for example "Make me a medieval inn, 21 by 15, with a stable, for 1.21.11".

See also [its presentation](litematica-studio/README.md).

## Compiling the mod

The script does not use Gradle. It relies on the Java of the official launcher and on the files of a Modrinth profile named `Litematica`, in 1.21.11 with Litematica and MaLiLib, started at least once. For another profile, change the paths at the top of the script.

```powershell
powershell -ExecutionPolicy Bypass -File litematica-ai-builder\build.ps1
```

The result is in `litematica-ai-builder\build`. The shared engine is edited in `litematica-studio`: the script copies it into the mod at each compilation.

## License

[MIT](LICENSE). Independent project, not affiliated with Anthropic, Mojang or Microsoft.
