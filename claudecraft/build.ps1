# Compile ClaudeCraft avec le Java du launcher et les fichiers du profil Modrinth "Litematica".
# Le profil doit avoir ete lance au moins une fois en 1.21.11.
# Le moteur et les guides viennent du plugin litematica-studio, le dossier voisin. -Plugin CHEMIN pour en prendre un autre.
param([string]$Plugin)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $Plugin) { $Plugin = "$root\..\litematica-studio" }
$bin  = "$env:APPDATA\.minecraft\runtime\java-runtime-delta\windows\java-runtime-delta\bin"
$prof = "$env:APPDATA\ModrinthApp\profiles\Litematica"
$libs = "$env:APPDATA\ModrinthApp\meta\libraries"

$cp = @(Get-ChildItem "$prof\.fabric\remappedJars\minecraft-1.21.11-*\client-intermediary.jar" | Select-Object -First 1 -ExpandProperty FullName)
$cp += Get-ChildItem "$prof\mods\litematica-*.jar", "$prof\mods\malilib-*.jar" | Select-Object -ExpandProperty FullName
$cp += "$libs\com\mojang\brigadier\1.3.10\brigadier-1.3.10.jar"
$cp += "$libs\com\google\code\gson\gson\2.13.2\gson-2.13.2.jar"
$cp += "$libs\net\fabricmc\fabric-loader\0.20.1\fabric-loader-0.20.1.jar"
$cp += "$libs\net\fabricmc\sponge-mixin\0.17.5+mixin.0.8.7\sponge-mixin-0.17.5+mixin.0.8.7.jar"
$cp += "$libs\it\unimi\dsi\fastutil\8.5.18\fastutil-8.5.18.jar"
$cp += Get-ChildItem "$libs\com\mojang\datafixerupper", "$libs\org\apache\commons\commons-lang3" -Recurse -Filter *.jar | Select-Object -ExpandProperty FullName

if ($Plugin) {
    $skill = "$Plugin\skills\litematica"
    if (-not (Test-Path "$skill\scripts\litebuild")) { throw "Plugin introuvable : $Plugin" }
    foreach ($d in 'references', 'examples', 'scripts') {
        if (Test-Path "$root\studio\$d") { Remove-Item -Recurse -Force "$root\studio\$d" }
        Copy-Item "$skill\$d" "$root\studio\$d" -Recurse
    }
    "Plugin repris. Relire claudecraft-studio.txt si SKILL.md a change."
}

$classes = "$root\build\classes"
if (Test-Path $classes) { Remove-Item -Recurse -Force $classes }
New-Item -ItemType Directory -Force $classes | Out-Null
$src = Get-ChildItem "$root\src" -Recurse -Filter *.java | Select-Object -ExpandProperty FullName
& "$bin\javac.exe" -proc:none -encoding UTF-8 --release 21 -d $classes -cp ($cp -join ';') $src
if ($LASTEXITCODE -ne 0) { throw 'Echec de la compilation' }

# Le moteur du plugin, et la liste de ses fichiers pour que le mod puisse les extraire
Get-ChildItem "$root\studio" -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
Copy-Item "$root\studio" "$classes\studio" -Recurse
$list = Get-ChildItem "$root\studio" -Recurse -File | ForEach-Object { $_.FullName.Substring("$root\studio\".Length).Replace('\', '/') }
[IO.File]::WriteAllLines("$classes\studio\index.txt", [string[]]$list)

& "$bin\jar.exe" --create --file "$root\build\claudecraft-1.6.0.jar" -C $classes . -C "$root\resources" .
if ($LASTEXITCODE -ne 0) { throw 'Echec de la creation du jar' }
"OK : build\claudecraft-1.6.0.jar"
