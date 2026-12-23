import net.fabricmc.loom.task.prod.ClientProductionRunTask

plugins {
    id("dev.kikugie.loom-back-compat")
}

version = "${sc.properties["mod.version"]}+mc${sc.current.version}"
base.archivesName = "litematica-ai-builder"

// Java of the players: the one each Minecraft version asks for
val javaVersion = when {
    sc.current.parsed >= "26.1" -> 25
    sc.current.parsed >= "1.20.5" -> 21
    else -> 17
}

repositories {
    exclusiveContent {
        forRepository { maven("https://api.modrinth.com/maven") }
        filter { includeGroup("maven.modrinth") }
    }
}

java {
    toolchain.languageVersion = JavaLanguageVersion.of(25)
}

// -Pcheck adds check/java, which tries the mod in the real game, see checkInGame below. Never in a released jar.
val checking = providers.gradleProperty("check").isPresent
if (checking) sourceSets.main { java.srcDir(rootProject.file("check/java")) }

val playedMods = configurations.create("playedMods") { isTransitive = false }

dependencies {
    playedMods("maven.modrinth:litematica:${sc.properties["deps.litematica"]}")
    playedMods("maven.modrinth:malilib:${sc.properties["deps.malilib"]}")
    minecraft("com.mojang:minecraft:${sc.current.version}")
    loomx.applyMojangMappings()
    modImplementation("net.fabricmc:fabric-loader:${sc.properties["deps.fabric_loader"]}")
    modImplementation("maven.modrinth:litematica:${sc.properties["deps.litematica"]}")
    modImplementation("maven.modrinth:malilib:${sc.properties["deps.malilib"]}")
}

loom {
    runConfigs.all {
        runDirectory = rootProject.file("run/${sc.current.version}")
    }
}

// The building engine: this folder and the litematica-studio plugin, with the list of the files so that the mod can unpack them.
val engine = tasks.register("engine") {
    val own = rootProject.file("studio")
    val plugin = rootProject.file("../litematica-studio/skills/litematica")
    val out = layout.buildDirectory.dir("engine")
    val parts = listOf("references", "examples", "scripts")
    inputs.files(fileTree(own) { include("*.py") })
    inputs.files(parts.map { fileTree(plugin.resolve(it)) { exclude("**/__pycache__/**") } })
    outputs.dir(out)
    doLast {
        val to = out.get().asFile.resolve("studio")
        to.deleteRecursively()
        to.mkdirs()
        own.listFiles { f -> f.extension == "py" }!!.forEach { it.copyTo(to.resolve(it.name)) }
        for (p in parts) plugin.resolve(p).walk().filter { it.isFile && "__pycache__" !in it.path }
            .forEach { it.copyTo(to.resolve(it.relativeTo(plugin).path)) }
        to.resolve("index.txt").writeText(to.walk().filter { it.isFile }.map { it.relativeTo(to).invariantSeparatorsPath }.sorted().joinToString("\n"))
    }
}

tasks {
    withType<JavaCompile>().configureEach {
        options.release = javaVersion
        options.encoding = "UTF-8"
    }

    processResources {
        from(engine)
        val values = mapOf("version" to sc.properties["mod.version"], "minecraft" to sc.properties["mod.minecraft"], "java" to javaVersion.toString(),
            "check" to if (checking) "\", \"aibuilder.Check" else "",
            "mixins" to if (sc.current.parsed >= "26.4") "\", \"TreeAccessor" else "")
        inputs.properties(values)
        filesMatching(listOf("fabric.mod.json", "ai-builder.mixins.json")) { expand(values) }
    }

    register<ClientProductionRunTask>("checkInGame") {
        description = "Plays this Minecraft version for a minute with the mod and Litematica (needs -Pcheck). Results in run/<version>"
        val folder = rootProject.file("run/${sc.current.version}")
        mods.from(loomx.modJar.flatMap { it.archiveFile }, playedMods)
        runDir = folder
        javaLauncher = project.extensions.getByType<JavaToolchainService>().launcherFor { languageVersion = JavaLanguageVersion.of(javaVersion) }
        doFirst {
            require(checking) { "Run it with -Pcheck" }
            folder.mkdirs()
            folder.resolve("check.txt").delete()
            // No tutorial, no sound, no pause when the window is in the background.
            folder.resolve("options.txt").writeText("pauseOnLostFocus:false\nonboardAccessibility:false\ntutorialStep:none\nsoundCategory_master:0.0\nguiScale:2\n")
        }
    }

    register<Copy>("collect") {
        description = "Builds the jar of this Minecraft version and puts it in build/jars"
        doFirst { require(!checking) { "The jars to release are built without -Pcheck" } }
        from(loomx.modJar.flatMap { it.archiveFile })
        into(rootProject.layout.projectDirectory.dir("build/jars"))
    }
}
