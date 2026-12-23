package aibuilder.mixin;

import com.mojang.blaze3d.platform.NativeImage;
import net.minecraft.client.renderer.texture.SpriteContents;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** The 3D previews need the pixels of the block textures. */
@Mixin(SpriteContents.class)
public interface SpriteAccessor {
    @Accessor("originalImage")
    NativeImage aibuilder$image();
}
