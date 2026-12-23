package aibuilder.mixin;

import com.mojang.blaze3d.platform.InputConstants;
import aibuilder.Popup;
//? if >=1.21.9
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.gui.screens.ChatScreen;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** The mouse is free on the chat screen. */
@Mixin(ChatScreen.class)
abstract class ChatMixin {
    @Inject(method = "mouseClicked", at = @At("HEAD"), cancellable = true)
    //? if >=1.21.9 {
    private void aibuilder$click(MouseButtonEvent click, boolean twice, CallbackInfoReturnable<Boolean> cir) {
        if (click.button() == InputConstants.MOUSE_BUTTON_LEFT && Popup.click(click.x(), click.y())) cir.setReturnValue(true);
    }
    //?} else {
    /*private void aibuilder$click(double x, double y, int button, CallbackInfoReturnable<Boolean> cir) {
        if (button == InputConstants.MOUSE_BUTTON_LEFT && Popup.click(x, y)) cir.setReturnValue(true);
    }
    *///?}
}
