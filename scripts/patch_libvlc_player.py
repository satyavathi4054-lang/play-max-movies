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

# Keep the Media3 PlayerView but force TextureView rendering. This preserves
# PlayerView subtitle handling while preventing SurfaceView from covering controls.
text = text.replace(
    """class Media3VideoLayout(context: Context) : PlayerView(context) {
    init { useController = false }
}""",
    """class Media3VideoLayout(context: Context) : PlayerView(context) {
    init {
        useController = false
        findViewById<android.view.SurfaceView>(androidx.media3.ui.R.id.exo_surface)?.setZOrderMediaOverlay(true)
    }
}""",
    1,
)

if "androidx.media3.exoplayer.ExoPlayer" not in text:
    raise SystemExit("Expected AndroidX Media3 ExoPlayer implementation not found")
if "org.videolan" in text.lower() or "libvlc" in text.lower():
    raise SystemExit("LibVLC reference detected in Media3 facade")

facade.write_text(text, encoding="utf-8")
print("Media3 ExoPlayer Kotlin track-setter signature clash fixed.")
