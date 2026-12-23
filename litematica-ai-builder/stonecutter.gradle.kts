// The version the files of src are written for. Do not commit another one: gradlew "Reset active project" puts it back.
stonecutter active "1.21.11"

stonecutter parameters {
    // Classes and methods that Mojang only renamed. The rest is in Game, Canvas, Window, Texture and the mixins.
    replacements {
        string(current.parsed < "1.21.11") {
            replace("Identifier", "ResourceLocation")
        }
        string(current.parsed < "1.21.11") {
            replace(".identifier()", ".location()")
        }
        string(current.parsed >= "26.1") {
            replace("GuiGraphics", "GuiGraphicsExtractor")
        }
        string(current.parsed >= "26.1") {
            replace("void render(", "void extractRenderState(")
        }
        string(current.parsed >= "26.1") {
            replace("super.render(", "super.extractRenderState(")
        }
        string(current.parsed >= "26.1") {
            replace("gui.drawString(", "gui.text(")
        }
    }
}
