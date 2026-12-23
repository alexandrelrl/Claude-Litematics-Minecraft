package claudecraft;

import net.minecraft.class_2561;

import java.util.List;

/** The conversations as the menu shows them: the same text as in the game's chat, with the pictures. */
final class Transcript {
    enum Kind { PLAYER, CLAUDE, INFO, ERROR }

    /** One of text, preview and picture; the others are null. */
    record Entry(Kind kind, class_2561 text, Preview preview, Picture picture) {}

    private static final int MAX = 600;
    private static int revision;

    private Transcript() {}

    static void add(Entry e) {
        add(Conversation.current(), e);
    }

    static synchronized void add(Conversation c, Entry e) {
        List<Entry> l = c.entries;
        l.add(e);
        if (l.size() > MAX) l.subList(0, l.size() - MAX).clear();
        revision++;
    }

    static void text(Kind kind, class_2561 text) {
        add(new Entry(kind, text, null, null));
    }

    static List<Entry> entries() {
        return entries(Conversation.current());
    }

    static synchronized List<Entry> entries(Conversation c) {
        return List.copyOf(c.entries);
    }

    /** Another conversation is shown. */
    static synchronized void changed() {
        revision++;
    }

    static synchronized int revision() {
        return revision;
    }

    /** The last preview of a construction, or null. */
    static synchronized Preview preview(String slug) {
        List<Entry> l = Conversation.current().entries;
        for (int i = l.size() - 1; i >= 0; i--) {
            Preview p = l.get(i).preview;
            if (p != null && p.version != null && slug.equals(p.slug)) return p;
        }
        return null;
    }
}
