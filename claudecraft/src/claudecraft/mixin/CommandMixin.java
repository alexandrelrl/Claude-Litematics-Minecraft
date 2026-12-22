package claudecraft.mixin;

import claudecraft.ClaudeCraft;
import com.mojang.brigadier.CommandDispatcher;
import net.minecraft.class_2641;
import net.minecraft.class_310;
import net.minecraft.class_437;
import net.minecraft.class_634;
import net.minecraft.class_637;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** class_634 is the client's network handler. */
@Mixin(class_634.class)
abstract class CommandMixin {
    @Shadow
    private CommandDispatcher<class_637> field_3696;

    /** Command typed in the chat. */
    @Inject(method = "method_45730", at = @At("HEAD"), cancellable = true)
    private void claudecraft$intercept(String command, CallbackInfo ci) {
        if (ClaudeCraft.onCommand(command)) ci.cancel();
    }

    /** Command run by clicking on a chat message; the screen is what vanilla would show next. */
    @Inject(method = "method_71927", at = @At("HEAD"), cancellable = true)
    private void claudecraft$interceptClick(String command, class_437 next, CallbackInfo ci) {
        if (ClaudeCraft.onCommand(command.startsWith("/") ? command.substring(1) : command)) {
            class_310.method_1551().method_1507(next);
            ci.cancel();
        }
    }

    /** Command tree received from the server. */
    @Inject(method = "method_11145", at = @At("TAIL"))
    private void claudecraft$addToTree(class_2641 packet, CallbackInfo ci) {
        ClaudeCraft.addToTree(this.field_3696);
    }
}
