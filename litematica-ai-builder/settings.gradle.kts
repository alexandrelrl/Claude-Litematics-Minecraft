pluginManagement {
    repositories {
        mavenCentral()
        gradlePluginPortal()
        maven("https://maven.fabricmc.net/")
        maven("https://maven.kikugie.dev/releases")
    }
}

plugins {
    id("dev.kikugie.stonecutter") version "0.10.1"
    // One build script for the obfuscated versions (up to 1.21.11) and the others (26.1 and later)
    id("dev.kikugie.loom-back-compat") version "0.4.3"
    // Downloads the JDK that compiles the mod when it is missing
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

stonecutter {
    create(rootProject) {
        // One jar per entry. The Minecraft releases each one accepts are in stonecutter.properties.toml.
        versions("1.20.1", "1.20.2", "1.20.4", "1.20.6", "1.21.1", "1.21.3", "1.21.4", "1.21.5", "1.21.8", "1.21.10", "1.21.11",
            "26.1.2", "26.2", "26.3", "26.4.1")
        vcsVersion = "1.21.11"
    }
}

rootProject.name = "litematica-ai-builder"
