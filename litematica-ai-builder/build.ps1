# Compiles Litematica AI Builder with the Java of the launcher and the files of the Modrinth profile "Litematica".
# The profile must have been started at least once in 1.21.11.
# The engine and the guides come from the litematica-studio plugin, the neighboring folder. -Plugin PATH to use another one.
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
$cp += "$libs\org\lwjgl\lwjgl\3.3.3\lwjgl-3.3.3.jar"
$cp += "$libs\org\lwjgl\lwjgl-tinyfd\3.3.3\lwjgl-tinyfd-3.3.3.jar"
$cp += "$libs\org\joml\joml\1.10.8\joml-1.10.8.jar"
$cp += "$libs\it\unimi\dsi\fastutil\8.5.18\fastutil-8.5.18.jar"
$cp += Get-ChildItem "$libs\com\mojang\datafixerupper", "$libs\org\apache\commons\commons-lang3" -Recurse -Filter *.jar | Select-Object -ExpandProperty FullName

if ($Plugin) {
    $skill = "$Plugin\skills\litematica"
    if (-not (Test-Path "$skill\scripts\litebuild")) { throw "Plugin not found: $Plugin" }
    foreach ($d in 'references', 'examples', 'scripts') {
        if (Test-Path "$root\studio\$d") { Remove-Item -Recurse -Force "$root\studio\$d" }
        Copy-Item "$skill\$d" "$root\studio\$d" -Recurse
    }
    "Plugin copied. Review ai-builder-studio.txt if SKILL.md has changed."
}

$classes = "$root\build\classes"
if (Test-Path $classes) { Remove-Item -Recurse -Force $classes }
New-Item -ItemType Directory -Force $classes | Out-Null
$src = Get-ChildItem "$root\src" -Recurse -Filter *.java | Select-Object -ExpandProperty FullName
& "$bin\javac.exe" -proc:none -encoding UTF-8 --release 21 -d $classes -cp ($cp -join ';') $src
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }

# The engine of the plugin, and the list of its files so that the mod can unpack them
Get-ChildItem "$root\studio" -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
Copy-Item "$root\studio" "$classes\studio" -Recurse
$list = Get-ChildItem "$root\studio" -Recurse -File | ForEach-Object { $_.FullName.Substring("$root\studio\".Length).Replace('\', '/') }
[IO.File]::WriteAllLines("$classes\studio\index.txt", [string[]]$list)

$version = (Get-Content "$root\resources\fabric.mod.json" -Raw | ConvertFrom-Json).version
& "$bin\jar.exe" --create --file "$root\build\litematica-ai-builder-$version.jar" -C $classes . -C "$root\resources" .
if ($LASTEXITCODE -ne 0) { throw 'Creation of the jar failed' }
"OK: build\litematica-ai-builder-$version.jar"
