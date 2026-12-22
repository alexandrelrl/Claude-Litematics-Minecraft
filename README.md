# Claude Litematics for Minecraft

Create **litematics** with Claude, from the Minecraft chat. A litematic (`.litematic` file) is a build that the [Litematica](https://github.com/maruohon/litematica) mod shows as a hologram in your world.

> `/claude create a cyberpunk tower around the cactus farm`

This repository contains two projects, each usable without the other:

| Folder | What | Where it is used |
|---|---|---|
| [`claudecraft`](claudecraft) | **ClaudeCraft 1.21.11**, a client-side Fabric mod for Minecraft Java 1.21.11 | in game, with `/claude` or the chat menu |
| [`litematica-studio`](litematica-studio) | **Litematica Studio 1.4.1**, a Claude plugin with the building engine | in the Claude app |

The version number of the mod is the Minecraft version it is made for.

## What it does

- **Builds as holograms**: Claude writes the build, looks at images of the result and corrects it before delivering. It does not place or break any block.
- **Chat menu** (J key, can be changed): long messages, pictures and 3D models to reproduce, and a 3D preview you can turn before anything is created.
- **Farms, circuits and duplications**: Claude works out the mechanism, tries the machine in a private test server if you allow it, measures its rate and improves it, as far as the game allows.
- **Dashboard**: in the menu, the step, the time and the best rate, with the machine turning in 3D.
- **Adapted to the place**: it looks for the spot you mention among the loaded blocks and builds around it.
- **Versions**: a change replaces the old hologram, and you can go back.
- **Litematic management**: load, move, unload, delete. Each deletion asks for your confirmation in a popup and goes through a trash.
- **Model**: chosen automatically for each request, or imposed by you. The effort is yours to set.
- **Pictures and 3D models**: pixel art, and conversion of OBJ, STL or GLB files into blocks.

Claude answers in the language you write in.

## Installing the mod

You need Windows, Fabric Loader, Claude Code signed in to your account, and Python 3.9 or newer. Litematica and MaLiLib are used to see the holograms.

1. Download `claudecraft-1.21.11.jar` from the [latest release](https://github.com/alexandrelrl/Claude-Litematics-Minecraft/releases/latest), or compile it (see below).
2. Put `claudecraft-1.21.11.jar` in the `mods` folder of your profile, in place of any older version.
3. In game, type `/claude setup`, then `/claude hello`.

The [full guide](claudecraft/resources/claudecraft-guide.md) covers the steps, the commands, the settings and privacy.

## Installing the plugin

With Claude Code, from this repository:

```powershell
& "$env:USERPROFILE\.local\bin\claude.exe" --plugin-dir .\litematica-studio
```

See also [its presentation](litematica-studio/README.md).

## Compiling the mod

The script does not use Gradle. It relies on the Java of the official launcher and on the files of a Modrinth profile named `Litematica`, in 1.21.11 with Litematica and MaLiLib, started at least once. For another profile, change the paths at the top of the script.

```powershell
powershell -ExecutionPolicy Bypass -File claudecraft\build.ps1
```

The result is in `claudecraft\build`. The shared engine is edited in `litematica-studio`: the script copies it into the mod at each compilation.

## License

[MIT](LICENSE). Independent project, not affiliated with Anthropic, Mojang or Microsoft.
