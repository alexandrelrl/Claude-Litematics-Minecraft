# Adding a version of Minecraft

One source tree makes one jar per version. [Stonecutter](https://stonecutter.kikugie.dev/) comments such as `//? if >=1.21.5 {` select the code of each version. The files are written for 1.21.11, the "active" version, and the code of the others is commented out.

## Before starting

Litematica and MaLiLib must exist for the new version: look at their Modrinth pages. Without them there is no hologram, and the mod does not compile.

## Steps

The examples are for an imaginary 26.5.

1. **Declare it.** Add `"26.5"` to `versions(...)` in `settings.gradle.kts`, and this to `stonecutter.properties.toml`:

   ```toml
   ["26.5"]
   mod.minecraft = "~26.5"
   deps.litematica = "..."
   deps.malilib = "..."
   ```

   The two ids are at the end of the addresses of the versions on Modrinth. When the new version of Minecraft only fixes bugs, widening `mod.minecraft` of the previous entry is often enough: try the existing jar first.
2. **Add its blocks** to the engine: `python litematica-studio/tools/update_blocks.py WORK_FOLDER 26.5`. It asks what the new shapes look like.
3. **Compile**: `build.ps1 26.5`. If the game changed something the mod uses, the errors are nearly always in these files:

   | File | What it hides |
   |---|---|
   | `Game` | chat, screens, keys, saved data, block models |
   | `Canvas` | drawing |
   | `Window` | mouse, keyboard and drawing of the screens |
   | `Texture` | pictures sent to the graphics card |
   | `FileWindow` | the system's window to choose files |
   | `mixin/*` | the places of the game the mod hooks into |

   Names that Mojang only changed go in the replacements of `stonecutter.gradle.kts`.
4. **Try it in the game**: `gradlew -Pcheck :26.5:checkInGame`. It opens the game with Litematica, creates a world, tries the command, the menu, the 3D preview, the popup and a hologram, then closes it. Results in `run/26.5/check.txt`, pictures in `run/26.5/screenshots`. Look at the pictures: a wrong color or an empty preview does not make an error. With the environment variable `CHECK_FILES=1`, it also opens the window to choose files and waits for you to close it. With `CHECK_PYTHON=1`, it also downloads the portable Python and starts it. What it does not try: Claude itself, and real clicks. Its window takes the focus, so do not play at the same time.
5. **Compile everything** with `build.ps1`, then update the table of the main README and the versions in `src/main/resources/ai-builder-guide.md`.

A `java` version is chosen in `build.gradle.kts`: change it only when Minecraft asks for a newer one.

## What to expect

- A version that adds blocks and fixes bugs: steps 1, 2 and 5, no code.
- A version that changes the drawing or the screens, as 1.21.6, 1.21.9, 26.1 and 26.4 did: a few methods to adapt in the files above.
- Removing an old version: delete its entry in both files. Its comments can stay until they are in the way.
