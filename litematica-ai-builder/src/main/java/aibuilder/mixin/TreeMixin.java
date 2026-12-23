package aibuilder.mixin;

import aibuilder.AiBuilder;
//? if >=26.4 {
/*import net.minecraft.client.multiplayer.ClientCommonPacketListenerImpl;
import net.minecraft.commands.SuggestionBox;
*///?} else {
import com.mojang.brigadier.CommandDispatcher;
import net.minecraft.client.multiplayer.ClientPacketListener;
import net.minecraft.client.multiplayer.ClientSuggestionProvider;
//?}
import net.minecraft.network.protocol.game.ClientboundCommandsPacket;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** The commands that the server announces: /claude joins them, so that the chat completes it. */
//? if >=26.4 {
/*@Mixin(ClientCommonPacketListenerImpl.class)
abstract class TreeMixin {
    @Shadow
    protected SuggestionBox commandSuggestions;

    @Inject(method = "handleCommands", at = @At("TAIL"))
    private void aibuilder$addToTree(ClientboundCommandsPacket packet, CallbackInfo ci) {
        AiBuilder.addToTree(((TreeAccessor) commandSuggestions).aibuilder$dispatcher());
    }
}
*///?} else {
@Mixin(ClientPacketListener.class)
abstract class TreeMixin {
    @Shadow
    private CommandDispatcher</*? if >=1.21.6 {*/ClientSuggestionProvider/*?} else {*//*net.minecraft.commands.SharedSuggestionProvider*//*?}*/> commands;

    @Inject(method = "handleCommands", at = @At("TAIL"))
    private void aibuilder$addToTree(ClientboundCommandsPacket packet, CallbackInfo ci) {
        AiBuilder.addToTree(this.commands);
    }
}
//?}
