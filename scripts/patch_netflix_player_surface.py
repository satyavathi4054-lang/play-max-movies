#!/usr/bin/env python3
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
base = root / "app/src/main"
kt = base / "java/com/playmax/movies"
facade = kt / "Media3PlaybackFacade.kt"
activity = kt / "MainActivity.kt"

s = facade.read_text(encoding="utf-8")
s = s.replace(
    "import android.net.Uri\n",
    "import android.net.Uri\nimport android.util.AttributeSet\n"
)
pattern = r"class\s+Media3VideoLayout\s*\(context:\s*Context\)\s*:\s*PlayerView\(context\)\s*\{\s*init\s*\{\s*useController\s*=\s*false\s*\}\s*\}"
new = """class Media3VideoLayout @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : PlayerView(context, attrs) {
    init { useController = false }
}"""
s, count = re.subn(pattern, new, s, count=1)
if count != 1:
    raise SystemExit("Media3VideoLayout declaration did not match after earlier patches")
facade.write_text(s, encoding="utf-8")

res = base / "res/layout"
res.mkdir(parents=True, exist_ok=True)
(res / "playmax_media3_video.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
< com.playmax.movies.Media3VideoLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:id="@+id/playmax_video_surface"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    app:surface_type="texture_view"
    app:resize_mode="fit"
    app:use_controller="false" />
""".replace("< com.", "<com."), encoding="utf-8")

a = activity.read_text(encoding="utf-8")
old = "val video = Media3VideoLayout(this); media3Video = video"
new = """val video = layoutInflater.inflate(
            R.layout.playmax_media3_video, playerOverlay, false
        ) as Media3VideoLayout
        media3Video = video"""
if old not in a:
    raise SystemExit("Media3VideoLayout creation site did not match")
a = a.replace(old, new, 1)

# Netflix-like clean controls: transparent control strip, slim red seek track,
# and a plain white central glyph without a bordered circular button.
a = a.replace(
    "val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x99000000.toInt()) }",
    "val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x66000000.toInt()) }",
    1
)
needle = """        playerSeek = SeekBar(this).also { bar ->
            bar.setOnSeekBarChangeListener"""
replacement = """        playerSeek = SeekBar(this).also { bar ->
            if (android.os.Build.VERSION.SDK_INT >= 21) {
                bar.progressTintList = android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.thumbTintList = android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.progressBackgroundTintList = android.content.res.ColorStateList.valueOf(0x66FFFFFF)
            }
            bar.setOnSeekBarChangeListener"""
if needle not in a:
    raise SystemExit("SeekBar setup did not match")
a = a.replace(needle, replacement, 1)
old_bg = """            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(0x99000000.toInt())
                setStroke(dp(1), 0x66FFFFFF)
            }
            elevation = dp(8).toFloat()"""
new_bg = """            background = null
            elevation = 0f"""
if old_bg not in a:
    raise SystemExit("Center play button background did not match")
a = a.replace(old_bg, new_bg, 1)
a = a.replace(
    "FrameLayout.LayoutParams(dp(64), dp(64), Gravity.CENTER)",
    "FrameLayout.LayoutParams(dp(72), dp(72), Gravity.CENTER)",
    1
)
activity.write_text(a, encoding="utf-8")
print("TextureView surface and Netflix-style player control styling applied.")
