package aibuilder.mixin;

import aibuilder.ChatMenu;
import net.minecraft.class_310;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** class_310 is the client. */
@Mixin(class_310.class)
abstract class TickMixin {
    @Inject(method = "method_1574", at = @At("TAIL"))
    private void aibuilder$tick(CallbackInfo ci) {
        ChatMenu.tick();
    }
}
