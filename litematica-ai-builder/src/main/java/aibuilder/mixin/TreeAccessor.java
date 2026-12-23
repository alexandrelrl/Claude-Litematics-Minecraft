package aibuilder.mixin;

//? if >=26.4 {
/*import com.mojang.brigadier.CommandDispatcher;
import net.minecraft.commands.CommandBox;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/^* Only in the versions that have it, see build.gradle.kts. ^/
@Mixin(CommandBox.class)
public interface TreeAccessor {
    @Accessor("dispatcher")
    CommandDispatcher<?> aibuilder$dispatcher();
}
*///?}
