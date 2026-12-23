package aibuilder;

import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.network.chat.Component;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;

/** One preview in large. Drag to turn, right-drag to move, wheel to zoom. */
final class ViewScreen extends Window {
    private static final int TOP = 24, BOTTOM = 28;

    private final Screen parent;
    private final Picture picture;
    private final String title;
    private final Preview preview;
    private Button create;

    ViewScreen(Screen parent, Picture picture, String title, Preview preview) {
        super(Component.literal(title));
        this.parent = parent;
        this.picture = picture;
        this.title = title;
        this.preview = preview;
    }

    @Override
    protected void init() {
        int y = height - 24, x = 6;
        create = null;
        if (preview != null && preview.usable()) {
            create = addRenderableWidget(Button.builder(Component.literal(preview.action()), b -> {
                AiBuilder.accept(preview);
                onClose();
            }).bounds(x, y, 120, 20).build());
            x += 124;
        }
        if (picture.turns()) {
            String[] names = {"Front", "Side", "Top", "Reset"};
            Model.Camera[] looks = {new Model.Camera(0, 0, 1, 0, 0), new Model.Camera(90, 0, 1, 0, 0), new Model.Camera(0, 90, 1, 0, 0), Model.Camera.START};
            for (int i = 0; i < 4; i++) {
                Model.Camera c = looks[i];
                addRenderableWidget(Button.builder(Component.literal(names[i]), b -> picture.look(c)).bounds(x, y, 40, 20).build());
                x += 43;
            }
        }
        addRenderableWidget(Button.builder(Component.literal("Back"), b -> onClose()).bounds(width - 56, y, 50, 20).build());
    }

    @Override
    void draw(Canvas g, int mouseX, int mouseY) {
        if (create != null) create.active = !preview.created && !AiBuilder.busy();
        g.text(font, title, 8, 8, 0xFFFFFFFF);
        String size = preview == null ? "" : preview.dimensions();
        g.text(font, size, width - 8 - font.width(size), 8, 0xFFB8BEC8);
        int w = width - 12, h = height - TOP - BOTTOM;
        if (picture.turns()) picture.draw(g, 6, TOP, w, h);
        else {
            int ph = picture.height(w, h), pw = picture.width(w, ph);
            picture.draw(g, (width - pw) / 2, TOP + (h - ph) / 2, pw, ph);
        }
    }

    @Override
    boolean dragged(int button, double dx, double dy) {
        if (isDragging() || !picture.turns()) return false; // isDragging: the click was on a button
        if (button == InputConstants.MOUSE_BUTTON_LEFT) picture.turn(dx, dy);
        else picture.pan(dx / width, dy / (height - TOP - BOTTOM));
        return true;
    }

    @Override
    boolean scrolled(double x, double y, double notches) {
        if (picture.turns()) picture.zoom(notches);
        return true;
    }

    @Override
    public void onClose() {
        Game.open(parent);
    }

    @Override
    public void removed() {
        picture.release();
    }
}
