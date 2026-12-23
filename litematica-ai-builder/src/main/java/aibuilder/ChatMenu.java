package aibuilder;

import com.mojang.blaze3d.platform.InputConstants;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;

/** The key that opens the chat menu. Called by the mixins. */
public final class ChatMenu {
    /**
     * Listed in Options, Controls, Key Binds. Its name is shown as it is: Fabric Loader alone does not load the translations of a mod.
     * It is also the name saved in options.txt, so it must not change.
     */
    public static final KeyMapping KEY = Game.key("Claude chat menu", InputConstants.KEY_J);

    /** Opened on the next tick: a command closes the screen it was typed in just after running. */
    private static boolean wanted;

    private ChatMenu() {}

    static void open() {
        wanted = true;
    }

    public static void tick() {
        Minecraft mc = Minecraft.getInstance();
        boolean pressed = false;
        while (KEY.consumeClick()) pressed = true;
        if (mc.player == null) {
            wanted = false;
            return;
        }
        if (!wanted && !(pressed && Game.screen() == null)) return;
        wanted = false;
        if (!(Game.screen() instanceof ChatScreen)) Game.open(new ChatScreen());
    }
}
