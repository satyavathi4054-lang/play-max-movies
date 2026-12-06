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

# Inflate PlayerView from XML so Media3 reads surface_type during construction.
layout_dir = root / "app/src/main/res/layout"
layout_dir.mkdir(parents=True, exist_ok=True)
(layout_dir / "playmax_media3_player_view.xml").write_text('''<?xml version="1.0" encoding="utf-8"?>
<androidx.media3.ui.PlayerView xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/playmax_media3_player"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    app:surface_type="texture_view"
    app:use_controller="false"
    app:resize_mode="fit" />
''', encoding="utf-8")

text = text.replace(
    "import android.net.Uri",
    "import android.net.Uri\nimport android.view.LayoutInflater\nimport android.widget.FrameLayout\nimport androidx.media3.common.Player\nimport androidx.media3.ui.CaptionStyleCompat\nimport android.graphics.Color\nimport android.graphics.Typeface",
    1,
)
old = """class Media3VideoLayout(context: Context) : PlayerView(context) {
    init { useController = false }
}"""
new = """class Media3VideoLayout(context: Context) : FrameLayout(context) {
    private val playerView: PlayerView
    init {
        LayoutInflater.from(context).inflate(R.layout.playmax_media3_player_view, this, true)
        playerView = findViewById(R.id.playmax_media3_player)
        playerView.useController = false

        // Force the app's Netflix-like caption style instead of allowing
        // embedded subtitle files to restore their own black box/font styling.
        playerView.subtitleView?.apply {
            setApplyEmbeddedStyles(false)
            setApplyEmbeddedFontSizes(false)
            setStyle(
                CaptionStyleCompat(
                    Color.WHITE,
                    Color.TRANSPARENT,
                    Color.TRANSPARENT,
                    CaptionStyleCompat.EDGE_TYPE_DROP_SHADOW,
                    Color.BLACK,
                    Typeface.create("sans-serif-medium", Typeface.BOLD)
                )
            )
            setBottomPaddingFraction(0.17f)
            setFractionalTextSize(0.052f)
        }
    }
    var player: Player?
        get() = playerView.player
        set(value) { playerView.player = value }
    var useController: Boolean
        get() = playerView.useController
        set(value) { playerView.useController = value }
    fun setResizeMode(mode: Int) { playerView.resizeMode = mode }
}"""
if old not in text:
    raise SystemExit("Media3VideoLayout block missing; refusing unsafe patch")
text = text.replace(old, new, 1)

if "androidx.media3.exoplayer.ExoPlayer" not in text:
    raise SystemExit("Expected AndroidX Media3 ExoPlayer implementation not found")
if "org.videolan" in text.lower() or "libvlc" in text.lower():
    raise SystemExit("LibVLC reference detected in Media3 facade")

facade.write_text(text, encoding="utf-8")
print("Media3 ExoPlayer caption styling now overrides embedded subtitle styles.")
