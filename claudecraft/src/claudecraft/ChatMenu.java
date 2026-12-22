package claudecraft;

import net.minecraft.class_304;
import net.minecraft.class_310;

/** The key that opens the chat menu. Called by the mixins. */
public final class ChatMenu {
    /**
     * Listed in Options, Controls, Key Binds. Its name is shown as it is: Fabric Loader alone does not load the translations of a mod.
     * It is also the name saved in options.txt, so it must not change.
     */
    public static final class_304 KEY = new class_304("Claude chat menu", 74 /* J */, class_304.class_11900.field_62556);

    /** Opened on the next tick: a command closes the screen it was typed in just after running. */
    private static boolean wanted;

    private ChatMenu() {}

    static void open() {
        wanted = true;
    }

    public static void tick() {
        class_310 mc = class_310.method_1551();
        boolean pressed = false;
        while (KEY.method_1436()) pressed = true;
        if (mc.field_1724 == null) {
            wanted = false;
            return;
        }
        if (!wanted && !(pressed && mc.field_1755 == null)) return;
        wanted = false;
        if (!(mc.field_1755 instanceof ChatScreen)) mc.method_1507(new ChatScreen());
    }
}
