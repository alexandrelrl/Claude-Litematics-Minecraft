package aibuilder;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Where the request in progress stands, for the popup. Written by the worker and the reader of Claude's output, read by the game's thread.
 * Claude does not know how far it is: the percentage comes from the steps seen so far, and never goes back.
 */
final class Progress {
    static final String[] MACHINE = {"Study", "Search", "Design", "Trial", "Tune", "Done"}, BUILD = {"Study", "Search", "Design", "Check", "Done"};
    private static final double[] MACHINE_FLOOR = {2, 10, 20, 45, 60, 97}, BUILD_FLOOR = {3, 12, 25, 65, 97};
    /** Seconds in a phase after which about two thirds of its share is shown. */
    private static final double PACE = 90;
    private static final long LINGER = 15_000;

    /** What the studio says about the construction. Zero or null = not known yet. */
    record Sheet(String name, int[] size, int blocks, int version, int rate, String item, int first) {}
    private static final Sheet NOTHING = new Sheet(null, null, 0, 0, 0, null, 0);

    private static volatile boolean visible, running, machine, finished;
    private static volatile long start, phaseStart, end, read;
    private static volatile int phase, trials, versions, pages, plan = -1, week = -1;
    private static volatile String request = "", step = "", model = "";
    private static volatile Sheet sheet = NOTHING;
    private static volatile Path workshop;
    private static double shown;

    private Progress() {}

    static synchronized void begin(String text, Path dir) {
        request = text;
        workshop = dir;
        visible = machine = finished = false;
        phase = trials = versions = pages = 0;
        shown = 0;
        sheet = NOTHING;
        model = "";
        step = "Claude is thinking";
        start = phaseStart = System.currentTimeMillis();
        try {
            Files.deleteIfExists(dir.resolve("progress.json"));
        } catch (IOException ignored) {
            // Replaced as soon as the studio starts.
        }
        running = true;
    }

    /** @param creation false for a plain question: no popup unless Claude starts working */
    static void model(String label, boolean creation) {
        model = label;
        if (creation) visible = true;
    }

    static synchronized void tool(String tool, JsonObject input, boolean aboutMachine) {
        visible = true;
        if (aboutMachine && !machine) {
            machine = true;
            if (phase == 3) phase = 2; // "check" has no equivalent before the first trial
        }
        String name = tool.substring(tool.lastIndexOf("__") < 0 ? 0 : tool.lastIndexOf("__") + 2);
        switch (name) {
            case "guide" -> step("Reading the guides", 0);
            case "WebSearch" -> step("Searching the Internet", 1);
            case "WebFetch" -> {
                pages++;
                step("Reading " + host(input), 1);
            }
            case "build", "edit" -> {
                versions++;
                step(versions == 1 ? "Building the first version" : "Building version " + versions, machine && trials > 0 ? 4 : 2);
            }
            case "trial" -> {
                trials++;
                step("Trying it in the test server", trials == 1 ? 3 : 4);
            }
            case "view", "states", "compare" -> step("Checking the result", machine ? 2 : 3);
            case "search_world", "capture_world" -> step("Looking at the terrain", 1);
            case "deliver" -> step(machine ? "A version is ready, improving it" : "Preparing the hologram", machine ? 4 : 3);
            case "preview" -> step(machine ? "A version is ready, improving it" : "Preparing the 3D preview", machine ? 4 : 3);
            default -> { }
        }
    }

    private static void step(String text, int next) {
        step = text;
        if (next <= phase) return;
        phase = next;
        phaseStart = System.currentTimeMillis();
    }

    private static String host(JsonObject input) {
        try {
            String host = URI.create(input.get("url").getAsString()).getHost();
            return host.startsWith("www.") ? host.substring(4) : host;
        } catch (RuntimeException e) {
            return "a web page";
        }
    }

    /** Shares of the 5-hour and weekly limits already used, announced by Claude Code. */
    static void plan(JsonObject event) {
        plan = used(event, "five_hour", plan);
        week = used(event, "seven_day", week);
    }

    private static int used(JsonObject event, String window, int before) {
        try {
            return (int) Math.round(100 * event.getAsJsonObject("rate_limit_info").getAsJsonObject("unifiedWindows")
                    .getAsJsonObject(window).get("utilization").getAsDouble());
        } catch (RuntimeException e) {
            return before; // not a plan with that limit, or not in this event
        }
    }

    static void delivered() {
        finished = true;
    }

    static synchronized void end() {
        end = System.currentTimeMillis();
        step = finished ? "Ready" : "Finished";
        if (finished) phase = phases().length - 1;
        running = false;
    }

    static boolean visible() {
        return visible && (running || System.currentTimeMillis() - end < LINGER);
    }

    static String[] phases() {
        return machine ? MACHINE : BUILD;
    }

    static int phase() {
        return Math.min(phase, phases().length - 1);
    }

    static synchronized int percent() {
        if (!running) return finished ? 100 : (int) shown;
        double[] floor = machine ? MACHINE_FLOOR : BUILD_FLOOR;
        int p = Math.min(phase, floor.length - 2);
        double t = (System.currentTimeMillis() - phaseStart) / 1000.0;
        shown = Math.max(shown, floor[p] + (floor[p + 1] - floor[p]) * (1 - Math.exp(-t / PACE)));
        return (int) shown;
    }

    static int seconds() {
        return (int) (((running ? System.currentTimeMillis() : end) - start) / 1000);
    }

    /** Whether the last request has something to show: the menu keeps it after the popup is gone. */
    static boolean any() {
        return visible;
    }

    static boolean running() { return running; }
    static String step() { return step; }
    static String model() { return model; }
    static int trials() { return trials; }
    static int versions() { return versions; }
    static int pages() { return pages; }
    static int plan() { return plan; }
    static int week() { return week; }
    static boolean machine() { return machine; }
    static Path machineFile() { return workshop.resolve("progress.litematic"); }

    static String title() {
        String name = sheet.name;
        return name != null ? name : request;
    }

    /** The studio's sheet, read again every second. */
    static Sheet sheet() {
        long now = System.currentTimeMillis();
        if (now - read < 1000 || workshop == null) return sheet;
        read = now;
        try {
            Path file = workshop.resolve("progress.json");
            if (Files.exists(file)) {
                JsonObject o = JsonParser.parseString(Files.readString(file)).getAsJsonObject();
                int[] size = null;
                if (o.has("size")) {
                    size = new int[3];
                    for (int i = 0; i < 3; i++) size[i] = o.getAsJsonArray("size").get(i).getAsInt();
                }
                sheet = new Sheet(o.has("name") ? o.get("name").getAsString() : null, size, number(o, "blocks"), number(o, "version"),
                        number(o, "rate"), o.has("item") ? o.get("item").getAsString() : null, number(o, "first"));
            }
        } catch (IOException | RuntimeException ignored) {
            // Being written: the next reading will do.
        }
        return sheet;
    }

    private static int number(JsonObject o, String key) {
        return o.has(key) ? o.get(key).getAsInt() : 0;
    }
}
