package claudecraft;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.UnaryOperator;

/** Turns Claude's list of building operations into blocks. Has no Minecraft dependency. */
public final class Blueprint {
    public static final int LIMIT = 1024;
    public static final int MAX_BLOCKS = 3_000_000;
    private static final long MAX_WORK = 40_000_000L;
    private static final int OFFSET = 1 << 20;

    public String name = "construction";
    public final Map<Long, String> blocks = new HashMap<>();
    public final Set<String> problems = new LinkedHashSet<>();
    public int minX, minY, minZ, sizeX, sizeY, sizeZ;

    private final UnaryOperator<String> validator;
    private final Map<String, String> validated = new HashMap<>();
    private long work;

    private Blueprint(UnaryOperator<String> validator) {
        this.validator = validator;
    }

    /** @param validator returns the canonical block state, or null when the block does not exist */
    public static Blueprint parse(String json, UnaryOperator<String> validator) {
        JsonObject root = JsonParser.parseString(json).getAsJsonObject();
        Blueprint b = new Blueprint(validator);
        if (root.has("name")) b.name = root.get("name").getAsString();
        b.run(root.getAsJsonArray("ops"), 0, 0, 0, 0);
        b.computeBounds();
        b.connect();
        return b;
    }

    private void run(JsonArray ops, int dx, int dy, int dz, int depth) {
        if (ops == null) throw new IllegalArgumentException("champ \"ops\" manquant");
        if (depth > 6) throw new IllegalArgumentException("trop de repeat imbriqués");
        for (JsonElement e : ops) {
            JsonArray a = e.getAsJsonArray();
            try {
                op(a, dx, dy, dz, depth);
            } catch (IndexOutOfBoundsException | NumberFormatException | IllegalStateException
                     | UnsupportedOperationException ex) {
                String text = a.toString();
                throw new IllegalArgumentException("opération invalide : "
                        + text.substring(0, Math.min(120, text.length())));
            }
        }
    }

    private void op(JsonArray a, int dx, int dy, int dz, int depth) {
        String kind = a.get(0).getAsString();
        switch (kind) {
            case "set" -> put(i(a, 1) + dx, i(a, 2) + dy, i(a, 3) + dz, block(a, 4));
            case "fill", "hollow", "walls", "frame" -> box(kind, a, dx, dy, dz);
            case "line" -> line(a, dx, dy, dz);
            case "cylinder" -> cylinder(a, dx, dy, dz);
            case "cone" -> cone(a, dx, dy, dz);
            case "sphere" -> sphere(a, dx, dy, dz);
            case "gable" -> gable(a, dx, dy, dz);
            case "hip" -> hip(a, dx, dy, dz);
            case "door" -> door(a, dx, dy, dz);
            case "bed" -> bed(a, dx, dy, dz);
            case "repeat" -> {
                int count = i(a, 1);
                if (count > LIMIT) throw new IllegalArgumentException("repeat trop grand");
                for (int n = 0; n < count; n++) {
                    run(a.get(5).getAsJsonArray(), dx + n * i(a, 2), dy + n * i(a, 3), dz + n * i(a, 4), depth + 1);
                }
            }
            default -> problems.add("opération inconnue " + kind);
        }
    }

    private static int i(JsonArray a, int index) {
        return (int) Math.round(a.get(index).getAsDouble());
    }

    private static boolean flag(JsonArray a, int index) {
        return a.size() > index && a.get(index).getAsBoolean();
    }

    /** "a*3|b" is a weighted mix. */
    private String[] block(JsonArray a, int index) {
        List<String> choices = new ArrayList<>();
        for (String part : a.get(index).getAsString().split("\\|")) {
            int weight = 1;
            int star = part.lastIndexOf('*');
            if (star > 0) {
                weight = Math.max(1, Math.min(100, Integer.parseInt(part.substring(star + 1).trim())));
                part = part.substring(0, star);
            }
            String state = resolve(part.trim());
            if (state != null) for (int n = 0; n < weight; n++) choices.add(state);
        }
        return choices.toArray(new String[0]);
    }

    private String resolve(String raw) {
        String id = raw.indexOf(':') < 0 ? "minecraft:" + raw : raw;
        if (validated.containsKey(id)) return validated.get(id);
        String state = validator.apply(id);
        if (state == null) {
            problems.add(raw);
            int bracket = id.indexOf('[');
            if (bracket > 0) state = validator.apply(id.substring(0, bracket));
        }
        validated.put(id, state);
        return state;
    }

    private void put(int x, int y, int z, String[] choices) {
        if (++work > MAX_WORK) throw new IllegalArgumentException("construction trop grande");
        if (choices.length == 0) return;
        if (Math.abs(x) > LIMIT || Math.abs(y) > LIMIT || Math.abs(z) > LIMIT)
            throw new IllegalArgumentException("coordonnées hors limites (" + LIMIT + ")");
        String state = choices.length == 1 ? choices[0] : choices[Math.floorMod(hash(x, y, z), choices.length)];
        if (state.equals("minecraft:air")) {
            blocks.remove(key(x, y, z));
        } else {
            blocks.put(key(x, y, z), state);
            if (blocks.size() > MAX_BLOCKS) throw new IllegalArgumentException("construction trop grande");
        }
    }

    private static int hash(int x, int y, int z) {
        long h = x * 341873128712L + y * 132897987541L + z * 914744123L;
        h = (h ^ (h >>> 30)) * 0xbf58476d1ce4e5b9L;
        h = (h ^ (h >>> 27)) * 0x94d049bb133111ebL;
        return (int) (h ^ (h >>> 31));
    }

    private void box(String kind, JsonArray a, int dx, int dy, int dz) {
        int x1 = Math.min(i(a, 1), i(a, 4)) + dx, x2 = Math.max(i(a, 1), i(a, 4)) + dx;
        int y1 = Math.min(i(a, 2), i(a, 5)) + dy, y2 = Math.max(i(a, 2), i(a, 5)) + dy;
        int z1 = Math.min(i(a, 3), i(a, 6)) + dz, z2 = Math.max(i(a, 3), i(a, 6)) + dz;
        String[] block = block(a, 7);
        for (int y = y1; y <= y2; y++)
            for (int z = z1; z <= z2; z++)
                for (int x = x1; x <= x2; x++) {
                    boolean ex = x == x1 || x == x2, ey = y == y1 || y == y2, ez = z == z1 || z == z2;
                    boolean keep = switch (kind) {
                        case "hollow" -> ex || ey || ez;
                        case "walls" -> ex || ez;
                        case "frame" -> (ex && ey) || (ex && ez) || (ey && ez);
                        default -> true;
                    };
                    if (keep) put(x, y, z, block);
                    else work++;
                }
    }

    private void line(JsonArray a, int dx, int dy, int dz) {
        int x1 = i(a, 1), y1 = i(a, 2), z1 = i(a, 3), x2 = i(a, 4), y2 = i(a, 5), z2 = i(a, 6);
        String[] block = block(a, 7);
        int steps = Math.max(Math.abs(x2 - x1), Math.max(Math.abs(y2 - y1), Math.abs(z2 - z1)));
        for (int n = 0; n <= steps; n++) {
            double t = steps == 0 ? 0 : (double) n / steps;
            put((int) Math.round(x1 + (x2 - x1) * t) + dx, (int) Math.round(y1 + (y2 - y1) * t) + dy,
                    (int) Math.round(z1 + (z2 - z1) * t) + dz, block);
        }
    }

    private void disc(int cx, int y, int cz, double r, boolean hollow, String[] block) {
        int n = (int) Math.ceil(r);
        double outer = (r + 0.5) * (r + 0.5);
        for (int z = -n; z <= n; z++)
            for (int x = -n; x <= n; x++) {
                if (x * x + z * z >= outer) continue;
                if (hollow) {
                    int ax = Math.abs(x) + 1, az = Math.abs(z) + 1;
                    if (ax * ax + z * z < outer && x * x + az * az < outer) continue;
                }
                put(cx + x, y, cz + z, block);
            }
    }

    private void cylinder(JsonArray a, int dx, int dy, int dz) {
        double r = Math.min(LIMIT, a.get(4).getAsDouble());
        int h = Math.min(LIMIT, i(a, 5));
        String[] block = block(a, 6);
        for (int y = 0; y < h; y++) disc(i(a, 1) + dx, i(a, 2) + dy + y, i(a, 3) + dz, r, flag(a, 7), block);
    }

    private void cone(JsonArray a, int dx, int dy, int dz) {
        double r = Math.min(LIMIT, a.get(4).getAsDouble());
        int h = Math.min(LIMIT, i(a, 5));
        String[] block = block(a, 6);
        for (int y = 0; y < h; y++)
            disc(i(a, 1) + dx, i(a, 2) + dy + y, i(a, 3) + dz, r * (h - y - 1) / Math.max(1, h - 1), false, block);
    }

    private void sphere(JsonArray a, int dx, int dy, int dz) {
        double r = Math.min(LIMIT, a.get(4).getAsDouble());
        String[] block = block(a, 5);
        boolean hollow = flag(a, 6);
        int n = (int) Math.ceil(r);
        double outer = (r + 0.5) * (r + 0.5), inner = (r - 0.5) * (r - 0.5);
        for (int y = -n; y <= n; y++)
            for (int z = -n; z <= n; z++)
                for (int x = -n; x <= n; x++) {
                    double d = x * x + y * y + z * z;
                    if (d < outer && (!hollow || d >= inner))
                        put(i(a, 1) + dx + x, i(a, 2) + dy + y, i(a, 3) + dz + z, block);
                    else work++;
                }
    }

    private String[] stairs(String id, String facing) {
        String state = resolve(id + "[facing=" + facing + "]");
        return state == null ? new String[0] : new String[]{state};
    }

    /** ["gable", x1, y, z1, x2, z2, ridgeAxis, stairs, ridgeBlock, gableFill?] */
    private void gable(JsonArray a, int dx, int dy, int dz) {
        int x1 = Math.min(i(a, 1), i(a, 4)) + dx, x2 = Math.max(i(a, 1), i(a, 4)) + dx;
        int z1 = Math.min(i(a, 3), i(a, 5)) + dz, z2 = Math.max(i(a, 3), i(a, 5)) + dz;
        int y = i(a, 2) + dy;
        boolean alongX = a.get(6).getAsString().equals("x");
        String id = a.get(7).getAsString();
        String[] low = stairs(id, alongX ? "south" : "east"), high = stairs(id, alongX ? "north" : "west");
        String[] ridge = block(a, 8);
        String[] fill = a.size() > 9 && !a.get(9).isJsonNull() ? block(a, 9) : null;
        int from = alongX ? z1 : x1, to = alongX ? z2 : x2, start = alongX ? x1 : z1, end = alongX ? x2 : z2;
        for (; from <= to; from++, to--, y++) {
            for (int l = start; l <= end; l++) {
                if (from == to) {
                    put(alongX ? l : from, y, alongX ? from : l, ridge);
                } else {
                    put(alongX ? l : from, y, alongX ? from : l, low);
                    put(alongX ? l : to, y, alongX ? to : l, high);
                }
            }
            if (fill != null) for (int c = from + 1; c < to; c++) {
                // Set back by one so the roof overhangs the end walls.
                int s = Math.min(start + 1, end), t = Math.max(end - 1, start);
                put(alongX ? s : c, y, alongX ? c : s, fill);
                put(alongX ? t : c, y, alongX ? c : t, fill);
            }
        }
    }

    /** ["hip", x1, y, z1, x2, z2, stairs, topBlock] */
    private void hip(JsonArray a, int dx, int dy, int dz) {
        int x1 = Math.min(i(a, 1), i(a, 4)) + dx, x2 = Math.max(i(a, 1), i(a, 4)) + dx;
        int z1 = Math.min(i(a, 3), i(a, 5)) + dz, z2 = Math.max(i(a, 3), i(a, 5)) + dz;
        int y = i(a, 2) + dy;
        String id = a.get(6).getAsString();
        String[] top = block(a, 7);
        for (; x1 <= x2 && z1 <= z2; x1++, x2--, z1++, z2--, y++) {
            if (x1 == x2 || z1 == z2) {
                for (int x = x1; x <= x2; x++) for (int z = z1; z <= z2; z++) put(x, y, z, top);
                return;
            }
            for (int x = x1; x <= x2; x++) {
                // Facing south, left is east; facing north, left is west. Corners stay high towards the centre.
                put(x, y, z1, stairsShape(id, "south", x == x1 ? ",shape=outer_left" : x == x2 ? ",shape=outer_right" : ""));
                put(x, y, z2, stairsShape(id, "north", x == x1 ? ",shape=outer_right" : x == x2 ? ",shape=outer_left" : ""));
            }
            for (int z = z1 + 1; z < z2; z++) {
                put(x1, y, z, stairs(id, "east"));
                put(x2, y, z, stairs(id, "west"));
            }
        }
    }

    private String[] stairsShape(String id, String facing, String shape) {
        String state = resolve(id + "[facing=" + facing + shape + "]");
        return state == null ? new String[0] : new String[]{state};
    }

    private void door(JsonArray a, int dx, int dy, int dz) {
        int x = i(a, 1) + dx, y = i(a, 2) + dy, z = i(a, 3) + dz;
        String facing = a.get(4).getAsString(), id = a.get(5).getAsString();
        String hinge = a.size() > 6 ? ",hinge=" + a.get(6).getAsString() : "";
        putOne(x, y, z, id + "[facing=" + facing + ",half=lower" + hinge + "]");
        putOne(x, y + 1, z, id + "[facing=" + facing + ",half=upper" + hinge + "]");
    }

    /** The coordinates are those of the foot; the head lies in the facing direction. */
    private void bed(JsonArray a, int dx, int dy, int dz) {
        int x = i(a, 1) + dx, y = i(a, 2) + dy, z = i(a, 3) + dz;
        String facing = a.get(4).getAsString(), id = a.get(5).getAsString();
        putOne(x, y, z, id + "[facing=" + facing + ",part=foot]");
        int hx = facing.equals("east") ? 1 : facing.equals("west") ? -1 : 0;
        int hz = facing.equals("south") ? 1 : facing.equals("north") ? -1 : 0;
        putOne(x + hx, y, z + hz, id + "[facing=" + facing + ",part=head]");
    }

    private void putOne(int x, int y, int z, String id) {
        String state = resolve(id);
        if (state != null) put(x, y, z, new String[]{state});
    }

    private static long key(int x, int y, int z) {
        return ((long) (y + OFFSET) << 42) | ((long) (z + OFFSET) << 21) | (x + OFFSET);
    }

    public static int keyX(long k) { return (int) (k & 0x1FFFFF) - OFFSET; }
    public static int keyZ(long k) { return (int) (k >> 21 & 0x1FFFFF) - OFFSET; }
    public static int keyY(long k) { return (int) (k >> 42 & 0x1FFFFF) - OFFSET; }

    private void computeBounds() {
        if (blocks.isEmpty()) throw new IllegalArgumentException("la construction est vide");
        int x1 = Integer.MAX_VALUE, y1 = x1, z1 = x1, x2 = Integer.MIN_VALUE, y2 = x2, z2 = x2;
        for (long k : blocks.keySet()) {
            x1 = Math.min(x1, keyX(k)); x2 = Math.max(x2, keyX(k));
            y1 = Math.min(y1, keyY(k)); y2 = Math.max(y2, keyY(k));
            z1 = Math.min(z1, keyZ(k)); z2 = Math.max(z2, keyZ(k));
        }
        minX = x1; minY = y1; minZ = z1;
        sizeX = x2 - x1 + 1; sizeY = y2 - y1 + 1; sizeZ = z2 - z1 + 1;
        if ((long) sizeX * sizeY * sizeZ > 60_000_000L) throw new IllegalArgumentException("construction trop étendue");
    }

    // --- Fences, panes, bars and walls join their neighbours, as they would when placed by hand. ---

    private static String id(String state) {
        int bracket = state.indexOf('[');
        return bracket < 0 ? state : state.substring(0, bracket);
    }

    private static boolean isPane(String id) { return id.endsWith("glass_pane") || id.endsWith("_bars"); }
    private static boolean isFence(String id) { return id.endsWith("_fence"); }
    private static boolean isWall(String id) { return id.endsWith("_wall"); }

    private static boolean isFull(String id) {
        for (String s : new String[]{"stairs", "slab", "door", "torch", "lantern", "carpet", "button", "lever", "sign",
                "banner", "flower", "sapling", "leaves", "rail", "ladder", "vine", "chain", "candle", "pressure_plate",
                "bed", "head", "skull", "pot", "tulip", "grass", "fern", "bush", "water", "lava", "campfire", "rod",
                "anvil", "chest", "barrier", "shulker_box", "melon", "pumpkin", "jack_o_lantern", "cake", "hopper",
                "wire", "repeater", "comparator", "cauldron", "lectern", "bell", "dripstone", "bamboo", "azalea"})
            if (id.endsWith(s) || (s.equals("flower") && id.contains(s))) return id.endsWith("grass_block");
        return !isPane(id) && !isFence(id) && !isWall(id) && !id.endsWith("fence_gate") && !id.contains("potted_")
                && !id.endsWith("dandelion") && !id.endsWith("poppy") && !id.endsWith("snow");
    }

    private boolean joins(String self, int x, int y, int z, boolean northSouth) {
        String state = blocks.get(key(x, y, z));
        if (state == null) return false;
        String other = id(state);
        if (isFull(other)) return true;
        if (other.endsWith("fence_gate")) {
            boolean alongX = state.contains("facing=north") || state.contains("facing=south");
            return !isPane(self) && alongX != northSouth;
        }
        if (isFence(self))
            return isFence(other) && self.equals("minecraft:nether_brick_fence") == other.equals("minecraft:nether_brick_fence");
        return isPane(other) || isWall(other);
    }

    private void connect() {
        Map<Long, String> changes = new HashMap<>();
        for (Map.Entry<Long, String> e : blocks.entrySet()) {
            String self = id(e.getValue());
            boolean wall = isWall(self);
            if (!wall && !isPane(self) && !isFence(self)) continue;
            int x = keyX(e.getKey()), y = keyY(e.getKey()), z = keyZ(e.getKey());
            boolean n = joins(self, x, y, z - 1, true), s = joins(self, x, y, z + 1, true);
            boolean w = joins(self, x - 1, y, z, false), o = joins(self, x + 1, y, z, false);
            TreeMap<String, String> p = new TreeMap<>(properties(e.getValue()));
            String above = blocks.get(key(x, y + 1, z));
            String yes = !wall ? "true" : above != null && isFull(id(above)) ? "tall" : "low", no = wall ? "none" : "false";
            p.put("north", n ? yes : no);
            p.put("south", s ? yes : no);
            p.put("west", w ? yes : no);
            p.put("east", o ? yes : no);
            if (wall) {
                boolean straight = (n && s && !w && !o) || (w && o && !n && !s);
                p.put("up", String.valueOf(!straight || (above != null && !isFull(id(above)))));
            }
            changes.put(e.getKey(), format(self, p));
        }
        blocks.putAll(changes);
    }

    public static Map<String, String> properties(String state) {
        Map<String, String> out = new TreeMap<>();
        int bracket = state.indexOf('[');
        if (bracket < 0) return out;
        for (String pair : state.substring(bracket + 1, state.length() - 1).split(",")) {
            int eq = pair.indexOf('=');
            if (eq > 0) out.put(pair.substring(0, eq).trim(), pair.substring(eq + 1).trim());
        }
        return out;
    }

    private static String format(String id, Map<String, String> properties) {
        StringBuilder sb = new StringBuilder(id).append('[');
        properties.forEach((k, v) -> sb.append(k).append('=').append(v).append(','));
        sb.setCharAt(sb.length() - 1, ']');
        return sb.toString();
    }

    public Collection<String> states() {
        return blocks.values();
    }
}
