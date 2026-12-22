package claudecraft;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;

/**
 * A 3D scene and its renderer, in plain Java: no GPU, no game class, so it runs on any thread and survives rendering changes
 * of the game. A scene is a list of faces, each one being a template (a face of a block model, or a triangle) put somewhere.
 * The projection is orthographic.
 */
final class Model {
    static final int MAX_FACES = 1_500_000;

    /** A picture with its smaller copies, so that distant blocks do not flicker. ARGB. */
    static final class Texture {
        final int[] w, h;
        final int[][] levels;
        final boolean translucent;

        Texture(int w, int h, int[] argb) {
            List<int[]> l = new ArrayList<>(List.of(argb));
            List<int[]> sizes = new ArrayList<>(List.of(new int[]{w, h}));
            int a = w, b = h;
            while (a > 1 && b > 1) {
                int[] from = l.get(l.size() - 1), to = new int[(a / 2) * (b / 2)];
                for (int y = 0; y < b / 2; y++) for (int x = 0; x < a / 2; x++) {
                    int alpha = 0, red = 0, green = 0, blue = 0;
                    for (int i = 0; i < 4; i++) {
                        int p = from[(2 * y + (i >> 1)) * a + 2 * x + (i & 1)], q = p >>> 24;
                        alpha += q;
                        red += q * (p >> 16 & 255);
                        green += q * (p >> 8 & 255);
                        blue += q * (p & 255);
                    }
                    to[y * (a / 2) + x] = alpha == 0 ? 0 : (alpha + 2) / 4 << 24 | red / alpha << 16 | green / alpha << 8 | blue / alpha;
                }
                a /= 2;
                b /= 2;
                l.add(to);
                sizes.add(new int[]{a, b});
            }
            levels = l.toArray(int[][]::new);
            this.w = sizes.stream().mapToInt(s -> s[0]).toArray();
            this.h = sizes.stream().mapToInt(s -> s[1]).toArray();
            int partial = 0, visible = 0;
            for (int p : argb) {
                if (p >>> 24 > 8) visible++;
                if (p >>> 24 > 24 && p >>> 24 < 232) partial++;
            }
            translucent = partial * 4 > visible;
        }

        static Texture plain() {
            return new Texture(1, 1, new int[]{-1});
        }
    }

    /**
     * @param xyz      four corners, three numbers each; a triangle repeats its last corner
     * @param uv       four corners, 0 to 1 across the texture; repeats beyond
     * @param color    RGB multiplied with the texture
     * @param shade    light of the face, 0 to 1
     * @param side     direction the face looks to: 0 to 5 = down, up, north, south, west, east; BY_CORNERS; BOTH = also drawn from behind
     */
    record Face(float[] xyz, float[] uv, Texture texture, int color, float shade, int side) {}

    /** The corners go counterclockwise when seen from the front. */
    static final int BY_CORNERS = 6;
    static final int BOTH = 7;

    private Face[] faces = new Face[64];
    private int faceCount;
    private int[] template = new int[1024];
    private short[] at = new short[3072];
    private byte[] corners = new byte[1024];
    private int count;
    private final float[] low = {Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE}, high = {-Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};

    int template(Face f) {
        if (faceCount == faces.length) faces = Arrays.copyOf(faces, faceCount * 2);
        faces[faceCount] = f;
        return faceCount++;
    }

    /** @param dark how dark each corner is, two bits per corner (0 = fully lit) */
    void add(int face, int x, int y, int z, int dark) {
        if (count == MAX_FACES) throw new IllegalStateException("too large for a 3D preview");
        if (count == template.length) {
            int n = Math.min(MAX_FACES, count * 2);
            template = Arrays.copyOf(template, n);
            at = Arrays.copyOf(at, n * 3);
            corners = Arrays.copyOf(corners, n);
        }
        template[count] = face;
        at[3 * count] = (short) x;
        at[3 * count + 1] = (short) y;
        at[3 * count + 2] = (short) z;
        corners[count++] = (byte) dark;
        float[] p = faces[face].xyz;
        for (int i = 0; i < 12; i++) {
            float v = p[i] + (i % 3 == 0 ? x : i % 3 == 1 ? y : z);
            low[i % 3] = Math.min(low[i % 3], v);
            high[i % 3] = Math.max(high[i % 3], v);
        }
    }

    int size() {
        return count;
    }

    float extent(int axis) {
        return count == 0 ? 0 : high[axis] - low[axis];
    }

    /** Where we look from. yaw 0 = from the south, 90 = from the east; pitch 90 = from above. Pan in fractions of the image. */
    record Camera(float yaw, float pitch, float zoom, float panX, float panY) {
        static final Camera START = new Camera(35, 28, 1, 0, 0);
    }

    /** @return w * h ARGB pixels */
    int[] render(Camera camera, int w, int h, int background) {
        int[] out = new int[w * h];
        Arrays.fill(out, background);
        if (count == 0) return out;
        double yaw = Math.toRadians(camera.yaw), pitch = Math.toRadians(camera.pitch);
        float cy = (float) Math.cos(yaw), sy = (float) Math.sin(yaw), cp = (float) Math.cos(pitch), sp = (float) Math.sin(pitch);
        // Rows: right, down, towards the viewer.
        float[] m = {cy, 0, -sy, sp * sy, -cp, sp * cy, cp * sy, sp, cp * cy};
        float ex = extent(0), ey = extent(1), ez = extent(2);
        // Turning around must not change the size: the width is the diagonal, the height the one at this pitch.
        float flat = (float) Math.sqrt(ex * ex + ez * ez);
        float fit = Math.min(w / Math.max(.01f, flat), h / Math.max(.01f, flat * Math.abs(sp) + ey * cp)) * .92f;
        float scale = fit * camera.zoom;
        float mx = (low[0] + high[0]) / 2, my = (low[1] + high[1]) / 2, mz = (low[2] + high[2]) / 2;
        float ox = w * (.5f + camera.panX) - scale * (m[0] * mx + m[2] * mz);
        float oy = h * (.5f + camera.panY) - scale * (m[3] * mx + m[4] * my + m[5] * mz);

        float[] v = new float[12 * faceCount];
        boolean[] hidden = new boolean[faceCount];
        int[] level = new int[faceCount];
        for (int f = 0; f < faceCount; f++) {
            Face face = faces[f];
            for (int i = 0; i < 4; i++) for (int r = 0; r < 3; r++) {
                float s = 0;
                for (int c = 0; c < 3; c++) s += m[3 * r + c] * face.xyz[3 * i + c];
                v[12 * f + 3 * i + r] = s * scale;
            }
            int b = 12 * f;
            float area = (v[b + 6] - v[b]) * (v[b + 10] - v[b + 4]) - (v[b + 7] - v[b + 1]) * (v[b + 9] - v[b + 3]);
            hidden[f] = switch (face.side) {
                case BY_CORNERS -> area >= 0;
                case BOTH -> false;
                default -> m[6 + (face.side < 2 ? 1 : face.side < 4 ? 2 : 0)] * (face.side % 2 == 0 ? -1 : 1) <= 0;
            };
            float drawn = Math.abs(area), texels = Math.abs((face.uv[4] - face.uv[0]) * (face.uv[7] - face.uv[3]) - (face.uv[5] - face.uv[1]) * (face.uv[6] - face.uv[2]))
                    * face.texture.w[0] * face.texture.h[0];
            level[f] = drawn <= 0 ? 0 : Math.max(0, Math.min(face.texture.levels.length - 1, (int) Math.floor(Math.log(texels / drawn) / Math.log(4) + .4)));
        }

        float[] depth = new float[w * h];
        Arrays.fill(depth, -Float.MAX_VALUE);
        int bands = Math.max(1, Math.min(h, Math.min(8, Runtime.getRuntime().availableProcessors() - 1)));
        IntStream.range(0, bands).parallel().forEach(b -> {
            Raster r = new Raster(out, depth, w, h * b / bands, h * (b + 1) / bands);
            for (int i = 0; i < count; i++) {
                int f = template[i];
                if (!hidden[f] && !faces[f].texture.translucent) r.face(i, f, v, level[f], m, scale, ox, oy);
            }
        });
        // Glass and water, from the farthest to the closest, over the rest.
        int[] glass = IntStream.range(0, count).filter(i -> !hidden[template[i]] && faces[template[i]].texture.translucent).toArray();
        if (glass.length > 0) {
            long[] order = new long[glass.length];
            for (int k = 0; k < glass.length; k++) {
                int i = glass[k];
                float d = m[6] * at[3 * i] + m[7] * at[3 * i + 1] + m[8] * at[3 * i + 2];
                order[k] = (long) (d * 64) << 32 | i;
            }
            Arrays.parallelSort(order);
            IntStream.range(0, bands).parallel().forEach(b -> {
                Raster r = new Raster(out, depth, w, h * b / bands, h * (b + 1) / bands);
                for (long o : order) r.face((int) o, template[(int) o], v, level[template[(int) o]], m, scale, ox, oy);
            });
        }
        return out;
    }

    /** Draws the rows y0 to y1 only, so that several can work side by side. */
    private final class Raster {
        private final int[] out;
        private final float[] depth;
        private final int w, y0, y1;
        private final float[] x = new float[4], y = new float[4], z = new float[4], light = new float[4];

        Raster(int[] out, float[] depth, int w, int y0, int y1) {
            this.out = out;
            this.depth = depth;
            this.w = w;
            this.y0 = y0;
            this.y1 = y1;
        }

        void face(int i, int f, float[] v, int level, float[] m, float scale, float ox, float oy) {
            float px = at[3 * i], py = at[3 * i + 1], pz = at[3 * i + 2];
            float dy = oy + scale * (m[3] * px + m[4] * py + m[5] * pz);
            int b = 12 * f;
            float top = dy + Math.min(Math.min(v[b + 1], v[b + 4]), Math.min(v[b + 7], v[b + 10]));
            float bottom = dy + Math.max(Math.max(v[b + 1], v[b + 4]), Math.max(v[b + 7], v[b + 10]));
            if (bottom < y0 || top > y1) return;
            float dx = ox + scale * (m[0] * px + m[2] * pz), dz = scale * (m[6] * px + m[7] * py + m[8] * pz);
            Face face = faces[f];
            for (int c = 0; c < 4; c++) {
                x[c] = dx + v[b + 3 * c];
                y[c] = dy + v[b + 3 * c + 1];
                z[c] = dz + v[b + 3 * c + 2];
                light[c] = face.shade * (1 - .17f * (corners[i] >> 2 * c & 3));
            }
            triangle(face, level, 0, 1, 2);
            triangle(face, level, 0, 2, 3);
        }

        private void triangle(Face face, int level, int a, int b, int c) {
            float x1 = x[b] - x[a], y1_ = y[b] - y[a], x2 = x[c] - x[a], y2 = y[c] - y[a], det = x1 * y2 - x2 * y1_;
            if (Math.abs(det) < 1e-6f) return;
            int from = Math.max(y0, (int) Math.ceil(Math.min(y[a], Math.min(y[b], y[c])) - .5f));
            int to = Math.min(y1, (int) Math.ceil(Math.max(y[a], Math.max(y[b], y[c])) - .5f));
            if (from >= to) return;
            Texture t = face.texture;
            int[] pixels = t.levels[level];
            int tw = t.w[level], th = t.h[level];
            float[] uv = face.uv;
            float ua = uv[2 * a] * tw, va = uv[2 * a + 1] * th;
            float u1 = uv[2 * b] * tw - ua, v1 = uv[2 * b + 1] * th - va, u2 = uv[2 * c] * tw - ua, v2 = uv[2 * c + 1] * th - va;
            float z1 = z[b] - z[a], z2 = z[c] - z[a], l1 = light[b] - light[a], l2 = light[c] - light[a];
            float ux = (u1 * y2 - u2 * y1_) / det, uy = (u2 * x1 - u1 * x2) / det, vx = (v1 * y2 - v2 * y1_) / det, vy = (v2 * x1 - v1 * x2) / det;
            float zx = (z1 * y2 - z2 * y1_) / det, zy = (z2 * x1 - z1 * x2) / det, lx = (l1 * y2 - l2 * y1_) / det, ly = (l2 * x1 - l1 * x2) / det;
            int red = face.color >> 16 & 255, green = face.color >> 8 & 255, blue = face.color & 255;
            for (int row = from; row < to; row++) {
                float yc = row + .5f, left = Float.MAX_VALUE, right = -Float.MAX_VALUE;
                for (int e = 0; e < 3; e++) {
                    int p = e == 0 ? a : e == 1 ? b : c, q = e == 0 ? b : e == 1 ? c : a;
                    float yp = y[p], yq = y[q];
                    if (yp == yq || yc < Math.min(yp, yq) || yc >= Math.max(yp, yq)) continue;
                    // Always from the same end, so that two faces sharing an edge agree on it.
                    float cut = yp < yq ? x[p] + (x[q] - x[p]) * (yc - yp) / (yq - yp) : x[q] + (x[p] - x[q]) * (yc - yq) / (yp - yq);
                    left = Math.min(left, cut);
                    right = Math.max(right, cut);
                }
                int start = Math.max(0, (int) Math.ceil(left - .5f)), end = Math.min(w, (int) Math.ceil(right - .5f));
                if (start >= end) continue;
                float rx = start + .5f - x[a], ry = yc - y[a];
                float u = ua + ux * rx + uy * ry, vv = va + vx * rx + vy * ry, zz = z[a] + zx * rx + zy * ry, l = light[a] + lx * rx + ly * ry;
                for (int o = row * w + start, stop = row * w + end; o < stop; o++, u += ux, vv += vx, zz += zx, l += lx) {
                    if (zz < depth[o] - .02f) continue; // the overlay of a block lies exactly on it, and comes after
                    // The slight pull inwards keeps the edge of a face from reading the opposite edge of its texture.
                    int tx = Math.floorMod((int) Math.floor(clampEdge(u)), tw), ty = Math.floorMod((int) Math.floor(clampEdge(vv)), th);
                    int p = pixels[ty * tw + tx], alpha = p >>> 24;
                    if (alpha < 26) continue;
                    int k = Math.max(0, Math.min(256, (int) (l * 256)));
                    int r = (p >> 16 & 255) * red / 255 * k >> 8, g = (p >> 8 & 255) * green / 255 * k >> 8, bl = (p & 255) * blue / 255 * k >> 8;
                    if (t.translucent) {
                        int old = out[o], n = 255 - alpha;
                        r = (r * alpha + (old >> 16 & 255) * n) / 255;
                        g = (g * alpha + (old >> 8 & 255) * n) / 255;
                        bl = (bl * alpha + (old & 255) * n) / 255;
                    } else {
                        if (alpha < 100) continue;
                        depth[o] = zz;
                    }
                    out[o] = 0xFF000000 | r << 16 | g << 8 | bl;
                }
            }
        }
    }

    /** A coordinate that lands on an integer by rounding stays in the texel it comes from. */
    private static float clampEdge(float t) {
        float n = Math.round(t);
        return Math.abs(t - n) < 1e-3f && n > 0 ? n - 1e-3f : t;
    }
}
