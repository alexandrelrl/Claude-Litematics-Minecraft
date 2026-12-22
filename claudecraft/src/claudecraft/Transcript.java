package claudecraft;

import net.minecraft.class_2561;

import java.util.ArrayList;
import java.util.List;

/** The conversation as the menu shows it: the same one as in the game's chat, with the pictures. Lasts until the game closes. */
final class Transcript {
    enum Kind { PLAYER, CLAUDE, INFO, ERROR }

    /** One of text, preview and picture; the others are null. */
    record Entry(Kind kind, class_2561 text, Preview preview, Picture picture) {}

    private static final int MAX = 600;
    private static final List<Entry> ENTRIES = new ArrayList<>();
    private static int revision;

    private Transcript() {}

    static synchronized void add(Entry e) {
        ENTRIES.add(e);
        if (ENTRIES.size() > MAX) ENTRIES.subList(0, ENTRIES.size() - MAX).clear();
        revision++;
    }

    static void text(Kind kind, class_2561 text) {
        add(new Entry(kind, text, null, null));
    }

    static synchronized List<Entry> entries() {
        return List.copyOf(ENTRIES);
    }

    static synchronized int revision() {
        return revision;
    }

    /** The last preview of a construction, or null. */
    static synchronized Preview preview(String slug) {
        for (int i = ENTRIES.size() - 1; i >= 0; i--) {
            Preview p = ENTRIES.get(i).preview;
            if (p != null && p.version != null && slug.equals(p.slug)) return p;
        }
        return null;
    }
}
