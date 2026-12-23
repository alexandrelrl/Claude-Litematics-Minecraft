package claudecraft.mixin;

import claudecraft.Popup;
import net.minecraft.class_329;
import net.minecraft.class_332;
import net.minecraft.class_9779;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** class_329 draws what is on the screen during the game. */
@Mixin(class_329.class)
abstract class HudMixin {
    @Inject(method = "method_1753", at = @At("TAIL"))
    private void claudecraft$popup(class_332 graphics, class_9779 ticks, CallbackInfo ci) {
        Popup.draw(graphics);
    }
}
