#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
base = root / "app/src/main"
kt = base / "java/com/playmax/movies"
facade = kt / "Media3PlaybackFacade.kt"
activity = kt / "MainActivity.kt"
layout = base / "res/layout/playmax_media3_player_view.xml"

# patch_libvlc_player.py owns the TextureView wrapper. Do not rewrite its
# Media3VideoLayout class or generate a competing PlayerView layout here.
f = facade.read_text(encoding="utf-8")
if "class Media3VideoLayout(context: Context) : FrameLayout(context)" not in f:
    raise SystemExit("Expected FrameLayout Media3VideoLayout from patch_libvlc_player.py")
if not layout.is_file():
    raise SystemExit("TextureView PlayerView layout from patch_libvlc_player.py is missing")
l = layout.read_text(encoding="utf-8")
if 'app:surface_type="texture_view"' not in l:
    raise SystemExit("Media3 PlayerView is not configured for TextureView")

a = activity.read_text(encoding="utf-8")
if "val video = Media3VideoLayout(this); media3Video = video" not in a:
    raise SystemExit("Expected programmatic Media3VideoLayout construction; refusing incompatible inflation")

# Only apply visual control styling. Keep player construction and surface ownership
# exclusively in patch_libvlc_player.py.
def once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    return source.replace(old, new, 1)

a = once(
    a,
    "val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x99000000.toInt()) }",
    "val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x66000000.toInt()) }",
    "control strip styling"
)
a = once(
    a,
    """        playerSeek = SeekBar(this).also { bar ->
            bar.setOnSeekBarChangeListener""",
    """        playerSeek = SeekBar(this).also { bar ->
            if (android.os.Build.VERSION.SDK_INT >= 21) {
                bar.progressTintList = android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.thumbTintList = android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.progressBackgroundTintList = android.content.res.ColorStateList.valueOf(0x66FFFFFF)
            }
            bar.setOnSeekBarChangeListener""",
    "seek bar styling"
)
a = once(
    a,
    """            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(0x99000000.toInt())
                setStroke(dp(1), 0x66FFFFFF)
            }
            elevation = dp(8).toFloat()""",
    """            background = null
            elevation = 0f""",
    "center play button styling"
)
a = once(
    a,
    "FrameLayout.LayoutParams(dp(64), dp(64), Gravity.CENTER)",
    "FrameLayout.LayoutParams(dp(72), dp(72), Gravity.CENTER)",
    "center play button size"
)
activity.write_text(a, encoding="utf-8")
print("Player control styling applied; TextureView surface implementation preserved.")
