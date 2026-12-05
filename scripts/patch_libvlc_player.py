#!/usr/bin/env python3
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
facade = root / "app/src/main/java/com/playmax/movies/Media3PlaybackFacade.kt"
text = facade.read_text(encoding="utf-8")

# Keep ExoPlayer's explicit track-selection methods, but give Kotlin property
# setters distinct JVM names so they do not collide during compilation.
for prop, value_type, jvm_name in (
    ("rate", "Float", "setRateProperty"),
    ("audioTrack", "Int", "setAudioTrackProperty"),
    ("spuTrack", "Int", "setSpuTrackProperty"),
):
    annotation = f'    @set:JvmName("{jvm_name}")\n'
    declaration = f"    var {prop}: {value_type}"
    if declaration not in text:
        raise SystemExit(f"Media3 {prop} property declaration missing")
    if annotation.strip() not in text:
        text = text.replace(declaration, annotation + declaration, 1)

# Replace PlayerView/SurfaceView with a TextureView-backed native layer.
# SurfaceView can sit above sibling Android controls and swallow the centered Play button.
text = text.replace("import androidx.media3.ui.PlayerView\n", "")
text = text.replace("import androidx.media3.ui.AspectRatioFrameLayout\n", "import android.view.TextureView\nimport android.widget.FrameLayout\nimport androidx.media3.ui.SubtitleView\n")
old_view = """class Media3VideoLayout(context: Context) : PlayerView(context) {
    init { useController = false }
}"""
new_view = """class Media3VideoLayout(context: Context) : FrameLayout(context) {
    private val textureView = TextureView(context)
    private val subtitleView = SubtitleView(context)
    var player: ExoPlayer? = null
        set(value) {
            field?.clearVideoTextureView(textureView)
            field?.removeListener(subtitleListener)
            field = value
            value?.setVideoTextureView(textureView)
            value?.addListener(subtitleListener)
        }

    private val subtitleListener = object : androidx.media3.common.Player.Listener {
        override fun onCues(cueGroup: androidx.media3.common.text.CueGroup) {
            subtitleView.setCues(cueGroup.cues)
        }
    }

    init {
        addView(textureView, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT
        ))
        addView(subtitleView, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT
        ))
        subtitleView.setBottomPaddingFraction(0.08f)
    }

    fun setResizeMode(@Suppress("UNUSED_PARAMETER") mode: Int) {
        // TextureView follows the video bounds; overlay controls remain touchable.
    }
}"""
if old_view not in text:
    raise SystemExit("Expected Media3VideoLayout PlayerView block missing")
text = text.replace(old_view, new_view, 1)
text = text.replace("AspectRatioFrameLayout.RESIZE_MODE_ZOOM else AspectRatioFrameLayout.RESIZE_MODE_FIT", "0 else 0")

if "androidx.media3.exoplayer.ExoPlayer" not in text:
    raise SystemExit("Expected AndroidX Media3 ExoPlayer implementation not found")
if "org.videolan" in text.lower() or "libvlc" in text.lower():
    raise SystemExit("LibVLC reference detected in Media3 facade")

facade.write_text(text, encoding="utf-8")
print("Media3 ExoPlayer Kotlin track-setter signature clash fixed.")
