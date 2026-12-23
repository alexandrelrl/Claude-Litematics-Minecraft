# Working on this repository

- Everything is in English: code, comments, commits, documentation, in-game messages.
- Every change goes on its own branch, never directly on `main`.
- The mod has its own version number (1.6.0, 1.7.0...), not the Minecraft version. It is set once, in `litematica-ai-builder/stonecutter.properties.toml`; releases are tagged `v<version>` and carry one jar per Minecraft version.
- The shared engine is edited in `litematica-studio`; `litematica-ai-builder/build.ps1` adds it to the mod.
- One source tree makes the mod for every Minecraft version, with Stonecutter comments (`//? if >=1.21.5 {`). Keep them in `Game`, `Canvas`, `Window`, `Texture`, `FileWindow` and the mixins. The files are committed for 1.21.11, the active version. Compile every version before committing: `litematica-ai-builder/build.ps1`.
- A new Minecraft version: follow `litematica-ai-builder/UPDATING.md`.
