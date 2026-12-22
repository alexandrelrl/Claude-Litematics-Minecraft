package claudecraft;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonParseException;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.builder.RequiredArgumentBuilder;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.class_124;
import net.minecraft.class_2259;
import net.minecraft.class_2338;
import net.minecraft.class_2558;
import net.minecraft.class_2561;
import net.minecraft.class_2568;
import net.minecraft.class_310;
import net.minecraft.class_5250;
import net.minecraft.class_7923;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Minecraft names are Fabric "intermediary" names, so the mod compiles without a remapping step:
 * class_310 = client, class_2561 = text, class_2338 = block position, class_7923 = registries.
 */
public final class ClaudeCraft implements ClientModInitializer {
    public static final class Config {
        /** Path to claude.exe; empty = automatic search. */
        String claudePath = "";
        /** Path to python.exe, for the building tools; empty = automatic search. */
        String pythonPath = "";
        /** auto (or empty) = Claude picks one for each creation; defaut = the account's; otherwise the model to use every time. */
        String model = "auto";
        /** auto (or empty) = picked for each creation; defaut = Claude Code's own; otherwise low, medium, high, xhigh or max. */
        String effort = "auto";
        /** Lets Claude read the loaded blocks and the player's position. */
        boolean worldAccess = true;
        /** Show new builds in Litematica straight away. */
        boolean autoPlace = true;
    }

    private static final String DEFAULT = "defaut";
    private static final String AUTO = "auto";
    private static final List<String> MODELS = List.of(AUTO, "fable", "opus", "sonnet", "haiku", DEFAULT);
    private static final List<String> EFFORTS = List.of(AUTO, "low", "medium", "high", "xhigh", "max", DEFAULT);
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
    private static final Pattern BUILD = Pattern.compile("```build\\s*(.*?)```", Pattern.DOTALL);
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "ClaudeCraft");
        t.setDaemon(true);
        return t;
    });

    private static Config config = new Config();
    private static Path configFile;
    /** Without Python, Claude describes the build in JSON; with it, Claude uses the Litematica Studio tools. */
    private static String instructions;
    private static String studioInstructions;
    private static String choiceInstructions;
    /** Model of the last creation, as a hint for the next choice. */
    private static volatile String lastModel;
    private static Studio studio;
    private static boolean pythonHintShown;
    private static ClaudeCli cli;
    /** What happened between two requests and Claude must know: a restored version, a build edited by hand. */
    private static final List<String> notes = Collections.synchronizedList(new ArrayList<>());
    /** Simple mode: constructions of the current conversation, the only ones a new plan may replace. */
    private static final Set<String> ours = ConcurrentHashMap.newKeySet();
    /** Construction that /claude versions and /claude revenir talk about. */
    private static volatile String latest;
    private static volatile boolean busy;

    @Override
    public void onInitializeClient() {
        Path dir = FabricLoader.getInstance().getConfigDir();
        configFile = dir.resolve("claudecraft.json");
        cli = new ClaudeCli(dir.resolve("claudecraft"));
        studio = new Studio(dir.resolve("claudecraft"));
        try {
            if (Files.exists(configFile)) {
                Config loaded = GSON.fromJson(Files.readString(configFile), Config.class);
                if (loaded != null) config = loaded;
            } else {
                saveConfig();
            }
        } catch (IOException | JsonParseException e) {
            System.err.println("[ClaudeCraft] config illisible, valeurs par défaut utilisées : " + e);
        }
        try {
            WorldBridge.start(dir.resolve("claudecraft").resolve("pont.json"), () -> config.worldAccess);
        } catch (IOException e) {
            System.err.println("[ClaudeCraft] acces au monde indisponible : " + e);
        }
        instructions = text("/claudecraft-instructions.txt");
        studioInstructions = text("/claudecraft-studio.txt");
        choiceInstructions = text("/claudecraft-choix.txt");
        try (InputStream in = ClaudeCraft.class.getResourceAsStream("/LISEZMOI.md")) {
            Files.createDirectories(dir.resolve("claudecraft"));
            Files.write(dir.resolve("claudecraft").resolve("LISEZMOI.md"), in.readAllBytes());
        } catch (IOException e) {
            System.err.println("[ClaudeCraft] guide non enregistre : " + e);
        }
        Runtime.getRuntime().addShutdownHook(new Thread(() -> cli.cancel()));
    }

    private static String text(String resource) {
        try (InputStream in = ClaudeCraft.class.getResourceAsStream(resource)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void saveConfig() throws IOException {
        Files.createDirectories(configFile.getParent());
        Files.writeString(configFile, GSON.toJson(config));
    }

    /** Adds /claude to the client's command tree, for colouring and completion only. */
    public static <S> void addToTree(CommandDispatcher<S> dispatcher) {
        LiteralArgumentBuilder<S> root = LiteralArgumentBuilder.<S>literal("claude").executes(c -> 1);
        for (String sub : new String[]{"aide", "installation", "nouveau", "stop", "reglages", "versions", "revenir", "recuperer"})
            root.then(LiteralArgumentBuilder.<S>literal(sub).executes(c -> 1));
        choices(root, "modele", MODELS);
        choices(root, "effort", EFFORTS);
        choices(root, "monde", List.of("oui", "non"));
        root.then(RequiredArgumentBuilder.<S, String>argument("demande", StringArgumentType.greedyString()).executes(c -> 1));
        dispatcher.register(root);
    }

    private static <S> void choices(LiteralArgumentBuilder<S> root, String name, List<String> values) {
        root.then(LiteralArgumentBuilder.<S>literal(name).executes(c -> 1)
                .then(RequiredArgumentBuilder.<S, String>argument("valeur", StringArgumentType.word())
                        .suggests((c, b) -> {
                            values.stream().filter(v -> v.startsWith(b.getRemaining())).forEach(b::suggest);
                            return b.buildFuture();
                        }).executes(c -> 1)));
    }

    /** @return true when the command was ours and must not reach the server */
    public static boolean onCommand(String command) {
        if (!command.equals("claude") && !command.startsWith("claude ")) return false;
        String text = command.substring("claude".length()).trim();
        if (text.isEmpty() || text.equals("aide")) {
            help();
        } else if (text.equals("installation")) {
            installation();
        } else if (text.equals("nouveau")) {
            if (busy) error("Une demande est en cours : /claude stop pour l'annuler.");
            else {
                cli.reset();
                notes.clear();
                ours.clear();
                info("Nouvelle conversation.");
            }
        } else if (text.equals("stop")) {
            LitematicaFiles.dismiss();
            if (busy) cli.cancel();
            else info("Aucune demande en cours.");
        } else if (text.equals("reglages") || text.equals("modele") || text.equals("effort") || text.equals("monde")) {
            settings();
        } else if (text.matches("modele \\S+")) {
            String model = text.substring(7).trim();
            if (!model.matches("[A-Za-z0-9._\\[\\]-]+") || model.startsWith("-")) {
                error("Nom de modèle invalide.");
                return true;
            }
            config.model = model;
            changed(model.equals(AUTO) ? "Modèle : auto. Claude choisira selon chaque création."
                    : model.equals(DEFAULT) ? "Modèle : celui de ton compte." : "Modèle : " + model + ", pour toutes les demandes.");
        } else if (text.matches("effort \\S+")) {
            String effort = text.substring(7).trim();
            if (!EFFORTS.contains(effort)) {
                error("Effort inconnu. Choix : " + String.join(", ", EFFORTS));
                return true;
            }
            config.effort = effort;
            changed(effort.equals(AUTO) ? "Effort : auto. Claude choisira selon chaque création."
                    : effort.equals(DEFAULT) ? "Effort : celui par défaut." : "Effort : " + effort + ", pour toutes les demandes.");
        } else if (text.matches("monde (oui|non)")) {
            config.worldAccess = text.endsWith("oui");
            changed(config.worldAccess ? "Claude voit les blocs chargés autour de toi et ta position." : "Claude ne voit plus le monde.");
        } else if (text.matches("recuperer( \\d{1,8})?")) {
            try { // Already on the game's thread.
                var done = LitematicaFiles.recover(text.length() > 10 ? Integer.parseInt(text.substring(10)) : 0);
                List<String> names = new ArrayList<>();
                done.getAsJsonArray("fichiers").forEach(f -> names.add(f.getAsString()));
                info("Récupéré : " + LitematicaFiles.shorten(names));
                notes.add("le joueur a récupéré de la corbeille : " + LitematicaFiles.shorten(names));
            } catch (WorldBridge.Refused e) {
                error(e.getMessage());
            } catch (IOException e) {
                error("Récupération impossible : " + e.getMessage());
            }
        } else if (text.matches("versions( \\S+)?")) {
            versions(text.substring(8).trim());
        } else if (text.matches("revenir( [a-z0-9_]+)??( \\d+)?")) {
            if (busy) error("Une demande est en cours : /claude stop pour l'annuler.");
            else {
                busy = true;
                WORKER.execute(() -> goBack(text.substring(7).trim()));
            }
        } else if (busy) {
            error("Claude travaille déjà : attends sa réponse ou tape /claude stop.");
        } else {
            busy = true;
            cli.begin();
            show(class_2561.method_43470("Toi > ").method_27692(class_124.field_1080)
                    .method_10852(class_2561.method_43470(text).method_27692(class_124.field_1068)));
            info("Claude réfléchit...");
            WORKER.execute(() -> work(text));
        }
        return true;
    }

    private static void work(String text) {
        try {
            adoptEdits();
            Path mcp = studio.prepare(config.pythonPath, schematicsDir());
            String prompt = prompt(text);
            Choice choice = choose(text);
            if (mcp != null) {
                String[] last = {""};
                String answer = ask(prompt, studioInstructions, choice, mcp, (tool, input) -> {
                    String step = progress(tool);
                    if (step != null && !step.equals(last[0])) info(step);
                    last[0] = step == null ? last[0] : step;
                });
                notes.clear();
                Studio.Delivery d = studio.takeDelivery();
                say(answer.trim());
                if (d != null) receive(d, text);
                return;
            }
            if (!pythonHintShown) {
                pythonHintShown = true;
                info("Python est introuvable : constructions en mode simple. Pour de meilleurs r\u00e9sultats, /claude installation");
            }
            String reply = ask(prompt, instructions, choice, null, (tool, input) -> {});
            notes.clear();
            Blueprint blueprint = null;
            Matcher m = BUILD.matcher(reply);
            if (m.find()) {
                say(BUILD.matcher(reply).replaceAll("").trim());
                info("Génération du schematic...");
                try {
                    blueprint = Blueprint.parse(m.group(1), ClaudeCraft::canonical);
                } catch (RuntimeException e) {
                    info("Plan invalide, je demande une correction...");
                    String fixed = ask("Ton bloc build est invalide : " + e.getMessage()
                            + ". Renvoie uniquement le bloc build complet et corrigé.", instructions, choice, null, (tool, input) -> {});
                    m = BUILD.matcher(fixed);
                    if (!m.find()) throw new ClaudeCli.Failure("Claude n'a pas renvoyé de plan corrigé.");
                    blueprint = Blueprint.parse(m.group(1), ClaudeCraft::canonical);
                }
            } else {
                say(reply.trim());
            }
            if (blueprint != null) save(blueprint, text);
        } catch (ClaudeCli.Failure e) {
            error(e.getMessage());
        } catch (Exception e) {
            e.printStackTrace();
            error("Erreur : " + e.getMessage());
        } finally {
            busy = false;
        }
    }

    private static boolean auto(String setting) {
        return setting == null || setting.isBlank() || setting.equals(AUTO);
    }

    /** What the player imposes, by the request first and by the settings otherwise; null = left to Claude. */
    private static String imposed(String ordered, String setting) {
        return ordered != null ? ordered : auto(setting) ? null : setting.equals(DEFAULT) ? "" : setting;
    }

    private static Choice choose(String text) throws IOException, InterruptedException, ClaudeCli.Failure {
        String model = imposed(Choice.orderedModel(text), config.model), effort = imposed(Choice.orderedEffort(text), config.effort);
        Choice c = Choice.NONE;
        if (model == null || effort == null) try {
            c = Choice.parse(cli.once(Choice.question(text, latest, lastModel, model), choiceInstructions, config.claudePath, Choice.ROUTER, Choice.SECONDS));
        } catch (ClaudeCli.Failure e) {
            if (cli.isCancelled() || ClaudeCli.find(config.claudePath) == null) throw e;
            // The request itself matters more than the best settings for it.
            System.err.println("[ClaudeCraft] choix automatique impossible : " + e.getMessage());
        }
        boolean creation = c != Choice.NONE;
        c = c.with(model, effort);
        if (creation && !c.model().isEmpty()) lastModel = c.model();
        if (creation || model != null || effort != null)
            info("Modèle : " + label(c.model()) + (c.modelImposed() ? " (imposé)" : "") + ", effort : " + label(c.effort()) + (c.effortImposed() ? " (imposé)" : "")
                    + (creation && !c.reason().isEmpty() ? ". " + c.reason() : ""));
        return c;
    }

    private static String ask(String text, String system, Choice choice, Path mcp,
                              java.util.function.BiConsumer<String, com.google.gson.JsonObject> onTool)
            throws IOException, InterruptedException, ClaudeCli.Failure {
        try {
            return cli.ask(text, system, config.claudePath, choice.model(), choice.effort(), mcp, onTool);
        } catch (ClaudeCli.Failure e) {
            // A model picked for the player may be out of reach of the account; one the player asked for must not be swapped.
            if (choice.modelImposed() || choice.model().isEmpty() || cli.isCancelled()
                    || !e.getMessage().toLowerCase(java.util.Locale.ROOT).matches("(?s).*(credit|limit|access|model|plan).*")) throw e;
            info(choice.model() + " n'est pas disponible : je continue avec le modèle de ton compte.");
            lastModel = null;
            return cli.ask(text, system, config.claudePath, "", choice.effort(), mcp, onTool);
        }
    }

    /** What to tell the player while Claude works; null = nothing. */
    private static String progress(String tool) {
        return switch (tool.substring(tool.lastIndexOf("__") + 2)) {
            case "consulter" -> "Claude consulte ses guides de construction...";
            case "construire" -> "Claude construit et regarde le rendu...";
            case "modifier" -> "Claude corrige sa construction...";
            case "chercher_monde" -> "Claude cherche l'endroit dans le monde...";
            case "capturer_monde" -> "Claude observe le terrain...";
            case "charger" -> "Claude affiche un hologramme...";
            case "decharger" -> "Claude décharge des schematics...";
            case "supprimer" -> "Claude veut supprimer des fichiers : à toi de confirmer.";
            case "restaurer" -> "Claude reprend une ancienne version...";
            case "voir" -> "Claude examine le schematic...";
            case "comparer" -> "Claude v\u00e9rifie les changements...";
            default -> null;
        };
    }

    /** Asks the game itself whether a block state exists, and returns it with all its properties. */
    static String canonical(String state) {
        try {
            return class_2259.method_9685(class_2259.method_41957(class_7923.field_41175, state, false).comp_622());
        } catch (CommandSyntaxException e) {
            return null;
        }
    }

    static boolean litematica() {
        return FabricLoader.getInstance().isModLoaded("litematica");
    }

    static Path workshop() {
        return studio.workshop();
    }

    static Path schematicsDir() {
        return litematica() ? LitematicaBridge.directory() : FabricLoader.getInstance().getGameDir().resolve("schematics");
    }

    // --- Versions ---

    private static String prompt(String text) {
        StringBuilder s = new StringBuilder();
        String where = config.worldAccess ? WorldBridge.context() : null;
        if (where != null) s.append("[Jeu : ").append(where).append("]\n");
        for (String n : List.copyOf(notes)) s.append("[Mod : ").append(n).append("]\n");
        return s.isEmpty() ? text : s.append('\n').append(text).toString();
    }

    /** Notices the schematics the player saved over since last time, before anything can replace them. */
    private static void adoptEdits() throws IOException {
        for (Versions h : Versions.all(studio.workshop())) {
            Versions.Version v = h.adoptEdits(schematicsDir());
            if (v == null) continue;
            notes.add("le joueur a modifié « " + h.slug + " » à la main ; c'est la version " + v.n + ", et son script part maintenant d'elle");
            info("Tes retouches de " + h.installed(schematicsDir()).getFileName() + " sont gardées en version " + v.n + ".");
        }
    }

    private static void receive(Studio.Delivery d, String request) throws Exception {
        Versions h = Versions.of(studio.workshop(), d.construction());
        if (d.build() == null) {
            Versions.Version v = h.get(d.restored());
            if (v != null) install(h, v, h.current(), List.of());
            return;
        }
        deliver(h, d.build(), d.file(), d.script(), request);
    }

    private static void save(Blueprint b, String request) throws Exception {
        if (!b.problems.isEmpty()) {
            String list = String.join(", ", b.problems);
            error("Éléments inconnus ignorés : " + (list.length() > 200 ? list.substring(0, 200) + "..." : list));
        }
        Versions h = Versions.of(studio.workshop(), b.name);
        // A plan only replaces a construction of the same conversation; otherwise the shared name is a coincidence.
        for (int n = 2; !ours.contains(h.slug) && (h.current() != null || Files.exists(h.installed(schematicsDir()))); n++)
            h = Versions.of(studio.workshop(), Versions.slug(b.name).substring(0, Math.min(36, Versions.slug(b.name).length())) + "_" + n);
        ours.add(h.slug);
        Versions.Version v = new Versions.Version();
        v.nom = b.name;
        v.taille = new int[]{b.sizeX, b.sizeY, b.sizeZ};
        v.blocs = b.blocks.size();
        v.min = new int[]{b.minX, b.minY, b.minZ};
        Path tmp = Files.createTempFile("claudecraft", ".litematic");
        try {
            LitematicWriter.write(b, tmp);
            deliver(h, v, tmp, null, request);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    private static void deliver(Versions h, Versions.Version v, Path file, Path script, String request) throws Exception {
        List<Path> old = h.importOld(schematicsDir(), studio.workshop(), v.nom, v.min);
        Versions.Version before = h.current();
        v.origine = "claude";
        v.demande = request.length() > 200 ? request.substring(0, 200) + "..." : request;
        h.add(v, file, script);
        if (script == null) h.restoreWorkshop(v);
        install(h, v, before, old);
    }

    /** Makes v the only file of this construction in the schematics folder, and its hologram the only one in the world. */
    private static void install(Versions h, Versions.Version v, Versions.Version before, List<Path> alsoOld) throws Exception {
        Path file = h.installed(schematicsDir());
        Files.createDirectories(file.getParent());
        List<Path> old = new ArrayList<>(alsoOld);
        if (!old.contains(file)) old.add(file);
        String where = onGame(() -> {
            List<LitematicaBridge.Spot> spots = null;
            boolean failed = false;
            if (litematica()) try {
                spots = spots(LitematicaBridge.unload(old), v, before);
            } catch (Throwable t) { // A Litematica update may change its internal classes.
                t.printStackTrace();
                failed = true;
            }
            try {
                Path tmp = file.resolveSibling(file.getFileName() + ".tmp");
                Files.copy(h.file(v), tmp, StandardCopyOption.REPLACE_EXISTING);
                Files.move(tmp, file, StandardCopyOption.REPLACE_EXISTING);
                for (Path p : alsoOld) if (!p.equals(file)) Files.deleteIfExists(p);
                if (h.current() != v) h.select(v);
            } catch (IOException e) {
                throw new java.io.UncheckedIOException(e);
            }
            if (!litematica()) return "Litematica n'est pas installé : le fichier est dans le dossier schematics.";
            if (!failed && spots.isEmpty()) return elsewhere(v) ? "Le terrain est dans " + v.dimension + " : charge le fichier là-bas depuis Litematica, à l'origine "
                    + v.min[0] + " " + v.min[1] + " " + v.min[2] + "." : "Le fichier est dans la liste de Litematica (touche M).";
            if (!failed) try {
                LitematicaBridge.place(file, v.nom, spots);
                class_2338 p = spots.get(0).origin();
                return "Hologramme en " + p.method_10263() + " " + p.method_10264() + " " + p.method_10260() + ".";
            } catch (Throwable t) {
                t.printStackTrace();
            }
            return "Affichage automatique impossible : charge le fichier depuis le menu Litematica (touche M).";
        });
        latest = h.slug;
        info(file.getFileName() + ", version " + v.n + (v.taille == null || v.blocs == 0 ? "" : " : " + v.taille[0] + "x" + v.taille[1] + "x" + v.taille[2]
                + ", " + v.blocs + " blocs"));
        info(where);
        if (before != null && before != v)
            show(gray("La version " + before.n + " est retirée, mais gardée dans l'historique. ")
                    .method_10852(button("Y revenir", "/claude revenir " + h.slug + " " + before.n, false)).method_10852(gray(" "))
                    .method_10852(button("Versions", "/claude versions " + h.slug, false)));
    }

    /** Built for a place in a dimension the player is not in. */
    static boolean elsewhere(Versions.Version v) {
        return v.dimension != null && class_310.method_1551().field_1687 != null && !v.dimension.equals(WorldBridge.dimension());
    }

    /** Where to show v, given where the player had the holograms of the version it replaces. */
    private static List<LitematicaBridge.Spot> spots(List<LitematicaBridge.Spot> old, Versions.Version v, Versions.Version before) {
        class_310 mc = class_310.method_1551();
        if (mc.field_1724 == null || elsewhere(v)) return List.of();
        boolean sameAxes = before != null && java.util.Objects.equals(before.dimension, v.dimension);
        if (!old.isEmpty() && (sameAxes || v.dimension == null)) {
            if (!sameAxes) return old;
            List<LitematicaBridge.Spot> moved = new ArrayList<>();
            for (LitematicaBridge.Spot s : old)
                moved.add(s.shifted(v.min[0] - before.min[0], v.min[1] - before.min[1], v.min[2] - before.min[2]));
            return moved;
        }
        if (old.isEmpty() && !config.autoPlace) return List.of();
        if (v.dimension != null) return List.of(LitematicaBridge.Spot.at(new class_2338(v.min[0], v.min[1], v.min[2])));
        return List.of(LitematicaBridge.Spot.at(v.taille == null ? inFront(10, 10, v.min[1]) : inFront(v.taille[0], v.taille[2], v.min[1])));
    }

    /** Lowest corner for a build of this size, a few blocks ahead of the player. */
    static class_2338 inFront(int sizeX, int sizeZ, int minY) {
        class_310 mc = class_310.method_1551();
        class_2338 p = mc.field_1724.method_24515();
        int x = p.method_10263() - sizeX / 2, z = p.method_10260() - sizeZ / 2;
        switch (mc.field_1724.method_5735().method_15434()) {
            case "south" -> z = p.method_10260() + 3;
            case "north" -> z = p.method_10260() - 2 - sizeZ;
            case "east" -> x = p.method_10263() + 3;
            default -> x = p.method_10263() - 2 - sizeX;
        }
        return new class_2338(x, p.method_10264() + minY, z);
    }

    private static <T> T onGame(java.util.function.Supplier<T> task) throws Exception {
        try {
            return CompletableFuture.supplyAsync(task, class_310.method_1551()).get(60, TimeUnit.SECONDS);
        } catch (ExecutionException e) {
            throw e.getCause() instanceof Exception x ? x : e;
        }
    }

    /** The named construction, or the last one touched; null after telling the player there is none. */
    private static Versions history(String name) throws IOException {
        List<Versions> all = Versions.all(studio.workshop());
        String wanted = name.isEmpty() ? latest : name;
        for (Versions h : all) if (h.slug.equals(wanted)) return h;
        if (name.isEmpty() && !all.isEmpty()) return all.get(0);
        error(all.isEmpty() ? "Aucune version enregistrée pour l'instant." : "Aucune construction « " + name + " ».");
        return null;
    }

    private static void versions(String name) {
        try {
            Versions h = history(name);
            if (h == null) return;
            info("Versions de " + h.slug + " :");
            List<Versions.Version> l = h.list();
            if (l.size() > 15) info("(les 15 dernières sur " + l.size() + ")");
            for (Versions.Version v : l.subList(Math.max(0, l.size() - 15), l.size())) {
                boolean now = v == h.current();
                String what = v.demande == null ? "" : v.demande.length() > 50 ? v.demande.substring(0, 50) + "..." : v.demande;
                show(gray(" " + v.n + ". " + new SimpleDateFormat("dd/MM HH:mm").format(new Date(v.date)) + " ")
                        .method_10852(class_2561.method_43470(what.replace("§", "") + " ").method_27692(class_124.field_1068))
                        .method_10852(now ? gray("(actuelle)") : button("Revenir", "/claude revenir " + h.slug + " " + v.n, false)));
            }
            List<Versions> all = Versions.all(studio.workshop());
            if (all.size() > 1) {
                class_5250 others = gray("Autres : ");
                for (Versions o : all.subList(0, Math.min(9, all.size())))
                    if (!o.slug.equals(h.slug)) others.method_10852(button(o.slug, "/claude versions " + o.slug, false)).method_10852(gray(" "));
                show(others);
            }
        } catch (IOException e) {
            error("Historique illisible : " + e.getMessage());
        }
    }

    /** @param args "", "3", "tour" or "tour 3" */
    private static void goBack(String args) {
        try {
            adoptEdits();
            String[] w = args.split(" ");
            String number = w[w.length - 1].matches("\\d{1,6}") ? w[w.length - 1] : "";
            Versions h = history(args.substring(0, args.length() - number.length()).trim());
            if (h == null) return;
            Versions.Version before = h.current(), v = number.isEmpty() ? h.previous() : h.get(Integer.parseInt(number));
            if (v == null) error(number.isEmpty() ? "Il n'y a pas de version plus ancienne." : "Pas de version " + number + ".");
            else if (v == before && Files.exists(h.installed(schematicsDir()))) info("La version " + v.n + " est déjà celle affichée.");
            else {
                h.restoreWorkshop(v);
                install(h, v, before, List.of());
                notes.add("le joueur est revenu à la version " + v.n + " de « " + h.slug + " » ; son script est celui de cette version");
            }
        } catch (Exception e) {
            e.printStackTrace();
            error("Erreur : " + e.getMessage());
        } finally {
            busy = false;
        }
    }

    // --- Settings ---

    private static void changed(String message) {
        try {
            saveConfig();
            info(message);
        } catch (IOException e) {
            error("Config non enregistrée : " + e.getMessage());
        }
    }

    private static String label(String setting) {
        return setting == null || setting.isBlank() ? "par défaut" : setting;
    }

    private static void settings() {
        row("Modèle", "modele", MODELS, auto(config.model) ? AUTO : config.model);
        row("Effort", "effort", EFFORTS, auto(config.effort) ? AUTO : config.effort);
        row("Voir le monde", "monde", List.of("oui", "non"), config.worldAccess ? "oui" : "non");
        info("auto = Claude choisit pour chaque création. Un autre choix s'impose à toutes les demandes.");
        info("Clique pour changer. Plus d'effort = plus soigné, mais plus lent et plus coûteux.");
    }

    private static void row(String title, String command, List<String> values, String current) {
        class_5250 line = gray(title + " : ");
        if (!values.contains(current)) line.method_10852(button(current, "/claude " + command + " " + current, true)).method_10852(gray(" "));
        for (String v : values) line.method_10852(button(v, "/claude " + command + " " + v, v.equals(current))).method_10852(gray(" "));
        show(line);
    }

    static class_5250 gray(String text) {
        return class_2561.method_43470(text).method_27692(class_124.field_1080);
    }

    static class_5250 button(String label, String command, boolean selected) {
        return class_2561.method_43470("[" + label + "]").method_27692(selected ? class_124.field_1065 : class_124.field_1060)
                .method_27694(s -> s.method_10958(new class_2558.class_10609(command))
                        .method_10949(new class_2568.class_10613(class_2561.method_43470(command))));
    }

    // --- Chat output ---

    private static void help() {
        info("/claude <demande> : parler à Claude ou demander une construction");
        info("/claude installation : installer et connecter Claude Code");
        info("/claude nouveau : oublier la conversation");
        info("/claude stop : annuler la demande en cours");
        info("/claude reglages : choisir le modèle, l'effort et l'accès au monde");
        info("/claude versions : voir les versions d'une construction");
        info("/claude recuperer : annuler la dernière suppression de fichiers");
        info("/claude revenir [numéro] : remettre la version précédente, ou une autre");
    }

    private static void installation() {
        info("1. Ouvre PowerShell et installe Claude Code. Garde la fen\u00eatre ouverte jusqu'au bout (plus de 300 Mo) :");
        copyable("irm https://claude.ai/install.ps1 | iex");
        info("2. Connecte-toi \u00e0 ton compte Claude (abonnement payant ou compte API) :");
        copyable("& \"$env:USERPROFILE\\.local\\bin\\claude.exe\"");
        info("3. Installe Python, pour les constructions d\u00e9taill\u00e9es :");
        copyable("winget install Python.Python.3.13 --scope user");
        info("4. Reviens en jeu et tape /claude salut");
        info("Guide complet : config/claudecraft/LISEZMOI.md, dans le dossier de ton profil");
    }

    private static void copyable(String command) {
        show(class_2561.method_43470("  " + command + " ").method_27692(class_124.field_1075)
                .method_10852(class_2561.method_43470("[Copier]").method_27692(class_124.field_1060))
                .method_27694(s -> s.method_10958(new class_2558.class_10606(command))
                        .method_10949(new class_2568.class_10613(class_2561.method_43470("Clique pour copier")))));
    }

    private static void say(String text) {
        if (text.isEmpty()) return;
        boolean first = true;
        for (String line : text.replace("\r", "").replace("§", "").split("\n+")) {
            class_5250 body = class_2561.method_43470(line).method_27692(class_124.field_1068);
            show(first ? class_2561.method_43470("Claude > ").method_27692(class_124.field_1065).method_10852(body) : body);
            first = false;
        }
    }

    private static void info(String text) {
        show(class_2561.method_43470("[Claude] " + text).method_27692(class_124.field_1080));
    }

    private static void error(String text) {
        show(class_2561.method_43470("[Claude] " + text).method_27692(class_124.field_1061));
    }

    static void show(class_2561 text) {
        class_310 mc = class_310.method_1551();
        mc.execute(() -> {
            if (mc.field_1724 != null) mc.field_1724.method_7353(text, false);
        });
    }
}
