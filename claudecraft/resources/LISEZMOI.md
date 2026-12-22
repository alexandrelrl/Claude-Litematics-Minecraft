# ClaudeCraft

Parle à Claude depuis le chat de Minecraft avec `/claude`, et fais-lui générer des schematics Litematica. Le moteur du plugin Litematica Studio est intégré : Claude regarde le rendu de sa construction et la corrige avant de te la donner.

## Ce qu'il faut

- Windows 10 ou 11
- Minecraft Java **1.21.11** avec Fabric Loader 0.18 ou plus récent
- Claude Code, avec un abonnement Claude payant ou un compte API
- Litematica et MaLiLib pour 1.21.11 (facultatifs, mais nécessaires pour voir les constructions en hologramme)

- Python 3.9 ou plus récent (facultatif, mais nécessaire pour les constructions détaillées)

Fabric API n'est pas nécessaire. Le plugin n'a pas besoin d'être installé dans Claude.

## Installation

### 1. Le mod

Place `claudecraft-1.6.0.jar` dans le dossier `mods` de ton profil, avec Litematica et MaLiLib. Retire l'ancienne version s'il y en a une.

### 2. Claude Code

Ouvre PowerShell (menu Démarrer, tape « PowerShell ») et lance :

```powershell
irm https://claude.ai/install.ps1 | iex
```

Le téléchargement fait plus de 300 Mo. La fenêtre peut sembler bloquée : laisse-la ouverte jusqu'au message de fin.

### 3. La connexion

Dans PowerShell, lance :

```powershell
& "$env:USERPROFILE\.local\bin\claude.exe"
```

Suis les instructions pour te connecter à ton compte Claude. C'est à faire une seule fois.

### 4. Python

Si Python n'est pas déjà installé, lance dans PowerShell :

```powershell
winget install Python.Python.3.13 --scope user
```

Sans Python, le mod fonctionne en mode simple : Claude décrit la construction sans la voir.

### 5. Le test

En jeu, tape `/claude salut`. Il n'est pas nécessaire de redémarrer Minecraft après avoir installé Claude Code ou Python.

## Commandes

| Commande | Effet |
|---|---|
| `/claude <demande>` | parler à Claude ou demander une construction |
| `/claude aide` | liste des commandes |
| `/claude installation` | étapes d'installation, avec les commandes à copier d'un clic |
| `/claude nouveau` | oublier la conversation et repartir de zéro |
| `/claude stop` | annuler la demande en cours |
| `/claude reglages` | choisir d'un clic le modèle, l'effort et l'accès au monde |
| `/claude modele <nom>` | changer de modèle : `auto`, `fable`, `opus`, `sonnet`, `haiku`, `defaut` ou un nom complet. Selon ton abonnement, `fable` peut demander des crédits d'utilisation |
| `/claude effort <niveau>` | changer l'effort : `auto`, `low`, `medium`, `high`, `xhigh`, `max` ou `defaut` |
| `/claude monde <oui ou non>` | laisser ou non Claude voir les blocs chargés autour de toi |
| `/claude versions [nom]` | versions d'une construction, avec un bouton pour y revenir |
| `/claude recuperer [numéro]` | annuler la dernière suppression de fichiers, ou une autre |
| `/claude revenir [nom] [numéro]` | remettre la version précédente, ou une autre |

Exemples :

- `/claude construis une tour médiévale de 20 blocs de haut`
- `/claude crée-moi une tour style cyberpunk autour de la farm à cactus`
- `/claude ajoute un pont entre ici et la maison`
- `/claude refais le toit en spruce`
- `/claude remets la version d'avant`
- `/claude améliore les façades de mon fichier auberge.litematic`
- `/claude transforme logo.png en pixel art de 64 blocs de large`
- `/claude comment faire une potion de force ?`

## Constructions

- Chaque construction a un seul fichier, `claude_<nom>.litematic`, dans le dossier `schematics` de Litematica.
- Quand tu cites un lieu, Claude le cherche parmi les blocs chargés, observe le terrain et place l'hologramme exactement là. Reste assez près : ce que ton jeu n'a pas chargé lui est invisible.
- Sinon, l'hologramme s'affiche devant toi. Pour le déplacer ou le retirer, ouvre le menu de Litematica (touche M).
- Claude ne pose et ne casse aucun bloc : il ne crée que des hologrammes. Sur un serveur, les minerais lui sont cachés.
- Avant de livrer, Claude vérifie ses blocs, tes dimensions et les éléments demandés, puis examine des images du résultat.
- Il peut reprendre un schematic de ton dossier `schematics`. L'original n'est pas modifié.
- Pour convertir une image ou un modèle 3D (PNG, JPG, OBJ, STL, GLB), dépose le fichier dans `config/claudecraft/images`.
- Ses scripts et ses images de contrôle restent dans `config/claudecraft/atelier`.
- La redstone et les fermes techniques ne sont pas fiables.

## Choix du modèle et de l'effort

- Par défaut (`auto`), Claude choisit les deux pour chaque création, et le chat affiche son choix :

| Demande | Modèle | Effort |
|---|---|---|
| remplacer un bloc, forme élémentaire, retour à une version | `haiku` | `low` |
| petite construction, retouche, pixel art | `sonnet` | `medium` |
| bâtiment détaillé, construction adaptée à ton monde | `opus` | `high` |
| très grand projet, beaucoup de contraintes | `opus` | `xhigh` |

- Pour les imposer une seule fois, dis-le dans la demande : `/claude construis un puits avec opus, effort max`. L'un peut être imposé sans l'autre.
- Pour les imposer à toutes les demandes : `/claude modele opus`, `/claude effort high`. La valeur `auto` rend le choix à Claude.
- Un modèle imposé n'est jamais remplacé. Si un modèle choisi automatiquement n'est pas disponible sur ton compte, Claude continue avec celui de ton compte.
- `fable` et l'effort `max` ne sont jamais choisis tout seuls. Une simple question utilise les réglages de ton compte.
- Ce choix est une courte demande de plus à Claude (`haiku`), qui ajoute quelques secondes. Elle n'a pas lieu si tu imposes les deux.

## Fichiers et hologrammes

Claude gère aussi tes schematics, les siens comme les tiens. Par exemple :

- `/claude charge auberge` ou `/claude affiche l'auberge là où je regarde`
- `/claude tourne la tour de 90 degrés`
- `/claude décharge tout`
- `/claude supprime maison.litematic`

Avant toute suppression, le jeu affiche un popup avec la liste des fichiers et deux boutons, Oui et Non. Échap, ou pas de réponse en deux minutes environ, vaut Non. Si tu es dans un coffre ou en train d'écrire, le popup attend que tu fermes l'écran.

Un fichier supprimé quitte Litematica et va dans `config/claudecraft/corbeille`. Le bouton « Annuler » du chat, `/claude recuperer` ou une simple demande le remettent, avec son hologramme si le jeu n'a pas été fermé. Le mod ne vide jamais cette corbeille : fais-le toi-même si tu veux récupérer de la place. Claude ne touche à rien en dehors du dossier `schematics`.

## Versions

- Quand une construction change, son ancien hologramme est retiré, son fichier est remplacé, et le nouveau reprend la même place, la même rotation et le même miroir.
- L'ancienne version va dans l'historique, dans `config/claudecraft/atelier/<nom>/versions`, hors de la liste de Litematica.
- `/claude revenir` la remet, avec son script : les demandes suivantes repartent d'elle. Les versions plus récentes restent disponibles.
- Si tu modifies toi-même le fichier `claude_<nom>.litematic`, tes retouches deviennent une version à part, et Claude repart d'elles.
- Les fichiers numérotés de la version 1.1 (`claude_maison_2.litematic`...) rejoignent l'historique à la prochaine modification de leur construction.

## Réglages

En jeu : `/claude reglages`. Le changement vaut dès la demande suivante. Tout est aussi dans `config/claudecraft.json`, lu au démarrage du jeu :

| Réglage | Rôle |
|---|---|
| `claudePath` | chemin de `claude.exe` ; vide = recherche automatique |
| `pythonPath` | chemin de `python.exe` ; vide = recherche automatique |
| `model` | `auto` ou vide = choisi pour chaque création ; `defaut` = celui de ton compte ; sinon, le modèle à toujours utiliser |
| `effort` | `auto` ou vide = choisi pour chaque création ; `defaut` = celui par défaut ; sinon, l'effort à toujours utiliser |
| `worldAccess` | `true` = Claude peut voir les blocs chargés et ta position |
| `autoPlace` | `true` = afficher l'hologramme automatiquement |

## Problèmes fréquents

**« Claude Code est introuvable »**
L'installation n'est pas terminée. Refais l'étape 2 en laissant la fenêtre ouverte jusqu'au bout. Si Claude Code est installé ailleurs, indique son chemin dans `claudePath`, avec des `/` à la place des `\`.

**« Claude Code n'est pas connecté »**
Refais l'étape 3.

**La réponse est longue à venir**
Claude fait plusieurs essais : une construction peut prendre plusieurs minutes, et le chat indique ce qu'il fait. Au bout de 30 minutes, la demande est abandonnée. `/claude stop` l'annule avant.

**« Python est introuvable »**
Refais l'étape 4. Si Python est installé ailleurs, indique son chemin dans `pythonPath`, avec des `/` à la place des `\`.

**« Éléments inconnus ignorés »** (mode simple)
Claude a utilisé un bloc ou une propriété qui n'existe pas en 1.21.11. Le reste de la construction est généré normalement.

**`/claude` est une commande inconnue**
Le mod n'est pas chargé. Vérifie qu'il est dans le dossier `mods` du bon profil et que le jeu est en 1.21.11 avec Fabric.

## Confidentialité et utilisation

- Claude reçoit le texte que tu écris après `/claude`, pas le reste du chat. Si l'accès au monde est actif, il reçoit aussi ta position, le bloc que tu vises et, quand il en a besoin, les blocs du lieu concerné. Ni le contenu des coffres, ni les panneaux, ni les autres joueurs. `/claude monde non` coupe tout cela. Les autres joueurs ne voient ni tes demandes ni les réponses.
- Depuis le jeu, Claude n'a que les outils de construction du mod. Il peut lire, charger, décharger et supprimer tes schematics (avec corbeille), lire les fichiers de `config/claudecraft/images`, et écrire dans `config/claudecraft/atelier`. Il n'a ni terminal ni accès à tes autres fichiers.
- Pour lire le monde et gérer tes schematics, le mod ouvre un accès réservé à ton PC et protégé par un jeton (`config/claudecraft/pont.json`). Il ne permet pas de modifier le monde et disparaît à la fermeture du jeu.
- Pour construire, Claude écrit de petits scripts Python que le mod exécute sur ton PC. Ils sont vérifiés avant exécution et n'ont pas accès à Internet, aux autres programmes ni aux autres dossiers. Cette protection est sérieuse, mais ce n'est pas une isolation complète.
- Chaque demande compte dans l'utilisation de ton compte Claude. Une construction détaillée consomme nettement plus qu'une simple question.
