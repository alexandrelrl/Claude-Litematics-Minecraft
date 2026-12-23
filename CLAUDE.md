# Working on this repository

- Everything is in English: code, comments, commits, documentation, in-game messages.
- Every change goes on its own branch, never directly on `main`.
- The mod has its own version number (1.6.0, 1.7.0...), not the Minecraft version. It is set in `litematica-ai-builder/resources/fabric.mod.json`; releases are tagged `v<version>`.
- The shared engine is edited in `litematica-studio`; `litematica-ai-builder/build.ps1` copies it into the mod.
