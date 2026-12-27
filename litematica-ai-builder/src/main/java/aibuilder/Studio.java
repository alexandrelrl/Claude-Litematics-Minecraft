package aibuilder;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;

/**
 * The Litematica Studio plugin, bundled in the jar: unpacks it, finds Python and describes the MCP server
 * that Claude Code starts. Claude gets the plugin's tools only, not a shell.
 */
final class Studio {
    /** What Claude left with "deliver" (a new build) or "restore" (restored = number of an earlier version, build = null). */
    record Delivery(String construction, int restored, Versions.Version build, Path file, Path script) {}

    private final Path dir;
    final PortablePython portable;
    private boolean unpacked;
    private Path python;

    Studio(Path dir) {
        this.dir = dir.toAbsolutePath();
        portable = new PortablePython(this.dir.resolve("python"));
    }

    /** Folder where the player drops pictures and 3D models. */
    Path images() {
        return dir.resolve("images");
    }

    /** @return the MCP configuration file, or null when Python is missing */
    Path prepare(String configuredPython, Path litematics) throws IOException, InterruptedException {
        if (python(configuredPython) == null) return null;
        unpack();
        Files.createDirectories(images());
        Files.createDirectories(workshop());
        Files.createDirectories(litematics);
        JsonArray args = new JsonArray();
        for (Object a : new Object[]{"-I", "-B", dir.resolve("studio").resolve("server.py"), workshop(),
                litematics.toAbsolutePath(), images()}) args.add(a.toString());
        JsonObject server = new JsonObject();
        server.addProperty("command", python.toString());
        server.add("args", args);
        JsonObject environment = new JsonObject();
        environment.addProperty("LITEMATICA_MC", Game.version()); // read by blocks.py
        Path textures = Game.textures();
        if (textures != null) environment.addProperty("LITEMATICA_CLIENT", textures.toString()); // read by textures.py
        server.add("env", environment);
        JsonObject servers = new JsonObject();
        servers.add("litematica", server);
        JsonObject root = new JsonObject();
        root.add("mcpServers", servers);
        Path file = dir.resolve("mcp.json");
        Files.writeString(file, root.toString());
        Files.deleteIfExists(deliveryFile());
        return file;
    }

    /** Turns a 3D file into plain triangles, see mesh.py. */
    void mesh(Path model, Path output, String configuredPython) throws IOException, InterruptedException {
        Path exe = python(configuredPython);
        if (exe == null) throw new IOException("3D files need Python: /claude setup, step 3");
        unpack();
        Process p = new ProcessBuilder(exe.toString(), "-I", "-B", dir.resolve("studio").resolve("mesh.py").toString(), model.toString(), output.toString())
                .redirectErrorStream(true).start();
        String said = Attachment.output(p, 120);
        if (p.exitValue() != 0) throw new IOException(said.isEmpty() ? "unreadable model" : said.length() > 200 ? said.substring(0, 200) : said);
    }

    /** Also asked by the thread that reads the files. */
    synchronized Path python(String configured) throws InterruptedException {
        if (python == null || !Files.isRegularFile(python)) python = findPython(configured);
        return python;
    }

    /** @return what Claude delivered during the last request, or null */
    Delivery takeDelivery() throws IOException {
        if (!Files.exists(deliveryFile())) return null;
        JsonObject o = JsonParser.parseString(Files.readString(deliveryFile())).getAsJsonObject();
        Files.delete(deliveryFile());
        String construction = Versions.slug(o.get("construction").getAsString());
        if (o.has("version")) return new Delivery(construction, o.get("version").getAsInt(), null, null, null);
        Path home = workshop().resolve(construction);
        return new Delivery(construction, 0, new Gson().fromJson(o, Versions.Version.class),
                home.resolve("delivery.litematic"), home.resolve("delivery.py"));
    }

    Path workshop() {
        return dir.resolve("workshop");
    }

    private Path trialSettings() {
        return dir.resolve("trials").resolve("settings.json");
    }

    /** The test server is always a 1.21.11 one, see trial.py: Minecraft 1.20.4 and older come with a Java too old for it. */
    static boolean trialsPossible() {
        return Runtime.version().feature() >= 21;
    }

    boolean trialsEnabled() {
        return trialsPossible() && Files.isRegularFile(trialSettings());
    }

    /** The test server needs the player's agreement to the Minecraft EULA; it runs with the Java of the game. */
    void trials(boolean accepted) throws IOException {
        if (!accepted) {
            Files.deleteIfExists(trialSettings());
            return;
        }
        Path java = Path.of(System.getProperty("java.home"), "bin", File.separatorChar == '\\' ? "java.exe" : "java");
        JsonObject o = new JsonObject();
        o.addProperty("java", java.toString());
        o.addProperty("eula", true);
        Files.createDirectories(trialSettings().getParent());
        Files.writeString(trialSettings(), o.toString());
    }

    private Path deliveryFile() {
        return workshop().resolve("delivery.json");
    }

    private synchronized void unpack() throws IOException {
        if (unpacked) return;
        for (String name : new String(resource("index.txt"), StandardCharsets.UTF_8).split("\\R")) {
            if (name.isBlank()) continue;
            Path target = dir.resolve("studio").resolve(name);
            Files.createDirectories(target.getParent());
            Path tmp = target.resolveSibling(target.getFileName() + ".tmp");
            Files.write(tmp, resource(name));
            Files.move(tmp, target, StandardCopyOption.REPLACE_EXISTING);
        }
        unpacked = true;
    }

    private static byte[] resource(String name) throws IOException {
        try (InputStream in = Studio.class.getResourceAsStream("/studio/" + name)) {
            if (in == null) throw new IOException("resource missing from the mod: studio/" + name);
            return in.readAllBytes();
        }
    }

    /** The one of the settings, then the ones of the PC, then the one the mod downloaded. */
    private Path findPython(String configured) throws InterruptedException {
        boolean windows = File.separatorChar == '\\';
        List<Path> candidates = new ArrayList<>();
        if (configured != null && !configured.isBlank()) {
            try {
                candidates.add(Path.of(configured));
            } catch (RuntimeException ignored) {
                // Not a path.
            }
        }
        if (windows) {
            for (String root : new String[]{System.getenv("LOCALAPPDATA") + "\\Programs\\Python", System.getenv("ProgramFiles")}) {
                try (Stream<Path> s = Files.list(Path.of(root))) {
                    s.filter(p -> p.getFileName().toString().matches("Python3\\d+"))
                            .sorted(Comparator.comparingInt((Path p) -> Integer.parseInt(p.getFileName().toString().substring(6))).reversed())
                            .forEach(p -> candidates.add(p.resolve("python.exe")));
                } catch (IOException | RuntimeException ignored) {
                    // No Python there.
                }
            }
        }
        String path = System.getenv("PATH");
        if (path != null) for (String dir : path.split(File.pathSeparator)) {
            try {
                if (!dir.isBlank()) candidates.add(Path.of(dir.replace("\"", ""), windows ? "python.exe" : "python3"));
            } catch (RuntimeException ignored) {
                // Malformed PATH entry.
            }
        }
        candidates.add(portable.exe());
        for (Path p : candidates) if (works(p)) return p;
        return null;
    }

    /** Runs it: Windows ships a fake python.exe that only opens the Microsoft Store. */
    private static boolean works(Path exe) throws InterruptedException {
        if (!Files.exists(exe)) return false;
        try {
            Process p = new ProcessBuilder(exe.toString(), "-I", "-c", "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)")
                    .redirectErrorStream(true).redirectOutput(ProcessBuilder.Redirect.DISCARD).start();
            p.getOutputStream().close();
            if (p.waitFor(10, TimeUnit.SECONDS)) return p.exitValue() == 0;
            p.destroyForcibly();
        } catch (IOException ignored) {
            // Not executable.
        }
        return false;
    }
}
