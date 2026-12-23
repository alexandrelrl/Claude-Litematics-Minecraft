package aibuilder;

import net.minecraft.class_11908;
import net.minecraft.class_11909;
import net.minecraft.class_2558;
import net.minecraft.class_2561;
import net.minecraft.class_2583;
import net.minecraft.class_310;
import net.minecraft.class_332;
import net.minecraft.class_4185;
import net.minecraft.class_437;
import net.minecraft.class_5481;
import net.minecraft.class_7529;
import net.minecraft.class_7919;
import org.lwjgl.PointerBuffer;
import org.lwjgl.system.MemoryStack;
import org.lwjgl.util.tinyfd.TinyFileDialogs;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The chat with Claude in a window: same conversation as /claude, without its length limit, with pictures and 3D previews. */
final class ChatScreen extends class_437 {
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
    private record Block(Transcript.Entry entry, List<class_5481> lines, int y, int height) {}

    private record Area(int x, int y, int w, int h, Runnable action, Picture turned) {
        boolean has(double mx, double my) {
            return mx >= x && mx < x + w && my >= y && my < y + h;
        }
    }

    private class_7529 input;
    private class_4185 send, stop, fresh, first, board;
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
        super(class_2561.method_43470("Claude"));
    }

    /** False while the player writes: a popup must not catch what they type. */
    static boolean idle() {
        return draft.isBlank();
    }

    @Override
    protected void method_25426() { // init
        panel = panelFits();
        int beside = panel ? PANEL + 4 : 0;
        // Beside the dashboard of a smaller window, the conversations move behind the "Chats" button.
        tabs = field_22789 >= 420 && field_22789 - 12 - SIDE - 4 - beside >= CHAT;
        if (tabs) listing = false;
        int side = tabs ? SIDE + 4 : 0, w = Math.min(field_22789 - 12 - side - beside, 560);
        left = (field_22789 - w - side - beside) / 2 + side;
        right = left + w;
        int end = right + beside; // the title bar spans the dashboard too
        top = 26;
        int row = field_22790 - 24;
        input = class_7529.method_71507().method_71508(left).method_71512(row - INPUT - 3)
                .method_71510(class_2561.method_43470("Write to Claude. Enter to send, Shift+Enter for a new line."))
                .method_71509(field_22793, w - BAR_WIDTH /* the text always leaves room for the scroll bar */, INPUT, class_2561.method_43470("Message"));
        input.method_44400(draft);
        input.method_44401(t -> draft = t);
        method_37063(input);
        method_48265(input); // initial focus

        button("Add files...", left, row, 74, "Pictures (PNG, JPG, GIF, BMP) or 3D models (OBJ, STL, GLB, glTF) for Claude to analyze and reproduce", ChatScreen::choose);
        first = button("", left + 78, row, 104, "On: Claude shows a 3D preview and waits for your approval before creating a hologram", () -> {
            AiBuilder.togglePreviewFirst();
            label();
        });
        label();
        send = button("Send", right - 60, row, 60, null, this::send);

        int x = end - 20;
        button("x", x, 3, 20, "Close", this::method_25419);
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
            method_41843(); // the widgets are placed again
        });
        stop = button("Stop", x - 65 - 40, 3, 37, "Cancel the request in progress", () -> AiBuilder.onCommand("claude stop"));
        laidOut = -1;
    }

    private boolean panelFits() {
        return AiBuilder.dashboard() && field_22789 - 12 - PANEL - 4 >= CHAT;
    }

    private class_4185 button(String label, int x, int y, int w, String tip, Runnable action) {
        var b = class_4185.method_46430(class_2561.method_43470(label), q -> {
            action.run();
            method_25395(input); // the focus goes back to the text
        }).method_46434(x, y, w, 20);
        if (tip != null) b.method_46436(class_7919.method_47407(class_2561.method_43470(tip)));
        return method_37063(b.method_46431());
    }

    /** Back to the end of the current conversation. */
    private void messages() {
        listing = false;
        doomed = null;
        scroll = 0;
    }

    private void label() {
        first.method_25355(class_2561.method_43470("Preview first: " + (AiBuilder.previewFirst() ? "on" : "off")));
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
        input.method_44400("");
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
        // The system's window blocks its thread until the player answers.
        Thread t = new Thread(() -> {
            try (MemoryStack stack = MemoryStack.stackPush()) {
                List<String> kinds = new ArrayList<>(Attachment.PICTURES);
                kinds.addAll(Attachment.MODELS);
                PointerBuffer filters = stack.mallocPointer(kinds.size());
                for (String k : kinds) filters.put(stack.UTF8("*." + k));
                filters.flip();
                String chosen = TinyFileDialogs.tinyfd_openFileDialog("Pictures and 3D models for Claude", "", filters, "Pictures and 3D models", true);
                if (chosen != null) {
                    List<Path> l = new ArrayList<>();
                    for (String f : chosen.split("\\|")) l.add(Path.of(f));
                    class_310.method_1551().execute(() -> attach(l));
                }
            } catch (RuntimeException e) {
                fail("The file window could not be opened (" + e.getMessage() + "). Drop the files on the menu instead.");
            } finally {
                choosing = false;
            }
        }, "Litematica AI Builder file window");
        t.setDaemon(true);
        t.start();
    }

    /** On the game's thread, so that it is said in the conversation shown. */
    private static void fail(String text) {
        class_310.method_1551().execute(() -> AiBuilder.error(text));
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
    public void method_29638(List<Path> files) { // files dropped on the window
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
            List<class_5481> lines = e.text() == null ? List.of() : field_22793.method_1728(e.text(), w);
            int h = e.preview() != null ? card + 18 : e.picture() != null ? e.picture().height(180, 90) + 4 : Math.max(1, lines.size()) * LINE + 1;
            l.add(new Block(e, lines, y, h));
            y += h;
        }
        blocks = l;
        content = y;
    }

    @Override
    public void method_25394(class_332 g, int mouseX, int mouseY, float delta) { // render
        if (panel != panelFits()) method_41843();
        // As wide as the conversation, scroll bar included when there is one.
        input.method_25358(right - left - (input.method_44390() > 0 ? BAR_WIDTH : 0));
        boolean busy = AiBuilder.busy();
        stop.field_22764 = busy;
        List<Pending> files = List.copyOf(FILES);
        send.field_22763 = !busy && files.stream().allMatch(p -> p.attachment != null) && (!draft.isBlank() || !files.isEmpty());

        g.method_25303(field_22793, "Claude", left, 9, 0xFFD97757);
        if (busy && Progress.visible()) {
            int from = left + 42, to = stop.method_46426() - 6;
            g.method_25303(field_22793, Popup.cut(field_22793, Popup.brief(), to - from), from, 5, 0xFFA3A9B5);
            g.method_25294(from, 17, to, 19, 0xFF2A2F39);
            g.method_25294(from, 17, from + (to - from) * Progress.percent() / 100, 19, 0xFF58C94B);
        } else if (busy) g.method_25303(field_22793, (Conversation.working() == Conversation.shown() ? "working" : "other chat") + ".".repeat(1 + (int) (System.currentTimeMillis() / 400 % 3)), left + 42, 9, 0xFFA3A9B5);

        bottom = field_22790 - 24 - INPUT - 7 - (files.isEmpty() ? 0 : THUMB + 4);
        g.method_25294(left, top, right, bottom, 0xB0101217);
        layOut();
        scroll = Math.max(0, Math.min(scroll, Math.max(0, content - (bottom - top - 8))));
        areas.clear();
        Map<Picture, Boolean> now = new IdentityHashMap<>();
        // Short conversations start at the top, long ones show their end.
        int start = content <= bottom - top - 8 ? top + 4 : (int) (bottom - 4 - content + scroll);
        g.method_44379(left, top, right, bottom);
        if (blocks.isEmpty()) {
            int y = top + 8;
            for (class_5481 line : field_22793.method_1728(class_2561.method_43470("Ask a question or describe a build. Add pictures or 3D models to have them reproduced in blocks. "
                    + "Claude shows its builds here in 3D before creating them.\n\nEnter sends, Shift+Enter starts a new line. You can drop files on this window. This is the same conversation as with /claude."), right - left - 16)) {
                g.method_35720(field_22793, line, left + 8, y, 0xFFA3A9B5);
                y += LINE;
            }
        }
        for (Block b : blocks) {
            int y = start + b.y;
            if (y + b.height < top || y > bottom) continue;
            Transcript.Entry e = b.entry;
            g.method_25294(left + 2, y, left + 4, y + b.height, BAR[e.kind().ordinal()]);
            if (e.preview() != null) card(g, e.preview(), y, mouseX, mouseY, now);
            else if (e.picture() != null) {
                Picture p = e.picture();
                int h = p.height(180, 90), w = p.width(180, h);
                p.draw(g, left + 10, y + 1, w, h);
                now.put(p, true);
                area(left + 10, y + 1, w, h, () -> open(p, "Attached file", null), p.turns() ? p : null);
            } else {
                for (int i = 0; i < b.lines.size(); i++) g.method_35720(field_22793, b.lines.get(i), left + 9, y + 1 + i * LINE, COLOR[e.kind().ordinal()]);
            }
        }
        if (listing) {
            areas.clear(); // the messages behind do not answer
            int to = left + Math.min(170, right - left - 40);
            g.method_25294(left, top, right, bottom, 0x90000000);
            g.method_25294(left, top, to, bottom, 0xFF16191F);
            conversations(g, left, to, bottom, mouseX, mouseY);
            area(left, top, to - left, bottom - top, () -> {}, null);
            area(to, top, right - to, bottom - top, () -> listing = false, null);
        }
        g.method_44380();
        if (!listing && content > bottom - top - 8) {
            int track = bottom - top, thumb = Math.max(12, track * track / content);
            int at = top + (int) ((track - thumb) * (1 - scroll / Math.max(1, content - (track - 8))));
            g.method_25294(right - 3, at, right - 1, at + thumb, 0xFF5A606C);
        }

        if (tabs) {
            int from = left - SIDE - 4, to = left - 4, end = field_22790 - 4;
            g.method_25294(from, top, to, end, 0x90101217);
            g.method_44379(from, top, to, end);
            conversations(g, from, to, end, mouseX, mouseY);
            g.method_44380();
        }

        int x = left, y = bottom + 3;
        for (Pending p : files) {
            int w = THUMB;
            g.method_25294(x, y, x + w, y + THUMB, 0xFF2A2F39);
            if (p.picture != null) {
                int h = p.picture.height(w - 2, THUMB - 2), pw = p.picture.width(w - 2, h);
                p.picture.draw(g, x + (w - pw) / 2, y + (THUMB - h) / 2, pw, h);
                now.put(p.picture, true);
            } else g.method_25303(field_22793, "...", x + 8, y + 8, 0xFFFFFFFF);
            boolean over = mouseX >= x && mouseX < x + w && mouseY >= y && mouseY < y + THUMB;
            if (over) {
                g.method_25294(x, y, x + w, y + THUMB, 0xA0000000);
                g.method_25303(field_22793, "x", x + w / 2 - 2, y + 8, 0xFFFF8A8A);
                g.method_51438(field_22793, class_2561.method_43470(p.name + " (click to remove)"), mouseX, mouseY);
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
        if (panel) Popup.panel(g, right + 4, top, PANEL, field_22790 - top - 4);
        else Popup.forget();
        super.method_25394(g, mouseX, mouseY, delta);
    }

    /** One tab per conversation, between these limits. */
    private void conversations(class_332 g, int from, int to, int end, int mouseX, int mouseY) {
        List<Conversation> all = Conversation.all();
        listScroll = Math.max(0, Math.min(listScroll, Math.max(0, all.size() * ROW + 4 - (end - top))));
        int y = top + 2 - (int) listScroll;
        for (Conversation c : all) {
            int visible = Math.max(top, y), height = Math.min(end, y + ROW) - visible, row = y;
            y += ROW;
            if (height <= 0) continue;
            boolean now = c == Conversation.shown(), working = c == Conversation.working(), over = mouseX >= from && mouseX < to && mouseY >= visible && mouseY < visible + height;
            if (now || over) g.method_25294(from + 2, row, to - 2, row + ROW - 1, now ? 0xFF343B48 : 0xFF2A2F39);
            if (now) g.method_25294(from + 2, row, from + 4, row + ROW - 1, 0xFFD97757);
            int room = to - from - 14;
            if (working || c.unread() && !over) {
                String mark = working ? ".".repeat(1 + (int) (System.currentTimeMillis() / 400 % 3)) : "new";
                g.method_25303(field_22793, mark, to - (working ? 14 : 24), row + 5, 0xFFD97757);
                room -= working ? 12 : 22;
            } else if (now || over || c == doomed) {
                String label = c == doomed ? "Delete?" : "x";
                int w = field_22793.method_1727(label) + 10, x = to - w - 4;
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
            g.method_25303(field_22793, field_22793.method_27523(c.title(), room), from + 9, row + 5, 0xFFFFFFFF);
            // Under the tab, and not while aiming at the "x": it must not hide the question.
            if (over && c != doomed && mouseX < from + 9 + room && field_22793.method_1727(c.title()) > room)
                g.method_51438(field_22793, class_2561.method_43470(c.title()), mouseX, row + ROW + 16);
            area(from, visible, to - from, height, () -> {
                AiBuilder.open(c);
                messages();
            }, null);
        }
    }

    private void area(int x, int y, int w, int h, Runnable action, Picture turned) {
        areas.add(new Area(x, y, w, h, action, turned));
    }

    private void card(class_332 g, Preview p, int y, int mouseX, int mouseY, Map<Picture, Boolean> now) {
        int w = Math.min(right - left - 20, 300), x = left + 10;
        p.picture.draw(g, x, y + 1, w, card);
        now.put(p.picture, true);
        g.method_25303(field_22793, field_22793.method_27523(p.title.replace("§", ""), w - 10), x + 4, y + 5, 0xFFFFFFFF);
        g.method_25303(field_22793, p.dimensions(), x + 4, y + card - 9, 0xFFB8BEC8);
        int by = y + card + 2, bx = x;
        if (p.usable()) {
            boolean can = !p.created && !AiBuilder.busy();
            bx = chip(g, p.created ? "Created" : p.action(), bx, by, can, 0xFF2F7D4F, mouseX, mouseY, () -> AiBuilder.accept(p));
        }
        chip(g, "Enlarge", bx, by, true, 0xFF3A4150, mouseX, mouseY, () -> open(p.picture, p.title, p));
        area(x, y + 1, w, card, () -> open(p.picture, p.title, p), p.picture);
    }

    private int chip(class_332 g, String label, int x, int y, boolean on, int color, int mouseX, int mouseY, Runnable action) {
        int w = field_22793.method_1727(label) + 10;
        boolean over = on && mouseX >= x && mouseX < x + w && mouseY >= y && mouseY < y + 13;
        g.method_25294(x, y, x + w, y + 13, on ? over ? color + 0x181818 : color : 0xFF2A2F39);
        g.method_25303(field_22793, label, x + 5, y + 3, on ? 0xFFFFFFFF : 0xFF8A909C);
        if (on) area(x, y, w, 13, action, null);
        return x + w + 4;
    }

    private void open(Picture p, String title, Preview preview) {
        class_310.method_1551().method_1507(new ViewScreen(this, p, title.replace("§", ""), preview));
    }

    // --- mouse and keyboard ---

    @Override
    public boolean method_25402(class_11909 click, boolean twice) { // mouseClicked
        if (super.method_25402(click, twice)) return true;
        double x = click.comp_4798(), y = click.comp_4799();
        if (click.method_74245() != 0) return false;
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
        class_2583 s = styleAt(x, y);
        if (s == null) return false;
        if (s.method_10970() instanceof class_2558.class_10609 run) {
            String c = run.comp_3506();
            AiBuilder.onCommand(c.startsWith("/") ? c.substring(1) : c);
            return true;
        }
        if (s.method_10970() instanceof class_2558.class_10606 copy) {
            class_310.method_1551().field_1774.method_1455(copy.comp_3503());
            return true;
        }
        return false;
    }

    /** The style of the letter under the mouse. */
    private class_2583 styleAt(double x, double y) {
        int start = content <= bottom - top - 8 ? top + 4 : (int) (bottom - 4 - content + scroll);
        for (Block b : blocks) {
            int i = (int) Math.floor((y - start - b.y - 1) / LINE);
            if (y < start + b.y || y >= start + b.y + b.height || i < 0 || i >= b.lines.size()) continue;
            class_2583[] found = {null};
            float[] at = {left + 9};
            b.lines.get(i).accept((index, style, letter) -> {
                at[0] += field_22793.method_27525(class_2561.method_43470(Character.toString(letter)).method_10862(style));
                if (x >= at[0]) return true;
                found[0] = style;
                return false;
            });
            return x < left + 9 ? null : found[0];
        }
        return null;
    }

    @Override
    public boolean method_25403(class_11909 click, double dx, double dy) { // mouseDragged
        if (held == null) return super.method_25403(click, dx, dy);
        moved |= Math.abs(dx) + Math.abs(dy) > 0;
        held.turn(dx, dy);
        return true;
    }

    @Override
    public boolean method_25406(class_11909 click) { // mouseReleased
        if (held == null) return super.method_25406(click);
        held = null;
        if (!moved) onRelease.run();
        return true;
    }

    @Override
    public boolean method_25401(double x, double y, double horizontal, double vertical) { // mouseScrolled
        if (y >= top && (y < bottom || x < left)) {
            if (listing || tabs && x < left) listScroll -= vertical * 30;
            else scroll += vertical * 30;
            return true;
        }
        return super.method_25401(x, y, horizontal, vertical);
    }

    @Override
    public boolean method_25404(class_11908 key) { // keyPressed
        if ((key.comp_4795() == 257 || key.comp_4795() == 335) && method_25399() == input && !key.method_74239()) {
            send();
            return true;
        }
        return super.method_25404(key);
    }

    @Override
    public void method_25432() { // removed
        for (Picture p : drawn.keySet()) p.release();
        drawn.clear();
        Popup.forget();
        held = null;
    }

    @Override
    public boolean method_25421() { // the game goes on behind
        return false;
    }
}
