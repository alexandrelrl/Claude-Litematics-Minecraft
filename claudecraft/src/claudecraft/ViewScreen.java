package claudecraft;

import net.minecraft.class_11909;
import net.minecraft.class_2561;
import net.minecraft.class_310;
import net.minecraft.class_332;
import net.minecraft.class_4185;
import net.minecraft.class_437;

/** One preview in large. Drag to turn, right-drag to move, wheel to zoom. */
final class ViewScreen extends class_437 {
    private static final int TOP = 24, BOTTOM = 28;

    private final class_437 parent;
    private final Picture picture;
    private final String title;
    private final Preview preview;
    private class_4185 create;

    ViewScreen(class_437 parent, Picture picture, String title, Preview preview) {
        super(class_2561.method_43470(title));
        this.parent = parent;
        this.picture = picture;
        this.title = title;
        this.preview = preview;
    }

    @Override
    protected void method_25426() { // init
        int y = field_22790 - 24, x = 6;
        create = null;
        if (preview != null && preview.usable()) {
            create = method_37063(class_4185.method_46430(class_2561.method_43470(preview.action()), b -> {
                ClaudeCraft.accept(preview);
                method_25419();
            }).method_46434(x, y, 120, 20).method_46431());
            x += 124;
        }
        if (picture.turns()) {
            String[] names = {"Front", "Side", "Top", "Reset"};
            Model.Camera[] looks = {new Model.Camera(0, 0, 1, 0, 0), new Model.Camera(90, 0, 1, 0, 0), new Model.Camera(0, 90, 1, 0, 0), Model.Camera.START};
            for (int i = 0; i < 4; i++) {
                Model.Camera c = looks[i];
                method_37063(class_4185.method_46430(class_2561.method_43470(names[i]), b -> picture.look(c)).method_46434(x, y, 40, 20).method_46431());
                x += 43;
            }
        }
        method_37063(class_4185.method_46430(class_2561.method_43470("Back"), b -> method_25419()).method_46434(field_22789 - 56, y, 50, 20).method_46431());
    }

    @Override
    public void method_25394(class_332 g, int mouseX, int mouseY, float delta) { // render
        if (create != null) create.field_22763 = !preview.created && !ClaudeCraft.busy();
        g.method_25303(field_22793, title, 8, 8, 0xFFFFFFFF);
        String size = preview == null ? "" : preview.dimensions();
        g.method_25303(field_22793, size, field_22789 - 8 - field_22793.method_1727(size), 8, 0xFFB8BEC8);
        int w = field_22789 - 12, h = field_22790 - TOP - BOTTOM;
        if (picture.turns()) picture.draw(g, 6, TOP, w, h);
        else {
            int ph = picture.height(w, h), pw = picture.width(w, ph);
            picture.draw(g, (field_22789 - pw) / 2, TOP + (h - ph) / 2, pw, ph);
        }
        super.method_25394(g, mouseX, mouseY, delta);
    }

    @Override
    public boolean method_25403(class_11909 click, double dx, double dy) { // mouseDragged
        if (super.method_25403(click, dx, dy)) return true;
        if (!picture.turns()) return false;
        if (click.method_74245() == 0) picture.turn(dx, dy);
        else picture.pan(dx / field_22789, dy / (field_22790 - TOP - BOTTOM));
        return true;
    }

    @Override
    public boolean method_25401(double x, double y, double horizontal, double vertical) { // mouseScrolled
        if (picture.turns()) picture.zoom(vertical);
        return true;
    }

    @Override
    public void method_25419() { // close
        class_310.method_1551().method_1507(parent);
    }

    @Override
    public void method_25432() { // removed
        picture.release();
    }

    @Override
    public boolean method_25421() { // the game goes on behind
        return false;
    }
}
