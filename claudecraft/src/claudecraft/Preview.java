package claudecraft;

import java.nio.file.Path;

/**
 * A build Claude shows before creating it, or a litematic it was asked to show. The files are copies: what the player sees
 * is what they get, whatever Claude does afterwards.
 */
final class Preview {
    final String title;
    /** Construction it belongs to; null for a file of the player. */
    final String slug;
    /** Name in the litematics folder, for a file of the player. */
    final String owned;
    final Path file;
    /** null when it was made without Python */
    final Path script;
    /** What to add to the history; null when it is already there. */
    final Versions.Version version;
    final String request;
    final int[] size;
    final int blocks;
    final Picture picture;
    /** The hologram was asked for. */
    volatile boolean created;

    Preview(String title, String slug, String owned, Path file, Path script, Versions.Version version, String request, int[] size, int blocks) {
        this.title = title;
        this.slug = slug;
        this.owned = owned;
        this.file = file;
        this.script = script;
        this.version = version;
        this.request = request;
        this.size = size;
        this.blocks = blocks;
        this.picture = Picture.of(file);
    }

    /** Whether there is something to create, or to show in the world. */
    boolean usable() {
        return version != null || owned != null;
    }

    String action() {
        return owned != null ? "Show in the world" : "Create the hologram";
    }

    String dimensions() {
        return size == null ? "" : size[0] + " x " + size[1] + " x " + size[2] + (blocks > 0 ? ", " + blocks + " blocks" : "");
    }
}
