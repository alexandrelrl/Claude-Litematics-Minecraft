package claudecraft;

import claudecraft.mixin.SpriteAccessor;
import net.minecraft.class_1011;
import net.minecraft.class_1058;
import net.minecraft.class_10889;
import net.minecraft.class_2259;
import net.minecraft.class_2338;
import net.minecraft.class_2350;
import net.minecraft.class_238;
import net.minecraft.class_2487;
import net.minecraft.class_2499;
import net.minecraft.class_2505;
import net.minecraft.class_2507;
import net.minecraft.class_2680;
import net.minecraft.class_2682;
import net.minecraft.class_310;
import net.minecraft.class_5819;
import net.minecraft.class_773;
import net.minecraft.class_777;
import net.minecraft.class_7923;

import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;

/** Makes a Model out of a litematic, with the models and textures of the game, or out of a 3D file prepared by mesh.py. */
final class Models {
    private static final long MAX_CELLS = 60_000_000;
    /** Same order as class_2350: down, up, north, south, west, east. */
    private static final int[][] STEP = {{0, -1, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}, {-1, 0, 0}, {1, 0, 0}};
    private static final float[] SHADE = {.5f, 1, .8f, .8f, .62f, .62f};

    private Models() {}

    /** What one block state looks like. */
    private static final class Look {
        /** Faces hidden by a full neighbor on that side; 6 = never hidden. */
        final List<List<Model.Face>> faces = new ArrayList<>();
        final int[][] templates = new int[7][];
        boolean empty, full, sameHides;

        Look() {
            for (int i = 0; i < 7; i++) faces.add(new ArrayList<>());
        }
    }

    private record Region(int x, int y, int z, int sx, int sy, int sz, int[] palette, long[] data, int bits) {
        int state(long index) {
            long bit = index * bits;
            int word = (int) (bit >>> 6), shift = (int) (bit & 63);
            long v = data[word] >>> shift;
            if (shift + bits > 64) v |= data[word + 1] << (64 - shift);
            return (int) (v & (1L << bits) - 1);
        }
    }

    /** Reads the file on the calling thread; only the looks of the blocks are asked to the game's thread. */
    static Model litematic(Path file) throws Exception {
        class_2487 root = class_2507.method_30613(file, class_2505.method_53898());
        class_2487 all = root.method_68568("Regions");
        Map<String, Integer> ids = new HashMap<>();
        List<String> states = new ArrayList<>();
        states.add("minecraft:air");
        ids.put("minecraft:air", 0);
        List<Region> regions = new ArrayList<>();
        int[] lo = {Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE}, hi = {Integer.MIN_VALUE, Integer.MIN_VALUE, Integer.MIN_VALUE};
        for (String name : all.method_10541()) {
            class_2487 r = all.method_68568(name), at = r.method_68568("Position"), size = r.method_68568("Size");
            int[] from = new int[3], n = new int[3];
            for (int i = 0; i < 3; i++) {
                String axis = "xyz".substring(i, i + 1);
                int s = size.method_68083(axis, 0);
                from[i] = at.method_68083(axis, 0) + (s < 0 ? s + 1 : 0);
                n[i] = Math.abs(s);
                lo[i] = Math.min(lo[i], from[i]);
                hi[i] = Math.max(hi[i], from[i] + n[i]);
            }
            class_2499 palette = r.method_68569("BlockStatePalette");
            int[] local = new int[palette.size()];
            for (int i = 0; i < local.length; i++) {
                String s = state(palette.method_68582(i));
                Integer id = ids.get(s);
                if (id == null) {
                    ids.put(s, id = states.size());
                    states.add(s);
                }
                local[i] = id;
            }
            long[] data = r.method_10565("BlockStates").orElseThrow(() -> new IOException("no blocks in this file"));
            int bits = Math.max(2, 32 - Integer.numberOfLeadingZeros(local.length - 1));
            if (data.length < ((long) n[0] * n[1] * n[2] * bits + 63) / 64) throw new IOException("incomplete file");
            regions.add(new Region(from[0], from[1], from[2], n[0], n[1], n[2], local, data, bits));
        }
        if (regions.isEmpty()) throw new IOException("empty litematic");
        int sx = hi[0] - lo[0], sy = hi[1] - lo[1], sz = hi[2] - lo[2];
        // One empty cell all around spares every bounds check below.
        int w = sx + 2, d = sz + 2;
        if ((long) w * d * (sy + 2) > MAX_CELLS || states.size() > Short.MAX_VALUE) throw new IOException("too large for a 3D preview");
        short[] cells = new short[w * d * (sy + 2)];
        for (Region r : regions) {
            long i = 0;
            for (int y = 0; y < r.sy; y++) for (int z = 0; z < r.sz; z++) {
                int o = ((r.y - lo[1] + y + 1) * d + r.z - lo[2] + z + 1) * w + r.x - lo[0] + 1;
                for (int x = 0; x < r.sx; x++, i++, o++) {
                    int s = r.state(i);
                    if (s < r.palette.length && r.palette[s] != 0) cells[o] = (short) r.palette[s];
                }
            }
        }
        Look[] looks = WorldBridge.onGame(() -> looks(states));
        return assemble(cells, w, d, sx, sy, sz, looks);
    }

    private static String state(class_2487 tag) {
        StringBuilder s = new StringBuilder(tag.method_68564("Name", "minecraft:air"));
        class_2487 properties = tag.method_68568("Properties");
        char separator = '[';
        for (String k : properties.method_10541()) {
            s.append(separator).append(k).append('=').append(properties.method_68564(k, ""));
            separator = ',';
        }
        return separator == '[' ? s.toString() : s.append(']').toString();
    }

    private static Model assemble(short[] cells, int w, int d, int sx, int sy, int sz, Look[] looks) {
        Model m = new Model();
        for (Look l : looks) for (int i = 0; i < 7; i++) l.templates[i] = l.faces.get(i).stream().mapToInt(m::template).toArray();
        int[] step = {-w * d, w * d, -w, w, -1, 1};
        for (int y = 0; y < sy; y++) for (int z = 0; z < sz; z++) for (int x = 0; x < sx; x++) {
            int o = ((y + 1) * d + z + 1) * w + x + 1, s = cells[o];
            Look l = looks[s];
            if (l.empty) continue;
            boolean open = false;
            for (int i = 0; i < 6; i++) {
                int n = cells[o + step[i]];
                if (looks[n].full) continue;
                open = true;
                if (n == s && l.sameHides) continue;
                for (int t : l.templates[i]) m.add(t, x, y, z, corners(cells, looks, o + step[i], i, step));
            }
            if (open) for (int t : l.templates[6]) m.add(t, x, y, z, 0);
        }
        return m;
    }

    /** The two directions along a face, and for each of the four corners of the face the side it is on. */
    private static final int[][] ALONG = {{4, 5, 2, 3}, {4, 5, 2, 3}, {4, 5, 0, 1}, {4, 5, 0, 1}, {2, 3, 0, 1}, {2, 3, 0, 1}};

    /** Darkens the corners stuck between blocks. Bit pairs in the order (low, low), (high, low), (high, high), (low, high), see order(). */
    private static int corners(short[] cells, Look[] looks, int front, int side, int[] step) {
        int[] a = ALONG[side];
        int dark = 0;
        for (int c = 0; c < 4; c++) {
            int p = step[a[c == 1 || c == 2 ? 1 : 0]], q = step[a[c >= 2 ? 3 : 2]];
            boolean one = looks[cells[front + p]].full, two = looks[cells[front + q]].full;
            int k = one && two ? 3 : (one ? 1 : 0) + (two ? 1 : 0) + (looks[cells[front + p + q]].full ? 1 : 0);
            dark |= k << 2 * c;
        }
        return dark;
    }

    /** Turns the corners of a face so that they start where corners() starts, whichever way the model lists them. */
    private static Model.Face order(Model.Face f, int side) {
        int[] a = ALONG[side];
        int i = axis(a[0]), j = axis(a[2]);
        float ci = 0, cj = 0;
        for (int c = 0; c < 4; c++) {
            ci += f.xyz()[3 * c + i] / 4;
            cj += f.xyz()[3 * c + j] / 4;
        }
        int[] from = {-1, -1, -1, -1};
        for (int c = 0; c < 4; c++) {
            boolean p = f.xyz()[3 * c + i] > ci, q = f.xyz()[3 * c + j] > cj;
            from[p ? q ? 2 : 1 : q ? 3 : 0] = c;
        }
        for (int c : from) if (c < 0) return f;
        float[] xyz = new float[12], uv = new float[8];
        for (int c = 0; c < 4; c++) {
            System.arraycopy(f.xyz(), 3 * from[c], xyz, 3 * c, 3);
            System.arraycopy(f.uv(), 2 * from[c], uv, 2 * c, 2);
        }
        return new Model.Face(xyz, uv, f.texture(), f.color(), f.shade(), side);
    }

    private static int axis(int side) {
        return side < 2 ? 1 : side < 4 ? 2 : 0;
    }

    // --- blocks ---

    private static Look[] looks(List<String> states) {
        class_310 mc = class_310.method_1551();
        class_773 models = mc.method_1554().method_4743();
        Map<class_1058, Model.Texture> textures = new IdentityHashMap<>();
        Look[] out = new Look[states.size()];
        for (int i = 0; i < out.length; i++) {
            class_2680 s;
            try {
                s = class_2259.method_41957(class_7923.field_41175, states.get(i), false).comp_622();
            } catch (com.mojang.brigadier.exceptions.CommandSyntaxException e) {
                s = null; // Block of another version or of a mod.
            }
            out[i] = look(mc, models, s, textures);
        }
        return out;
    }

    private static Look look(class_310 mc, class_773 models, class_2680 s, Map<class_1058, Model.Texture> textures) {
        Look l = new Look();
        if (s == null || s.method_26215()) {
            l.empty = true;
            return l;
        }
        l.full = s.method_26216();
        for (class_10889 part : models.method_3335(s).method_68512(class_5819.method_43049(42))) {
            for (int side = 0; side < 7; side++) {
                class_2350 d = side == 6 ? null : class_2350.values()[side];
                for (class_777 q : part.method_68509(d)) {
                    Model.Face f = face(mc, s, q, textures);
                    l.faces.get(side).add(side == 6 ? f : order(f, side));
                }
            }
        }
        boolean none = l.faces.stream().allMatch(List::isEmpty);
        // Chests, beds, signs, banners, heads and liquids are not drawn from a block model: their outline stands in for them.
        if (none) boxes(mc, models, s, textures, l);
        l.empty = l.faces.stream().allMatch(List::isEmpty);
        l.sameHides = s.method_26187(s, class_2350.field_11036) && s.method_26187(s, class_2350.field_11043) || !s.method_26227().method_15769();
        return l;
    }

    private static Model.Face face(class_310 mc, class_2680 s, class_777 q, Map<class_1058, Model.Texture> textures) {
        class_1058 sprite = q.comp_3724();
        float[] xyz = new float[12], uv = new float[8];
        float u0 = sprite.method_4594(), u1 = sprite.method_4577(), v0 = sprite.method_4593(), v1 = sprite.method_4575();
        for (int i = 0; i < 4; i++) {
            xyz[3 * i] = q.method_76648(i).x();
            xyz[3 * i + 1] = q.method_76648(i).y();
            xyz[3 * i + 2] = q.method_76648(i).z();
            long packed = q.method_76649(i);
            uv[2 * i] = clamp((Float.intBitsToFloat((int) (packed >>> 32)) - u0) / (u1 - u0));
            uv[2 * i + 1] = clamp((Float.intBitsToFloat((int) packed) - v0) / (v1 - v0));
        }
        int color = q.comp_3722() < 0 ? 0xFFFFFF : mc.method_1505().method_1697(s, null, null, q.comp_3722()) & 0xFFFFFF;
        float shade = q.comp_3725() ? SHADE[q.comp_3723().ordinal()] : 1;
        return new Model.Face(xyz, uv, texture(sprite, textures), color, shade, Model.BY_CORNERS);
    }

    private static float clamp(float v) {
        return Math.max(0, Math.min(1, v));
    }

    private static Model.Texture texture(class_1058 sprite, Map<class_1058, Model.Texture> known) {
        return known.computeIfAbsent(sprite, k -> {
            class_1011 image = ((SpriteAccessor) k.method_45851()).claudecraft$image();
            int w = k.method_45851().method_45807(), h = k.method_45851().method_45815(); // first frame of an animation
            int[] argb = new int[w * h];
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) argb[y * w + x] = image.method_61940(x, y);
            return new Model.Texture(w, h, argb);
        });
    }

    private static void boxes(class_310 mc, class_773 models, class_2680 s, Map<class_1058, Model.Texture> textures, Look l) {
        boolean liquid = !s.method_26227().method_15769();
        List<class_238> boxes = liquid ? List.of(new class_238(0, 0, 0, 1, .89, 1)) : s.method_26218(class_2682.field_12294, class_2338.field_10980).method_1090();
        Model.Texture t = texture(models.method_3339(s), textures);
        int color = 0xFFFFFF;
        if (liquid && class_7923.field_41175.method_10221(s.method_26204()).method_12832().contains("water")) color = 0x3F76E4;
        for (class_238 b : boxes) {
            float[] p = {(float) b.field_1323, (float) b.field_1322, (float) b.field_1321, (float) b.field_1320, (float) b.field_1325, (float) b.field_1324};
            for (int side = 0; side < 6; side++) {
                int fixed = axis(side), i = axis(ALONG[side][0]), j = axis(ALONG[side][2]);
                float[] xyz = new float[12], uv = new float[8];
                for (int c = 0; c < 4; c++) {
                    float a = p[c == 1 || c == 2 ? i + 3 : i], e = p[c >= 2 ? j + 3 : j];
                    xyz[3 * c + fixed] = p[side % 2 == 1 ? fixed + 3 : fixed];
                    xyz[3 * c + i] = a;
                    xyz[3 * c + j] = e;
                    uv[2 * c] = clamp(a);
                    uv[2 * c + 1] = clamp(j == 1 ? 1 - e : e);
                }
                l.faces.get(liquid ? side : 6).add(new Model.Face(xyz, uv, t, color, SHADE[side], side));
            }
        }
    }

    // --- 3D files ---

    /** Reads what mesh.py wrote: textures as the original picture files, then triangles. */
    static Model mesh(Path file) throws IOException {
        try (DataInputStream in = new DataInputStream(new BufferedInputStream(Files.newInputStream(file), 1 << 16))) {
            Model.Texture[] textures = new Model.Texture[in.readInt()];
            for (int i = 0; i < textures.length; i++) textures[i] = decode(in.readNBytes(in.readInt()));
            Model.Texture plain = Model.Texture.plain();
            Model m = new Model();
            int n = in.readInt();
            for (int k = 0; k < n; k++) {
                float[] xyz = new float[12], uv = new float[8];
                for (int i = 0; i < 9; i++) xyz[i] = in.readFloat();
                for (int i = 0; i < 6; i++) uv[i] = in.readFloat();
                System.arraycopy(xyz, 6, xyz, 9, 3);
                System.arraycopy(uv, 4, uv, 6, 2);
                int texture = in.readInt(), color = in.readInt();
                float ax = xyz[3] - xyz[0], ay = xyz[4] - xyz[1], az = xyz[5] - xyz[2], bx = xyz[6] - xyz[0], by = xyz[7] - xyz[1], bz = xyz[8] - xyz[2];
                float nx = ay * bz - az * by, ny = az * bx - ax * bz, nz = ax * by - ay * bx, len = (float) Math.sqrt(nx * nx + ny * ny + nz * nz);
                if (!(len > 0)) continue;
                float shade = .72f + .2f * ny / len + .1f * Math.abs(nz) / len;
                Model.Texture t = texture < 0 || textures[texture] == null ? plain : textures[texture];
                m.add(m.template(new Model.Face(xyz, uv, t, color, shade, Model.BOTH)), 0, 0, 0, 0);
            }
            return m;
        }
    }

    private static Model.Texture decode(byte[] picture) {
        try {
            BufferedImage i = ImageIO.read(new ByteArrayInputStream(picture));
            if (i == null) return null;
            i = Attachment.shrink(i, 1024);
            return new Model.Texture(i.getWidth(), i.getHeight(), i.getRGB(0, 0, i.getWidth(), i.getHeight(), null, 0, i.getWidth()));
        } catch (IOException | RuntimeException e) {
            return null; // The shape without its texture is still worth showing.
        }
    }

    /** Six views on one picture, which is how Claude sees a 3D file. */
    static BufferedImage sheet(Model m) {
        float[][] views = {{35, 28}, {215, 28}, {0, 0}, {90, 0}, {180, 0}, {0, 90}};
        int w = 500, h = 500;
        BufferedImage all = new BufferedImage(3 * w, 2 * h, BufferedImage.TYPE_INT_RGB);
        for (int i = 0; i < 6; i++)
            all.setRGB(i % 3 * w, i / 3 * h, w, h, m.render(new Model.Camera(views[i][0], views[i][1], 1, 0, 0), w, h, i % 2 == 0 ? 0xFFE6EAF0 : 0xFFD8DEE8), 0, w);
        return all;
    }
}
