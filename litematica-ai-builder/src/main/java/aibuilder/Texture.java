package aibuilder;

import com.mojang.blaze3d.platform.NativeImage;
import net.minecraft.client.Minecraft;
//? if >=26.4 {
/*import net.minecraft.client.renderer.texture.ExternalTextureProvider;
import net.minecraft.client.renderer.texture.TextureResources;
*///?} else
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.resources.Identifier;

/** A picture that the game can draw and that can be changed. Game's thread only. */
final class Texture {
    private static int next;

    final int width, height;
    final Identifier id;
    private final NativeImage image;
    //? if >=26.4 {
    /*private TextureResources texture;
    *///?} else
    private final DynamicTexture texture;

    Texture(int width, int height) {
        this.width = width;
        this.height = height;
        image = new NativeImage(width, height, false);
        id = Game.id("picture/" + next++);
        //? if >=26.4 {
        //?} else {
        //? if >=1.21.5 {
        texture = new DynamicTexture(() -> "Litematica AI Builder picture", image);
        //?} else
        //texture = new DynamicTexture(image);
        Minecraft.getInstance().getTextureManager().register(id, texture);
        //?}
    }

    void show(int[] argb) {
        for (int y = 0, i = 0; y < height; y++) for (int x = 0; x < width; x++) Game.pixel(image, x, y, argb[i++]);
        //? if >=26.4 {
        /*TextureResources before = texture;
        texture = TextureResources.from2dImage(() -> "Litematica AI Builder picture", image);
        Minecraft.getInstance().getTextureManager().registerProvider(id, new ExternalTextureProvider(texture));
        if (before != null) before.close();
        *///?} else
        texture.upload();
    }

    void close() {
        Minecraft.getInstance().getTextureManager().release(id);
        //? if >=26.4 {
        /*if (texture != null) texture.close(); // the game does not close the textures of others
        image.close();
        *///?}
    }
}
