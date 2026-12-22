package claudecraft.mixin;

import claudecraft.ChatMenu;
import net.minecraft.class_304;
import net.minecraft.class_315;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Mutable;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.Arrays;

/** class_315 holds the options. The key joins the list before the options are read, so that the player's choice is kept. */
@Mixin(class_315.class)
abstract class KeyMixin {
    @Mutable
    @Final
    @Shadow
    public class_304[] field_1839;

    @Inject(method = "method_1636", at = @At("HEAD"))
    private void claudecraft$addKey(CallbackInfo ci) {
        if (Arrays.asList(field_1839).contains(ChatMenu.KEY)) return;
        field_1839 = Arrays.copyOf(field_1839, field_1839.length + 1);
        field_1839[field_1839.length - 1] = ChatMenu.KEY;
    }
}
