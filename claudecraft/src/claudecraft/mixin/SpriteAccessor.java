package claudecraft.mixin;

import net.minecraft.class_1011;
import net.minecraft.class_7764;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** class_7764 is the content of a block texture; the 3D previews need its pixels. */
@Mixin(class_7764.class)
public interface SpriteAccessor {
    @Accessor("field_40539")
    class_1011 claudecraft$image();
}
