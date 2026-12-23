package aibuilder;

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
import net.minecraft.ChatFormatting;
import net.minecraft.commands.arguments.blocks.BlockStateParser;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.MutableComponent;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The commands, the settings and the requests. What depends on the version of the game is in Game, Canvas, Window and the mixins. */
public final class AiBuilder implements ClientModInitializer {
    public static final class Config {
        /** Path to claude.exe; empty = automatic search. */
        String claudePath = "";
        /** Path to python.exe, for the building tools; empty = automatic search. */
        String pythonPath = "";
        /** auto (or empty) = Claude picks one for each creation; default = the account's; otherwise the model to use every time. */
        String model = "auto";
        /** auto (or empty) = picked for each creation; default = Claude Code's own; otherwise low, medium, high, xhigh or max. */
        String effort = MEDIUM;
        /** Lets Claude read the loaded blocks and the player's position. */
        boolean worldAccess = true;
        /** Show new builds in Litematica straight away. */
        boolean autoPlace = true;
        /** Progress popup over the game, outside the menu: detailed, compact, bar or off. */
        String hud = "off";
        /** The dashboard of the request is shown beside the conversation in the menu. */
        boolean dashboard = true;
        /** Claude shows a 3D preview and waits before creating a hologram. */
        boolean previewFirst = true;
    }

    private static final String PYTHON_COMMAND = "winget install Python.Python.3.13 --scope user";
    private static final String DEFAULT = "default";
    private static final String AUTO = "auto";
    private static final String MEDIUM = "medium";
    private static final List<String> MODELS = List.of(AUTO, "fable", "opus", "sonnet", "haiku", DEFAULT);
    private static final List<String> EFFORTS = List.of("low", MEDIUM, "high", "xhigh", "max", DEFAULT);
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
    private static final Pattern BUILD = Pattern.compile("```build\\s*(.*?)```", Pattern.DOTALL);
    private static final ExecutorService WORKER = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "Litematica AI Builder");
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
    private static volatile boolean busy;
    /** The request being handled, to remember what a preview answers to. */
    private static volatile String current = "";
    private static int previews;
    /** Whether the request being handled showed the player a construction to approve. */
    private static volatile boolean previewed;

    @Override
    public void onInitializeClient() {
        Path dir = FabricLoader.getInstance().getConfigDir();
        configFile = dir.resolve("claudecraft.json");
        Migration.run(dir.resolve("claudecraft"));
        cli = new ClaudeCli(dir.resolve("claudecraft"));
        studio = new Studio(dir.resolve("claudecraft"));
        try {
            if (Files.exists(configFile)) {
                Config loaded = GSON.fromJson(Files.readString(configFile), Config.class);
                if (loaded != null) config = loaded;
                if ("defaut".equals(config.model)) config.model = DEFAULT; // before the mod was in English
                if (!Popup.MODES.contains(config.hud)) config.hud = "off";
                if ("defaut".equals(config.effort)) config.effort = DEFAULT;
                if (auto(config.effort)) config.effort = MEDIUM; // Claude used to choose it
            } else {
                saveConfig();
            }
        } catch (IOException | JsonParseException e) {
            System.err.println("[Litematica AI Builder] unreadable config, default values used: " + e);
        }
        try {
            WorldBridge.start(dir.resolve("claudecraft").resolve("bridge.json"), () -> config.worldAccess);
        } catch (IOException e) {
            System.err.println("[Litematica AI Builder] world access unavailable: " + e);
        }
        instructions = text("/ai-builder-instructions.txt");
        studioInstructions = text("/ai-builder-studio.txt");
        choiceInstructions = text("/ai-builder-choice.txt");
        try (InputStream in = AiBuilder.class.getResourceAsStream("/ai-builder-guide.md")) {
            Files.createDirectories(dir.resolve("claudecraft"));
            Files.write(dir.resolve("claudecraft").resolve("README.md"), in.readAllBytes());
        } catch (IOException e) {
            System.err.println("[Litematica AI Builder] guide not saved: " + e);
        }
        clearPreviews();
        Conversation.load(dir.resolve("claudecraft").resolve("conversations"), Conversation.claudeSessions());
        Runtime.getRuntime().addShutdownHook(new Thread(() -> cli.cancel()));
    }

    private static String text(String resource) {
        try (InputStream in = AiBuilder.class.getResourceAsStream(resource)) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8).replace("{mc}", Game.version());
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void saveConfig() throws IOException {
        Files.createDirectories(configFile.getParent());
        Files.writeString(configFile, GSON.toJson(config));
    }

    /** Adds /claude to the client's command tree, for coloring and completion only. */
    public static <S> void addToTree(CommandDispatcher<S> dispatcher) {
        LiteralArgumentBuilder<S> root = LiteralArgumentBuilder.<S>literal("claude").executes(c -> 1);
        for (String sub : new String[]{"help", "setup", "new", "stop", "settings", "versions", "revert", "recover", "trials", "popup", "menu", "preview"})
            root.then(LiteralArgumentBuilder.<S>literal(sub).executes(c -> 1));
        choices(root, "model", MODELS);
        choices(root, "effort", EFFORTS);
        choices(root, "world", List.of("yes", "no"));
        root.then(RequiredArgumentBuilder.<S, String>argument("request", StringArgumentType.greedyString()).executes(c -> 1));
        dispatcher.register(root);
    }

    private static <S> void choices(LiteralArgumentBuilder<S> root, String name, List<String> values) {
        root.then(LiteralArgumentBuilder.<S>literal(name).executes(c -> 1)
                .then(RequiredArgumentBuilder.<S, String>argument("value", StringArgumentType.word())
                        .suggests((c, b) -> {
                            values.stream().filter(v -> v.startsWith(b.getRemaining())).forEach(b::suggest);
                            return b.buildFuture();
                        }).executes(c -> 1)));
    }

    /** @return true when the command was ours and must not reach the server */
    public static boolean onCommand(String command) {
        if (!command.equals("claude") && !command.startsWith("claude ")) return false;
        String request = command.substring("claude".length()).trim(), text = english(request);
        if (text.isEmpty() || text.equals("help")) {
            help();
        } else if (text.equals("setup")) {
            setup();
        } else if (text.equals("setup python")) {
            if (busy) error("A request is in progress: wait for its end, or type /claude stop.");
            else {
                busy = true;
                studio.portable.begin();
                background(AiBuilder::installPython);
            }
        } else if (text.equals("new")) {
            newConversation();
        } else if (text.equals("stop")) {
            LitematicaFiles.dismiss();
            if (busy) {
                cli.cancel();
                studio.portable.cancel();
            }
            else info("No request in progress.");
        } else if (text.equals("settings") || text.equals("model") || text.equals("effort") || text.equals("world")) {
            settings();
        } else if (text.matches("trials( (accept|off))?")) {
            try {
                if (!text.equals("trials")) studio.trials(text.endsWith("accept"));
                trials();
            } catch (IOException e) {
                error("Not saved: " + e.getMessage());
            }
        } else if (text.equals("popup")) {
            show(gray("[Claude] Progress popup: "));
            row("Popup", "popup", Popup.MODES, config.hud);
        } else if (text.matches("popup (" + String.join("|", Popup.MODES) + ")")) {
            popup(text.substring(6));
            info("Popup: " + config.hud + ".");
        } else if (text.matches("model \\S+")) {
            String model = text.substring(6).trim();
            if (!model.matches("[A-Za-z0-9._\\[\\]-]+") || model.startsWith("-")) {
                error("Invalid model name.");
                return true;
            }
            config.model = model;
            changed(model.equals(AUTO) ? "Model: auto. Claude will choose for each creation."
                    : model.equals(DEFAULT) ? "Model: your account's." : "Model: " + model + ", for every request.");
        } else if (text.matches("effort \\S+")) {
            String effort = text.substring(7).trim();
            if (!EFFORTS.contains(effort)) {
                error("Unknown effort. Choices: " + String.join(", ", EFFORTS));
                return true;
            }
            config.effort = effort;
            changed(effort.equals(DEFAULT) ? "Effort: the default one." : "Effort: " + effort + ", for every request.");
        } else if (text.matches("world (yes|no)")) {
            config.worldAccess = text.endsWith("yes");
            changed(config.worldAccess ? "Claude sees the blocks loaded around you and your position." : "Claude no longer sees the world.");
        } else if (text.matches("recover( \\d{1,8})?")) {
            try { // Already on the game's thread.
                var done = LitematicaFiles.recover(text.length() > 8 ? Integer.parseInt(text.substring(8)) : 0);
                List<String> names = new ArrayList<>();
                done.getAsJsonArray("files").forEach(f -> names.add(f.getAsString()));
                info("Recovered: " + LitematicaFiles.shorten(names));
                Conversation.current().notes.add("the player recovered from the trash: " + LitematicaFiles.shorten(names));
            } catch (WorldBridge.Refused e) {
                error(e.getMessage());
            } catch (IOException e) {
                error("Recovery failed: " + e.getMessage());
            }
        } else if (text.matches("menu( [0-9a-f-]{36})?")) {
            if (text.length() > 5) Conversation.open(text.substring(5));
            ChatMenu.open();
        } else if (text.matches("preview( [a-z0-9_]+)?")) {
            preview(text.substring(7).trim());
        } else if (text.matches("versions( \\S+)?")) {
            versions(text.substring(8).trim());
        } else if (text.matches("revert( [a-z0-9_]+)??( \\d+)?")) {
            if (busy) error("A request is in progress: /claude stop to cancel it.");
            else {
                busy = true;
                background(() -> goBack(text.substring(6).trim()));
            }
        } else {
            submit(request, List.of());
        }
        return true;
    }

    /** @return false when Claude is already working */
    static boolean submit(String request, List<Attachment> files) {
        if (busy) {
            error("Claude is already working: wait for the answer or type /claude stop.");
            return false;
        }
        busy = true;
        current = request;
        previewed = false;
        cli.begin();
        Progress.begin(request.isBlank() ? "Request" : request, studio.workshop());
        // The game's chat only gets the beginning of a long request; the menu keeps it all.
        String flat = request.replaceAll("\\s+", " "), brief = flat.length() > 200 ? flat.substring(0, 200) + "..." : flat;
        Conversation.current().used(flat.replace("§", ""));
        if (!files.isEmpty()) brief += files.size() == 1 ? " (1 file)" : " (" + files.size() + " files)";
        chat(Component.literal("You > ").withStyle(ChatFormatting.GRAY)
                .append(Component.literal(brief).withStyle(ChatFormatting.WHITE)));
        for (String line : request.replace("\r", "").replace("§", "").split("\n")) Transcript.text(Transcript.Kind.PLAYER, Component.literal(line));
        for (Attachment a : files) Transcript.add(new Transcript.Entry(Transcript.Kind.PLAYER, null, null, Picture.of(a)));
        step("Claude is thinking...");
        Conversation.current().save();
        background(() -> work(request, files, config.previewFirst));
        return true;
    }

    /** The task belongs to the conversation shown now, even if the player goes to another one meanwhile. busy must be set already. */
    private static void background(Runnable task) {
        Conversation c = Conversation.begin();
        WORKER.execute(() -> {
            try {
                task.run();
            } finally {
                Transcript.step(c, null);
                c.save();
                Conversation.end();
                busy = false;
            }
        });
    }

    // --- Conversations: the player can leave the one where Claude works, its answer still goes there ---

    static void newConversation() {
        Conversation.start();
        chat(gray("[Claude] New conversation. The others are in the menu.")); // the menu shows its welcome text instead
    }

    static void open(Conversation c) {
        Conversation.open(c);
    }

    static void delete(Conversation c) {
        try {
            Conversation.delete(c);
        } catch (IOException e) {
            error("Conversation not deleted, try again: " + e.getMessage());
        }
    }

    static boolean busy() {
        return busy;
    }

    static boolean previewFirst() {
        return config.previewFirst;
    }

    static void togglePreviewFirst() {
        config.previewFirst = !config.previewFirst;
        try {
            saveConfig();
        } catch (IOException e) {
            error("Config not saved: " + e.getMessage());
        }
    }

    static Attachment read(Path file) throws IOException, InterruptedException {
        return Attachment.read(file, studio, config.pythonPath);
    }

    /** The commands of the first versions were in French: they still work, but only as whole commands. */
    private static final Map<String, String> FRENCH = Map.of("aide", "help", "installation", "setup", "nouveau", "new", "reglages", "settings",
            "modele", "model", "monde", "world", "revenir", "revert", "recuperer", "recover");

    private static String english(String command) {
        String[] w = command.split(" ", 2);
        String first = FRENCH.get(w[0]), rest = w.length < 2 ? "" : w[1];
        if (first == null) return command;
        if (first.equals("model") && rest.equals("defaut")) rest = DEFAULT;
        if (first.equals("world")) rest = rest.equals("oui") ? "yes" : rest.equals("non") ? "no" : rest;
        return (first + " " + rest).trim();
    }

    private static void work(String text, List<Attachment> files, boolean previewFirst) {
        try {
            adoptEdits();
            Path mcp = studio.prepare(config.pythonPath, litematicsDir());
            String prompt = prompt(text, files, previewFirst);
            Choice choice = choose(files.isEmpty() ? text : text + "\n[attached: " + (files.stream().anyMatch(a -> a.model != null) ? "3D model" : "picture") + " to look at]");
            if (mcp != null) {
                String[] last = {""};
                String answer = ask(prompt, files, studioInstructions, choice, mcp, (tool, input) -> {
                    Progress.tool(tool, input, machine(tool, input));
                    String step = progress(tool);
                    if (step != null && !step.equals(last[0])) step(step);
                    last[0] = step == null ? last[0] : step;
                });
                Conversation.current().notes.clear();
                Studio.Delivery d = studio.takeDelivery();
                Transcript.step(Conversation.current(), null);
                say(answer.trim());
                if (d != null || previewed) Progress.delivered();
                if (d != null) receive(d, text);
                return;
            }
            if (!pythonHintShown) {
                pythonHintShown = true;
                info("Python was not found: builds in simple mode. For better results:");
                offerPython();
            }
            String reply = ask(prompt, files, instructions, choice, null, (tool, input) -> {});
            Conversation.current().notes.clear();
            Blueprint blueprint = null;
            Matcher m = BUILD.matcher(reply);
            if (m.find()) {
                say(BUILD.matcher(reply).replaceAll("").trim());
                step("Generating the litematic...");
                try {
                    blueprint = Blueprint.parse(m.group(1), AiBuilder::canonical);
                } catch (RuntimeException e) {
                    step("Invalid plan, asking for a correction...");
                    String fixed = ask("Your build block is invalid: " + e.getMessage()
                            + ". Send back only the complete, corrected build block.", List.of(), instructions, choice, null, (tool, input) -> {});
                    m = BUILD.matcher(fixed);
                    if (!m.find()) throw new ClaudeCli.Failure("Claude did not send a corrected plan.");
                    blueprint = Blueprint.parse(m.group(1), AiBuilder::canonical);
                }
            } else {
                say(reply.trim());
            }
            if (blueprint != null) save(blueprint, text, previewFirst);
        } catch (ClaudeCli.Failure e) {
            error(e.getMessage());
        } catch (Exception e) {
            e.printStackTrace();
            error("Error: " + e.getMessage());
        } finally {
            Progress.end();
        }
    }

    static String popup() {
        return config.hud;
    }

    static boolean dashboard() {
        return config.dashboard;
    }

    static void toggleDashboard() {
        config.dashboard = !config.dashboard;
        try {
            saveConfig();
        } catch (IOException e) {
            System.err.println("[Litematica AI Builder] dashboard choice not saved: " + e);
        }
    }

    static void popup(String mode) {
        config.hud = mode;
        try {
            saveConfig();
        } catch (IOException e) {
            System.err.println("[Litematica AI Builder] popup choice not saved: " + e);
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
        String model = imposed(Choice.orderedModel(text), config.model), ordered = Choice.orderedEffort(text);
        String effort = ordered != null ? ordered : config.effort.equals(DEFAULT) ? "" : config.effort;
        Choice c = Choice.NONE;
        if (model == null) try {
            c = Choice.parse(cli.once(Choice.question(text, Conversation.current().latest, lastModel), choiceInstructions, config.claudePath, Choice.ROUTER, Choice.SECONDS)).avoiding(text);
        } catch (ClaudeCli.Failure e) {
            if (cli.isCancelled() || ClaudeCli.find(config.claudePath) == null) throw e;
            // The request itself matters more than the best settings for it.
            System.err.println("[Litematica AI Builder] automatic choice failed: " + e.getMessage());
        }
        boolean creation = c != Choice.NONE;
        c = c.with(model, effort);
        if (creation && !c.model().isEmpty()) lastModel = c.model();
        Progress.model(label(c.model()) + ", " + label(c.effort()), creation);
        if (creation || model != null || ordered != null)
            step("Model: " + label(c.model()) + (c.modelImposed() ? " (imposed)" : "") + ", effort: " + label(c.effort()) + (ordered != null ? " (imposed)" : "")
                    + (creation && !c.reason().isEmpty() ? ". " + c.reason() : ""));
        return c;
    }

    private static String ask(String text, List<Attachment> files, String system, Choice choice, Path mcp,
                              java.util.function.BiConsumer<String, com.google.gson.JsonObject> onTool)
            throws IOException, InterruptedException, ClaudeCli.Failure {
        try {
            return send(text, files, system, choice.model(), choice.effort(), mcp, onTool);
        } catch (ClaudeCli.Failure e) {
            // A model picked for the player may be out of reach of the account; one the player asked for must not be swapped.
            if (choice.modelImposed() || choice.model().isEmpty() || cli.isCancelled()
                    || !e.getMessage().toLowerCase(java.util.Locale.ROOT).matches("(?s).*(credit|limit|access|model|plan).*")) throw e;
            info(choice.model() + " is not available: carrying on with your account's model.");
            lastModel = null;
            return send(text, files, system, "", choice.effort(), mcp, onTool);
        }
    }

    private static String send(String text, List<Attachment> files, String system, String model, String effort, Path mcp,
                               java.util.function.BiConsumer<String, com.google.gson.JsonObject> onTool)
            throws IOException, InterruptedException, ClaudeCli.Failure {
        try {
            return cli.ask(text, files, system, config.claudePath, model, effort, mcp, onTool);
        } catch (ClaudeCli.Lost e) {
            Conversation.current().session = null;
            info("Claude no longer has the memory of this conversation: it starts again from this message.");
            return cli.ask(text, files, system, config.claudePath, model, effort, mcp, onTool);
        }
    }

    /** Whether this call shows that the request is about a farm, a circuit or a duplication. */
    private static boolean machine(String tool, com.google.gson.JsonObject input) {
        return tool.endsWith("__trial") || tool.endsWith("__guide") && input != null && input.has("guide")
                && List.of("method", "redstone").contains(input.get("guide").getAsString());
    }

    /** What to tell the player while Claude works; null = nothing. */
    private static String progress(String tool) {
        int cut = tool.lastIndexOf("__");
        return switch (cut < 0 ? tool : tool.substring(cut + 2)) {
            case "WebSearch" -> "Claude is searching the Internet...";
            case "WebFetch" -> "Claude is reading a web page...";
            case "guide" -> "Claude is reading its building guides...";
            case "build" -> "Claude is building and checking the render...";
            case "edit" -> "Claude is correcting its build...";
            case "search_world" -> "Claude is looking for the place in the world...";
            case "capture_world" -> "Claude is studying the terrain...";
            case "load" -> "Claude is showing a hologram...";
            case "unload" -> "Claude is unloading litematics...";
            case "delete" -> "Claude wants to delete files: it is up to you to confirm.";
            case "restore" -> "Claude is going back to an old version...";
            case "trial" -> "Claude is trying the machine in a test server...";
            case "states" -> "Claude is checking the orientations...";
            case "preview" -> "Claude is preparing the 3D preview...";
            case "view" -> "Claude is examining the litematic...";
            case "compare" -> "Claude is checking the changes...";
            default -> null;
        };
    }

    /** Asks the game itself whether a block state exists, and returns it with all its properties. */
    static String canonical(String state) {
        try {
            return BlockStateParser.serialize(Game.block(state));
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

    static Path litematicsDir() {
        return litematica() ? LitematicaBridge.directory() : FabricLoader.getInstance().getGameDir().resolve("schematics");
    }

    // --- Versions ---

    private static String prompt(String text, List<Attachment> files, boolean previewFirst) {
        StringBuilder s = new StringBuilder();
        String where = config.worldAccess ? WorldBridge.context() : null;
        if (where != null) s.append("[Game: ").append(where).append("]\n");
        for (String n : List.copyOf(Conversation.current().notes)) s.append("[Mod: ").append(n).append("]\n");
        for (Attachment a : files) s.append("[Mod: ").append(a.describe()).append("]\n");
        if (previewFirst) s.append("[Mod: preview first. A new or changed build must be shown with a 3D preview and approved before it is delivered]\n");
        return s.isEmpty() ? text : s.append('\n').append(text).toString();
    }

    /** Notices the litematics the player saved over since last time, before anything can replace them. */
    private static void adoptEdits() throws IOException {
        for (Versions h : Versions.all(studio.workshop())) {
            Versions.Version v = h.adoptEdits(litematicsDir());
            if (v == null) continue;
            Conversation.current().notes.add("the player edited \"" + h.slug + "\" by hand; it is now version " + v.n + ", and its script now starts from it");
            info("Your edits to " + h.installed(litematicsDir()).getFileName() + " are kept as version " + v.n + ".");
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
        Preview p = Transcript.preview(d.construction());
        if (p != null) p.created = true;
    }

    private static void save(Blueprint b, String request, boolean previewFirst) throws Exception {
        if (!b.problems.isEmpty()) {
            String list = String.join(", ", b.problems);
            error("Unknown elements ignored: " + (list.length() > 200 ? list.substring(0, 200) + "..." : list));
        }
        Versions h = Versions.of(studio.workshop(), b.name);
        // A plan only replaces a construction of the same conversation; otherwise the shared name is a coincidence.
        for (int n = 2; !Conversation.current().ours.contains(h.slug) && (h.current() != null || Files.exists(h.installed(litematicsDir()))); n++)
            h = Versions.of(studio.workshop(), Versions.slug(b.name).substring(0, Math.min(36, Versions.slug(b.name).length())) + "_" + n);
        Conversation.current().ours.add(h.slug);
        Versions.Version v = new Versions.Version();
        v.name = b.name;
        v.size = new int[]{b.sizeX, b.sizeY, b.sizeZ};
        v.blocks = b.blocks.size();
        v.min = new int[]{b.minX, b.minY, b.minZ};
        Path tmp = Files.createTempFile("ai-builder", ".litematic");
        try {
            LitematicWriter.write(b, tmp);
            if (previewFirst) {
                preview(new Preview(b.name, h.slug, null, keep(tmp, ".litematic"), null, v, request, v.size, v.blocks));
                info("Nothing is created yet: approve the preview in the menu, or ask for a change.");
            } else deliver(h, v, tmp, null, request);
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    // --- 3D previews ---

    private static Path previewDir() {
        return studio.workshop().resolveSibling("previews");
    }

    /** The previews of the last session are of no use: the conversation they belong to is gone. */
    private static void clearPreviews() {
        if (!Files.isDirectory(previewDir())) return;
        try (var s = Files.list(previewDir())) {
            for (Path p : s.toList()) if (p.getFileName().toString().matches("\\d+\\.(litematic|py)")) Files.deleteIfExists(p);
        } catch (IOException e) {
            System.err.println("[Litematica AI Builder] old previews not removed: " + e);
        }
    }

    private static synchronized Path keep(Path file, String kind) throws IOException {
        Files.createDirectories(previewDir());
        return Files.copy(file, previewDir().resolve(++previews + kind), StandardCopyOption.REPLACE_EXISTING);
    }

    /** Shows it in the menu, and says so in the chat when the menu is closed. */
    private static void preview(Preview p) {
        preview(p, Conversation.current());
    }

    private static void preview(Preview p, Conversation c) {
        Transcript.step(c, null);
        Transcript.add(c, new Transcript.Entry(Transcript.Kind.CLAUDE, null, p, null));
        Minecraft mc = Minecraft.getInstance();
        mc.execute(() -> {
            if (!(Game.screen() instanceof ChatScreen)) chat(gray("[Claude] 3D preview of " + p.title.replace("§", "") + " ").append(button("Open", "/claude menu " + c.id(), false)));
        });
    }

    /** Asked by the preview tool: a construction of the workshop (its files were frozen by server.py), or a file of the player. */
    static com.google.gson.JsonObject showPreview(com.google.gson.JsonObject q) throws IOException {
        // This runs on the game's thread, but for Claude.
        Conversation c = Conversation.working() == null ? Conversation.shown() : Conversation.working();
        if (q.has("file")) {
            Path file = LitematicaFiles.existing(q.get("file").getAsString());
            String name = LitematicaFiles.relative(file);
            preview(new Preview(name, null, name, keep(file, ".litematic"), null, null, null, null, 0), c);
        } else {
            Versions.Version v = GSON.fromJson(q, Versions.Version.class);
            String slug = Versions.slug(q.get("construction").getAsString());
            Path home = studio.workshop().resolve(slug);
            previewed = true;
            preview(new Preview(v.name, slug, null, keep(home.resolve("preview.litematic"), ".litematic"), keep(home.resolve("preview.py"), ".py"), v, current, v.size, v.blocks), c);
        }
        return new com.google.gson.JsonObject();
    }

    /** /claude preview: the current version of a construction. */
    private static void preview(String name) {
        try {
            Versions h = history(name);
            if (h == null) return;
            Versions.Version v = h.current();
            preview(new Preview(h.slug + ", version " + v.n, h.slug, null, keep(h.file(v), ".litematic"), null, null, null, v.size, v.blocks));
            ChatMenu.open();
        } catch (IOException e) {
            error("Preview impossible: " + e.getMessage());
        }
    }

    /** The player approves a preview: exactly what they saw is delivered, without asking Claude again. */
    static void accept(Preview p) {
        if (busy || p.created || !p.usable()) return;
        busy = true;
        p.created = true;
        background(() -> {
            try {
                if (p.owned != null) {
                    com.google.gson.JsonObject q = new com.google.gson.JsonObject();
                    q.addProperty("op", "load");
                    q.addProperty("file", p.owned);
                    info(p.owned + ": " + onGame(() -> LitematicaFiles.answer(q)).get("result").getAsString());
                    return;
                }
                adoptEdits();
                Versions h = Versions.of(studio.workshop(), p.slug);
                deliver(h, p.version, p.file, p.script, p.request);
                h.restoreWorkshop(p.version); // the next change starts from what was approved
                Conversation.current().notes.add("the player approved the 3D preview of \"" + p.slug + "\": the mod delivered it as version " + p.version.n
                        + ", and its script is the one of that version. Do not deliver it again");
            } catch (Exception e) {
                p.created = false;
                e.printStackTrace();
                error("Error: " + e.getMessage());
            }
        });
    }

    private static void deliver(Versions h, Versions.Version v, Path file, Path script, String request) throws Exception {
        List<Path> old = h.importOld(litematicsDir(), studio.workshop(), v.name, v.min);
        Versions.Version before = h.current();
        v.origin = "claude";
        v.request = request.length() > 200 ? request.substring(0, 200) + "..." : request;
        h.add(v, file, script);
        if (script == null) h.restoreWorkshop(v);
        install(h, v, before, old);
    }

    /** Makes v the only file of this construction in the litematics folder, and its hologram the only one in the world. */
    private static void install(Versions h, Versions.Version v, Versions.Version before, List<Path> alsoOld) throws Exception {
        Path file = h.installed(litematicsDir());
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
            if (!litematica()) return "Litematica is not installed: the file is in the schematics folder.";
            if (!failed && spots.isEmpty()) return elsewhere(v) ? "The terrain is in " + v.dimension + ": load the file there from Litematica, with the origin "
                    + v.min[0] + " " + v.min[1] + " " + v.min[2] + "." : "The file is in Litematica's list (M key).";
            if (!failed) try {
                LitematicaBridge.place(file, v.name, spots);
                BlockPos p = spots.get(0).origin();
                return "Hologram at " + p.getX() + " " + p.getY() + " " + p.getZ() + ".";
            } catch (Throwable t) {
                t.printStackTrace();
            }
            return "It could not be shown automatically: load the file from the Litematica menu (M key).";
        });
        Conversation.current().latest = h.slug;
        info(file.getFileName() + ", version " + v.n + (v.size == null || v.blocks == 0 ? "" : ": " + v.size[0] + "x" + v.size[1] + "x" + v.size[2]
                + ", " + v.blocks + " blocks"));
        info(where);
        if (before != null && before != v)
            show(gray("Version " + before.n + " was removed, but kept in the history. ")
                    .append(button("Go back to it", "/claude revert " + h.slug + " " + before.n, false)).append(gray(" "))
                    .append(button("Versions", "/claude versions " + h.slug, false)));
    }

    /** Built for a place in a dimension the player is not in. */
    static boolean elsewhere(Versions.Version v) {
        return v.dimension != null && Minecraft.getInstance().level != null && !v.dimension.equals(WorldBridge.dimension());
    }

    /** Where to show v, given where the player had the holograms of the version it replaces. */
    private static List<LitematicaBridge.Spot> spots(List<LitematicaBridge.Spot> old, Versions.Version v, Versions.Version before) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || elsewhere(v)) return List.of();
        boolean sameAxes = before != null && java.util.Objects.equals(before.dimension, v.dimension);
        if (!old.isEmpty() && (sameAxes || v.dimension == null)) {
            if (!sameAxes) return old;
            List<LitematicaBridge.Spot> moved = new ArrayList<>();
            for (LitematicaBridge.Spot s : old)
                moved.add(s.shifted(v.min[0] - before.min[0], v.min[1] - before.min[1], v.min[2] - before.min[2]));
            return moved;
        }
        if (old.isEmpty() && !config.autoPlace) return List.of();
        if (v.dimension != null) return List.of(LitematicaBridge.Spot.at(new BlockPos(v.min[0], v.min[1], v.min[2])));
        return List.of(LitematicaBridge.Spot.at(v.size == null ? inFront(10, 10, v.min[1]) : inFront(v.size[0], v.size[2], v.min[1])));
    }

    /** Lowest corner for a build of this size, a few blocks ahead of the player. */
    static BlockPos inFront(int sizeX, int sizeZ, int minY) {
        Minecraft mc = Minecraft.getInstance();
        BlockPos p = mc.player.blockPosition();
        int x = p.getX() - sizeX / 2, z = p.getZ() - sizeZ / 2;
        switch (mc.player.getDirection().getSerializedName()) {
            case "south" -> z = p.getZ() + 3;
            case "north" -> z = p.getZ() - 2 - sizeZ;
            case "east" -> x = p.getX() + 3;
            default -> x = p.getX() - 2 - sizeX;
        }
        return new BlockPos(x, p.getY() + minY, z);
    }

    private static <T> T onGame(java.util.function.Supplier<T> task) throws Exception {
        try {
            return CompletableFuture.supplyAsync(task, Minecraft.getInstance()).get(60, TimeUnit.SECONDS);
        } catch (ExecutionException e) {
            throw e.getCause() instanceof Exception x ? x : e;
        }
    }

    /** The named construction, or the last one touched; null after telling the player there is none. */
    private static Versions history(String name) throws IOException {
        List<Versions> all = Versions.all(studio.workshop());
        String wanted = name.isEmpty() ? Conversation.current().latest : name;
        for (Versions h : all) if (h.slug.equals(wanted)) return h;
        if (name.isEmpty() && !all.isEmpty()) return all.get(0);
        error(all.isEmpty() ? "No version saved yet." : "No construction \"" + name + "\".");
        return null;
    }

    private static void versions(String name) {
        try {
            Versions h = history(name);
            if (h == null) return;
            info("Versions of " + h.slug + ":");
            List<Versions.Version> l = h.list();
            if (l.size() > 15) info("(the last 15 of " + l.size() + ")");
            for (Versions.Version v : l.subList(Math.max(0, l.size() - 15), l.size())) {
                boolean now = v == h.current();
                String what = v.request == null ? "" : v.request.length() > 50 ? v.request.substring(0, 50) + "..." : v.request;
                show(gray(" " + v.n + ". " + new SimpleDateFormat("yyyy-MM-dd HH:mm").format(new Date(v.date)) + " ")
                        .append(Component.literal(what.replace("§", "") + " ").withStyle(ChatFormatting.WHITE))
                        .append(now ? gray("(current)") : button("Go back", "/claude revert " + h.slug + " " + v.n, false)));
            }
            List<Versions> all = Versions.all(studio.workshop());
            if (all.size() > 1) {
                MutableComponent others = gray("Others: ");
                for (Versions o : all.subList(0, Math.min(9, all.size())))
                    if (!o.slug.equals(h.slug)) others.append(button(o.slug, "/claude versions " + o.slug, false)).append(gray(" "));
                show(others);
            }
        } catch (IOException e) {
            error("Unreadable history: " + e.getMessage());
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
            if (v == null) error(number.isEmpty() ? "There is no older version." : "No version " + number + ".");
            else if (v == before && Files.exists(h.installed(litematicsDir()))) info("Version " + v.n + " is already the one shown.");
            else {
                h.restoreWorkshop(v);
                install(h, v, before, List.of());
                Conversation.current().notes.add("the player went back to version " + v.n + " of \"" + h.slug + "\"; its script is the one of that version");
            }
        } catch (Exception e) {
            e.printStackTrace();
            error("Error: " + e.getMessage());
        }
    }

    // --- Settings ---

    private static void changed(String message) {
        try {
            saveConfig();
            info(message);
        } catch (IOException e) {
            error("Config not saved: " + e.getMessage());
        }
    }

    private static String label(String setting) {
        return setting == null || setting.isBlank() ? "default" : setting;
    }

    private static void settings() {
        row("Model", "model", MODELS, auto(config.model) ? AUTO : config.model);
        row("Effort", "effort", EFFORTS, config.effort);
        row("See the world", "world", List.of("yes", "no"), config.worldAccess ? "yes" : "no");
        info("Model auto = Claude chooses for each creation. Any other choice applies to every request.");
        info("Click to change. More effort = more care, but slower and more expensive.");
    }

    private static void row(String title, String command, List<String> values, String current) {
        MutableComponent line = gray(title + ": ");
        if (!values.contains(current)) line.append(button(current, "/claude " + command + " " + current, true)).append(gray(" "));
        for (String v : values) line.append(button(v, "/claude " + command + " " + v, v.equals(current))).append(gray(" "));
        show(line);
    }

    static MutableComponent gray(String text) {
        return Component.literal(text).withStyle(ChatFormatting.GRAY);
    }

    static MutableComponent button(String label, String command, boolean selected) {
        return Component.literal("[" + label + "]").withStyle(selected ? ChatFormatting.GOLD : ChatFormatting.GREEN)
                .withStyle(s -> Game.runs(s, command, command));
    }

    // --- Chat output ---

    private static void help() {
        info("/claude <request>: talk to Claude or ask for a build");
        info("/claude menu, or the key of the menu (J unless you changed it): the chat in a window, for long messages, pictures and 3D previews");
        info("/claude preview: see a construction in 3D");
        info("/claude setup: install and connect Claude Code");
        info("/claude new: start a new conversation (the menu lists them all)");
        info("/claude stop: cancel the request in progress");
        info("/claude settings: choose the model, the effort and the world access");
        info("/claude popup: also show the progress over the game, outside the menu");
        info("/claude trials: let Claude try its machines in a test server");
        info("/claude versions: see the versions of a construction");
        info("/claude recover: undo the last deletion of files");
        info("/claude revert [number]: put back the previous version, or another one");
    }

    private static void trials() {
        if (!Studio.trialsPossible()) {
            info("Trials are not available here: the test server needs Java 21, and this version of Minecraft runs on Java " + Runtime.version().feature() + ".");
            return;
        }
        if (studio.trialsEnabled()) {
            show(gray("[Claude] Trials are on: Claude runs its farms and circuits in a test server before delivering them. ").append(button("turn off", "/claude trials off", false)));
            return;
        }
        info("Claude can try its farms and circuits before delivering them, in a Minecraft server that runs on this PC only, in an empty world. Your worlds are never touched.");
        info("At the first trial, the mod downloads the official server from Mojang (about 60 MB). A trial uses the processor for one to three minutes, and up to 1 GB of memory per machine.");
        info("Using the server means that you accept the Minecraft EULA: https://aka.ms/MinecraftEULA");
        show(gray("[Claude] ").append(button("I accept the EULA, turn on", "/claude trials accept", false)));
    }

    private static void setup() {
        info("1. Open PowerShell and install Claude Code. Keep the window open until the end (more than 300 MB):");
        copyable("irm https://claude.ai/install.ps1 | iex");
        info("2. Sign in to your Claude account (paid plan or API account):");
        copyable("& \"$env:USERPROFILE\\.local\\bin\\claude.exe\"");
        info("3. Install Python, for detailed builds, if you do not have it:");
        offerPython();
        info("4. Come back to the game and type /claude hello");
        info("Full guide: config/claudecraft/README.md, in the folder of your profile");
    }

    /** A button where the mod can do it, otherwise the command to copy. */
    private static void offerPython() {
        if (!PortablePython.possible()) {
            copyable(PYTHON_COMMAND);
            return;
        }
        show(gray("  ").append(button("Install Python (" + PortablePython.MEGABYTES + ")", "/claude setup python", false))
                .append(gray(" from python.org, in the mod's folder only")));
    }

    private static void installPython() {
        try {
            if (studio.python(config.pythonPath) != null) {
                info("Python is already there: detailed builds are available.");
                return;
            }
            if (!PortablePython.possible()) {
                info("The mod cannot install Python on this PC. Install Python 3.9 or newer yourself:");
                copyable(PYTHON_COMMAND);
                return;
            }
            int[] shown = {0};
            step("Downloading Python from python.org...");
            studio.portable.install(percent -> {
                if (percent < shown[0] + 25 || percent >= 100) return;
                shown[0] = percent - percent % 25;
                step("Downloading Python: " + shown[0] + "%");
            });
            if (studio.python(config.pythonPath) == null) throw new IOException("it does not start on this PC");
            info("Python is installed: detailed builds are available, no need to restart the game.");
        } catch (IOException | InterruptedException e) {
            error("Python was not installed: " + (e instanceof java.net.UnknownHostException ? "no connection to python.org" : e.getMessage())
                    + ". Try again with /claude setup python, or install it yourself:");
            copyable(PYTHON_COMMAND);
        }
    }

    private static void copyable(String command) {
        show(Component.literal("  " + command + " ").withStyle(ChatFormatting.AQUA)
                .append(Component.literal("[Copy]").withStyle(ChatFormatting.GREEN))
                .withStyle(s -> Game.copies(s, command, "Click to copy")));
    }

    private static void say(String text) {
        if (text.isEmpty()) return;
        boolean first = true;
        for (String line : text.replace("\r", "").replace("§", "").split("\n+")) {
            MutableComponent body = Component.literal(line).withStyle(ChatFormatting.WHITE);
            chat(first ? Component.literal("Claude > ").withStyle(ChatFormatting.GOLD).append(body) : body);
            Transcript.text(Transcript.Kind.CLAUDE, Component.literal(line));
            first = false;
        }
    }

    /** A step of the request in progress: a line in the game's chat, and a single line in the menu until the result is there. */
    private static void step(String text) {
        chat(gray("[Claude] " + text));
        Transcript.step(Conversation.current(), text);
    }

    private static void info(String text) {
        chat(Component.literal("[Claude] " + text).withStyle(ChatFormatting.GRAY));
        Transcript.text(Transcript.Kind.INFO, Component.literal(text));
    }

    static void error(String text) {
        chat(Component.literal("[Claude] " + text).withStyle(ChatFormatting.RED));
        Transcript.text(Transcript.Kind.ERROR, Component.literal(text));
    }

    static void show(Component text) {
        Transcript.text(Transcript.Kind.INFO, text);
        chat(text);
    }

    /** The game's chat only, not the menu. */
    private static void chat(Component text) {
        Minecraft.getInstance().execute(() -> Game.chat(text));
    }
}
