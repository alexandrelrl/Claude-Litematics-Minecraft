package aibuilder;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import javax.imageio.ImageIO;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.TimeUnit;

/**
 * A picture or a 3D file the player gives to Claude. It is copied to the images folder, where the building tools can read it,
 * and Claude also sees it directly in the request: the picture itself, or six views of the 3D file.
 */
final class Attachment {
    static final Set<String> PICTURES = Set.of("png", "jpg", "jpeg", "gif", "bmp");
    static final Set<String> MODELS = Set.of("obj", "stl", "glb", "gltf");
    static final int MAX = 8;
    private static final long MAX_BYTES = 200L << 20;
    /** Beyond this, Claude would shrink the picture anyway. */
    private static final int SEEN = 1568;

    /** Path in the images folder, as the building tools expect it. */
    final String name;
    /** What Claude sees and what the chat shows. */
    final BufferedImage picture;
    /** null for a picture */
    final Model model;

    private Attachment(String name, BufferedImage picture, Model model) {
        this.name = name;
        this.picture = picture;
        this.model = model;
    }

    static boolean accepts(Path file) {
        String e = extension(file);
        return PICTURES.contains(e) || MODELS.contains(e);
    }

    private static String extension(Path file) {
        String n = file.getFileName().toString();
        return n.substring(n.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
    }

    /** Slow: not on the game's thread. */
    static Attachment read(Path file, Studio studio, String configuredPython) throws IOException, InterruptedException {
        if (!Files.isRegularFile(file)) throw new IOException("not a file");
        if (!accepts(file)) throw new IOException("unsupported format. Pictures: PNG, JPG, GIF, BMP. 3D: OBJ, STL, GLB, glTF");
        if (Files.size(file) > MAX_BYTES) throw new IOException("larger than 200 MB");
        Files.createDirectories(studio.images());
        if (PICTURES.contains(extension(file))) {
            BufferedImage original = ImageIO.read(file.toFile());
            if (original == null) throw new IOException("unreadable picture");
            BufferedImage small = shrink(original, SEEN);
            // Always a PNG of a reasonable size: the only format the building tools read without help.
            ByteArrayOutputStream png = new ByteArrayOutputStream();
            ImageIO.write(small, "png", png);
            return new Attachment(store(studio.images(), stem(file) + ".png", png.toByteArray()), small, null);
        }
        String name = copyModel(file, studio.images());
        Path triangles = Files.createTempFile("ai-builder", ".mesh");
        try {
            studio.mesh(studio.images().resolve(name), triangles, configuredPython);
            Model m = Models.mesh(triangles);
            if (m.size() == 0) throw new IOException("empty model");
            return new Attachment(name, Models.sheet(m), m);
        } catch (IllegalStateException e) {
            throw new IOException(e.getMessage(), e);
        } finally {
            Files.deleteIfExists(triangles);
        }
    }

    private static String stem(Path file) {
        String n = file.getFileName().toString();
        n = n.substring(0, n.lastIndexOf('.')).replaceAll("[^\\p{L}\\p{N} ._-]", "_").strip();
        return n.isEmpty() ? "file" : n.length() > 60 ? n.substring(0, 60).strip() : n;
    }

    /** @return the name it got: the same one when the same file is already there, otherwise a free one */
    private static String store(Path folder, String name, byte[] content) throws IOException {
        int dot = name.lastIndexOf('.');
        for (int n = 1; ; n++) {
            String candidate = n == 1 ? name : name.substring(0, dot) + "_" + n + name.substring(dot);
            Path p = folder.resolve(candidate);
            if (Files.exists(p) && !java.util.Arrays.equals(Files.readAllBytes(p), content)) continue;
            if (!Files.exists(p)) Files.write(p, content);
            return candidate;
        }
    }

    /** A model travels with its materials and textures, so each one gets a folder. */
    private static String copyModel(Path file, Path images) throws IOException {
        List<Path> with = new ArrayList<>();
        try {
            if (extension(file).equals("obj")) {
                for (String line : Files.readAllLines(file, StandardCharsets.ISO_8859_1))
                    if (line.startsWith("mtllib ")) with.add(Path.of(new String(line.substring(7).strip().getBytes(StandardCharsets.ISO_8859_1), StandardCharsets.UTF_8)));
                for (Path m : List.copyOf(with)) {
                    Path mtl = beside(file, m);
                    if (mtl == null) continue;
                    for (String line : new String(Files.readAllBytes(mtl), StandardCharsets.UTF_8).split("\\R")) {
                        String[] w = line.strip().split("\\s+");
                        if (w[0].equals("map_Kd") && w.length > 1) {
                            Path texture = Path.of(w[w.length - 1]);
                            with.add(m.getParent() == null ? texture : m.getParent().resolve(texture));
                        }
                    }
                }
            } else if (extension(file).equals("gltf")) {
                JsonObject o = JsonParser.parseString(Files.readString(file)).getAsJsonObject();
                for (String key : new String[]{"buffers", "images"})
                    for (JsonElement e : o.has(key) ? o.getAsJsonArray(key) : new JsonArray()) {
                        JsonElement uri = e.getAsJsonObject().get("uri");
                        if (uri != null && !uri.getAsString().startsWith("data:")) with.add(Path.of(uri.getAsString()));
                    }
            }
        } catch (RuntimeException e) { // Malformed: the reader will say what is wrong, or do without the textures.
            System.err.println("[Litematica AI Builder] files next to " + file.getFileName() + ": " + e);
        }
        String stem = stem(file), kind = extension(file);
        for (int n = 1; ; n++) {
            String folder = n == 1 ? stem : stem + "_" + n;
            Path home = images.resolve(folder), copy = home.resolve(stem + "." + kind);
            if (Files.exists(home) && !(Files.exists(copy) && Files.mismatch(copy, file) < 0)) continue;
            Files.createDirectories(home);
            Files.copy(file, copy, StandardCopyOption.REPLACE_EXISTING);
            for (Path p : with) {
                Path from = beside(file, p);
                if (from == null) continue;
                Path to = home.resolve(p).normalize();
                Files.createDirectories(to.getParent());
                Files.copy(from, to, StandardCopyOption.REPLACE_EXISTING);
            }
            return folder + "/" + stem + "." + kind;
        }
    }

    /** A file the model mentions, only if it is in the folder of the model: a downloaded model must not pull in anything else. */
    private static Path beside(Path model, Path mentioned) {
        Path root = model.toAbsolutePath().normalize().getParent(), p = root.resolve(mentioned).normalize();
        return !mentioned.isAbsolute() && p.startsWith(root) && Files.isRegularFile(p) ? p : null;
    }

    static BufferedImage shrink(BufferedImage i, int max) {
        double k = Math.min(1, (double) max / Math.max(i.getWidth(), i.getHeight()));
        return resize(i, Math.max(1, (int) Math.round(i.getWidth() * k)), Math.max(1, (int) Math.round(i.getHeight() * k)));
    }

    /** By halves, otherwise a strong reduction would skip pixels. */
    static BufferedImage resize(BufferedImage i, int w, int h) {
        while (i.getType() != BufferedImage.TYPE_INT_ARGB || i.getWidth() != w || i.getHeight() != h) {
            int a = Math.max(w, i.getWidth() / 2), b = Math.max(h, i.getHeight() / 2);
            BufferedImage o = new BufferedImage(i.getWidth() < w ? w : a, i.getHeight() < h ? h : b, BufferedImage.TYPE_INT_ARGB);
            Graphics2D g = o.createGraphics();
            g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
            g.drawImage(i, 0, 0, o.getWidth(), o.getHeight(), null);
            g.dispose();
            i = o;
        }
        return i;
    }

    /** What the request says about it; the picture comes with it. */
    String describe() {
        if (model == null) return "the player attached a picture, shown above; images file \"" + name + "\"";
        return String.format(Locale.ROOT, "the player attached a 3D model, images file \"%s\"; the sheet above shows it from the front right, the back left, "
                + "the front, then the right, the back and the top; proportions width x height x depth = %.2f x %.2f x %.2f", name, model.extent(0), model.extent(1), model.extent(2));
    }

    JsonObject block() throws IOException {
        ByteArrayOutputStream png = new ByteArrayOutputStream();
        ImageIO.write(picture, "png", png);
        String type = "image/png";
        if (png.size() > 3 << 20) { // a photo: far lighter as a JPEG, and below the size the API accepts
            BufferedImage opaque = new BufferedImage(picture.getWidth(), picture.getHeight(), BufferedImage.TYPE_INT_RGB);
            Graphics2D g = opaque.createGraphics();
            g.drawImage(picture, 0, 0, java.awt.Color.WHITE, null);
            g.dispose();
            png.reset();
            ImageIO.write(opaque, "jpg", png);
            type = "image/jpeg";
        }
        JsonObject source = new JsonObject(), o = new JsonObject();
        source.addProperty("type", "base64");
        source.addProperty("media_type", type);
        source.addProperty("data", Base64.getEncoder().encodeToString(png.toByteArray()));
        o.addProperty("type", "image");
        o.add("source", source);
        return o;
    }

    /** Waits for a small helper process and returns what it wrote. */
    static String output(Process p, int seconds) throws IOException, InterruptedException {
        p.getOutputStream().close();
        var text = java.util.concurrent.CompletableFuture.supplyAsync(() -> {
            try {
                return new String(p.getInputStream().readAllBytes(), StandardCharsets.UTF_8).strip();
            } catch (IOException e) {
                return "";
            }
        });
        if (!p.waitFor(seconds, TimeUnit.SECONDS)) {
            p.destroyForcibly();
            throw new IOException("too long to read (more than " + seconds + " seconds)");
        }
        return text.join();
    }
}
