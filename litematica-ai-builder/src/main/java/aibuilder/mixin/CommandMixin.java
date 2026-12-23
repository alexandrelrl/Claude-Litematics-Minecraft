package aibuilder.mixin;

import aibuilder.AiBuilder;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.multiplayer.ClientPacketListener;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** The commands leaving the game. */
@Mixin(ClientPacketListener.class)
abstract class CommandMixin {
    /** Command typed in the chat. */
    @Inject(method = "sendCommand", at = @At("HEAD"), cancellable = true)
    private void aibuilder$intercept(String command, CallbackInfo ci) {
        if (AiBuilder.onCommand(command)) ci.cancel();
    }

    //? if >=1.21.6 {
    /** Command run by clicking on a chat message; the screen is what vanilla would show next. */
    @Inject(method = "sendUnattendedCommand", at = @At("HEAD"), cancellable = true)
    private void aibuilder$interceptClick(String command, Screen next, CallbackInfo ci) {
        if (AiBuilder.onCommand(command.startsWith("/") ? command.substring(1) : command)) {
            aibuilder.Game.open(next);
            ci.cancel();
        }
    }
    //?} else {
    /*/^* Command run by clicking on a chat message. ^/
    @Inject(method = "sendUnsignedCommand", at = @At("HEAD"), cancellable = true)
    private void aibuilder$interceptClick(String command, CallbackInfoReturnable<Boolean> cir) {
        if (AiBuilder.onCommand(command)) cir.setReturnValue(true);
    }
    *///?}
}
