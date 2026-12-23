package aibuilder;

import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.Style;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.util.FormattedCharSequence;
import net.minecraft.client.gui.components.MultiLineEditBox;
import net.minecraft.client.gui.components.Tooltip;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The chat with Claude in a window: same conversation as /claude, without its length limit, with pictures and 3D previews. */
final class ChatScreen extends Window {
    private static final int LINE = 10, INPUT = 52, THUMB = 26, ROW = 18, SIDE = 116;
    /** The scroll bar of the text box, which the game draws outside its frame. */
    private static final int BAR_WIDTH = 6;
    /** Width of the dashboard, and the least the conversation keeps beside it. */
    private static final int PANEL = 158, CHAT = 250;
    private static final int[] BAR = {0xFF6EA8FE, 0xFFD97757, 0xFF5A606C, 0xFFE5484D};
    private static final int[] COLOR = {0xFFFFFFFF, 0xFFFFFFFF, 0xFFA3A9B5, 0xFFFF8A8A};

    /** Reads the files one after the other. */
    private static final ExecutorService READER = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "Litematica AI Builder files");
        t.setDaemon(true);
        return t;
    });

    /** What is being written survives closing the menu. */
    private static String draft = "";
    private static final List<Pending> FILES = Collections.synchronizedList(new ArrayList<>());
    private static volatile boolean choosing;

    /** A file about to be sent; attachment = null while it is being read. */
    private static final class Pending {
        final String name;
        volatile Attachment attachment;
        volatile Picture picture;

        Pending(String name) {
            this.name = name;
        }
    }

    /** An entry laid out for the current width. */
    private record Block(Transcript.Entry entry, List<FormattedCharSequence> lines, int y, int height) {}

    private record Area(int x, int y, int w, int h, Runnable action, Picture turned) {
        boolean has(double mx, double my) {
            return mx >= x && mx < x + w && my >= y && my < y + h;
        }
    }

    private MultiLineEditBox input;
    private Button send, stop, fresh, first, board;
    /** Whether the dashboard was beside the conversation when the widgets were placed. */
    private boolean panel;
    private int left, right, top, bottom;
    private List<Block> blocks = List.of();
    /** Height of the 3D cards: they must fit whole in a small window. */
    private int card;
    private int content, laidOut = -1;
    /** Distance from the end of the conversation, so that new messages stay in view. */
    private double scroll;
    /** The tabs of the conversations have their own column; in a small window, the "Chats" button shows it over the messages. */
    private boolean tabs;
    private boolean listing;
    private double listScroll;
    /** Its deletion waits for a second click. */
    private Conversation doomed;
    private final List<Area> areas = new ArrayList<>();
    private Picture held;
    private boolean moved;
    private Runnable onRelease;
    private final Map<Picture, Boolean> drawn = new IdentityHashMap<>();

    ChatScreen() {
        super(Component.literal("Claude"));
    }

    /** False while the player writes: a popup must not catch what they type. */
    static boolean idle() {
        return draft.isBlank();
    }

    @Override
    protected void init() {
        panel = panelFits();
        int beside = panel ? PANEL + 4 : 0;
        // Beside the dashboard of a smaller window, the conversations move behind the "Chats" button.
        tabs = width >= 420 && width - 12 - SIDE - 4 - beside >= CHAT;
        if (tabs) listing = false;
        int side = tabs ? SIDE + 4 : 0, w = Math.min(width - 12 - side - beside, 560);
        left = (width - w - side - beside) / 2 + side;
        right = left + w;
        int end = right + beside; // the title bar spans the dashboard too
        top = 26;
        int row = height - 24;
        input = Game.textBox(font, left, row - INPUT - 3, w - BAR_WIDTH /* the text always leaves room for the scroll bar */, INPUT,
                Component.literal("Write to Claude. Enter to send, Shift+Enter for a new line."), Component.literal("Message"), t -> draft = t);
        input.setValue(draft);
        addRenderableWidget(input);
        setInitialFocus(input); // initial focus

        button("Add files...", left, row, 74, "Pictures (PNG, JPG, GIF, BMP) or 3D models (OBJ, STL, GLB, glTF) for Claude to analyze and reproduce", ChatScreen::choose);
        first = button("", left + 78, row, 104, "On: Claude shows a 3D preview and waits for your approval before creating a hologram", () -> {
            AiBuilder.togglePreviewFirst();
            label();
        });
        label();
        send = button("Send", right - 60, row, 60, null, this::send);

        int x = end - 20;
        button("x", x, 3, 20, "Close", this::onClose);
        button(tabs ? "+ New conversation" : "New", tabs ? left - side : (x -= 40), 3, tabs ? SIDE : 37, "Leave this conversation and start a new one. The others stay in the list, and Claude finishes what it is doing", () -> {
            AiBuilder.newConversation();
            messages();
            listScroll = 0; // its tab is the first one
        });
        if (!tabs) button("Chats", x -= 40, 3, 37, "Your conversations: open or delete one", () -> {
            listing = !listing;
            doomed = null;
        });
        button("Settings", x -= 57, 3, 54, "Model, effort and world access", () -> {
            messages();
            AiBuilder.onCommand("claude settings");
        });
        board = button("Dashboard", x - 65, 3, 62, "Show or hide the progress of the last request", () -> {
            AiBuilder.toggleDashboard();
            rebuildWidgets(); // the widgets are placed again
        });
        stop = button("Stop", x - 65 - 40, 3, 37, "Cancel the request in progress", () -> AiBuilder.onCommand("claude stop"));
        laidOut = -1;
    }

    private boolean panelFits() {
        return AiBuilder.dashboard() && width - 12 - PANEL - 4 >= CHAT;
    }

    private Button button(String label, int x, int y, int w, String tip, Runnable action) {
        var b = Button.builder(Component.literal(label), q -> {
            action.run();
            setFocused(input); // the focus goes back to the text
        }).bounds(x, y, w, 20);
        if (tip != null) b.tooltip(Tooltip.create(Component.literal(tip)));
        return addRenderableWidget(b.build());
    }

    /** Back to the end of the current conversation. */
    private void messages() {
        listing = false;
        doomed = null;
        scroll = 0;
    }

    private void label() {
        first.setMessage(Component.literal("Preview first: " + (AiBuilder.previewFirst() ? "on" : "off")));
    }

    // --- sending ---

    private void send() {
        String text = draft.strip();
        List<Attachment> files = new ArrayList<>();
        for (Pending p : List.copyOf(FILES)) {
            if (p.attachment == null) return; // still being read
            files.add(p.attachment);
        }
        if (text.isEmpty() && files.isEmpty() || AiBuilder.busy()) return;
        // A command typed here by habit works too.
        if (text.startsWith("/claude") && files.isEmpty()) {
            if (!AiBuilder.onCommand(text.substring(1))) return;
        } else if (!AiBuilder.submit(text.isEmpty() ? "Reproduce this in blocks." : text, files)) return;
        clear();
        input.setValue("");
        draft = "";
        messages();
        listScroll = 0;
    }

    private static void clear() {
        for (Pending p : List.copyOf(FILES)) if (p.picture != null) p.picture.release();
        FILES.clear();
    }

    private static void choose() {
        if (choosing) return;
        choosing = true;
        List<String> kinds = new ArrayList<>(Attachment.PICTURES);
        kinds.addAll(Attachment.MODELS);
        FileWindow.open("Pictures and 3D models", kinds, files -> Minecraft.getInstance().execute(() -> {
            choosing = false;
            if (!files.isEmpty()) attach(files);
        }), error -> Minecraft.getInstance().execute(() -> {
            choosing = false;
            fail("The file window could not be opened (" + error + "). Drop the files on the menu instead.");
        }));
    }

    /** On the game's thread, so that it is said in the conversation shown. */
    private static void fail(String text) {
        Minecraft.getInstance().execute(() -> AiBuilder.error(text));
    }

    static void attach(List<Path> files) {
        for (Path f : files) {
            if (FILES.size() >= Attachment.MAX) {
                AiBuilder.error("At most " + Attachment.MAX + " files per message.");
                return;
            }
            Pending p = new Pending(f.getFileName().toString());
            FILES.add(p);
            READER.execute(() -> {
                try {
                    Attachment a = AiBuilder.read(f);
                    p.picture = new Picture(a.picture);
                    p.attachment = a;
                } catch (Exception | OutOfMemoryError e) {
                    FILES.remove(p);
                    fail(p.name + ": " + (e.getMessage() == null ? e.toString() : e.getMessage()));
                }
            });
        }
    }

    @Override
    public void onFilesDrop(List<Path> files) { // files dropped on the window
        attach(files);
    }

    // --- drawing ---

    private void layOut() {
        int revision = Transcript.revision(), fits = Math.max(50, Math.min(130, bottom - top - 28));
        if (laidOut == revision && card == fits) return;
        laidOut = revision;
        card = fits;
        int w = right - left - 16, y = 0;
        List<Block> l = new ArrayList<>();
        Transcript.Kind before = null;
        for (Transcript.Entry e : Transcript.entries()) {
            if (before != null && before != e.kind()) y += 5;
            before = e.kind();
            List<FormattedCharSequence> lines = e.text() == null ? List.of() : font.split(e.text(), w);
            int h = e.preview() != null ? card + 18 : e.picture() != null ? e.picture().height(180, 90) + 4 : Math.max(1, lines.size()) * LINE + 1;
            l.add(new Block(e, lines, y, h));
            y += h;
        }
        blocks = l;
        content = y;
    }

    @Override
    void draw(Canvas g, int mouseX, int mouseY) {
        if (panel != panelFits()) rebuildWidgets();
        // As wide as the conversation, scroll bar included when there is one.
        input.setWidth(right - left - Game.scrollBar(input));
        boolean busy = AiBuilder.busy();
        Game.show(stop, busy);
        List<Pending> files = List.copyOf(FILES);
        send.active = !busy && files.stream().allMatch(p -> p.attachment != null) && (!draft.isBlank() || !files.isEmpty());

        g.text(font, "Claude", left, 9, 0xFFD97757);
        if (busy && Progress.visible()) {
            int from = left + 42, to = stop.getX() - 6;
            g.text(font, Popup.cut(font, Popup.brief(), to - from), from, 5, 0xFFA3A9B5);
            g.fill(from, 17, to, 19, 0xFF2A2F39);
            g.fill(from, 17, from + (to - from) * Progress.percent() / 100, 19, 0xFF58C94B);
        } else if (busy) g.text(font, (Conversation.working() == Conversation.shown() ? "working" : "other chat") + ".".repeat(1 + (int) (System.currentTimeMillis() / 400 % 3)), left + 42, 9, 0xFFA3A9B5);

        bottom = height - 24 - INPUT - 7 - (files.isEmpty() ? 0 : THUMB + 4);
        g.fill(left, top, right, bottom, 0xB0101217);
        layOut();
        scroll = Math.max(0, Math.min(scroll, Math.max(0, content - (bottom - top - 8))));
        areas.clear();
        Map<Picture, Boolean> now = new IdentityHashMap<>();
        // Short conversations start at the top, long ones show their end.
        int start = content <= bottom - top - 8 ? top + 4 : (int) (bottom - 4 - content + scroll);
        g.clip(left, top, right, bottom);
        if (blocks.isEmpty()) {
            int y = top + 8;
            for (FormattedCharSequence line : font.split(Component.literal("Ask a question or describe a build. Add pictures or 3D models to have them reproduced in blocks. "
                    + "Claude shows its builds here in 3D before creating them.\n\nEnter sends, Shift+Enter starts a new line. You can drop files on this window. This is the same conversation as with /claude."), right - left - 16)) {
                g.text(font, line, left + 8, y, 0xFFA3A9B5);
                y += LINE;
            }
        }
        for (Block b : blocks) {
            int y = start + b.y;
            if (y + b.height < top || y > bottom) continue;
            Transcript.Entry e = b.entry;
            g.fill(left + 2, y, left + 4, y + b.height, BAR[e.kind().ordinal()]);
            if (e.preview() != null) card(g, e.preview(), y, mouseX, mouseY, now);
            else if (e.picture() != null) {
                Picture p = e.picture();
                int h = p.height(180, 90), w = p.width(180, h);
                p.draw(g, left + 10, y + 1, w, h);
                now.put(p, true);
                area(left + 10, y + 1, w, h, () -> open(p, "Attached file", null), p.turns() ? p : null);
            } else {
                for (int i = 0; i < b.lines.size(); i++) g.text(font, b.lines.get(i), left + 9, y + 1 + i * LINE, COLOR[e.kind().ordinal()]);
            }
        }
        if (listing) {
            areas.clear(); // the messages behind do not answer
            int to = left + Math.min(170, right - left - 40);
            g.fill(left, top, right, bottom, 0x90000000);
            g.fill(left, top, to, bottom, 0xFF16191F);
            conversations(g, left, to, bottom, mouseX, mouseY);
            area(left, top, to - left, bottom - top, () -> {}, null);
            area(to, top, right - to, bottom - top, () -> listing = false, null);
        }
        g.unclip();
        if (!listing && content > bottom - top - 8) {
            int track = bottom - top, thumb = Math.max(12, track * track / content);
            int at = top + (int) ((track - thumb) * (1 - scroll / Math.max(1, content - (track - 8))));
            g.fill(right - 3, at, right - 1, at + thumb, 0xFF5A606C);
        }

        if (tabs) {
            int from = left - SIDE - 4, to = left - 4, end = height - 4;
            g.fill(from, top, to, end, 0x90101217);
            g.clip(from, top, to, end);
            conversations(g, from, to, end, mouseX, mouseY);
            g.unclip();
        }

        int x = left, y = bottom + 3;
        for (Pending p : files) {
            int w = THUMB;
            g.fill(x, y, x + w, y + THUMB, 0xFF2A2F39);
            if (p.picture != null) {
                int h = p.picture.height(w - 2, THUMB - 2), pw = p.picture.width(w - 2, h);
                p.picture.draw(g, x + (w - pw) / 2, y + (THUMB - h) / 2, pw, h);
                now.put(p.picture, true);
            } else g.text(font, "...", x + 8, y + 8, 0xFFFFFFFF);
            boolean over = mouseX >= x && mouseX < x + w && mouseY >= y && mouseY < y + THUMB;
            if (over) {
                g.fill(x, y, x + w, y + THUMB, 0xA0000000);
                g.text(font, "x", x + w / 2 - 2, y + 8, 0xFFFF8A8A);
                g.tooltip(Component.literal(p.name + " (click to remove)"), mouseX, mouseY);
            }
            area(x, y, w, THUMB, () -> {
                FILES.remove(p);
                if (p.picture != null) p.picture.release();
            }, null);
            x += w + 3;
        }
        // What scrolled out of view gives its memory back.
        for (Picture p : drawn.keySet()) if (!now.containsKey(p)) p.release();
        drawn.clear();
        drawn.putAll(now);
        if (panel) Popup.panel(g, right + 4, top, PANEL, height - top - 4);
        else Popup.forget();
    }

    /** One tab per conversation, between these limits. */
    private void conversations(Canvas g, int from, int to, int end, int mouseX, int mouseY) {
        List<Conversation> all = Conversation.all();
        listScroll = Math.max(0, Math.min(listScroll, Math.max(0, all.size() * ROW + 4 - (end - top))));
        int y = top + 2 - (int) listScroll;
        for (Conversation c : all) {
            int visible = Math.max(top, y), height = Math.min(end, y + ROW) - visible, row = y;
            y += ROW;
            if (height <= 0) continue;
            boolean now = c == Conversation.shown(), working = c == Conversation.working(), over = mouseX >= from && mouseX < to && mouseY >= visible && mouseY < visible + height;
            if (now || over) g.fill(from + 2, row, to - 2, row + ROW - 1, now ? 0xFF343B48 : 0xFF2A2F39);
            if (now) g.fill(from + 2, row, from + 4, row + ROW - 1, 0xFFD97757);
            int room = to - from - 14;
            if (working || c.unread() && !over) {
                String mark = working ? ".".repeat(1 + (int) (System.currentTimeMillis() / 400 % 3)) : "new";
                g.text(font, mark, to - (working ? 14 : 24), row + 5, 0xFFD97757);
                room -= working ? 12 : 22;
            } else if (now || over || c == doomed) {
                String label = c == doomed ? "Delete?" : "x";
                int w = font.width(label) + 10, x = to - w - 4;
                // Before the tab: the first area under the mouse wins.
                chip(g, label, x, row + 2, true, c == doomed ? 0xFFB3363A : 0xFF3A4150, mouseX, mouseY, () -> {
                    if (doomed == c) {
                        doomed = null;
                        scroll = 0;
                        AiBuilder.delete(c);
                    } else doomed = c;
                });
                room = x - from - 12;
            }
            g.text(font, font.plainSubstrByWidth(c.title(), room), from + 9, row + 5, 0xFFFFFFFF);
            // Under the tab, and not while aiming at the "x": it must not hide the question.
            if (over && c != doomed && mouseX < from + 9 + room && font.width(c.title()) > room)
                g.tooltip(Component.literal(c.title()), mouseX, row + ROW + 16);
            area(from, visible, to - from, height, () -> {
                AiBuilder.open(c);
                messages();
            }, null);
        }
    }

    private void area(int x, int y, int w, int h, Runnable action, Picture turned) {
        areas.add(new Area(x, y, w, h, action, turned));
    }

    private void card(Canvas g, Preview p, int y, int mouseX, int mouseY, Map<Picture, Boolean> now) {
        int w = Math.min(right - left - 20, 300), x = left + 10;
        p.picture.draw(g, x, y + 1, w, card);
        now.put(p.picture, true);
        g.text(font, font.plainSubstrByWidth(p.title.replace("§", ""), w - 10), x + 4, y + 5, 0xFFFFFFFF);
        g.text(font, p.dimensions(), x + 4, y + card - 9, 0xFFB8BEC8);
        int by = y + card + 2, bx = x;
        if (p.usable()) {
            boolean can = !p.created && !AiBuilder.busy();
            bx = chip(g, p.created ? "Created" : p.action(), bx, by, can, 0xFF2F7D4F, mouseX, mouseY, () -> AiBuilder.accept(p));
        }
        chip(g, "Enlarge", bx, by, true, 0xFF3A4150, mouseX, mouseY, () -> open(p.picture, p.title, p));
        area(x, y + 1, w, card, () -> open(p.picture, p.title, p), p.picture);
    }

    private int chip(Canvas g, String label, int x, int y, boolean on, int color, int mouseX, int mouseY, Runnable action) {
        int w = font.width(label) + 10;
        boolean over = on && mouseX >= x && mouseX < x + w && mouseY >= y && mouseY < y + 13;
        g.fill(x, y, x + w, y + 13, on ? over ? color + 0x181818 : color : 0xFF2A2F39);
        g.text(font, label, x + 5, y + 3, on ? 0xFFFFFFFF : 0xFF8A909C);
        if (on) area(x, y, w, 13, action, null);
        return x + w + 4;
    }

    private void open(Picture p, String title, Preview preview) {
        Game.open(new ViewScreen(this, p, title.replace("§", ""), preview));
    }

    // --- mouse and keyboard ---

    @Override
    boolean clicked(double x, double y, int button) {
        if (button != InputConstants.MOUSE_BUTTON_LEFT) return false;
        boolean list = y >= top && y < bottom;
        for (Area a : areas) {
            if (!a.has(x, y) || !list && a.y < bottom && a.x >= left) continue;
            if (a.turned != null) { // a click enlarges, a drag turns
                held = a.turned;
                moved = false;
                onRelease = a.action;
            } else a.action.run();
            return true;
        }
        if (!list || listing || x < left || x >= right) return false;
        Style s = styleAt(x, y);
        if (s == null) return false;
        String c = Game.command(s), copy = Game.copied(s);
        if (c != null) {
            AiBuilder.onCommand(c.startsWith("/") ? c.substring(1) : c);
            return true;
        }
        if (copy != null) {
            Minecraft.getInstance().keyboardHandler.setClipboard(copy);
            return true;
        }
        return false;
    }

    /** The style of the letter under the mouse. */
    private Style styleAt(double x, double y) {
        int start = content <= bottom - top - 8 ? top + 4 : (int) (bottom - 4 - content + scroll);
        for (Block b : blocks) {
            int i = (int) Math.floor((y - start - b.y - 1) / LINE);
            if (y < start + b.y || y >= start + b.y + b.height || i < 0 || i >= b.lines.size()) continue;
            Style[] found = {null};
            float[] at = {left + 9};
            b.lines.get(i).accept((index, style, letter) -> {
                at[0] += font.width(Component.literal(Character.toString(letter)).setStyle(style));
                if (x >= at[0]) return true;
                found[0] = style;
                return false;
            });
            return x < left + 9 ? null : found[0];
        }
        return null;
    }

    @Override
    boolean dragged(int button, double dx, double dy) {
        if (held == null) return false;
        moved |= Math.abs(dx) + Math.abs(dy) > 0;
        held.turn(dx, dy);
        return true;
    }

    @Override
    boolean released() {
        if (held == null) return false;
        held = null;
        if (!moved) onRelease.run();
        return true;
    }

    @Override
    boolean scrolled(double x, double y, double notches) {
        if (y >= top && (y < bottom || x < left)) {
            if (listing || tabs && x < left) listScroll -= notches * 30;
            else scroll += notches * 30;
            return true;
        }
        return false;
    }

    @Override
    boolean pressed(int key, boolean shift) {
        if ((key == InputConstants.KEY_RETURN || key == InputConstants.KEY_NUMPADENTER) && getFocused() == input && !shift) {
            send();
            return true;
        }
        return false;
    }

    @Override
    public void removed() {
        for (Picture p : drawn.keySet()) p.release();
        drawn.clear();
        Popup.forget();
        held = null;
    }
}
