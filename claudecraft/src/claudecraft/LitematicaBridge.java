package claudecraft;

import fi.dy.masa.litematica.data.DataManager;
import fi.dy.masa.litematica.data.SchematicHolder;
import fi.dy.masa.litematica.schematic.LitematicaSchematic;
import fi.dy.masa.litematica.schematic.placement.SchematicPlacement;
import fi.dy.masa.litematica.util.PositionUtils;
import net.minecraft.class_2338;
import net.minecraft.class_2415;
import net.minecraft.class_2470;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

/** Only loaded when Litematica is installed. Call from the game's thread. */
final class LitematicaBridge {
    /** Where the player had put a hologram. */
    record Spot(class_2338 origin, class_2470 rotation, class_2415 mirror, boolean enabled, boolean rendered, boolean locked) {
        static Spot at(class_2338 origin) {
            return new Spot(origin, class_2470.field_11467, class_2415.field_11302, true, true, false);
        }

        /** Same place in the world for a file whose lowest corner moved by (x, y, z). */
        Spot shifted(int x, int y, int z) {
            class_2338 d = PositionUtils.getTransformedBlockPos(new class_2338(x, y, z), mirror, rotation);
            return new Spot(origin.method_10069(d.method_10263(), d.method_10264(), d.method_10260()), rotation, mirror, enabled, rendered, locked);
        }
    }

    private LitematicaBridge() {}

    static Path directory() {
        return DataManager.getSchematicsBaseDirectory();
    }

    /** @param file null for a schematic that only exists in memory */
    record Loaded(Path file, String name, List<Spot> spots) {}

    private static Loaded describe(LitematicaSchematic s) {
        List<Spot> spots = new ArrayList<>();
        for (SchematicPlacement p : DataManager.getSchematicPlacementManager().getAllPlacementsOfSchematic(s))
            spots.add(new Spot(p.getOrigin(), p.getRotation(), p.getMirror(), p.isEnabled(), p.isRenderingEnabled(), p.isLocked()));
        return new Loaded(s.getFile(), s.getMetadata().getName(), spots);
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
        return "Litematica n'arrive pas à lire " + file.getFileName() + ".";
    }

    static int[] size(Path file) {
        LitematicaSchematic s = read(file);
        if (s == null) return new int[]{10, 10, 10};
        var v = s.getTotalSize();
        return new int[]{v.method_10263(), v.method_10264(), v.method_10260()};
    }

    private static LitematicaSchematic read(Path file) {
        return LitematicaSchematic.createFromFile(file.getParent(), file.getFileName().toString());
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
        LitematicaSchematic schematic = read(file);
        if (schematic == null) throw new IllegalStateException("Litematica n'a pas pu lire " + file);
        SchematicHolder.getInstance().addSchematic(schematic, true);
        var manager = DataManager.getSchematicPlacementManager();
        String inside = schematic.getMetadata().getName();
        String title = name != null ? name : inside == null || inside.isBlank() ? file.getFileName().toString() : inside;
        for (Spot s : spots) {
            SchematicPlacement p = SchematicPlacement.createFor(schematic, s.origin, title, s.enabled, s.rendered);
            if (s.rotation != class_2470.field_11467) p.setRotation(s.rotation, null);
            if (s.mirror != class_2415.field_11302) p.setMirror(s.mirror, null);
            if (s.locked) p.toggleLocked();
            manager.addSchematicPlacement(p, false);
            manager.setSelectedSchematicPlacement(p);
        }
    }
}
