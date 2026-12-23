package aibuilder;

import net.minecraft.client.Minecraft;

import java.awt.image.BufferedImage;
import java.nio.file.Path;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * An image on a screen: a picture, or a 3D model that can be turned. The drawing is done on another thread and shown when ready.
 * Everything else happens on the game's thread.
 */
final class Picture {
    interface Source {
        Model load() throws Exception;
    }

    private static final int BACKGROUND = 0xFF20242C;
    /** Two threads: one long loading must not freeze the view being turned. */
    private static final ExecutorService DRAWER = Executors.newFixedThreadPool(2, r -> {
        Thread t = new Thread(r, "Litematica AI Builder 3D");
        t.setDaemon(true);
        return t;
    });

    private record Shot(Model.Camera camera, int w, int h) {}

    private record Drawn(Shot shot, int[] pixels) {}

    private final BufferedImage still;
    private final Source source;
    private volatile Model model;
    private volatile String error;
    private volatile Drawn drawn;
    private volatile boolean working;
    private Model.Camera camera = Model.Camera.START;
    private Shot shown;
    private Texture texture;

    Picture(BufferedImage still) {
        this.still = still;
        this.source = null;
    }

    Picture(Source source) {
        this.still = null;
        this.source = source;
    }

    static Picture of(Attachment a) {
        return a.model == null ? new Picture(a.picture) : new Picture(() -> a.model);
    }

    static Picture of(Path litematic) {
        return new Picture(() -> Models.litematic(litematic));
    }

    boolean turns() {
        return still == null;
    }

    /** Height for this width; a 3D view takes the height it is given. */
    int height(int width, int max) {
        return still == null ? max : Math.max(8, Math.min(max, width * still.getHeight() / still.getWidth()));
    }

    /** Width that keeps the proportions once the height is limited. */
    int width(int width, int height) {
        return still == null ? width : Math.max(8, Math.min(width, height * still.getWidth() / still.getHeight()));
    }

    void turn(double dx, double dy) {
        camera = new Model.Camera((float) ((camera.yaw() - dx * .7) % 360), (float) Math.max(-90, Math.min(90, camera.pitch() + dy * .7)), camera.zoom(), camera.panX(), camera.panY());
    }

    /** @param dx fraction of the width */
    void pan(double dx, double dy) {
        camera = new Model.Camera(camera.yaw(), camera.pitch(), camera.zoom(), camera.panX() + (float) dx, camera.panY() + (float) dy);
    }

    void zoom(double notches) {
        float z = (float) Math.max(.3, Math.min(20, camera.zoom() * Math.pow(1.2, notches))), k = z / camera.zoom();
        camera = new Model.Camera(camera.yaw(), camera.pitch(), z, camera.panX() * k, camera.panY() * k);
    }

    void look(Model.Camera c) {
        camera = c;
    }

    /** True once the current view is on screen. */
    boolean ready() {
        return shown != null && (still != null || shown.camera.equals(camera)) && !working;
    }

    String error() {
        return error;
    }

    void draw(Canvas g, int x, int y, int w, int h) {
        Minecraft mc = Minecraft.getInstance();
        int scale = Math.max(1, (int) mc.getWindow().getGuiScale());
        Shot wanted = new Shot(still != null ? Model.Camera.START : camera, Math.min(2000, w * scale), Math.min(2000, h * scale));
        Drawn d = drawn;
        if (d != null) {
            drawn = null;
            upload(d);
        }
        if (!wanted.equals(shown) && !working && error == null) {
            working = true;
            DRAWER.execute(() -> work(wanted));
        }
        if (shown != null) {
            g.image(texture.id, x, y, w, h, shown.w, shown.h);
        } else {
            g.fill(x, y, x + w, y + h, BACKGROUND);
            String text = error != null ? "No preview: " + error : "Drawing the preview...";
            var lines = mc.font.split(net.minecraft.network.chat.Component.literal(text), w - 8);
            for (int i = 0; i < lines.size(); i++)
                g.centered(mc.font, lines.get(i), x + w / 2, y + h / 2 - 5 * lines.size() + 10 * i, 0xFFB8BEC8);
        }
    }

    private void work(Shot s) {
        try {
            int[] pixels;
            if (still != null) {
                pixels = Attachment.resize(still, s.w, s.h).getRGB(0, 0, s.w, s.h, null, 0, s.w);
            } else {
                Model m = model;
                if (m == null) model = m = source.load();
                if (m.size() == 0) throw new IllegalStateException("nothing to show");
                pixels = m.render(s.camera, s.w, s.h, BACKGROUND);
            }
            drawn = new Drawn(s, pixels);
        } catch (Exception | OutOfMemoryError e) {
            e.printStackTrace();
            error = e instanceof OutOfMemoryError ? "not enough memory" : e.getMessage() == null ? e.toString() : e.getMessage();
        } finally {
            working = false;
        }
    }

    private void upload(Drawn d) {
        if (texture == null || texture.width != d.shot.w || texture.height != d.shot.h) {
            release(false);
            texture = new Texture(d.shot.w, d.shot.h);
        }
        texture.show(d.pixels);
        shown = d.shot;
    }

    /** Gives the memory back; it is drawn again if it is shown again. */
    void release() {
        release(true);
    }

    private void release(boolean all) {
        if (texture != null) texture.close();
        texture = null;
        shown = null;
        if (all) {
            model = null;
            drawn = null;
        }
    }
}
