package aibuilder.mixin;

import aibuilder.ChatMenu;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Twenty times per second. */
@Mixin(Minecraft.class)
abstract class TickMixin {
    @Inject(method = "tick", at = @At("TAIL"))
    private void aibuilder$tick(CallbackInfo ci) {
        ChatMenu.tick();
    }
}
