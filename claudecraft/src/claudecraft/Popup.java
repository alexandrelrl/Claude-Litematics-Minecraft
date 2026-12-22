package claudecraft;

import net.minecraft.class_10799;
import net.minecraft.class_1011;
import net.minecraft.class_1043;
import net.minecraft.class_2960;
import net.minecraft.class_310;
import net.minecraft.class_327;
import net.minecraft.class_332;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.List;
import java.util.Locale;

/** Draws the progress of the request at the top right of the screen. Game's thread only. */
public final class Popup {
    static final List<String> MODES = List.of("detailed", "compact", "bar", "off");
    private static final int WIDTH = 158, BAR_WIDTH = 124, PAD = 6, LINE = 11, BUTTON = 11;
    private static final int FRAME_W = 120, FRAME_H = 72, TURN_MS = 1200;
    private static final int WHITE = 0xFFFFFFFF, GRAY = 0xFFB9B9B9, YELLOW = 0xFFFFD75E, GREEN = 0xFF7DFF7D;
    private static final class_2960 PICTURE = class_2960.method_60655("claudecraft", "progress");

    /** Place of the plus or minus button, as last drawn. */
    private static int buttonX, buttonY;
    private static int pictureVersion;
    private static boolean pictureLoaded;
    /** What the plus button goes back to. */
    private static String opened = "detailed";

    private Popup() {}

    private static boolean shown() {
        return Progress.visible() && !ClaudeCraft.popup().equals("off") && class_310.method_1551().field_1724 != null;
    }

    public static void draw(class_332 g) {
        class_310 mc = class_310.method_1551();
        if (!shown() || mc.field_1690.field_1842) return;
        String mode = ClaudeCraft.popup();
        boolean bar = mode.equals("bar"), detailed = mode.equals("detailed");
        class_327 font = mc.field_1772;
        Progress.Sheet s = Progress.sheet();
        int w = bar ? BAR_WIDTH : WIDTH, x = g.method_51421() - w - 4;
        int y = mc.field_1724.method_6026().isEmpty() ? 4 : 56; // below the icons of the potion effects
        boolean picture = detailed && picture(mc, s) && g.method_51443() - y > 230;
        int rows = !detailed ? 0 : (Progress.machine() ? 2 : 0) + (s.size() != null ? 1 : 0) + 3 + (Progress.plan() >= 0 ? 1 : 0);
        int h = PAD * 2 + 22 + (bar ? 0 : 8 + LINE * 3) + (rows > 0 ? 5 + rows * LINE + (picture ? FRAME_H + 4 : 0) : 0) - 3;

        g.method_25294(x - 1, y - 1, x + w + 1, y + h + 1, 0xFF000000);
        g.method_25294(x, y, x + w, y + h, 0xFF5B4A8A);
        g.method_25294(x + 1, y + 1, x + w - 1, y + h - 1, 0xF0100C14);

        int left = x + PAD, right = x + w - PAD, line = y + PAD;
        buttonX = right - BUTTON;
        buttonY = line - 2;
        g.method_25294(buttonX, buttonY, right, buttonY + BUTTON, 0xFF000000);
        g.method_25294(buttonX + 1, buttonY + 1, right - 1, buttonY + BUTTON - 1, 0xFF6B6B6B);
        g.method_25294(buttonX + 3, buttonY + 5, right - 3, buttonY + 6, WHITE);
        if (bar) g.method_25294(buttonX + 5, buttonY + 3, buttonX + 6, buttonY + 8, WHITE);
        int percent = Progress.percent();
        String p = percent + "%";
        int px = buttonX - 4 - font.method_1727(p);
        g.method_51433(font, p, px, line, WHITE, true);
        g.method_51433(font, cut(font, Progress.title(), px - left - 4), left, line, YELLOW, true);
        line += 13;
        g.method_25294(left, line, right, line + 6, 0xFF000000);
        g.method_25294(left + 1, line + 1, right - 1, line + 5, 0xFF2B2B2B);
        g.method_25294(left + 1, line + 1, left + 1 + (right - left - 2) * percent / 100, line + 5, 0xFF58C94B);
        if (bar) return;

        line += 9;
        String[] phases = Progress.phases();
        int phase = Progress.phase(), n = phases.length;
        for (int i = 0; i < n; i++) {
            int a = left + (right - left + 2) * i / n, b = left + (right - left + 2) * (i + 1) / n - 2;
            g.method_25294(a, line, b, line + 2, i < phase || percent == 100 ? 0xFF58C94B : i == phase ? YELLOW : 0xFF444444);
        }
        line += 5;
        g.method_51433(font, phases[phase], left, line, percent == 100 ? GREEN : YELLOW, true);
        String count = (phase + 1) + "/" + n;
        g.method_51433(font, count, right - font.method_1727(count), line, GRAY, true);
        line += LINE;
        g.method_51433(font, cut(font, Progress.step(), right - left), left, line, WHITE, true);
        line += LINE;
        int rest = Progress.secondsLeft();
        row(g, font, left, right, line, time(Progress.seconds()), rest < 0 ? "" : time(rest) + " left at most", GRAY);
        line += LINE;
        if (!detailed) return;

        g.method_25294(left, line, right, line + 1, 0xFF3A3346);
        line += 5;
        if (picture) {
            int frame = (int) (System.currentTimeMillis() / TURN_MS % 4), fx = (left + right - FRAME_W) / 2;
            g.method_25290(class_10799.field_56883, PICTURE, fx, line, frame * FRAME_W, 0, FRAME_W, FRAME_H, FRAME_W * 4, FRAME_H);
            line += FRAME_H + 4;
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
        if (Progress.plan() >= 0) row(g, font, left, right, line, "Plan used (5 h)", Progress.plan() + "%", WHITE);
    }

    private static void row(class_332 g, class_327 font, int left, int right, int y, String name, String value, int color) {
        g.method_51433(font, name, left, y, GRAY, true);
        String v = cut(font, value, right - left - font.method_1727(name) - 4);
        g.method_51433(font, v, right - font.method_1727(v), y, color, true);
    }

    private static String cut(class_327 font, String text, int width) {
        String t = text.replace("§", "").replace('\n', ' ');
        return font.method_1727(t) <= width ? t : font.method_27523(t, Math.max(0, width - font.method_1727("..."))) + "...";
    }

    private static String time(int seconds) {
        return String.format(Locale.ROOT, "%d:%02d", seconds / 60, seconds % 60);
    }

    /** Loads the picture of the last version. @return whether there is one to draw */
    private static boolean picture(class_310 mc, Progress.Sheet s) {
        if (s.picture() == 0) return false;
        if (s.picture() == pictureVersion) return pictureLoaded;
        pictureVersion = s.picture();
        try (InputStream in = Files.newInputStream(Progress.picture())) {
            class_1011 image = class_1011.method_4309(in);
            mc.method_1531().method_4616(PICTURE, new class_1043(() -> "claudecraft progress", image));
            pictureLoaded = true;
        } catch (IOException | RuntimeException e) {
            pictureLoaded = false;
        }
        return pictureLoaded;
    }

    /** A new request numbers its versions from 1 again. */
    static void forgetPicture() {
        pictureVersion = 0;
        pictureLoaded = false;
    }

    /** Click with the chat open. @return true when it was on the button */
    public static boolean click(double x, double y) {
        if (!shown() || x < buttonX || x >= buttonX + BUTTON || y < buttonY || y >= buttonY + BUTTON) return false;
        String mode = ClaudeCraft.popup();
        if (!mode.equals("bar")) opened = mode;
        ClaudeCraft.popup(mode.equals("bar") ? opened : "bar");
        return true;
    }

    /** The J key, with no screen open: detailed, compact, bar, and again. */
    public static void next() {
        if (shown()) ClaudeCraft.popup(MODES.get((MODES.indexOf(ClaudeCraft.popup()) + 1) % 3));
    }
}
