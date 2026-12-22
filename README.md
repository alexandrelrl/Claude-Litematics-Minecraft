# Claude in Minecraft

Parle à Claude depuis le chat de Minecraft et fais-lui créer des schematics [Litematica](https://github.com/maruohon/litematica), adaptés à ton monde.

> `/claude crée-moi une tour style cyberpunk autour de la farm à cactus`

Ce dépôt contient deux projets, utilisables l'un sans l'autre :

| Dossier | Quoi | Où ça s'utilise |
|---|---|---|
| [`claudecraft`](claudecraft) | **ClaudeCraft 1.6.0**, un mod Fabric côté client pour Minecraft Java 1.21.11 | en jeu, avec `/claude` |
| [`litematica-studio`](litematica-studio) | **Litematica Studio 1.3.0**, un plugin Claude avec le moteur de construction | dans l'application Claude |

## Ce que ça fait

- **Constructions en hologramme** : Claude écrit la construction, regarde des images du résultat et la corrige avant de la livrer. Il ne pose et ne casse aucun bloc.
- **Adaptées au lieu** : il cherche l'endroit que tu cites parmi les blocs chargés et construit autour.
- **Versions** : une modification remplace l'ancien hologramme, et tu peux revenir en arrière.
- **Gestion des schematics** : charger, déplacer, décharger, supprimer. Chaque suppression demande ta confirmation dans un popup et passe par une corbeille.
- **Modèle et effort** : choisis automatiquement selon la demande, ou imposés par toi.
- **Images et modèles 3D** : pixel art et conversion de fichiers OBJ, STL ou GLB en blocs.

## Installer le mod

Il faut Windows, Fabric Loader, Claude Code connecté à ton compte et Python 3.9 ou plus. Litematica et MaLiLib servent à voir les hologrammes.

1. Télécharge `claudecraft-1.6.0.jar` dans la [dernière version publiée](https://github.com/alexandrelrl/Claude-in-Minecraft/releases/latest), ou compile-le (voir plus bas).
2. Place `claudecraft-1.6.0.jar` dans le dossier `mods` de ton profil.
3. En jeu, tape `/claude installation`, puis `/claude salut`.

La [notice complète](claudecraft/resources/LISEZMOI.md) détaille les étapes, les commandes, les réglages et la confidentialité.

## Installer le plugin

Avec Claude Code, depuis ce dépôt :

```powershell
& "$env:USERPROFILE\.local\bin\claude.exe" --plugin-dir .\litematica-studio
```

Voir aussi [sa présentation](litematica-studio/README.md).

## Compiler le mod

Le script n'utilise pas Gradle. Il se sert du Java du launcher officiel et des fichiers d'un profil Modrinth nommé `Litematica`, en 1.21.11 avec Litematica et MaLiLib, lancé au moins une fois. Pour un autre profil, change les chemins au début du script.

```powershell
powershell -ExecutionPolicy Bypass -File claudecraft\build.ps1
```

Le résultat est dans `claudecraft\build`. Le moteur partagé se modifie dans `litematica-studio` : le script le recopie dans le mod à chaque compilation.

## Licence

[MIT](LICENSE). Projet indépendant, sans lien officiel avec Anthropic, Mojang ou Microsoft.
