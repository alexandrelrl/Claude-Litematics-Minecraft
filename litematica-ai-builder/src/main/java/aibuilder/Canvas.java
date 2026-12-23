package aibuilder;

import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
//? if >=26.4
//import net.minecraft.client.gui.GuiPipeline;
//? if >=1.21.6 <26.4
import net.minecraft.client.renderer.RenderPipelines;
//? if >=1.21.2 <1.21.6
//import net.minecraft.client.renderer.RenderType;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.util.FormattedCharSequence;

/** What the mod draws with. The drawing calls of the game change with its versions: they are all here. */
public final class Canvas {
    private final GuiGraphics gui;
    private Component tip;
    private int tipX, tipY;

    public Canvas(GuiGraphics gui) {
        this.gui = gui;
    }

    int width() {
        return gui.guiWidth();
    }

    int height() {
        return gui.guiHeight();
    }

    void fill(int x0, int y0, int x1, int y1, int color) {
        gui.fill(x0, y0, x1, y1, color);
    }

    void text(Font font, String text, int x, int y, int color) {
        gui.drawString(font, text, x, y, color);
    }

    void text(Font font, FormattedCharSequence text, int x, int y, int color) {
        gui.drawString(font, text, x, y, color);
    }

    void centered(Font font, FormattedCharSequence text, int x, int y, int color) {
        text(font, text, x - font.width(text) / 2, y, color);
    }

    /** A whole texture, stretched. */
    void image(Identifier id, int x, int y, int w, int h, int textureWidth, int textureHeight) {
        //? if >=26.4 {
        /*gui.blit(GuiPipeline.TEXTURED, id, x, y, 0, 0, w, h, textureWidth, textureHeight, textureWidth, textureHeight);
        *///?} else if >=1.21.6 {
        gui.blit(RenderPipelines.GUI_TEXTURED, id, x, y, 0, 0, w, h, textureWidth, textureHeight, textureWidth, textureHeight);
        //?} else if >=1.21.2 {
        /*gui.blit(RenderType::guiTextured, id, x, y, 0, 0, w, h, textureWidth, textureHeight, textureWidth, textureHeight);
        *///?} else
        //gui.blit(id, x, y, w, h, 0, 0, textureWidth, textureHeight, textureWidth, textureHeight);
    }

    void clip(int x0, int y0, int x1, int y1) {
        gui.enableScissor(x0, y0, x1, y1);
    }

    void unclip() {
        gui.disableScissor();
    }

    /** Shown above everything else, once the rest is drawn. */
    void tooltip(Component text, int x, int y) {
        tip = text;
        tipX = x;
        tipY = y;
    }

    void finish() {
        if (tip == null) return;
        Font font = Minecraft.getInstance().font;
        //? if >=1.21.6 {
        gui.setTooltipForNextFrame(font, tip, tipX, tipY);
        //?} else
        //gui.renderTooltip(font, tip, tipX, tipY);
    }
}
