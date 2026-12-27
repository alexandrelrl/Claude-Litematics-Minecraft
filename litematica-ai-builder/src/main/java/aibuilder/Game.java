package aibuilder;

import aibuilder.mixin.SpriteAccessor;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.SharedConstants;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.MultiLineEditBox;
import net.minecraft.client.gui.screens.Screen;
//? if >=1.21.11
import net.minecraft.client.model.geom.builders.UVPair;
import net.minecraft.client.multiplayer.ClientLevel;
//? if >=26.1 {
/*import net.minecraft.client.renderer.block.dispatch.BlockStateModelPart;
import net.minecraft.client.resources.model.geometry.BakedQuad;
*///?} else {
//? if >=1.21.5
import net.minecraft.client.renderer.block.model.BlockModelPart;
import net.minecraft.client.renderer.block.model.BakedQuad;
//?}
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.commands.arguments.blocks.BlockStateParser;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
//? if >=1.20.3
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.ClickEvent;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.HoverEvent;
import net.minecraft.network.chat.Style;
import net.minecraft.resources.Identifier;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.state.BlockState;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
//? if >=26.1
//import java.util.ArrayList;
//? if >=1.21.5
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;
import java.util.zip.ZipFile;

/**
 * What the game does differently from one version to the next, behind methods that do not change. With Canvas (drawing), Window (screens)
 * and the mixins, it is the only place that knows about versions: porting the mod means making these compile again.
 */
public final class Game {
    private Game() {}

    /** Version being played, such as 1.21.11. */
    static String version() {
        return FabricLoader.getInstance().getModContainer("minecraft").orElseThrow().getMetadata().getVersion().getFriendlyString();
    }

    /** File of the game that holds the textures, or null: the images of Claude then use plain colors. */
    static Path textures() {
        try {
            for (Path p : FabricLoader.getInstance().getModContainer("minecraft").orElseThrow().getOrigin().getPaths()) {
                if (!Files.isRegularFile(p)) continue;
                try (ZipFile zip = new ZipFile(p.toFile())) {
                    if (zip.getEntry("assets/minecraft/blockstates/stone.json") != null) return p.toAbsolutePath();
                } catch (IOException e) {
                    // not this one
                }
            }
        } catch (RuntimeException e) {
            // a launcher that does not say where the game is
        }
        return null;
    }

    /** Number that the saved files carry. */
    static int dataVersion() {
        //? if >=1.21.6 {
        return SharedConstants.getCurrentVersion().dataVersion().version();
        //?} else
        //return SharedConstants.getCurrentVersion().getDataVersion().getVersion();
    }

    // --- chat ---

    static Style runs(Style s, String command, String tip) {
        //? if >=1.21.5 {
        return s.withClickEvent(new ClickEvent.RunCommand(command)).withHoverEvent(new HoverEvent.ShowText(Component.literal(tip)));
        //?} else
        //return s.withClickEvent(new ClickEvent(ClickEvent.Action.RUN_COMMAND, command)).withHoverEvent(new HoverEvent(HoverEvent.Action.SHOW_TEXT, Component.literal(tip)));
    }

    static Style copies(Style s, String text, String tip) {
        //? if >=1.21.5 {
        return s.withClickEvent(new ClickEvent.CopyToClipboard(text)).withHoverEvent(new HoverEvent.ShowText(Component.literal(tip)));
        //?} else
        //return s.withClickEvent(new ClickEvent(ClickEvent.Action.COPY_TO_CLIPBOARD, text)).withHoverEvent(new HoverEvent(HoverEvent.Action.SHOW_TEXT, Component.literal(tip)));
    }

    /** The command that a click on this text runs, or null. */
    static String command(Style s) {
        //? if >=1.21.5 {
        return s.getClickEvent() instanceof ClickEvent.RunCommand run ? run.command() : null;
        //?} else
        //return s.getClickEvent() != null && s.getClickEvent().getAction() == ClickEvent.Action.RUN_COMMAND ? s.getClickEvent().getValue() : null;
    }

    /** What a click on this text copies, or null. */
    static String copied(Style s) {
        //? if >=1.21.5 {
        return s.getClickEvent() instanceof ClickEvent.CopyToClipboard copy ? copy.value() : null;
        //?} else
        //return s.getClickEvent() != null && s.getClickEvent().getAction() == ClickEvent.Action.COPY_TO_CLIPBOARD ? s.getClickEvent().getValue() : null;
    }

    static void chat(Component text) {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null) return;
        //? if >=26.1 {
        /*mc.player.sendSystemMessage(text);
        *///?} else
        mc.player.displayClientMessage(text, false);
    }

    // --- screens ---

    static Screen screen() {
        //? if >=26.2 {
        /*return Minecraft.getInstance().gui.screen();
        *///?} else
        return Minecraft.getInstance().screen;
    }

    public static void open(Screen screen) {
        //? if >=26.2 {
        /*Minecraft.getInstance().gui.setScreen(screen);
        *///?} else
        Minecraft.getInstance().setScreen(screen);
    }

    static void show(Button button, boolean visible) {
        //? if >=26.4 {
        /*button.setVisible(visible);
        *///?} else
        button.visible = visible;
    }

    /** The game is loading: something covers the screens. */
    static boolean loading() {
        //? if >=26.2 {
        /*return Minecraft.getInstance().gui.overlay() != null;
        *///?} else
        return Minecraft.getInstance().getOverlay() != null;
    }

    /** F1. */
    static boolean hidden() {
        //? if >=26.2 {
        /*return Minecraft.getInstance().gui.hud.isHidden();
        *///?} else
        return Minecraft.getInstance().options.hideGui;
    }

    // --- world ---

    static String dimension(ClientLevel world) {
        return world.dimension().identifier().toString();
    }

    static int bottom(ClientLevel world) {
        //? if >=1.21.2 {
        return world.getMinY();
        //?} else
        //return world.getMinBuildHeight();
    }

    // --- controls ---

    static KeyMapping key(String name, int code) {
        //? if >=1.21.9 {
        return new KeyMapping(name, code, KeyMapping.Category.MISC);
        //?} else
        //return new KeyMapping(name, code, KeyMapping.CATEGORY_MISC);
    }

    /** The width of the scroll bar that the game draws outside the frame of the text box, 0 while there is none. */
    static int scrollBar(MultiLineEditBox box) {
        //? if >=1.21.4 {
        return box.maxScrollAmount() > 0 ? 6 : 0;
        //?} else
        //return 8;
    }

    static MultiLineEditBox textBox(Font font, int x, int y, int w, int h, Component empty, Component name, Consumer<String> changed) {
        //? if >=1.21.6 {
        MultiLineEditBox box = MultiLineEditBox.builder().setX(x).setY(y).setPlaceholder(empty).build(font, w, h, name);
        //?} else
        //MultiLineEditBox box = new MultiLineEditBox(font, x, y, w, h, empty, name);
        box.setValueListener(changed);
        return box;
    }

    // --- pictures ---

    static Identifier id(String path) {
        //? if >=1.21 {
        return Identifier.fromNamespaceAndPath("claudecraft", path);
        //?} else
        //return new Identifier("claudecraft", path);
    }

    static void pixel(NativeImage image, int x, int y, int argb) {
        //? if >=1.21.2 {
        image.setPixel(x, y, argb);
        //?} else
        //image.setPixelRGBA(x, y, swap(argb));
    }

    static int pixel(NativeImage image, int x, int y) {
        //? if >=1.21.2 {
        return image.getPixel(x, y);
        //?} else
        //return swap(image.getPixelRGBA(x, y));
    }

    /** Red and blue the other way round. */
    private static int swap(int color) {
        return color & 0xFF00FF00 | color >> 16 & 0xFF | (color & 0xFF) << 16;
    }

    // --- saved data ---

    static CompoundTag read(Path file) throws IOException {
        //? if >=1.20.3 {
        return NbtIo.readCompressed(file, NbtAccounter.unlimitedHeap());
        //?} else
        //return NbtIo.readCompressed(file.toFile());
    }

    /** Empty when it is missing. */
    static CompoundTag tag(CompoundTag from, String name) {
        //? if >=1.21.5 {
        return from.getCompoundOrEmpty(name);
        //?} else
        //return from.getCompound(name);
    }

    static ListTag list(CompoundTag from, String name) {
        //? if >=1.21.5 {
        return from.getListOrEmpty(name);
        //?} else
        //return from.getList(name, Tag.TAG_COMPOUND);
    }

    static CompoundTag tag(ListTag from, int i) {
        //? if >=1.21.5 {
        return from.getCompoundOrEmpty(i);
        //?} else
        //return from.getCompound(i);
    }

    static int integer(CompoundTag from, String name) {
        //? if >=1.21.5 {
        return from.getIntOr(name, 0);
        //?} else
        //return from.getInt(name);
    }

    static String string(CompoundTag from, String name) {
        //? if >=1.21.5 {
        return from.getStringOr(name, "");
        //?} else
        //return from.getString(name);
    }

    /** Empty when it is missing. */
    static long[] longs(CompoundTag from, String name) {
        //? if >=1.21.5 {
        return from.getLongArray(name).orElse(new long[0]);
        //?} else
        //return from.getLongArray(name);
    }

    static Set<String> names(CompoundTag from) {
        //? if >=1.21.5 {
        return from.keySet();
        //?} else
        //return from.getAllKeys();
    }

    // --- looks of the blocks ---

    /** One face of a block model: four corners, x y z in blocks and u v in the atlas. */
    record Quad(float[] xyz, float[] uv, TextureAtlasSprite sprite, int tint, boolean shade, int side) {}

    interface Quads {
        /** @param side the side of the block it disappears with, as in Direction; 6 = none */
        void add(int side, Quad quad);
    }

    /** The block state that this text describes, such as "oak_stairs[facing=east]". */
    static BlockState block(String state) throws CommandSyntaxException {
        //? if >=1.21.2 {
        return BlockStateParser.parseForBlock(BuiltInRegistries.BLOCK, state, false).blockState();
        //?} else
        //return BlockStateParser.parseForBlock(BuiltInRegistries.BLOCK.asLookup(), state, false).blockState();
    }

    static boolean full(BlockState s) {
        //? if >=1.21.2 {
        return s.isSolidRender();
        //?} else
        //return s.isSolidRender(net.minecraft.world.level.EmptyBlockGetter.INSTANCE, net.minecraft.core.BlockPos.ZERO);
    }

    static void quads(BlockState s, Quads out) {
        //? if >=26.1 {
        /*List<BlockStateModelPart> parts = new ArrayList<>();
        Minecraft.getInstance().getModelManager().getBlockStateModelSet().get(s).collectParts(RandomSource.create(42), parts);
        *///?} else {
        var model = Minecraft.getInstance().getModelManager().getBlockModelShaper().getBlockModel(s);
        //? if >=1.21.5
        List<BlockModelPart> parts = model.collectParts(RandomSource.create(42));
        //?}
        for (int side = 0; side < 7; side++) {
            Direction d = side == 6 ? null : Direction.values()[side];
            //? if >=1.21.5 {
            for (var part : parts) for (BakedQuad q : part.getQuads(d)) out.add(side, quad(q));
            //?} else
            //for (BakedQuad q : model.getQuads(s, d, RandomSource.create(42))) out.add(side, quad(q));
        }
    }

    private static Quad quad(BakedQuad q) {
        float[] xyz = new float[12], uv = new float[8];
        //? if >=1.21.11 {
        for (int i = 0; i < 4; i++) {
            xyz[3 * i] = q.position(i).x();
            xyz[3 * i + 1] = q.position(i).y();
            xyz[3 * i + 2] = q.position(i).z();
            long packed = q.packedUV(i);
            uv[2 * i] = UVPair.unpackU(packed);
            uv[2 * i + 1] = UVPair.unpackV(packed);
        }
        //?} else if >=1.21.5 {
        /*unpack(q.vertices(), xyz, uv);
        *///?} else
        //unpack(q.getVertices(), xyz, uv);
        //? if >=26.3 {
        /*var m = q.materialInfo();
        // The game now names the side whose light the face takes, when it is not its own: "up" for the faces that are not shaded.
        return new Quad(xyz, uv, m.sprite(), m.tintIndex(), true, (m.shadeDirectionOverride() == null ? q.direction() : m.shadeDirectionOverride()).ordinal());
        *///?} else if >=26.1 {
        /*var m = q.materialInfo();
        return new Quad(xyz, uv, m.sprite(), m.tintIndex(), m.shade(), q.direction().ordinal());
        *///?} else if >=1.21.5 {
        return new Quad(xyz, uv, q.sprite(), q.tintIndex(), q.shade(), q.direction().ordinal());
        //?} else
        //return new Quad(xyz, uv, q.getSprite(), q.getTintIndex(), q.isShade(), q.getDirection().ordinal());
    }

    //? if <1.21.11 {
    /*// Eight numbers per corner: x, y, z, color, u, v, light, normal.
    private static void unpack(int[] v, float[] xyz, float[] uv) {
        for (int i = 0; i < 4; i++) {
            for (int k = 0; k < 3; k++) xyz[3 * i + k] = Float.intBitsToFloat(v[8 * i + k]);
            for (int k = 0; k < 2; k++) uv[2 * i + k] = Float.intBitsToFloat(v[8 * i + 4 + k]);
        }
    }
    *///?}

    static TextureAtlasSprite particle(BlockState s) {
        //? if >=26.1 {
        /*return Minecraft.getInstance().getModelManager().getBlockStateModelSet().getParticleMaterial(s).sprite();
        *///?} else
        return Minecraft.getInstance().getModelManager().getBlockModelShaper().getParticleIcon(s);
    }

    /** What biome-colored faces look like away from any biome. */
    static int tint(BlockState s, int index) {
        //? if >=26.1 {
        /*var source = Minecraft.getInstance().getBlockColors().getTintSource(s, index);
        return source == null ? -1 : source.color(s);
        *///?} else
        return Minecraft.getInstance().getBlockColors().getColor(s, null, null, index);
    }

    static NativeImage image(TextureAtlasSprite sprite) {
        return ((SpriteAccessor) sprite.contents()).aibuilder$image();
    }
}
