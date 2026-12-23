# Compiles Litematica AI Builder: one jar per Minecraft version, in build\jars.
#   build.ps1                    all the versions
#   build.ps1 1.21.11 26.4.1     only these ones, see settings.gradle.kts
# Gradle downloads what it needs (JDK 25, Minecraft, Litematica) the first time: about 5 GB in %USERPROFILE%\.gradle, and a long wait.
param([Parameter(ValueFromRemainingArguments)][string[]]$Versions)
$ErrorActionPreference = 'Stop'

# Any Java 17 or newer can start Gradle, which then uses its own: the one of the Minecraft launcher will do.
$java = @("$env:JAVA_HOME\bin\java.exe") + @(Get-ChildItem "$env:USERPROFILE\.gradle\jdks\*\bin\java.exe", "$env:USERPROFILE\.gradle\jdks\*\*\bin\java.exe",
    "$env:APPDATA\.minecraft\runtime\java-runtime-*\windows*\java-runtime-*\bin\java.exe", "$env:APPDATA\ModrinthApp\meta\java_versions\*\bin\java.exe" -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty FullName) | Where-Object {
        (Test-Path $_) -and (Test-Path "$_\..\..\release") -and ((Get-Content "$_\..\..\release" -Raw) -match 'JAVA_VERSION="(\d+)') -and [int]$Matches[1] -ge 17
    } | Select-Object -First 1
if (-not $java) { throw 'No Java 17 or newer found. Install the Minecraft launcher, or a JDK and set JAVA_HOME.' }
$env:JAVA_HOME = Split-Path (Split-Path $java)

$tasks = if ($Versions) { $Versions | ForEach-Object { ":${_}:collect" } } else { 'collect' }
Push-Location $PSScriptRoot
try {
    & .\gradlew.bat --console=plain $tasks
    if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
} finally {
    Pop-Location
}
Get-ChildItem "$PSScriptRoot\build\jars\*.jar" | Select-Object Name, Length
