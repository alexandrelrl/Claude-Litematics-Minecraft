package claudecraft;

import java.io.BufferedOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.GZIPOutputStream;

/** Writes a one-region .litematic file (compressed NBT). */
public final class LitematicWriter {
    private static final int DATA_VERSION = 4671; // Minecraft 1.21.11
    private static final int INT = 3, LONG = 4, STRING = 8, LIST = 9, COMPOUND = 10, LONG_ARRAY = 12;

    private LitematicWriter() {}

    public static void write(Blueprint b, Path file) throws IOException {
        Map<String, Integer> palette = new LinkedHashMap<>();
        palette.put("minecraft:air", 0);
        for (String s : b.states()) palette.putIfAbsent(s, palette.size());

        int bits = Math.max(2, 32 - Integer.numberOfLeadingZeros(palette.size() - 1));
        long volume = (long) b.sizeX * b.sizeY * b.sizeZ;
        long[] data = new long[(int) ((volume * bits + 63) / 64)];
        b.blocks.forEach((k, state) -> {
            long index = ((long) (Blueprint.keyY(k) - b.minY) * b.sizeZ + (Blueprint.keyZ(k) - b.minZ)) * b.sizeX
                    + (Blueprint.keyX(k) - b.minX);
            long value = palette.get(state), bit = index * bits;
            int word = (int) (bit >>> 6), shift = (int) (bit & 63);
            data[word] |= value << shift;
            if (shift + bits > 64) data[word + 1] |= value >>> (64 - shift);
        });

        long now = System.currentTimeMillis();
        try (DataOutputStream o = new DataOutputStream(new BufferedOutputStream(
                new GZIPOutputStream(Files.newOutputStream(file))))) {
            tag(o, COMPOUND, "");
            integer(o, "MinecraftDataVersion", DATA_VERSION);
            integer(o, "Version", 6);
            integer(o, "SubVersion", 1);

            tag(o, COMPOUND, "Metadata");
            vector(o, "EnclosingSize", b.sizeX, b.sizeY, b.sizeZ);
            string(o, "Author", "Claude");
            string(o, "Description", "");
            string(o, "Name", b.name);
            integer(o, "RegionCount", 1);
            tag(o, LONG, "TimeCreated");
            o.writeLong(now);
            tag(o, LONG, "TimeModified");
            o.writeLong(now);
            integer(o, "TotalBlocks", b.blocks.size());
            integer(o, "TotalVolume", (int) volume);
            o.writeByte(0);

            tag(o, COMPOUND, "Regions");
            tag(o, COMPOUND, "Main");
            vector(o, "Position", 0, 0, 0);
            vector(o, "Size", b.sizeX, b.sizeY, b.sizeZ);
            List<String> states = new ArrayList<>(palette.keySet());
            tag(o, LIST, "BlockStatePalette");
            o.writeByte(COMPOUND);
            o.writeInt(states.size());
            for (String state : states) {
                int bracket = state.indexOf('[');
                string(o, "Name", bracket < 0 ? state : state.substring(0, bracket));
                Map<String, String> properties = Blueprint.properties(state);
                if (!properties.isEmpty()) {
                    tag(o, COMPOUND, "Properties");
                    for (Map.Entry<String, String> p : properties.entrySet()) string(o, p.getKey(), p.getValue());
                    o.writeByte(0);
                }
                o.writeByte(0);
            }
            tag(o, LONG_ARRAY, "BlockStates");
            o.writeInt(data.length);
            for (long l : data) o.writeLong(l);
            for (String empty : new String[]{"TileEntities", "Entities", "PendingBlockTicks", "PendingFluidTicks"}) {
                tag(o, LIST, empty);
                o.writeByte(COMPOUND);
                o.writeInt(0);
            }
            o.writeByte(0); // Main
            o.writeByte(0); // Regions
            o.writeByte(0); // root
        }
    }

    private static void tag(DataOutputStream o, int type, String name) throws IOException {
        o.writeByte(type);
        o.writeUTF(name);
    }

    private static void integer(DataOutputStream o, String name, int value) throws IOException {
        tag(o, INT, name);
        o.writeInt(value);
    }

    private static void string(DataOutputStream o, String name, String value) throws IOException {
        tag(o, STRING, name);
        o.writeUTF(value);
    }

    private static void vector(DataOutputStream o, String name, int x, int y, int z) throws IOException {
        tag(o, COMPOUND, name);
        integer(o, "x", x);
        integer(o, "y", y);
        integer(o, "z", z);
        o.writeByte(0);
    }
}
