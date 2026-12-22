package claudecraft;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.FileTime;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

/**
 * Every delivered version of every construction, in atelier/NAME/versions: v1.litematic, v1.py, index.json.
 * The schematics folder only ever holds the current one, claude_NAME.litematic.
 */
final class Versions {
    /** Field names are the ones the Python tools read. */
    static final class Version {
        int n;
        String nom;
        long date;
        String demande;
        /** claude, joueur (edited by hand) or ancienne (made before the history existed). */
        String origine;
        /** null when unknown */
        int[] taille;
        int blocs;
        /** Lowest corner, in the coordinates of the script. */
        int[] min = {0, 0, 0};
        /** Set when those coordinates are the world's own. */
        String dimension;
    }

    private static final class Index {
        int courante;
        List<Version> versions = new ArrayList<>();
    }

    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().disableHtmlEscaping().create();

    final String slug;
    private final Path home;
    private final Index index;

    private Versions(Path workshop, String slug) throws IOException {
        this.slug = slug;
        this.home = workshop.resolve(slug);
        Index i = null;
        Path file = dir().resolve("index.json");
        if (Files.exists(file)) {
            try {
                i = GSON.fromJson(Files.readString(file), Index.class);
            } catch (JsonParseException e) {
                throw new IOException("historique illisible : " + file, e);
            }
        }
        index = i == null ? new Index() : i;
    }

    static Versions of(Path workshop, String name) throws IOException {
        return new Versions(workshop, slug(name));
    }

    /** Constructions with a history, the latest first. */
    static List<Versions> all(Path workshop) throws IOException {
        List<Versions> l = new ArrayList<>();
        if (!Files.isDirectory(workshop)) return l;
        try (Stream<Path> s = Files.list(workshop)) {
            for (Path p : s.toList())
                if (Files.exists(p.resolve("versions").resolve("index.json"))) l.add(new Versions(workshop, p.getFileName().toString()));
        }
        l.removeIf(v -> v.current() == null);
        l.sort(Comparator.comparingLong((Versions v) -> v.touched()).reversed());
        return l;
    }

    private long touched() {
        try {
            return Files.getLastModifiedTime(dir().resolve("index.json")).toMillis();
        } catch (IOException e) {
            return 0;
        }
    }

    /** Same rule as slug() in serveur.py. */
    static String slug(String name) {
        String s = Normalizer.normalize(name, Normalizer.Form.NFD).replaceAll("[^\\x00-\\x7F]", "").toLowerCase(java.util.Locale.ROOT)
                .replaceAll("[^a-z0-9]+", "_").replaceAll("^_+|_+$", "");
        if (s.length() > 40) s = s.substring(0, 40);
        return s.isEmpty() ? "construction" : s;
    }

    private Path dir() {
        return home.resolve("versions");
    }

    Path file(Version v) {
        return dir().resolve("v" + v.n + ".litematic");
    }

    Path installed(Path schematics) {
        return schematics.resolve("claude_" + slug + ".litematic");
    }

    List<Version> list() {
        return index.versions;
    }

    Version get(int n) {
        for (Version v : index.versions) if (v.n == n) return v;
        return null;
    }

    Version current() {
        return get(index.courante);
    }

    /** The version to return to when the player gives no number. */
    Version previous() {
        Version best = null;
        for (Version v : index.versions) if (v.n < index.courante && (best == null || v.n > best.n)) best = v;
        return best;
    }

    /** @param script the Python script, or null */
    Version add(Version v, Path litematic, Path script) throws IOException {
        Files.createDirectories(dir());
        v.n = index.versions.stream().mapToInt(o -> o.n).max().orElse(0) + 1;
        if (v.date == 0) v.date = System.currentTimeMillis();
        Files.copy(litematic, file(v), StandardCopyOption.REPLACE_EXISTING);
        if (script != null && Files.exists(script)) Files.copy(script, dir().resolve("v" + v.n + ".py"), StandardCopyOption.REPLACE_EXISTING);
        index.versions.add(v);
        index.courante = v.n;
        save();
        return v;
    }

    void select(Version v) throws IOException {
        index.courante = v.n;
        save();
    }

    private void save() throws IOException {
        Path tmp = dir().resolve("index.tmp");
        Files.writeString(tmp, GSON.toJson(index));
        Files.move(tmp, dir().resolve("index.json"), StandardCopyOption.REPLACE_EXISTING);
    }

    /** Puts the workshop back to this version, so that the next change starts from it. */
    void restoreWorkshop(Version v) throws IOException {
        Path script = dir().resolve("v" + v.n + ".py");
        if (Files.exists(script)) Files.copy(script, home.resolve("build.py"), StandardCopyOption.REPLACE_EXISTING);
        else Files.writeString(home.resolve("build.py"), "b = Build.load(\"version-" + v.n + "\")\n\nb.save()\n");
        Files.copy(file(v), home.resolve("plan.litematic"), StandardCopyOption.REPLACE_EXISTING);
        JsonObject report = new JsonObject();
        report.addProperty("nom", v.nom);
        report.add("erreurs", GSON.toJsonTree(List.of()));
        report.add("alertes", GSON.toJsonTree(List.of()));
        report.add("taille", GSON.toJsonTree(v.taille == null ? new int[]{0, 0, 0} : v.taille));
        report.addProperty("blocs", v.blocs);
        report.add("min", GSON.toJsonTree(v.min));
        report.addProperty("mc", "1.21.11");
        if (v.dimension != null) report.addProperty("dimension", v.dimension);
        Files.writeString(home.resolve("rapport.json"), report.toString());
    }

    /**
     * Keeps what the player changed by hand in the installed file: it becomes a version of its own, the current one.
     * @return that version, or null when the file is untouched
     */
    Version adoptEdits(Path schematics) throws IOException {
        Version now = current();
        Path file = installed(schematics);
        if (now == null || !Files.exists(file) || Files.mismatch(file, file(now)) < 0) return null;
        for (Version v : index.versions) if (Files.exists(file(v)) && Files.mismatch(file, file(v)) < 0) {
            select(v);
            restoreWorkshop(v);
            return null;
        }
        Version v = new Version();
        v.nom = now.nom;
        v.origine = "joueur";
        v.demande = "modifiée à la main";
        v.min = now.min.clone();
        v.dimension = now.dimension;
        add(v, file, null);
        restoreWorkshop(v);
        return v;
    }

    /**
     * Files left by ClaudeCraft 1.1, which numbered every change: claude_x.litematic, claude_x_2.litematic...
     * They join the history as its first versions.
     * @param min their lowest corner, which 1.1 did not record: assumed to be that of the new version
     * @return the files that are now superseded
     */
    List<Path> importOld(Path schematics, Path workshop, String name, int[] min) throws IOException {
        List<Path> old = new ArrayList<>();
        if (!index.versions.isEmpty()) return old;
        if (Files.exists(installed(schematics))) old.add(installed(schematics));
        for (int n = 2; Files.exists(numbered(schematics, n)); n++)
            if (!Files.isDirectory(workshop.resolve(slug + "_" + n))) old.add(numbered(schematics, n));
        List<FileTime> times = new ArrayList<>();
        for (Path p : old) times.add(Files.getLastModifiedTime(p));
        List<Path> sorted = new ArrayList<>(old);
        sorted.sort(Comparator.comparing(p -> times.get(old.indexOf(p))));
        for (Path p : sorted) {
            Version v = new Version();
            v.nom = name;
            v.origine = "ancienne";
            v.min = min.clone();
            v.demande = p.getFileName().toString();
            v.date = times.get(old.indexOf(p)).toMillis();
            add(v, p, null);
        }
        return old;
    }

    private Path numbered(Path schematics, int n) {
        return schematics.resolve("claude_" + slug + "_" + n + ".litematic");
    }
}
