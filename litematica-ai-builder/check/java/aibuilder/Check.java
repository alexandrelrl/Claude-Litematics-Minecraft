package aibuilder;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.brigadier.CommandDispatcher;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.network.chat.Component;

import java.io.PrintWriter;
import java.io.StringWriter;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

/**
 * Tries the mod in the real game, then closes it: gradlew :[version]:checkInGame. It is not in the released jars.
 * The same source for every version: what the game renames is found by type. Results in check.txt and in the screenshots folder.
 * Claude is never called.
 */
public final class Check implements ClientModInitializer {
    private static final String BUILD = """
            {"name": "Check", "ops": [
              ["fill", 0, 0, 0, 8, 0, 8, "grass_block"],
              ["walls", 1, 1, 1, 7, 4, 7, "oak_planks"],
              ["set", 1, 1, 1, "oak_log"], ["set", 7, 1, 1, "oak_log"],
              ["fill", 3, 2, 1, 5, 3, 1, "glass"], ["fill", 1, 2, 3, 1, 3, 5, "red_stained_glass"],
              ["fill", 1, 5, 0, 7, 5, 0, "stone_brick_stairs[facing=south]"], ["fill", 0, 5, 1, 8, 5, 8, "stone_brick_slab"],
              ["fill", 0, 1, 0, 0, 2, 0, "oak_leaves"], ["set", 8, 1, 0, "chest"], ["set", 8, 0, 4, "water"], ["set", 4, 6, 4, "redstone_lamp[lit=true]"],
              ["set", 0, 1, 8, "poppy"], ["set", 8, 1, 8, "oak_fence"]]}""";

    private final List<String> lines = new ArrayList<>();
    private Path dir;
    private boolean failed;

    @Override
    public void onInitializeClient() {
        dir = FabricLoader.getInstance().getGameDir();
        Thread t = new Thread(this::run, "Litematica AI Builder check");
        t.setDaemon(true);
        t.start();
    }

    private void run() {
        try {
            until("title screen", 180, () -> Game.screen() instanceof TitleScreen && !Game.loading());
            Thread.sleep(3000); // the game may still replace the screen
            game(() -> CreateWorldScreen.openFresh(Minecraft.getInstance(), null));
            until("world options", 60, () -> Game.screen() instanceof CreateWorldScreen);
            game(() -> press("selectWorld.create"));
            until("world", 180, () -> Minecraft.getInstance().player != null && Game.screen() == null && !Game.loading());
            Thread.sleep(4000);
            checks();
        } catch (Throwable e) {
            fail("stopped", e);
        }
        lines.add(failed ? "FAILED" : "PASSED");
        save();
        Minecraft.getInstance().execute(() -> Minecraft.getInstance().stop());
        try {
            Thread.sleep(20_000);
        } catch (InterruptedException ignored) {
            // Closing.
        }
        Runtime.getRuntime().halt(failed ? 1 : 0);
    }

    private void checks() throws Exception {
        Minecraft mc = Minecraft.getInstance();
        step("version " + Game.version() + ", data " + Game.dataVersion(), () -> true);
        step("key in the options", () -> Arrays.asList(mc.options.keyMappings).contains(ChatMenu.KEY));
        step("/claude in the command tree", () -> tree(mc.player.connection, 0));
        step("chat screen", () -> Class.forName(net.minecraft.client.gui.screens.ChatScreen.class.getName()) != null);
        game(() -> mc.player.connection.sendCommand("claude help"));
        Thread.sleep(700);
        picture("1-chat");
        if (System.getenv("CHECK_PYTHON") != null) { // downloads 13 MB
            game(() -> mc.player.connection.sendCommand("claude setup"));
            Thread.sleep(700);
            picture("1-setup");
            PortablePython python = new PortablePython(dir.resolve("python"));
            python.install(percent -> {});
            Process started = new ProcessBuilder(python.exe().toString(), "-I", "-c", "import json, ssl, zlib").start();
            lines.add((started.waitFor() == 0 ? "OK" : "FAILED") + " downloaded Python");
            failed |= started.exitValue() != 0;
        }

        Path file = dir.resolve("check.litematic");
        List<String> unknown = new ArrayList<>();
        Blueprint b = game(() -> Blueprint.parse(BUILD, s -> {
            String full = AiBuilder.canonical(s);
            if (full == null) unknown.add(s);
            return full;
        }));
        step("blocks " + b.blocks.size() + " " + b.problems + unknown, () -> unknown.isEmpty() && b.problems.isEmpty());
        LitematicWriter.write(b, file);

        Preview p = game(() -> {
            Preview made = new Preview("Check", null, "check.litematic", file, null, null, "check", new int[]{b.sizeX, b.sizeY, b.sizeZ}, b.blocks.size());
            Transcript.text(Transcript.Kind.PLAYER, Component.literal("A small house, please"));
            Transcript.text(Transcript.Kind.CLAUDE, Component.literal("Here it is: §ayellow§r, a stone roof and red glass."));
            Transcript.add(new Transcript.Entry(Transcript.Kind.CLAUDE, null, made, null));
            return made;
        });
        game(() -> mc.player.connection.sendCommand("claude menu"));
        until("menu opened by the command", 10, () -> Game.screen() instanceof ChatScreen);
        until("preview drawn", 30, () -> p.picture.ready() || p.picture.error() != null);
        step("preview error: " + p.picture.error(), () -> p.picture.error() == null);
        step("textures on the faces of the blocks", () -> {
            boolean[] whole = {false};
            Game.quads(Game.block("oak_planks"), (side, q) -> {
                float u = 0, v = 0;
                for (int i = 0; i < 4; i++) for (int k = 0; k < 4; k++) {
                    u = Math.max(u, q.uv()[2 * i] - q.uv()[2 * k]);
                    v = Math.max(v, q.uv()[2 * i + 1] - q.uv()[2 * k + 1]);
                }
                float w = q.sprite().getU1() - q.sprite().getU0(), h = q.sprite().getV1() - q.sprite().getV0();
                boolean inside = q.uv()[0] >= q.sprite().getU0() - w / 100 && q.uv()[0] <= q.sprite().getU1() + w / 100;
                whole[0] |= inside && u > w * .9 && v > h * .9;
            });
            return whole[0];
        });
        Thread.sleep(500);
        picture("2-menu");

        game(() -> Game.open(new ViewScreen(Game.screen(), p.picture, p.title, p)));
        until("large view", 30, () -> p.picture.ready());
        picture("3-view");
        step("mouse wheel", () -> scroll(Game.screen()));
        until("closer view", 30, () -> p.picture.ready());
        picture("4-zoom");
        game(() -> Game.open(null));

        String mode = AiBuilder.popup();
        game(() -> {
            AiBuilder.popup("detailed");
            Progress.begin("A small house", dir);
            Progress.model("Check", true);
            JsonObject input = new JsonObject();
            Progress.tool("Read", input, false);
        });
        step("popup shown", Progress::visible);
        Thread.sleep(2000); // alone: what the log says after this comes from the hologram
        picture("5-popup");
        if (FabricLoader.getInstance().isModLoaded("litematica")) {
            step("litematica reads the file", () -> LitematicaBridge.check(file) == null);
            step("litematica size", () -> Arrays.equals(LitematicaBridge.size(file), p.size));
            game(() -> {
                mc.player.setYRot(0);
                mc.player.setXRot(-20);
                LitematicaBridge.place(file, null, List.of(LitematicaBridge.Spot.at(mc.player.blockPosition().offset(-4, 4, 8))));
            });
            step("hologram loaded", () -> LitematicaBridge.loaded().size() == 1);
        } else {
            lines.add("SKIPPED litematica is not installed");
        }
        Thread.sleep(3000);
        picture("6-hologram");
        if (FabricLoader.getInstance().isModLoaded("litematica"))
            step("hologram removed", () -> LitematicaBridge.unload(List.of(file)).size() == 1 && LitematicaBridge.loaded().isEmpty());
        game(() -> {
            Progress.end();
            AiBuilder.popup(mode);
        });
        if (System.getenv("CHECK_FILES") != null) { // needs someone to close the window
            CompletableFuture<String> files = new CompletableFuture<>();
            game(() -> FileWindow.open("Pictures and 3D models", List.of("png", "obj"), l -> files.complete("answer " + l), e -> files.complete("error " + e)));
            lines.add("OK file window: " + files.get(60, TimeUnit.SECONDS));
        }
        lines.add("OK world question " + WorldBridge.answer(question())); // asked from outside the game's thread, as Claude does
    }

    private static JsonObject question() {
        JsonObject q = new JsonObject();
        q.addProperty("op", "locate");
        return q;
    }

    /** The command tree of the server, wherever this version keeps it. */
    private static boolean tree(Object in, int depth) throws IllegalAccessException {
        for (Class<?> c = in.getClass(); c != null && c != Object.class; c = c.getSuperclass())
            for (Field f : c.getDeclaredFields()) {
                if (Modifier.isStatic(f.getModifiers()) || f.getType().isPrimitive()) continue;
                boolean dispatcher = CommandDispatcher.class.isAssignableFrom(f.getType());
                if (!dispatcher && (depth > 0 || !f.getType().getName().startsWith("net.minecraft."))) continue;
                f.setAccessible(true);
                Object v = f.get(in);
                if (v == null || v == Minecraft.getInstance()) continue;
                if (dispatcher ? ((CommandDispatcher<?>) v).getRoot().getChild("claude") != null : tree(v, depth + 1)) return true;
            }
        return false;
    }

    /** Presses a button of the game, found by the name of its text. */
    private static void press(String text) throws ReflectiveOperationException {
        String wanted = Component.translatable(text).getString();
        for (var c : Game.screen().children())
            if (c instanceof Button b && b.getMessage().getString().equals(wanted))
                for (Field f : Button.class.getDeclaredFields())
                    if (f.getType() == Button.OnPress.class) {
                        f.setAccessible(true);
                        ((Button.OnPress) f.get(b)).onPress(b);
                        return;
                    }
        throw new NoSuchFieldException("button " + wanted);
    }

    private static boolean scroll(Object screen) throws ReflectiveOperationException {
        for (Method m : Window.class.getDeclaredMethods()) {
            Class<?>[] types = m.getParameterTypes();
            if (types.length < 3 || m.getReturnType() != boolean.class || m.getName().equals("scrolled") || !Arrays.stream(types).allMatch(t -> t == double.class)) continue;
            Object[] values = new Object[types.length];
            Arrays.fill(values, 50.0);
            values[types.length - 1] = 3.0;
            if (types.length == 4) values[2] = 0.0;
            return (boolean) m.invoke(screen, values);
        }
        return false;
    }

    private void picture(String name) throws Exception {
        CompletableFuture<String> done = new CompletableFuture<>();
        game(() -> {
            Minecraft mc = Minecraft.getInstance();
            for (Object owner : new Object[]{mc, mc.gameRenderer})
                for (Method m : owner.getClass().getMethods())
                    if (m.getParameterCount() == 0 && RenderTarget.class.isAssignableFrom(m.getReturnType()) && m.invoke(owner) instanceof RenderTarget target) {
                        Screenshot.grab(dir.toFile(), target, c -> done.complete(c.getString()));
                        return null;
                    }
            throw new NoSuchMethodException("the picture of the game");
        });
        done.get(20, TimeUnit.SECONDS);
        try (var files = Files.list(dir.resolve("screenshots"))) { // the game names it after the time
            Path made = files.filter(f -> f.getFileName().toString().startsWith("2")).filter(f -> !f.getFileName().toString().matches("\\d-.*"))
                    .max(java.util.Comparator.comparingLong(f -> f.toFile().lastModified())).orElseThrow();
            Files.move(made, dir.resolve("screenshots").resolve(name + ".png"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        }
        lines.add("PICTURE " + name);
    }

    // --- tools ---

    private interface Action {
        void run() throws Exception;
    }

    private static void game(Action a) throws Exception {
        game(() -> {
            a.run();
            return null;
        });
    }

    private static <T> T game(Callable<T> a) throws Exception {
        CompletableFuture<T> done = new CompletableFuture<>();
        Minecraft.getInstance().execute(() -> {
            try {
                done.complete(a.call());
            } catch (Throwable e) {
                done.completeExceptionally(e);
            }
        });
        return done.get(60, TimeUnit.SECONDS);
    }

    private void step(String name, Callable<Boolean> a) {
        try {
            boolean ok = game(a);
            lines.add((ok ? "OK " : "FAILED ") + name);
            failed |= !ok;
        } catch (Throwable e) {
            fail(name, e);
        }
        save();
    }

    private void until(String name, int seconds, Callable<Boolean> a) throws Exception {
        long end = System.currentTimeMillis() + seconds * 1000L;
        while (System.currentTimeMillis() < end) {
            Thread.sleep(200);
            boolean ok;
            try {
                ok = a.call();
            } catch (NullPointerException e) { // the game is still starting
                ok = false;
            }
            if (ok) {
                lines.add("OK " + name);
                save();
                return;
            }
        }
        throw new IllegalStateException("waited for: " + name + ", screen " + (Minecraft.getInstance() == null ? null : Game.screen()));
    }

    private void fail(String name, Throwable e) {
        failed = true;
        StringWriter s = new StringWriter();
        e.printStackTrace(new PrintWriter(s));
        lines.add("FAILED " + name + "\n" + s);
        save();
    }

    private void save() {
        try {
            Files.write(dir.resolve("check.txt"), lines);
        } catch (java.io.IOException e) {
            e.printStackTrace();
        }
    }
}
