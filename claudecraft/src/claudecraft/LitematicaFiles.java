package claudecraft;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import net.minecraft.class_2338;
import net.minecraft.class_2470;
import net.minecraft.class_2561;
import net.minecraft.class_310;
import net.minecraft.class_410;
import net.minecraft.class_433;
import net.minecraft.class_437;
import net.minecraft.class_442;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Predicate;
import java.util.stream.Stream;

/**
 * What Claude may do with the player's schematics: show, move, unload, delete. Everything stays inside the schematics
 * folder, and a deleted file goes to a bin (config/claudecraft/corbeille/NUMBER) from which it can come back.
 * Runs on the game's thread, except confirmDelete, which waits for the player.
 */
final class LitematicaFiles {
    private static final Set<String> KINDS = Set.of("litematic", "schem", "schematic", "nbt");
    private static final List<class_2470> TURNS = List.of(class_2470.field_11467, class_2470.field_11463, class_2470.field_11464, class_2470.field_11465);

    /** Holograms removed by a deletion, to put them back if it is undone before the game closes. */
    private record Removed(String dimension, Map<String, List<LitematicaBridge.Spot>> spots) {}

    private static final Map<Integer, Removed> REMOVED = new HashMap<>();

    private LitematicaFiles() {}

    static JsonObject answer(JsonObject q) {
        try {
            return switch (q.get("op").getAsString()) {
                case "hologrammes" -> list();
                case "charger" -> load(q);
                case "recharger" -> reload(q.get("fichier").getAsString());
                case "decharger" -> unload(q);
                case "recuperer" -> recover(q.has("numero") ? q.get("numero").getAsInt() : 0);
                default -> throw new WorldBridge.Refused("Opération inconnue.");
            };
        } catch (IOException e) {
            throw new WorldBridge.Refused("Fichier inaccessible : " + e.getMessage());
        }
    }

    // --- reading ---

    private static JsonObject list() throws IOException {
        JsonArray loaded = new JsonArray();
        if (ClaudeCraft.litematica()) for (LitematicaBridge.Loaded l : LitematicaBridge.loaded()) {
            JsonObject o = new JsonObject();
            o.addProperty("fichier", l.file() == null ? "" : relative(l.file()));
            o.addProperty("nom", l.name());
            JsonArray spots = new JsonArray();
            for (LitematicaBridge.Spot s : l.spots()) spots.add(describe(s));
            o.add("hologrammes", spots);
            loaded.add(o);
        }
        JsonArray bin = new JsonArray();
        for (int n : bins()) {
            JsonObject o = new JsonObject();
            o.addProperty("numero", n);
            JsonArray files = new JsonArray();
            for (Path p : content(n)) files.add(name(bin().resolve("" + n), p));
            o.add("fichiers", files);
            bin.add(o);
        }
        JsonObject o = new JsonObject();
        o.add("charges", loaded);
        o.add("corbeille", bin);
        return o;
    }

    private static JsonObject describe(LitematicaBridge.Spot s) {
        JsonObject o = new JsonObject();
        JsonArray at = new JsonArray();
        at.add(s.origin().method_10263());
        at.add(s.origin().method_10264());
        at.add(s.origin().method_10260());
        o.add("position", at);
        o.addProperty("rotation", 90 * TURNS.indexOf(s.rotation()));
        o.addProperty("visible", s.enabled() && s.rendered());
        return o;
    }

    // --- holograms ---

    private static JsonObject load(JsonObject q) throws IOException {
        needLitematica();
        if (class_310.method_1551().field_1724 == null) throw new WorldBridge.Refused("Le joueur n'est dans aucun monde.");
        Path file = existing(q.get("fichier").getAsString());
        boolean turned = q.has("rotation");
        class_2470 rotation = class_2470.field_11467;
        if (turned) {
            int degrees = q.get("rotation").getAsInt();
            if (degrees % 90 != 0) throw new WorldBridge.Refused("Rotation : 0, 90, 180 ou 270.");
            rotation = TURNS.get(Math.floorMod(degrees / 90, 4));
        }
        class_2338 wanted = null;
        if (q.has("position")) {
            JsonArray p = q.getAsJsonArray("position");
            wanted = new class_2338(p.get(0).getAsInt(), p.get(1).getAsInt(), p.get(2).getAsInt());
        }
        List<LitematicaBridge.Spot> now = new ArrayList<>();
        for (LitematicaBridge.Loaded l : LitematicaBridge.loaded())
            if (l.file() != null && LitematicaBridge.same(l.file(), file)) now.addAll(l.spots());
        if (!now.isEmpty() && wanted == null && !turned) {
            JsonObject o = result("Déjà affiché.", List.of(relative(file)));
            o.add("hologramme", describe(now.get(0)));
            return o;
        }
        LitematicaBridge.Spot spot;
        if (!now.isEmpty()) {
            LitematicaBridge.Spot s = now.get(0);
            spot = new LitematicaBridge.Spot(wanted != null ? wanted : s.origin(), turned ? rotation : s.rotation(), s.mirror(), true, true, s.locked());
        } else {
            spot = LitematicaBridge.Spot.at(wanted != null ? wanted : usual(file));
            spot = new LitematicaBridge.Spot(spot.origin(), rotation, spot.mirror(), true, true, false);
        }
        String error = LitematicaBridge.check(file);
        if (error != null) throw new WorldBridge.Refused(error);
        LitematicaBridge.unload(List.of(file));
        LitematicaBridge.place(file, null, List.of(spot));
        JsonObject o = result(now.isEmpty() ? "Hologramme affiché." : "Hologramme déplacé.", List.of(relative(file)));
        o.add("hologramme", describe(spot));
        return o;
    }

    /** Where a file goes when nobody says: the place it was built for, otherwise in front of the player. */
    private static class_2338 usual(Path file) throws IOException {
        String name = file.getFileName().toString();
        if (name.startsWith("claude_") && name.endsWith(".litematic")) {
            Versions h = Versions.of(ClaudeCraft.workshop(), name.substring(7, name.length() - 10));
            Versions.Version v = h.current();
            if (v != null && LitematicaBridge.same(h.installed(ClaudeCraft.schematicsDir()), file)) {
                if (ClaudeCraft.elsewhere(v)) throw new WorldBridge.Refused("Construit pour " + v.dimension
                        + ", où le joueur n'est pas. Donner une position pour l'afficher quand même ici.");
                if (v.dimension != null) return new class_2338(v.min[0], v.min[1], v.min[2]);
                if (v.taille != null) return ClaudeCraft.inFront(v.taille[0], v.taille[2], v.min[1]);
            }
        }
        int[] size = LitematicaBridge.size(file);
        return ClaudeCraft.inFront(size[0], size[2], 0);
    }

    /** After the file changed on disk: same holograms, new content. */
    private static JsonObject reload(String name) throws IOException {
        needLitematica();
        Path file = existing(name);
        String error = LitematicaBridge.check(file);
        if (error != null) throw new WorldBridge.Refused(error);
        List<LitematicaBridge.Spot> spots = LitematicaBridge.unload(List.of(file));
        if (!spots.isEmpty()) LitematicaBridge.place(file, null, spots);
        return result(spots.isEmpty() ? "Aucun hologramme à rafraîchir." : "Hologramme rafraîchi.", List.of(relative(file)));
    }

    private static JsonObject unload(JsonObject q) {
        needLitematica();
        boolean all = q.has("tout") && q.get("tout").getAsBoolean();
        List<String> wanted = strings(q, "fichiers");
        if (!all && wanted.isEmpty()) throw new WorldBridge.Refused("Donner des fichiers, ou tout.");
        if (!all) for (String w : wanted) if (LitematicaBridge.loaded().stream().noneMatch(is(w)))
            throw new WorldBridge.Refused("« " + w + " » n'est pas chargé. Rien n'a été déchargé.");
        List<String> done = new ArrayList<>();
        for (LitematicaBridge.Loaded l : LitematicaBridge.unloadIf(l -> all || wanted.stream().anyMatch(w -> is(w).test(l))))
            done.add(l.file() == null ? l.name() : relative(l.file()));
        return result("Déchargé ; les fichiers restent dans le dossier.", done);
    }

    private static Predicate<LitematicaBridge.Loaded> is(String wanted) {
        String w = wanted.replace('\\', '/');
        return l -> {
            if (l.file() == null) return w.equalsIgnoreCase(l.name());
            String r = relative(l.file());
            return w.equalsIgnoreCase(r) || (w + ".litematic").equalsIgnoreCase(r);
        };
    }

    // --- deletion ---

    /** How long the player has to answer. The callers wait a little longer (world.py). */
    static long patience = 110_000;

    /** The question being asked; its answer is false for no, Escape, or anything that closes the popup. */
    private static final AtomicReference<CompletableFuture<Boolean>> ASKED = new AtomicReference<>();

    private static final class Popup extends class_410 {
        private final CompletableFuture<Boolean> answer;
        private final class_437 parent;

        Popup(CompletableFuture<Boolean> answer, class_437 parent, class_2561 title, class_2561 message) {
            super(yes -> {
                answer.complete(yes);
                class_310.method_1551().method_1507(parent);
            }, title, message);
            this.answer = answer;
            this.parent = parent;
        }

        @Override
        public void method_25432() { // removed: death, disconnection, another screen
            super.method_25432();
            answer.complete(false);
        }
    }

    /** Nothing is deleted without the player's yes in the game. Not on the game's thread: this waits. */
    static JsonObject confirmDelete(JsonObject q) throws Exception {
        CompletableFuture<Boolean> answer = new CompletableFuture<>();
        if (!ASKED.compareAndSet(null, answer))
            throw new WorldBridge.Refused("Une confirmation est déjà affichée au joueur. Attendre sa réponse, et donner tous les fichiers en un seul appel.");
        try {
            List<String> names = WorldBridge.onGame(() -> valid(strings(q, "fichiers")));
            long end = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(patience);
            for (boolean told = false; !WorldBridge.onGame(() -> popup(answer, names)) && System.nanoTime() < end; told = true) {
                if (!told) say("Ferme cet écran pour confirmer ou refuser une suppression de schematics.");
                Thread.sleep(200);
            }
            boolean yes, late = false;
            try {
                yes = answer.get(Math.max(0, end - System.nanoTime()), TimeUnit.NANOSECONDS);
            } catch (TimeoutException e) {
                late = answer.complete(false);
                yes = answer.join();
            }
            if (yes) return WorldBridge.onGame(() -> {
                try {
                    return delete(names);
                } catch (IOException e) {
                    throw new WorldBridge.Refused("Fichier inaccessible : " + e.getMessage());
                }
            });
            say(late ? "Pas de réponse : rien n'a été supprimé." : "Suppression refusée : rien n'a été supprimé.");
            throw new WorldBridge.Refused(late ? "Le joueur n'a pas répondu à la confirmation. Rien n'a été supprimé."
                    : "Le joueur a refusé la suppression dans le popup. Rien n'a été supprimé. Ne pas la redemander sans nouvelle demande de sa part.");
        } finally {
            answer.complete(false);
            ASKED.set(null);
            class_310 mc = class_310.method_1551();
            mc.execute(() -> {
                if (mc.field_1755 instanceof Popup p && p.answer == answer) mc.method_1507(p.parent);
            });
        }
    }

    /** Takes the question back, as a no. */
    static void dismiss() {
        CompletableFuture<Boolean> a = ASKED.get();
        if (a != null) a.complete(false);
    }

    private static List<String> valid(List<String> names) {
        if (names.isEmpty()) throw new WorldBridge.Refused("Donner au moins un fichier.");
        try {
            Set<String> l = new LinkedHashSet<>();
            for (String n : names) l.add(relative(existing(n)));
            return List.copyOf(l);
        } catch (IOException e) {
            throw new WorldBridge.Refused("Fichier inaccessible : " + e.getMessage());
        }
    }

    /** @return false when the player is busy in another screen: chat being typed, chest, inventory */
    private static boolean popup(CompletableFuture<Boolean> answer, List<String> names) {
        if (answer.isDone()) return true;
        class_310 mc = class_310.method_1551();
        class_437 now = mc.field_1755;
        if (mc.method_18506() != null || now != null && !(now instanceof class_433) && !(now instanceof class_442)) return false;
        int n = names.size(), shown = n > 8 ? 7 : n;
        StringBuilder text = new StringBuilder();
        for (String name : names.subList(0, shown)) text.append(name.replace("§", "")).append('\n');
        if (n > shown) text.append("et ").append(n - shown).append(" autres\n");
        text.append("\nPour annuler ensuite : /claude recuperer");
        Popup p = new Popup(answer, now, class_2561.method_43470(n == 1 ? "Supprimer ce schematic ?" : "Supprimer ces " + n + " schematics ?"),
                class_2561.method_43470(text.toString()));
        mc.method_1507(p);
        p.method_2125(15); // buttons asleep for a moment: a click meant for the game must not answer
        return true;
    }

    private static void say(String text) {
        class_310.method_1551().execute(() -> ClaudeCraft.show(ClaudeCraft.gray("[Claude] " + text)));
    }

    private static JsonObject delete(List<String> names) throws IOException {
        if (names.isEmpty()) throw new WorldBridge.Refused("Donner au moins un fichier.");
        Set<Path> files = new LinkedHashSet<>();
        for (String n : names) files.add(existing(n)); // all of them must be valid before anything moves
        int number = bins().stream().mapToInt(n -> n).max().orElse(0) + 1;
        Path home = Files.createDirectories(bin().resolve("" + number));
        Map<String, List<LitematicaBridge.Spot>> spots = new HashMap<>();
        List<String> done = new ArrayList<>();
        for (Path f : files) {
            String name = relative(f);
            if (ClaudeCraft.litematica()) {
                List<LitematicaBridge.Spot> s = LitematicaBridge.unload(List.of(f));
                if (!s.isEmpty()) spots.put(name, s);
            }
            Path to = home.resolve(name);
            Files.createDirectories(to.getParent());
            Files.move(f, to);
            done.add(name);
        }
        if (class_310.method_1551().field_1687 != null) REMOVED.put(number, new Removed(WorldBridge.dimension(), spots));
        ClaudeCraft.show(ClaudeCraft.gray("[Claude] Supprimé : " + shorten(done) + " ")
                .method_10852(ClaudeCraft.button("Annuler", "/claude recuperer " + number, false)));
        JsonObject o = result("Supprimé, avec les hologrammes. Récupérable dans la corbeille.", done);
        o.addProperty("numero", number);
        return o;
    }

    /** @param number 0 = the last deletion */
    static JsonObject recover(int number) throws IOException {
        List<Integer> all = bins();
        if (all.isEmpty()) throw new WorldBridge.Refused("La corbeille est vide.");
        int n = number == 0 ? all.get(all.size() - 1) : number;
        if (!all.contains(n)) throw new WorldBridge.Refused("Rien dans la corbeille au numéro " + n + ". Existants : " + all);
        Path home = bin().resolve("" + n);
        Removed removed = REMOVED.remove(n);
        boolean here = removed != null && class_310.method_1551().field_1687 != null && removed.dimension.equals(WorldBridge.dimension());
        List<String> done = new ArrayList<>();
        for (Path f : content(n)) {
            String name = name(home, f);
            Path to = root().resolve(name);
            int dot = to.getFileName().toString().lastIndexOf('.');
            String stem = to.getFileName().toString().substring(0, dot), kind = to.getFileName().toString().substring(dot);
            for (int i = 1; Files.exists(to); i++) to = to.resolveSibling(stem + "_recupere" + (i == 1 ? "" : i) + kind);
            Files.createDirectories(to.getParent());
            Files.move(f, to);
            done.add(relative(to));
            List<LitematicaBridge.Spot> spots = here ? removed.spots.get(name) : null;
            if (spots != null && ClaudeCraft.litematica() && LitematicaBridge.check(to) == null) LitematicaBridge.place(to, null, spots);
        }
        try (Stream<Path> s = Files.walk(home)) { // only empty folders are left
            for (Path p : s.sorted(Comparator.reverseOrder()).toList()) Files.delete(p);
        }
        return result("Récupéré.", done);
    }

    // --- paths ---

    private static Path bin() {
        return ClaudeCraft.workshop().resolveSibling("corbeille");
    }

    private static List<Integer> bins() throws IOException {
        if (!Files.isDirectory(bin())) return List.of();
        List<Integer> l = new ArrayList<>();
        try (Stream<Path> s = Files.list(bin())) {
            for (Path p : s.toList()) {
                String n = p.getFileName().toString();
                if (n.matches("\\d{1,8}") && !content(Integer.parseInt(n)).isEmpty()) l.add(Integer.parseInt(n));
            }
        }
        l.sort(null);
        return l;
    }

    private static List<Path> content(int n) throws IOException {
        try (Stream<Path> s = Files.walk(bin().resolve("" + n))) {
            return s.filter(Files::isRegularFile).sorted().toList();
        }
    }

    private static Path root() {
        return ClaudeCraft.schematicsDir().toAbsolutePath().normalize();
    }

    private static String name(Path from, Path file) {
        return from.relativize(file).toString().replace('\\', '/');
    }

    private static String relative(Path file) {
        Path p = file.toAbsolutePath().normalize();
        return p.startsWith(root()) ? name(root(), p) : p.getFileName().toString();
    }

    /** A schematic that exists inside the schematics folder, links included. */
    private static Path existing(String name) throws IOException {
        for (String n : new String[]{name, name + ".litematic"}) {
            Path p;
            try {
                p = root().resolve(n).normalize();
            } catch (InvalidPathException e) {
                break;
            }
            if (!p.startsWith(root()) || !Files.isRegularFile(p)) continue;
            String file = p.getFileName().toString().toLowerCase(Locale.ROOT);
            if (p.toRealPath().startsWith(root().toRealPath()) && KINDS.contains(file.substring(file.lastIndexOf('.') + 1))) return p;
        }
        throw new WorldBridge.Refused("Schematic introuvable : « " + name + " ». L'outil fichiers donne la liste. Rien n'a été fait.");
    }

    private static void needLitematica() {
        if (!ClaudeCraft.litematica()) throw new WorldBridge.Refused("Litematica n'est pas installé.");
    }

    private static List<String> strings(JsonObject q, String key) {
        List<String> l = new ArrayList<>();
        if (q.has(key)) for (JsonElement e : q.getAsJsonArray(key)) l.add(e.getAsString());
        return l;
    }

    static String shorten(List<String> names) {
        return names.size() <= 4 ? String.join(", ", names) : String.join(", ", names.subList(0, 4)) + " et " + (names.size() - 4) + " autres";
    }

    private static JsonObject result(String message, List<String> files) {
        JsonObject o = new JsonObject();
        o.addProperty("resultat", message);
        JsonArray a = new JsonArray();
        files.forEach(a::add);
        o.add("fichiers", a);
        return o;
    }
}
