package aibuilder;

import fi.dy.masa.litematica.data.DataManager;
import fi.dy.masa.litematica.data.SchematicHolder;
import fi.dy.masa.litematica.schematic.LitematicaSchematic;
import fi.dy.masa.litematica.schematic.placement.SchematicPlacement;
import fi.dy.masa.litematica.util.PositionUtils;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.Rotation;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

/** Only loaded when Litematica is installed. Call from the game's thread. */
final class LitematicaBridge {
    /** Where the player had put a hologram. */
    record Spot(BlockPos origin, Rotation rotation, Mirror mirror, boolean enabled, boolean rendered, boolean locked) {
        static Spot at(BlockPos origin) {
            return new Spot(origin, Rotation.NONE, Mirror.NONE, true, true, false);
        }

        /** Same place in the world for a file whose lowest corner moved by (x, y, z). */
        Spot shifted(int x, int y, int z) {
            BlockPos d = PositionUtils.getTransformedBlockPos(new BlockPos(x, y, z), mirror, rotation);
            return new Spot(origin.offset(d.getX(), d.getY(), d.getZ()), rotation, mirror, enabled, rendered, locked);
        }
    }

    private LitematicaBridge() {}

    static Path directory() {
        return path(DataManager.getSchematicsBaseDirectory());
    }

    /** @param file null for a litematic that only exists in memory */
    record Loaded(Path file, String name, List<Spot> spots) {}

    private static Loaded describe(LitematicaSchematic s) {
        List<Spot> spots = new ArrayList<>();
        for (SchematicPlacement p : DataManager.getSchematicPlacementManager().getAllPlacementsOfSchematic(s))
            spots.add(new Spot(p.getOrigin(), p.getRotation(), p.getMirror(), p.isEnabled(), p.isRenderingEnabled(), p.isLocked()));
        return new Loaded(path(s.getFile()), s.getMetadata().getName(), spots);
    }

    static List<Loaded> loaded() {
        List<Loaded> l = new ArrayList<>();
        for (LitematicaSchematic s : SchematicHolder.getInstance().getAllSchematics()) l.add(describe(s));
        return l;
    }

    /** @return what was unloaded */
    static List<Loaded> unloadIf(java.util.function.Predicate<Loaded> which) {
        List<Loaded> l = new ArrayList<>();
        for (LitematicaSchematic s : new ArrayList<>(SchematicHolder.getInstance().getAllSchematics())) {
            Loaded d = describe(s);
            if (!which.test(d)) continue;
            SchematicHolder.getInstance().removeSchematic(s);
            l.add(d);
        }
        return l;
    }

    /** @return why Litematica cannot use this file, or null */
    static String check(Path file) {
        try {
            if (read(file) != null) return null;
        } catch (RuntimeException e) {
            e.printStackTrace();
        }
        return "Litematica cannot read " + file.getFileName() + ".";
    }

    static int[] size(Path file) {
        LitematicaSchematic s = read(file);
        if (s == null) return new int[]{10, 10, 10};
        var v = s.getTotalSize();
        return new int[]{v.getX(), v.getY(), v.getZ()};
    }

    private static LitematicaSchematic read(Path file) {
        //? if >=1.21.5 {
        Path folder = file.getParent();
        //?} else
        //java.io.File folder = file.getParent().toFile();
        return LitematicaSchematic.createFromFile(folder, file.getFileName().toString());
    }

    /** Litematica names files in one way or the other, depending on its version. */
    private static Path path(Object file) {
        return file instanceof java.io.File f ? f.toPath() : (Path) file;
    }

    /** Removes these files from Litematica's memory, with their holograms. */
    static List<Spot> unload(Collection<Path> files) {
        List<Spot> spots = new ArrayList<>();
        for (Loaded l : unloadIf(l -> l.file != null && files.stream().anyMatch(p -> same(p, l.file)))) spots.addAll(l.spots);
        return spots;
    }

    static boolean same(Path a, Path b) {
        return a.toAbsolutePath().normalize().equals(b.toAbsolutePath().normalize());
    }

    /** @param name null = the one in the file */
    static void place(Path file, String name, List<Spot> spots) {
        LitematicaSchematic litematic = read(file);
        if (litematic == null) throw new IllegalStateException("Litematica could not read " + file);
        SchematicHolder.getInstance().addSchematic(litematic, true);
        var manager = DataManager.getSchematicPlacementManager();
        String inside = litematic.getMetadata().getName();
        String title = name != null ? name : inside == null || inside.isBlank() ? file.getFileName().toString() : inside;
        for (Spot s : spots) {
            SchematicPlacement p = SchematicPlacement.createFor(litematic, s.origin, title, s.enabled, s.rendered);
            if (s.rotation != Rotation.NONE) p.setRotation(s.rotation, null);
            if (s.mirror != Mirror.NONE) p.setMirror(s.mirror, null);
            if (s.locked) p.toggleLocked();
            manager.addSchematicPlacement(p, false);
            manager.setSelectedSchematicPlacement(p);
        }
    }
}
