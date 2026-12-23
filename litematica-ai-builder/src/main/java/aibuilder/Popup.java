package aibuilder;

import net.minecraft.network.chat.Component;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.util.FormattedCharSequence;

import java.util.List;
import java.util.Locale;

/** Draws the progress of the request: the dashboard of the menu, and the optional popup over the game. Game's thread only. */
public final class Popup {
    static final List<String> MODES = List.of("detailed", "compact", "bar", "off");
    private static final int WIDTH = 158, BAR_WIDTH = 124, PAD = 6, LINE = 11, BUTTON = 11;
    private static final int MACHINE_H = 84, STEP_MS = 100;
    private static final int WHITE = 0xFFFFFFFF, GRAY = 0xFFB9B9B9, YELLOW = 0xFFFFD75E, GREEN = 0xFF7DFF7D;

    /** Place of the plus or minus button, as last drawn. */
    private static int buttonX, buttonY;
    private static Picture machine;
    private static int machineVersion;
    /** What the plus button goes back to. */
    private static String opened = "detailed";

    private Popup() {}

    private static boolean shown() {
        return Progress.visible() && !AiBuilder.popup().equals("off") && Minecraft.getInstance().player != null;
    }

    public static void draw(Canvas g) {
        Minecraft mc = Minecraft.getInstance();
        if (Game.screen() instanceof ChatScreen) return; // the menu draws its dashboard itself
        if (!shown() || Game.hidden() || Game.screen() instanceof ViewScreen) {
            forget();
            return;
        }
        String mode = AiBuilder.popup();
        boolean bar = mode.equals("bar"), detailed = mode.equals("detailed");
        Progress.Sheet s = Progress.sheet();
        int w = bar ? BAR_WIDTH : WIDTH, x = g.width() - w - 4;
        int y = mc.player.getActiveEffects().isEmpty() ? 4 : 56; // below the icons of the potion effects
        Picture picture = detailed && g.height() - y > 240 ? machine(s) : null;
        if (picture == null) forget();
        int rows = detailed ? rows(s) : 0;
        int h = PAD * 2 + 22 + (bar ? 0 : 8 + LINE * 3) + (rows > 0 ? 5 + rows * LINE + (picture != null ? MACHINE_H + 4 : 0) : 0) - 3;
        frame(g, x, y, w, h);
        buttonX = x + w - PAD - BUTTON;
        buttonY = y + PAD - 2;
        g.fill(buttonX, buttonY, buttonX + BUTTON, buttonY + BUTTON, 0xFF000000);
        g.fill(buttonX + 1, buttonY + 1, buttonX + BUTTON - 1, buttonY + BUTTON - 1, 0xFF6B6B6B);
        g.fill(buttonX + 3, buttonY + 5, buttonX + BUTTON - 3, buttonY + 6, WHITE);
        if (bar) g.fill(buttonX + 5, buttonY + 3, buttonX + 6, buttonY + 8, WHITE);
        content(g, s, x, y, w, BUTTON + 4, mode, picture, picture == null ? 0 : MACHINE_H);
    }

    /** The dashboard of the menu, in the given space. */
    static void panel(Canvas g, int x, int y, int w, int h) {
        if (!Progress.any()) { // nothing built since the game started, or a plain question
            forget();
            frame(g, x, y, w, h);
            Font font = Minecraft.getInstance().font;
            g.text(font, "Dashboard", x + PAD, y + PAD, YELLOW);
            int line = y + PAD + 15;
            for (FormattedCharSequence l : font.split(Component.literal("The progress of your next build will show here."), w - PAD * 2)) {
                g.text(font, l, x + PAD, line, GRAY);
                line += LINE;
            }
            return;
        }
        Progress.Sheet s = Progress.sheet();
        // The picture takes the height that the text leaves.
        int room = h - (PAD * 2 + 22 + 8 + LINE * 3 + 5 + rows(s) * LINE) - 1;
        Picture picture = room >= 36 ? machine(s) : null;
        if (picture == null) forget();
        frame(g, x, y, w, h);
        content(g, s, x, y, w, 0, "detailed", picture, Math.min(room, MACHINE_H + 40));
    }

    private static int rows(Progress.Sheet s) {
        return (Progress.machine() ? 2 : 0) + (s.size() != null ? 1 : 0) + 3 + (Progress.plan() >= 0 ? 1 : 0) + (Progress.week() >= 0 ? 1 : 0);
    }

    private static void frame(Canvas g, int x, int y, int w, int h) {
        g.fill(x - 1, y - 1, x + w + 1, y + h + 1, 0xFF000000);
        g.fill(x, y, x + w, y + h, 0xFF5B4A8A);
        g.fill(x + 1, y + 1, x + w - 1, y + h - 1, 0xF0100C14);
    }

    private static void content(Canvas g, Progress.Sheet s, int x, int y, int w, int corner, String mode, Picture picture, int pictureHeight) {
        Font font = Minecraft.getInstance().font;
        int left = x + PAD, right = x + w - PAD, line = y + PAD;
        int percent = Progress.percent();
        String p = percent + "%";
        int px = right - corner - font.width(p);
        g.text(font, p, px, line, WHITE);
        g.text(font, cut(font, Progress.title(), px - left - 4), left, line, YELLOW);
        line += 13;
        g.fill(left, line, right, line + 6, 0xFF000000);
        g.fill(left + 1, line + 1, right - 1, line + 5, 0xFF2B2B2B);
        g.fill(left + 1, line + 1, left + 1 + (right - left - 2) * percent / 100, line + 5, 0xFF58C94B);
        if (mode.equals("bar")) return;

        line += 9;
        String[] phases = Progress.phases();
        int phase = Progress.phase(), n = phases.length;
        for (int i = 0; i < n; i++) {
            int a = left + (right - left + 2) * i / n, b = left + (right - left + 2) * (i + 1) / n - 2;
            g.fill(a, line, b, line + 2, i < phase || percent == 100 ? 0xFF58C94B : i == phase ? YELLOW : 0xFF444444);
        }
        line += 5;
        g.text(font, phases[phase], left, line, percent == 100 ? GREEN : YELLOW);
        String count = (phase + 1) + "/" + n;
        g.text(font, count, right - font.width(count), line, GRAY);
        line += LINE;
        g.text(font, cut(font, Progress.step(), right - left), left, line, WHITE);
        line += LINE;
        row(g, font, left, right, line, "Time", time(Progress.seconds()), WHITE);
        line += LINE;
        if (!mode.equals("detailed")) return;

        g.fill(left, line, right, line + 1, 0xFF3A3346);
        line += 5;
        if (picture != null) {
            picture.draw(g, left, line, right - left, pictureHeight);
            line += pictureHeight + 4;
        }
        if (Progress.machine()) {
            String gain = s.rate() > s.first() && s.first() > 0 ? " (+" + Math.round(100.0 * (s.rate() - s.first()) / s.first()) + "%)" : "";
            row(g, font, left, right, line, "Best rate", s.rate() == 0 ? "not measured" : String.format(Locale.ROOT, "%,d/h", s.rate()) + gain, s.rate() == 0 ? GRAY : GREEN);
            line += LINE;
            row(g, font, left, right, line, "Trials in game", "" + Progress.trials(), WHITE);
            line += LINE;
        }
        row(g, font, left, right, line, "Versions built", "" + Progress.versions(), WHITE);
        line += LINE;
        row(g, font, left, right, line, "Web pages read", "" + Progress.pages(), WHITE);
        line += LINE;
        if (s.size() != null) {
            row(g, font, left, right, line, "Size", s.size()[0] + " x " + s.size()[1] + " x " + s.size()[2], WHITE);
            line += LINE;
        }
        row(g, font, left, right, line, "Model", Progress.model(), WHITE);
        line += LINE;
        if (Progress.plan() >= 0) {
            row(g, font, left, right, line, "Plan used (5 h)", Progress.plan() + "%", WHITE);
            line += LINE;
        }
        if (Progress.week() >= 0) row(g, font, left, right, line, "Plan used (week)", Progress.week() + "%", WHITE);
    }

    private static void row(Canvas g, Font font, int left, int right, int y, String name, String value, int color) {
        g.text(font, name, left, y, GRAY);
        String v = cut(font, value, right - left - font.width(name) - 4);
        g.text(font, v, right - font.width(v), y, color);
    }

    static String cut(Font font, String text, int width) {
        String t = text.replace("§", "").replace('\n', ' ');
        return font.width(t) <= width ? t : font.plainSubstrByWidth(t, Math.max(0, width - font.width("..."))) + "...";
    }

    /** One line for the title bar of the chat menu. */
    static String brief() {
        return Progress.percent() + "%  " + Progress.step() + ", " + time(Progress.seconds());
    }

    private static String time(int seconds) {
        return String.format(Locale.ROOT, "%d:%02d", seconds / 60, seconds % 60);
    }

    /** The last version, seen from an angle that goes round. @return null when there is nothing to draw */
    private static Picture machine(Progress.Sheet s) {
        if (s.version() == 0) return null;
        if (s.version() != machineVersion || machine == null) {
            forget();
            machine = Picture.of(Progress.machineFile());
            machineVersion = s.version();
        }
        if (machine.error() != null) return null; // too large, or replaced while it was read
        machine.look(new Model.Camera(System.currentTimeMillis() / STEP_MS * 4 % 360, 28, 1, 0, 0));
        return machine;
    }

    static void forget() {
        if (machine != null) machine.release();
        machine = null;
    }

    /** Click with the chat open. @return true when it was on the button */
    public static boolean click(double x, double y) {
        if (!shown() || x < buttonX || x >= buttonX + BUTTON || y < buttonY || y >= buttonY + BUTTON) return false;
        String mode = AiBuilder.popup();
        if (!mode.equals("bar")) opened = mode;
        AiBuilder.popup(mode.equals("bar") ? opened : "bar");
        return true;
    }
}
