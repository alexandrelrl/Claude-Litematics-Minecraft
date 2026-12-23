package aibuilder;

import org.lwjgl.PointerBuffer;
import org.lwjgl.system.MemoryStack;
//? if >=26.3 {
/*import net.minecraft.client.Minecraft;
import org.lwjgl.sdl.SDLDialog;
import org.lwjgl.sdl.SDLError;
import org.lwjgl.sdl.SDL_DialogFileCallback;
import org.lwjgl.sdl.SDL_DialogFileFilter;
import org.lwjgl.system.MemoryUtil;
*///?} else
import org.lwjgl.util.tinyfd.TinyFileDialogs;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

/** The system's window to choose files. It comes from the library that the game uses for its own window, which 26.3 replaced. */
final class FileWindow {
    private FileWindow() {}

    //? if >=26.3 {
    /*private static Consumer<List<Path>> chosen;
    private static Consumer<String> failed;
    private static SDL_DialogFileFilter.Buffer filter;
    // Never freed: the system may call it at any time.
    private static final SDL_DialogFileCallback ANSWER = SDL_DialogFileCallback.create((data, list, which) -> {
        if (list == 0) {
            failed.accept(SDLError.SDL_GetError());
            return;
        }
        List<Path> files = new ArrayList<>();
        for (long p = list; MemoryUtil.memGetAddress(p) != 0; p += Long.BYTES) files.add(Path.of(MemoryUtil.memUTF8(MemoryUtil.memGetAddress(p))));
        chosen.accept(files);
    });

    // One at a time, from the game's thread. The answer comes on any thread; an empty list when the player gives up.
    static void open(String name, List<String> kinds, Consumer<List<Path>> then, Consumer<String> error) {
        chosen = then;
        failed = error;
        if (filter == null) filter = SDL_DialogFileFilter.create(1).name(MemoryUtil.memUTF8(name)).pattern(MemoryUtil.memUTF8(String.join(";", kinds)));
        SDLDialog.SDL_ShowOpenFileDialog(ANSWER, 0, Minecraft.getInstance().getWindow().handle(), filter, (CharSequence) null, true);
    }
    *///?} else {
    /** One at a time, from the game's thread. The answer comes on any thread; an empty list when the player gives up. */
    static void open(String name, List<String> kinds, Consumer<List<Path>> then, Consumer<String> error) {
        // This window blocks its thread until the player answers.
        Thread t = new Thread(() -> {
            try (MemoryStack stack = MemoryStack.stackPush()) {
                PointerBuffer filters = stack.mallocPointer(kinds.size());
                for (String k : kinds) filters.put(stack.UTF8("*." + k));
                filters.flip();
                String answer = TinyFileDialogs.tinyfd_openFileDialog(name + " for Claude", "", filters, name, true);
                List<Path> files = new ArrayList<>();
                if (answer != null) for (String f : answer.split("\\|")) files.add(Path.of(f));
                then.accept(files);
            } catch (RuntimeException e) {
                error.accept(e.getMessage());
            }
        }, "Litematica AI Builder file window");
        t.setDaemon(true);
        t.start();
    }
    //?}
}
