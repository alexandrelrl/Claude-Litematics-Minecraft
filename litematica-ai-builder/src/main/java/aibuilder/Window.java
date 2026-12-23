package aibuilder;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
//? if >=1.21.9 {
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
//?}
import net.minecraft.network.chat.Component;

/** A screen of the mod. The game changes the shape of these methods with its versions: the screens only fill in the ones declared here. */
abstract class Window extends Screen {
    Window(Component title) {
        super(title);
    }

    /** What is behind the buttons. */
    abstract void draw(Canvas g, int mouseX, int mouseY);

    /** A click that no button took. */
    boolean clicked(double x, double y, int button) {
        return false;
    }

    /** Asked before the buttons, like the three below. @return whether it was used */
    boolean dragged(int button, double dx, double dy) {
        return false;
    }

    boolean released() {
        return false;
    }

    boolean scrolled(double x, double y, double notches) {
        return false;
    }

    boolean pressed(int key, boolean shift) {
        return false;
    }

    @Override
    public boolean isPauseScreen() { // the game goes on behind
        return false;
    }

    //? if >=26.4 {
    /*@Override
    public void extractRenderState(GuiGraphics graphics) {
        var mouse = minecraft.mouseHandler;
        Canvas g = new Canvas(graphics);
        draw(g, (int) mouse.getScaledXPos(minecraft.getWindow()), (int) mouse.getScaledYPos(minecraft.getWindow()));
        super.extractRenderState(graphics);
        g.finish();
    }
    *///?} else if >=1.21.6 {
    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        Canvas g = new Canvas(graphics);
        draw(g, mouseX, mouseY);
        super.render(graphics, mouseX, mouseY, delta);
        g.finish();
    }
    //?} else if >=1.20.2 {
    /*private boolean behind;

    // Here the game draws the background with the buttons, which would cover the drawing: it is drawn first instead.
    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        renderBackground(graphics, mouseX, mouseY, delta);
        Canvas g = new Canvas(graphics);
        draw(g, mouseX, mouseY);
        behind = true;
        super.render(graphics, mouseX, mouseY, delta);
        behind = false;
        g.finish();
    }

    @Override
    public void renderBackground(GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        if (!behind) super.renderBackground(graphics, mouseX, mouseY, delta);
    }
    *///?} else {
    /*@Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        renderBackground(graphics);
        Canvas g = new Canvas(graphics);
        draw(g, mouseX, mouseY);
        super.render(graphics, mouseX, mouseY, delta);
        g.finish();
    }
    *///?}

    //? if >=1.21.9 {
    @Override
    public boolean mouseClicked(MouseButtonEvent click, boolean twice) {
        return super.mouseClicked(click, twice) || clicked(click.x(), click.y(), click.button());
    }

    @Override
    public boolean mouseDragged(MouseButtonEvent click, double dx, double dy) {
        return dragged(click.button(), dx, dy) || super.mouseDragged(click, dx, dy);
    }

    @Override
    public boolean mouseReleased(MouseButtonEvent click) {
        return released() || super.mouseReleased(click);
    }

    @Override
    public boolean keyPressed(KeyEvent key) {
        return pressed(key.key(), key.hasShiftDown()) || super.keyPressed(key);
    }
    //?} else {
    /*@Override
    public boolean mouseClicked(double x, double y, int button) {
        return super.mouseClicked(x, y, button) || clicked(x, y, button);
    }

    @Override
    public boolean mouseDragged(double x, double y, int button, double dx, double dy) {
        return dragged(button, dx, dy) || super.mouseDragged(x, y, button, dx, dy);
    }

    @Override
    public boolean mouseReleased(double x, double y, int button) {
        return released() || super.mouseReleased(x, y, button);
    }

    @Override
    public boolean keyPressed(int key, int scan, int modifiers) {
        return pressed(key, hasShiftDown()) || super.keyPressed(key, scan, modifiers);
    }
    *///?}

    //? if >=1.20.2 {
    @Override
    public boolean mouseScrolled(double x, double y, double horizontal, double vertical) {
        return scrolled(x, y, vertical) || super.mouseScrolled(x, y, horizontal, vertical);
    }
    //?} else {
    /*@Override
    public boolean mouseScrolled(double x, double y, double notches) {
        return scrolled(x, y, notches) || super.mouseScrolled(x, y, notches);
    }
    *///?}
}
