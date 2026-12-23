package aibuilder.mixin;

import aibuilder.Canvas;
import aibuilder.Popup;
//? if >=26.2 {
/*import net.minecraft.client.gui.Hud;
*///?} else
import net.minecraft.client.gui.Gui;
import net.minecraft.client.gui.GuiGraphics;
//? if >=1.21 <26.4
import net.minecraft.client.DeltaTracker;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** What is on the screen during the game. */
@Mixin(/*? if >=26.2 {*//*Hud*//*?} else {*/Gui/*?}*/.class)
abstract class HudMixin {
    @Inject(method = /*? if >=26.1 {*//*"extractRenderState"*//*?} else {*/"render"/*?}*/, at = @At("TAIL"))
    private void aibuilder$popup(GuiGraphics graphics, /*? if <1.21 {*//*float ticks, *//*?} else if <26.4 {*/DeltaTracker ticks, /*?}*/CallbackInfo ci) {
        Popup.draw(new Canvas(graphics));
    }
}
