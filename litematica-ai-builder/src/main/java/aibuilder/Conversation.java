package aibuilder;

import com.google.gson.Gson;
import com.google.gson.JsonParseException;
import net.minecraft.network.chat.Component;
import net.minecraft.client.Minecraft;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * One conversation with Claude, and the list of them. Each is saved in a file, without its pictures and previews.
 * The one shown in the menu can change at any time, on the game's thread; Claude keeps working in the one of its request.
 */
final class Conversation {
    private static final String ELSEWHERE = "the player used another conversation in the meantime: constructions and holograms may have changed since. "
            + "Check their current state before changing one";
    private static final String UUID_FORM = "[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}";

    private record Line(Transcript.Kind kind, String text) {}

    /** What the file holds. */
    private static final class Saved {
        String title, session, latest;
        long used;
        List<String> sessions, notes, ours;
        List<Line> lines;
    }

    /** The last used first. Never empty: there is always one shown. */
    private static final List<Conversation> ALL = new ArrayList<>(List.of(new Conversation(UUID.randomUUID().toString())));
    private static volatile Conversation shown = ALL.get(0);
    /** The one of the request in progress, or null. */
    private static volatile Conversation working;
    private static Path dir;
    /** Where Claude Code keeps its sessions: one folder per working directory. */
    private static Path claude;

    private final String id;
    /** Beginning of the first request; null until there is one. */
    private volatile String title;
    private volatile long used;
    /** Session of Claude Code to resume, or null. */
    volatile String session;
    /** Every session started for this conversation, even by a request that failed: they are deleted with it. */
    private final Set<String> sessions = ConcurrentHashMap.newKeySet();
    /** What happened between two requests and Claude must know: a restored version, a build edited by hand. */
    final List<String> notes = Collections.synchronizedList(new ArrayList<>());
    /** Simple mode: constructions of this conversation, the only ones a new plan may replace. */
    final Set<String> ours = ConcurrentHashMap.newKeySet();
    /** Construction that /claude versions and /claude revert talk about. */
    volatile String latest;
    /** Claude finished in it while another one was shown. */
    private volatile boolean unread;
    /** Only touched by Transcript, once loaded. */
    final List<Transcript.Entry> entries = new ArrayList<>();
    /** What Claude is doing in it, or null. Only touched by Transcript, and not saved. */
    String step;

    private Conversation(String id) {
        this.id = id;
    }

    static Path claudeSessions() {
        String moved = System.getenv("CLAUDE_CONFIG_DIR");
        return (moved == null || moved.isBlank() ? Path.of(System.getProperty("user.home"), ".claude") : Path.of(moved)).resolve("projects");
    }

    /** Reads the saved conversations. The game still starts on a new one. */
    static synchronized void load(Path folder, Path claudeSessions) {
        dir = folder;
        claude = claudeSessions;
        if (!Files.isDirectory(dir)) return;
        List<Conversation> found = new ArrayList<>();
        try (var files = Files.list(dir)) {
            for (Path f : files.toList()) {
                String name = f.getFileName().toString();
                if (!name.matches(UUID_FORM + "\\.json")) continue;
                try {
                    Conversation c = read(name.substring(0, name.length() - 5), Files.readString(f));
                    if (c != null) found.add(c);
                } catch (IOException | JsonParseException e) {
                    System.err.println("[Litematica AI Builder] unreadable conversation " + name + ": " + e);
                }
            }
        } catch (IOException e) {
            System.err.println("[Litematica AI Builder] conversations not loaded: " + e);
        }
        found.sort(Comparator.comparingLong((Conversation c) -> c.used).reversed());
        ALL.addAll(found);
    }

    private static Conversation read(String id, String json) {
        Saved s = new Gson().fromJson(json, Saved.class);
        if (s == null || s.title == null) return null;
        Conversation c = new Conversation(id);
        c.title = s.title;
        c.used = s.used;
        c.session = s.session;
        c.latest = s.latest;
        if (s.sessions != null) c.sessions.addAll(s.sessions);
        if (s.notes != null) c.notes.addAll(s.notes);
        if (s.ours != null) c.ours.addAll(s.ours);
        if (s.lines != null) for (Line l : s.lines)
            if (l.kind != null && l.text != null) c.entries.add(new Transcript.Entry(l.kind, Component.literal(l.text), null, null));
        return c;
    }

    /** Does nothing for one that was deleted, or where nothing was asked. */
    void save() {
        synchronized (Conversation.class) {
            if (dir == null || title == null || !ALL.contains(this)) return;
            Saved s = new Saved();
            s.title = title;
            s.used = used;
            s.session = session;
            s.latest = latest;
            s.sessions = List.copyOf(sessions);
            synchronized (notes) {
                s.notes = List.copyOf(notes);
            }
            s.ours = List.copyOf(ours);
            s.lines = new ArrayList<>();
            for (Transcript.Entry e : Transcript.entries(this)) if (e.text() != null) s.lines.add(new Line(e.kind(), e.text().getString()));
            try {
                Files.createDirectories(dir);
                Path tmp = dir.resolve(id + ".tmp");
                Files.writeString(tmp, new Gson().toJson(s));
                Files.move(tmp, file(), StandardCopyOption.REPLACE_EXISTING);
            } catch (IOException e) {
                System.err.println("[Litematica AI Builder] conversation not saved: " + e);
            }
        }
    }

    private Path file() {
        return dir.resolve(id + ".json");
    }

    static Conversation shown() {
        return shown;
    }

    static Conversation working() {
        return working;
    }

    /** The player acts on the game's thread, in the one shown. The other threads act for the request in progress. */
    static Conversation current() {
        Conversation w = working;
        return w == null || Minecraft.getInstance().isSameThread() ? shown : w;
    }

    /** A request starts in the one shown. */
    static synchronized Conversation begin() {
        return working = shown;
    }

    static synchronized void end() {
        if (working != shown) working.unread = true;
        working = null;
    }

    boolean unread() {
        return unread;
    }

    String id() {
        return id;
    }

    static synchronized void open(String id) {
        for (Conversation c : all()) if (c.id.equals(id)) open(c);
    }

    static synchronized List<Conversation> all() {
        return List.copyOf(ALL);
    }

    String title() {
        return title == null ? "New conversation" : title;
    }

    /** A request is sent in this conversation. */
    void used(String request) {
        synchronized (Conversation.class) {
            if (title == null) title = request.length() > 80 ? request.substring(0, 80) + "..." : request;
            used = System.currentTimeMillis();
            ALL.remove(this);
            ALL.add(0, this);
        }
    }

    /** Claude Code opened a session: it exists on the disk from now on. */
    void opened(String session) {
        if (session.matches(UUID_FORM) && sessions.add(session)) save();
    }

    static synchronized void start() {
        Conversation c = new Conversation(UUID.randomUUID().toString());
        c.latest = shown.latest;
        ALL.add(0, c);
        enter(c);
    }

    static synchronized void open(Conversation c) {
        if (c == shown || !ALL.contains(c)) return;
        enter(c);
        if (ALL.get(0) != c && c.session != null && !c.notes.contains(ELSEWHERE)) c.notes.add(ELSEWHERE);
    }

    /**
     * Deletes it for good, with its sessions of Claude Code, unless Claude is working in it. When it is the one shown, the last used of the others opens, or a new one.
     * If a file resists, the conversation stays in the list so that the player can try again.
     */
    static synchronized void delete(Conversation c) throws IOException {
        if (c == working || !ALL.contains(c)) return;
        if (dir != null) {
            for (String s : c.sessions) forget(s);
            Files.deleteIfExists(c.file());
        }
        if (c == shown) {
            Conversation next = ALL.stream().filter(o -> o != c).findFirst().orElse(null);
            if (next == null) start();
            else open(next);
        }
        ALL.remove(c);
    }

    /** Claude Code has no command for a single session: its transcript, and the folder of the same name. */
    private static void forget(String session) throws IOException {
        if (!session.matches(UUID_FORM) || !Files.isDirectory(claude)) return; // the name comes from a file: it must stay in that folder
        List<Path> projects;
        try (var s = Files.list(claude)) {
            projects = s.filter(Files::isDirectory).toList();
        }
        for (Path project : projects) {
            Files.deleteIfExists(project.resolve(session + ".jsonl"));
            Path more = project.resolve(session);
            if (!Files.isDirectory(more)) continue;
            List<Path> inside;
            try (var s = Files.walk(more)) { // does not follow links
                inside = s.sorted(Comparator.reverseOrder()).toList();
            }
            for (Path p : inside) Files.deleteIfExists(p);
        }
    }

    private static void enter(Conversation c) {
        if (shown.title == null) ALL.remove(shown); // nothing was asked in it: not worth keeping
        shown = c;
        c.unread = false;
        Transcript.changed();
    }
}
