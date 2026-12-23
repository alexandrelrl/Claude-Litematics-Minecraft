package claudecraft;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.BiConsumer;
import java.util.function.Consumer;

/** Runs the locally installed Claude Code in non-interactive mode. Of its own tools only web search and fetch are on; the bundled Studio may be added. */
public final class ClaudeCli {
    public static class Failure extends Exception {
        public Failure(String message) { super(message); }
    }

    /** The session to resume is no longer on the disk: deleted by the player, or by Claude Code after a month. */
    public static final class Lost extends Failure {
        Lost() { super("Claude no longer has this conversation."); }
    }

    private static final int TIMEOUT_MINUTES = 60;

    private final Path workDir;
    private volatile Process process;
    private volatile boolean cancelled;

    public ClaudeCli(Path workDir) {
        this.workDir = workDir.toAbsolutePath();
    }

    public void begin() {
        cancelled = false;
    }

    public void cancel() {
        cancelled = true;
        Process p = process;
        if (p != null) kill(p);
    }

    /** On Windows a killed process leaves its children running: the tool server and the build script. */
    private static void kill(Process p) {
        List<ProcessHandle> children = p.descendants().toList();
        p.destroyForcibly();
        children.forEach(ProcessHandle::destroyForcibly);
    }

    public boolean isCancelled() {
        return cancelled;
    }

    static Path find(String configured) {
        if (configured != null && !configured.isBlank()) return Path.of(configured);
        boolean windows = File.separatorChar == '\\';
        List<Path> candidates = new ArrayList<>();
        String exe = windows ? "claude.exe" : "claude";
        candidates.add(Path.of(System.getProperty("user.home"), ".local", "bin", exe));
        String path = System.getenv("PATH");
        if (path != null) for (String dir : path.split(File.pathSeparator)) {
            try {
                if (!dir.isBlank()) candidates.add(Path.of(dir.replace("\"", ""), exe));
            } catch (RuntimeException ignored) {
                // Malformed PATH entry.
            }
        }
        String local = System.getenv("LOCALAPPDATA");
        if (windows && local != null) candidates.add(Path.of(local, "Microsoft", "WinGet", "Links", exe));
        for (Path p : candidates) if (Files.isRegularFile(p)) return p;
        return null;
    }

    /**
     * @param files     shown to Claude before the text
     * @param mcpConfig tool server to start, or null for none
     * @param onTool    receives the name and input of each tool as Claude calls it
     */
    String ask(String prompt, List<Attachment> files, String systemPrompt, String executable, String model, String effort, Path mcpConfig,
                      BiConsumer<String, JsonObject> onTool)
            throws IOException, InterruptedException, Failure {
        Path exe = find(executable);
        if (exe == null) throw new Failure("Claude Code was not found. Type /claude setup "
                + "to see how to install it.");
        Files.createDirectories(workDir);
        Path system = workDir.resolve("instructions.txt");
        Files.writeString(system, systemPrompt);

        List<String> cmd = new ArrayList<>(List.of(exe.toString(), "-p", "--output-format", "stream-json", "--verbose",
                "--tools", "WebSearch,WebFetch", "--strict-mcp-config", "--disable-slash-commands",
                "--system-prompt-file", system.toString()));
        String allowed = "WebSearch,WebFetch";
        if (mcpConfig != null) {
            cmd.addAll(List.of("--mcp-config", mcpConfig.toString()));
            allowed += ",mcp__litematica";
        }
        cmd.addAll(List.of("--allowedTools", allowed));
        if (model != null && !model.isBlank()) cmd.addAll(List.of("--model", model));
        if (effort != null && !effort.isBlank()) cmd.addAll(List.of("--effort", effort));
        String session = Conversation.current().session;
        if (session != null) cmd.addAll(List.of("--resume", session));

        if (!files.isEmpty()) { // pictures only go through the JSON form of the request
            cmd.addAll(List.of("--input-format", "stream-json"));
            JsonArray content = new JsonArray();
            for (Attachment a : files) content.add(a.block());
            JsonObject text = new JsonObject(), message = new JsonObject(), event = new JsonObject();
            text.addProperty("type", "text");
            text.addProperty("text", prompt);
            content.add(text);
            message.addProperty("role", "user");
            message.add("content", content);
            event.addProperty("type", "user");
            event.add("message", message);
            prompt = event + "\n";
        }
        return interpret(run(cmd, prompt, onTool, Conversation.current()::opened, TIMEOUT_MINUTES * 60), true);
    }

    /** A short question outside the conversation, without any tool. */
    public String once(String prompt, String systemPrompt, String executable, String model, int seconds)
            throws IOException, InterruptedException, Failure {
        Path exe = find(executable);
        if (exe == null) throw new Failure("Claude Code was not found.");
        Files.createDirectories(workDir);
        Path system = workDir.resolve("choice.txt");
        Files.writeString(system, systemPrompt);
        return interpret(run(List.of(exe.toString(), "-p", "--output-format", "stream-json", "--verbose", "--tools", "",
                "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
                "--system-prompt-file", system.toString(), "--model", model), prompt, (tool, input) -> {}, session -> {}, seconds), false);
    }

    /** @return what the process wrote: standard output, then errors */
    private String[] run(List<String> cmd, String prompt, BiConsumer<String, JsonObject> onTool, Consumer<String> onSession, int seconds)
            throws IOException, InterruptedException, Failure {
        ProcessBuilder builder = new ProcessBuilder(cmd).directory(workDir.toFile());
        builder.environment().put("ENABLE_TOOL_SEARCH", "false"); // every Studio tool is visible from the start
        builder.environment().put("MCP_TOOL_TIMEOUT", "240000");
        Process p = builder.start();
        process = p;
        try {
            if (cancelled) kill(p);
            CompletableFuture<String> out = CompletableFuture.supplyAsync(() -> follow(p.getInputStream(), onTool, onSession));
            CompletableFuture<String> err = CompletableFuture.supplyAsync(() -> read(p.getErrorStream()));
            try (var in = p.getOutputStream()) {
                in.write(prompt.getBytes(StandardCharsets.UTF_8));
            } catch (IOException ignored) {
                // The process ended early; its output says why.
            }
            if (!p.waitFor(seconds, TimeUnit.SECONDS)) {
                kill(p);
                throw new Failure("No answer after " + (seconds < 120 ? seconds + " seconds." : seconds / 60 + " minutes."));
            }
            if (cancelled) throw new Failure("Request cancelled.");
            return new String[]{out.join().trim(), err.join().trim()};
        } finally {
            process = null;
        }
    }

    private String interpret(String[] output, boolean remember) throws Failure {
        String out = output[0], err = output[1];
        JsonObject json;
        try {
            json = JsonParser.parseString(out).getAsJsonObject();
        } catch (RuntimeException e) {
            throw new Failure(shorten(err.isEmpty() ? out : err));
        }
        String result = json.has("result") && !json.get("result").isJsonNull() ? json.get("result").getAsString() : "";
        if (json.has("is_error") && json.get("is_error").getAsBoolean()) {
            if (json.has("startup_failure_reason") && "resume_target_not_found".equals(json.get("startup_failure_reason").getAsString())
                    || err.startsWith("No conversation found with session ID")) throw new Lost();
            if (result.toLowerCase().contains("login") || result.toLowerCase().contains("authenticat"))
                throw new Failure("Claude Code is not signed in: type /claude setup, step 2. ("
                        + shorten(result) + ")");
            throw new Failure(shorten(result));
        }
        if (result.isBlank()) throw new Failure("Claude sent an empty answer.");
        if (remember && json.has("session_id")) Conversation.current().session = json.get("session_id").getAsString();
        return result;
    }

    private static String shorten(String s) {
        if (s.isBlank()) return "Claude Code stopped without a message.";
        return s.length() > 300 ? s.substring(0, 300) + "..." : s;
    }

    /** Reads the event stream; returns the final "result" event, or the raw text when there is none. */
    private static String follow(InputStream in, BiConsumer<String, JsonObject> onTool, Consumer<String> onSession) {
        StringBuilder other = new StringBuilder();
        String result = null;
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            for (String line; (line = reader.readLine()) != null; ) {
                try {
                    JsonObject event = JsonParser.parseString(line).getAsJsonObject();
                    String type = event.get("type").getAsString();
                    if (type.equals("result")) result = line;
                    if (type.equals("rate_limit_event")) Progress.plan(event);
                    if (type.equals("system") && event.has("session_id")) onSession.accept(event.get("session_id").getAsString());
                    if (!type.equals("assistant")) continue;
                    for (JsonElement e : event.getAsJsonObject("message").getAsJsonArray("content")) {
                        JsonObject block = e.getAsJsonObject();
                        if (block.get("type").getAsString().equals("tool_use"))
                            onTool.accept(block.get("name").getAsString(), block.getAsJsonObject("input"));
                    }
                } catch (RuntimeException e) {
                    if (other.length() < 2000) other.append(line).append('\n');
                }
            }
        } catch (IOException ignored) {
            // The process was stopped.
        }
        return result != null ? result : other.toString();
    }

    private static String read(InputStream in) {
        try (in) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            return "";
        }
    }
}
