package claudecraft.mixin;

import claudecraft.Popup;
import net.minecraft.class_11908;
import net.minecraft.class_309;
import net.minecraft.class_310;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** class_309 receives the keyboard. */
@Mixin(class_309.class)
abstract class KeyMixin {
    private static final int PRESSED = 1, J = 74;

    @Inject(method = "method_1466", at = @At("HEAD"))
    private void claudecraft$key(long window, int action, class_11908 key, CallbackInfo ci) {
        class_310 game = class_310.method_1551();
        if (action == PRESSED && key.comp_4795() == J && game.method_18854() && game.field_1755 == null) Popup.next();
    }
}
