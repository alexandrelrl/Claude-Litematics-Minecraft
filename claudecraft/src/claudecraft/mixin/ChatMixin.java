package claudecraft.mixin;

import claudecraft.Popup;
import net.minecraft.class_11909;
import net.minecraft.class_408;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** class_408 is the chat screen: the mouse is free there. */
@Mixin(class_408.class)
abstract class ChatMixin {
    @Inject(method = "method_25402", at = @At("HEAD"), cancellable = true)
    private void claudecraft$click(class_11909 click, boolean twice, CallbackInfoReturnable<Boolean> cir) {
        if (click.method_74245() == 0 && Popup.click(click.comp_4798(), click.comp_4799())) cir.setReturnValue(true);
    }
}
