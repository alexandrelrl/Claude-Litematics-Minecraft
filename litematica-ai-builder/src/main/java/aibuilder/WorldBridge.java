package aibuilder;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.minecraft.world.level.block.Block;
import net.minecraft.commands.arguments.blocks.BlockStateParser;
import net.minecraft.core.BlockPos;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.level.block.state.BlockState;
//? if >=1.20.5 {
import net.minecraft.world.level.chunk.status.ChunkStatus;
//?} else
//import net.minecraft.world.level.chunk.ChunkStatus;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.LevelChunkSection;
import net.minecraft.client.Minecraft;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.registries.BuiltInRegistries;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import java.util.function.Supplier;
import java.util.regex.Pattern;
import java.util.zip.GZIPOutputStream;

/**
 * The game as seen by the building tools: a read-only view of the loaded world, and the actions of LitematicaFiles.
 * One JSON question and one JSON answer per connection, on the loopback interface, protected by a token stored in
 * bridge.json. It works on servers too, since it reads the chunks the client already has.
 */
final class WorldBridge {
    private static final int MAX_FOUND = 40_000, MAX_VOLUME = 1_200_000, ABSENT = 0xFFFF;
    private static final Pattern ORE = Pattern.compile(".*_ore|ancient_debris");

    static final class Refused extends RuntimeException {
        Refused(String message) { super(message); }
    }

    private WorldBridge() {}

    static void start(Path file, BooleanSupplier allowed) throws IOException {
        byte[] secret = new byte[24];
        new SecureRandom().nextBytes(secret);
        String token = HexFormat.of().formatHex(secret);
        ServerSocket server = new ServerSocket(0, 8, InetAddress.getLoopbackAddress());
        JsonObject info = new JsonObject();
        info.addProperty("port", server.getLocalPort());
        info.addProperty("token", token);
        String content = info.toString();
        Files.createDirectories(file.getParent());
        Files.writeString(file, content);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try { // Another instance of the game may have replaced the file.
                if (Files.readString(file).equals(content)) Files.delete(file);
            } catch (IOException ignored) {
                // Already gone.
            }
        }));
        Thread t = new Thread(() -> {
            while (true) {
                try {
                    Socket s = server.accept();
                    // One thread each: a deletion waits for the player, the other questions must not.
                    Thread one = new Thread(() -> serve(s, token, allowed), "Litematica AI Builder question");
                    one.setDaemon(true);
                    one.start();
                } catch (IOException ignored) {
                    // The caller left.
                }
            }
        }, "Litematica AI Builder world");
        t.setDaemon(true);
        t.start();
    }

    private static void serve(Socket socket, String token, BooleanSupplier allowed) {
        try (Socket s = socket) {
            s.setSoTimeout(5000);
            JsonObject answer;
            try {
                JsonObject q = JsonParser.parseString(line(s.getInputStream())).getAsJsonObject();
                if (!MessageDigest.isEqual(token.getBytes(StandardCharsets.UTF_8),
                        q.get("token").getAsString().getBytes(StandardCharsets.UTF_8))) return;
                String op = q.get("op").getAsString();
                if (op.equals("delete")) answer = LitematicaFiles.confirmDelete(q);
                else if (!List.of("locate", "search", "capture").contains(op)) answer = onGame(() -> LitematicaFiles.answer(q));
                else if (allowed.getAsBoolean()) answer = answer(q);
                else throw new Refused("The player has turned off the world access. They can turn it back on with /claude world yes");
            } catch (Refused e) {
                answer = failure(e.getMessage());
            } catch (Exception e) {
                answer = failure("Question refused by the game: " + e);
            }
            s.getOutputStream().write((answer + "\n").getBytes(StandardCharsets.UTF_8));
        } catch (IOException ignored) {
            // The caller left.
        }
    }

    private static String line(InputStream raw) throws IOException {
        InputStream in = new BufferedInputStream(raw);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        for (int c; (c = in.read()) >= 0 && c != '\n'; ) {
            if (out.size() > 65536) throw new IOException("question too long");
            out.write(c);
        }
        return out.toString(StandardCharsets.UTF_8);
    }

    private static JsonObject failure(String message) {
        JsonObject o = new JsonObject();
        o.addProperty("error", message);
        return o;
    }

    static JsonObject answer(JsonObject q) throws Exception {
        return switch (q.get("op").getAsString()) {
            case "locate" -> onGame(WorldBridge::where);
            case "search" -> onGame(() -> find(q));
            case "capture" -> capture(q.getAsJsonArray("zone"));
            default -> throw new Refused("Unknown operation.");
        };
    }

    /** The world may only be read from the game's own thread. */
    static <T> T onGame(Supplier<T> task) throws Exception {
        try {
            return CompletableFuture.supplyAsync(task, Minecraft.getInstance()).get(20, TimeUnit.SECONDS);
        } catch (java.util.concurrent.ExecutionException e) {
            if (e.getCause() instanceof Refused r) throw r;
            throw e;
        }
    }

    private static LocalPlayer player() {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || mc.level == null) throw new Refused("The player is not in any world.");
        return mc.player;
    }

    static String dimension() {
        return Game.dimension(Minecraft.getInstance().level);
    }

    /** Finding ores through the ground would be cheating on a server. */
    private static boolean hideOres() {
        return !Minecraft.getInstance().isLocalServer();
    }

    private static String name(Block block) {
        return BuiltInRegistries.BLOCK.getKey(block).toString().replaceFirst("^minecraft:", "");
    }

    private static JsonArray array(int... values) {
        JsonArray a = new JsonArray();
        for (int v : values) a.add(v);
        return a;
    }

    private static JsonObject where() {
        LocalPlayer p = player();
        BlockPos at = p.blockPosition();
        ClientLevel world = Minecraft.getInstance().level;
        JsonObject o = new JsonObject();
        o.addProperty("dimension", dimension());
        o.add("position", array(at.getX(), at.getY(), at.getZ()));
        o.addProperty("facing", p.getDirection().getSerializedName());
        HitResult hit = p.pick(128, 1, false);
        if (hit instanceof BlockHitResult b && b.getType() != HitResult.Type.MISS) {
            BlockPos t = b.getBlockPos();
            JsonObject aim = new JsonObject();
            aim.addProperty("block", name(world.getBlockState(t).getBlock()));
            aim.add("position", array(t.getX(), t.getY(), t.getZ()));
            o.add("aim", aim);
        }
        return o;
    }

    /** One line for the prompt, so that "here" and "there" mean something; null outside a world. */
    static String context() {
        try {
            JsonObject o = onGame(WorldBridge::where);
            String s = "dimension " + o.get("dimension").getAsString() + ", player at " + o.get("position") + ", facing "
                    + o.get("facing").getAsString();
            JsonObject aim = o.getAsJsonObject("aim");
            return aim == null ? s : s + ", aiming at " + aim.get("block").getAsString() + " at " + aim.get("position");
        } catch (Exception e) {
            return null;
        }
    }

    private static LevelChunk chunk(ClientLevel world, int cx, int cz) {
        return world.getChunkSource().getChunk(cx, cz, ChunkStatus.FULL, false);
    }

    private static JsonObject find(JsonObject q) {
        LocalPlayer p = player();
        BlockPos at = p.blockPosition();
        ClientLevel world = Minecraft.getInstance().level;
        int radius = Math.max(8, Math.min(512, q.get("radius").getAsInt()));
        StringBuilder regex = new StringBuilder();
        for (JsonElement e : q.getAsJsonArray("blocks")) {
            if (!regex.isEmpty()) regex.append('|');
            regex.append(Pattern.quote(e.getAsString().trim()).replace("*", "\\E.*\\Q"));
        }
        Pattern wanted = Pattern.compile(regex.toString());
        boolean[] hidden = {false};
        boolean hide = hideOres();
        Map<Block, Boolean> known = new IdentityHashMap<>();
        java.util.function.Predicate<BlockState> test = s -> known.computeIfAbsent(s.getBlock(), b -> {
            String n = name(b);
            if (n.equals("air") || !wanted.matcher(n).matches()) return false;
            if (hide && ORE.matcher(n).matches()) {
                hidden[0] = true;
                return false;
            }
            return true;
        });

        int px = at.getX(), pz = at.getZ(), r = (radius >> 4) + 1;
        List<int[]> order = new ArrayList<>();
        for (int x = -r; x <= r; x++) for (int z = -r; z <= r; z++) order.add(new int[]{x, z});
        order.sort(Comparator.comparingInt(c -> c[0] * c[0] + c[1] * c[1]));
        JsonArray found = new JsonArray(), names = new JsonArray();
        Map<Block, Integer> ids = new IdentityHashMap<>();
        int chunks = 0, bottom = Game.bottom(world);
        boolean cut = false;
        search:
        for (int[] c : order) {
            int cx = (px >> 4) + c[0], cz = (pz >> 4) + c[1];
            LevelChunk chunk = chunk(world, cx, cz);
            if (chunk == null) continue;
            chunks++;
            LevelChunkSection[] sections = chunk.getSections();
            for (int i = 0; i < sections.length; i++) {
                if (sections[i].hasOnlyAir() || !sections[i].maybeHas(test)) continue;
                for (int y = 0; y < 16; y++) for (int z = 0; z < 16; z++) for (int x = 0; x < 16; x++) {
                    BlockState s = sections[i].getBlockState(x, y, z);
                    if (!test.test(s)) continue;
                    int wx = (cx << 4) + x, wz = (cz << 4) + z;
                    if (Math.abs(wx - px) > radius || Math.abs(wz - pz) > radius) continue;
                    if (found.size() >= MAX_FOUND * 4) {
                        cut = true;
                        break search;
                    }
                    Integer id = ids.get(s.getBlock());
                    if (id == null) {
                        ids.put(s.getBlock(), id = ids.size());
                        names.add(name(s.getBlock()));
                    }
                    found.add(wx);
                    found.add(bottom + (i << 4) + y);
                    found.add(wz);
                    found.add(id);
                }
            }
        }
        JsonObject o = new JsonObject();
        o.addProperty("dimension", dimension());
        o.add("player", array(px, at.getY(), pz));
        o.addProperty("chunks", chunks);
        o.addProperty("truncated", cut);
        o.addProperty("excluded", hidden[0]);
        o.add("names", names);
        o.add("positions", found);
        return o;
    }

    private record Copy(int[] zone, String dimension, List<BlockState> palette, byte[] data, boolean hide) {}

    private static JsonObject capture(JsonArray zone) throws Exception {
        int[] v = new int[6];
        for (int i = 0; i < 6; i++) v[i] = zone.get(i).getAsInt();
        for (int i = 0; i < 3; i++) if (v[i] > v[i + 3]) throw new Refused("Inverted zone.");
        Copy copy = onGame(() -> copy(v));
        ByteArrayOutputStream packed = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(packed)) {
            gz.write(copy.data);
        }
        JsonArray palette = new JsonArray();
        for (BlockState s : copy.palette) palette.add(visible(s, copy));
        JsonObject o = new JsonObject();
        o.add("zone", array(copy.zone));
        o.addProperty("dimension", copy.dimension);
        o.addProperty("version", Game.version());
        o.add("palette", palette);
        o.addProperty("data", Base64.getEncoder().encodeToString(packed.toByteArray()));
        return o;
    }

    private static String visible(BlockState s, Copy copy) {
        String n = name(s.getBlock());
        if (copy.hide && ORE.matcher(n).matches())
            return n.startsWith("deepslate") ? "deepslate" : n.startsWith("nether") || n.startsWith("ancient") ? "netherrack" : "stone";
        return BlockStateParser.serialize(s);
    }

    /** Blocks in y, z, x order, as big-endian 16-bit palette indexes; 0xFFFF where the chunk is not loaded. */
    private static Copy copy(int[] v) {
        player();
        ClientLevel world = Minecraft.getInstance().level;
        int bottom = Game.bottom(world), top = bottom + world.getHeight() - 1;
        int y0 = Math.max(v[1], bottom), y1 = Math.min(v[4], top);
        if (y0 > y1) throw new Refused("Zone outside the world: y goes from " + bottom + " to " + top + ".");
        int sx = 1 + v[3] - v[0], sy = 1 + y1 - y0, sz = 1 + v[5] - v[2];
        if (sx > 4096 || sz > 4096 || (long) sx * sy * sz > MAX_VOLUME) throw new Refused("Zone too large, maximum " + MAX_VOLUME + " blocks.");
        byte[] data = new byte[2 * sx * sy * sz];
        List<BlockState> palette = new ArrayList<>();
        Map<BlockState, Integer> ids = new IdentityHashMap<>();
        for (int cx = v[0] >> 4; cx <= v[3] >> 4; cx++) for (int cz = v[2] >> 4; cz <= v[5] >> 4; cz++) {
            LevelChunk chunk = chunk(world, cx, cz);
            LevelChunkSection[] sections = chunk == null ? null : chunk.getSections();
            for (int y = y0; y <= y1; y++) {
                LevelChunkSection section = chunk == null ? null : sections[(y - bottom) >> 4];
                for (int z = Math.max(v[2], cz << 4); z <= Math.min(v[5], (cz << 4) + 15); z++)
                    for (int x = Math.max(v[0], cx << 4); x <= Math.min(v[3], (cx << 4) + 15); x++) {
                        int id = ABSENT;
                        if (section != null) {
                            BlockState s = section.getBlockState(x & 15, y & 15, z & 15);
                            Integer known = ids.get(s);
                            if (known == null) {
                                ids.put(s, known = palette.size());
                                palette.add(s);
                            }
                            id = known;
                        }
                        int at = 2 * (((y - y0) * sz + z - v[2]) * sx + x - v[0]);
                        data[at] = (byte) (id >> 8);
                        data[at + 1] = (byte) id;
                    }
            }
        }
        return new Copy(new int[]{v[0], y0, v[2], v[3], y1, v[5]}, dimension(), palette, data, hideOres());
    }
}
