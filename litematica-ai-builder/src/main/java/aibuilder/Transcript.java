package aibuilder;

import net.minecraft.network.chat.Component;

import java.util.ArrayList;
import java.util.List;

/** The conversations as the menu shows them: the same text as in the game's chat, with the pictures. */
final class Transcript {
    enum Kind { PLAYER, CLAUDE, INFO, ERROR }

    /** One of text, preview and picture; the others are null. */
    record Entry(Kind kind, Component text, Preview preview, Picture picture) {}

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

    static void text(Kind kind, Component text) {
        add(new Entry(kind, text, null, null));
    }

    /** What Claude is doing, on one line that the next step replaces; null removes it. It is not part of the conversation. */
    static synchronized void step(Conversation c, String text) {
        c.step = text;
        revision++;
    }

    /** What the menu shows: the conversation, then the step in progress. */
    static synchronized List<Entry> entries() {
        Conversation c = Conversation.current();
        List<Entry> l = new ArrayList<>(c.entries);
        if (c.step != null) l.add(new Entry(Kind.INFO, Component.literal(c.step), null, null));
        return l;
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
