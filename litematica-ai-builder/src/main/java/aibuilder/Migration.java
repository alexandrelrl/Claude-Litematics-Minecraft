package aibuilder;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

/**
 * Up to 1.6 the mod wrote its files in French. Brings the player's history, captures and trash to the English names.
 * Every step can be run again: if one fails, the next start of the game finishes the work.
 */
final class Migration {
    private static final Map<String, String> KEYS = Map.of("courante", "current", "nom", "name", "demande", "request", "origine", "origin",
            "taille", "size", "blocs", "blocks", "erreurs", "errors", "alertes", "warnings");
    private static final Map<String, String> ORIGINS = Map.of("joueur", "player", "ancienne", "old");
    /** Files the mod had unpacked or generated itself. */
    private static final List<String> OBSOLETE = List.of("LISEZMOI.md", "choix.txt", "pont.json", "workshop/vue.png", "workshop/livraison.json",
            "studio/serveur.py", "studio/executer.py", "studio/references/organique.md", "studio/examples/maison_medievale.py",
            "studio/examples/tour_cyberpunk.py", "studio/examples/dragon_ile.py",
            "studio/examples/medieval_house.py", "studio/examples/cyberpunk_tower.py", "studio/examples/dragon_island.py"); // up to 1.11.1

    private Migration() {}

    static void run(Path dir) {
        try {
            Path old = dir.resolve("atelier"), workshop = dir.resolve("workshop");
            if (Files.isDirectory(old)) {
                for (Path home : list(old)) {
                    translate(home.resolve("versions").resolve("index.json"), home.resolve("versions").resolve("index.json"));
                    translate(home.resolve("rapport.json"), home.resolve("report.json"));
                }
                if (Files.isDirectory(old.resolve("monde"))) move(old.resolve("monde"), workshop.resolve("_captures"));
                move(old, workshop);
            }
            if (Files.isDirectory(dir.resolve("corbeille"))) move(dir.resolve("corbeille"), dir.resolve("trash"));
            for (String name : OBSOLETE) Files.deleteIfExists(dir.resolve(name));
        } catch (IOException | RuntimeException e) {
            System.err.println("[Litematica AI Builder] old files not fully converted: " + e);
        }
    }

    private static List<Path> list(Path dir) throws IOException {
        try (Stream<Path> s = Files.list(dir)) {
            return s.toList();
        }
    }

    /** Moves the content of a folder, without ever overwriting: what already exists on the other side stays where it is. */
    private static void move(Path from, Path to) throws IOException {
        Files.createDirectories(to);
        for (Path p : list(from)) {
            Path target = to.resolve(p.getFileName().toString());
            if (!Files.exists(target)) Files.move(p, target);
        }
        if (list(from).isEmpty()) Files.delete(from);
    }

    private static void translate(Path from, Path to) throws IOException {
        if (!Files.isRegularFile(from)) return;
        JsonElement content = JsonParser.parseString(Files.readString(from));
        Path tmp = to.resolveSibling(to.getFileName() + ".tmp");
        Files.writeString(tmp, translate(content).toString());
        Files.move(tmp, to, StandardCopyOption.REPLACE_EXISTING);
        if (!from.equals(to)) Files.delete(from);
    }

    private static JsonElement translate(JsonElement e) {
        if (e.isJsonArray()) {
            JsonArray a = new JsonArray();
            for (JsonElement x : e.getAsJsonArray()) a.add(translate(x));
            return a;
        }
        if (!e.isJsonObject()) return e;
        JsonObject o = new JsonObject();
        for (Map.Entry<String, JsonElement> x : e.getAsJsonObject().entrySet()) {
            String key = KEYS.getOrDefault(x.getKey(), x.getKey());
            if (key.equals("origin") && x.getValue().isJsonPrimitive())
                o.addProperty(key, ORIGINS.getOrDefault(x.getValue().getAsString(), x.getValue().getAsString()));
            else o.add(key, translate(x.getValue()));
        }
        return o;
    }
}
