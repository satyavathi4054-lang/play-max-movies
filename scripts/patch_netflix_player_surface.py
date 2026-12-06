#!/usr/bin/env python3
from pathlib import Path
import sys
import re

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

# Play Now opens directly in landscape fullscreen; Back closes the player to portrait details.
# Remove an inline fullscreen toggle only when this source variant has one.
# The player itself is launched in landscape from the Play Now action.
fullscreen_toggle = "            row.addView(control(\"⛶\") { togglePlayerFullscreen() })\n"
if fullscreen_toggle in a:
    a = a.replace(fullscreen_toggle, "", 1)
# Remove any native fullscreen/rotation control regardless of label formatting.
a = re.sub(r"^\s*row\.addView\(control\(\"(?:⛶|FULLSCREEN|ROTATE)\"\) \{[^\n]*\}\)\s*\n", "", a, flags=re.M)
# Enter landscape only after the native player overlay is visible and its
# original Movie Details rectangle has been saved. This is the actual Play Now path.
a = once(
    a,
    "        playerOverlay.visibility = View.VISIBLE\n",
    "        playerOverlay.visibility = View.VISIBLE\n        enterPlayerLandscape()\n",
    "launch player in landscape after overlay is shown"
)

# Make landscape entry idempotent: Play Now always enters landscape, never toggles back.
# This also neutralizes any stale JavaScript fullscreen bridge calls.
landscape_method = re.compile(r"    private fun togglePlayerFullscreen\(\) \{.*?\n    \}\n\n    private fun stopInlineMedia3\(\)", re.S)
landscape_replacement = """    private fun enterPlayerLandscape() {
        if (!::playerOverlay.isInitialized || playerOverlay.visibility != View.VISIBLE) return
        if (!playerFullscreen) {
            savedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
            playerFullscreen = true
        }
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
        playerOverlay.layoutParams = FrameLayout.LayoutParams(-1, -1)
        setPlayerFullscreenSystemUi(true)
        playerOverlay.post { remeasureFullscreenPlayerToDisplay() }
        playerOverlay.postDelayed({ remeasureFullscreenPlayerToDisplay() }, 250)
        playerOverlay.postDelayed({ remeasureFullscreenPlayerToDisplay() }, 600)
        playerOverlay.postDelayed({ remeasureFullscreenPlayerToDisplay() }, 1000)
        applyFullscreenVideoSizing()
    }

    // Legacy callers may still invoke this name; it can only enter landscape.
    private fun togglePlayerFullscreen() = enterPlayerLandscape()

    private fun stopInlineMedia3()"""
a, n = landscape_method.subn(landscape_replacement, a, count=1)
if n != 1:
    raise SystemExit(f"landscape-only player method: expected one match, found {n}")

# Remove the fullscreen bridge from JavaScript; rotation is owned by Play Now.
a = re.sub(r"\s*@JavascriptInterface fun toggleFullscreen\(\) \{ runOnUiThread \{ togglePlayerFullscreen\(\) \} \}", "", a)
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

# Apply the approved subtle PLAY MAX watermark and a cleaner OTT control treatment.
a = once(
    a,
    "setTextColor(0xBFFFFFFF.toInt())",
    "setTextColor(0x66FFFFFF.toInt())",
    "watermark opacity"
)
a = once(
    a,
    """            setPadding(dp(7), dp(8), dp(7), dp(8))
            isSingleLine = true
            setOnClickListener { action() }""",
    """            setPadding(dp(9), dp(8), dp(9), dp(8))
            isSingleLine = true
            typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.BOLD)
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.RECTANGLE
                cornerRadius = dp(6).toFloat()
                setColor(0x33000000)
                setStroke(dp(1), 0x22FFFFFF)
            }
            setOnClickListener { action() }""",
    "OTT control button styling"
)

# Add the approved Netflix-inspired red accent and movie title overlay.
a = once(
    a,
    "    private var playerControlsContainer: View? = null\n",
    "    private var playerControlsContainer: View? = null\n    private var playerTitleOverlay: View? = null\n",
    "player title state"
)
a = once(
    a,
    "        playerControlsContainer?.visibility = View.VISIBLE\n        playerPlayPause?.visibility = View.VISIBLE\n",
    "        playerControlsContainer?.visibility = View.VISIBLE\n        playerPlayPause?.visibility = View.VISIBLE\n        playerTitleOverlay?.visibility = View.VISIBLE\n",
    "show title with controls"
)
hide_controls_old = """            playerControlsContainer?.visibility = View.GONE
            playerPlayPause?.visibility = View.GONE
"""
hide_controls_new = """            playerControlsContainer?.visibility = View.GONE
            playerPlayPause?.visibility = View.GONE
            playerTitleOverlay?.visibility = View.GONE
"""
hide_controls_count = a.count(hide_controls_old)
if hide_controls_count < 1:
    raise SystemExit("hide title with controls: no matching hide blocks found")
a = a.replace(hide_controls_old, hide_controls_new)
title_anchor = """        playerOverlay.addView(
            watermark,
            FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.END).apply {
                topMargin = dp(8)
                marginEnd = dp(9)
            }
        )
"""
title_insert = title_anchor + """
        // Netflix-inspired title: slim red vertical accent and bold white movie name.
        // The title follows the same visibility lifecycle as the playback controls.
        val titleStrip = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(2), dp(8), dp(2))
            isClickable = false
            isFocusable = false
        }
        titleStrip.addView(View(this).apply {
            setBackgroundColor(0xFFE50914.toInt())
        }, LinearLayout.LayoutParams(dp(4), dp(46)))
        val titleLabel = TextView(this).apply {
            text = title
            setTextColor(Color.WHITE)
            textSize = 20f
            typeface = android.graphics.Typeface.create("sans-serif", android.graphics.Typeface.BOLD)
            maxLines = 2
            ellipsize = android.text.TextUtils.TruncateAt.END
            gravity = Gravity.CENTER_VERTICAL
            setShadowLayer(dp(3).toFloat(), 0f, dp(1).toFloat(), Color.BLACK)
            setPadding(dp(10), 0, 0, 0)
        }
        titleStrip.addView(titleLabel, LinearLayout.LayoutParams(
            (resources.displayMetrics.widthPixels * 0.68f).toInt(), -2
        ))
        playerTitleOverlay = titleStrip
        playerOverlay.addView(
            titleStrip,
            FrameLayout.LayoutParams(-2, -2, Gravity.TOP or Gravity.START).apply {
                topMargin = dp(18)
                marginStart = dp(72)
            }
        )

        // Compact top-left Back button, separate from Android hardware Back.
        val playerBackButton = TextView(this).apply {
            text = "←"
            textSize = 22f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.RECTANGLE
                cornerRadius = dp(11).toFloat()
                setColor(0x66000000)
                setStroke(dp(1), 0x55FFFFFF)
            }
            elevation = dp(6).toFloat()
            contentDescription = "Back to movie details"
            setOnClickListener { handlePlayMaxBack() }
        }
        playerOverlay.addView(
            playerBackButton,
            FrameLayout.LayoutParams(dp(42), dp(42), Gravity.TOP or Gravity.START).apply {
                topMargin = dp(16)
                marginStart = dp(16)
            }
        )
"""
a = once(a, title_anchor, title_insert, "Netflix movie title overlay")
locked_hide_old = """            playerControlsContainer?.visibility = View.GONE
            playerPlayPause?.visibility = View.GONE
            Toast.makeText(this@MainActivity, "Screen locked · tap video to unlock", Toast.LENGTH_SHORT).show()"""
locked_hide_new = """            playerControlsContainer?.visibility = View.GONE
            playerPlayPause?.visibility = View.GONE
            playerTitleOverlay?.visibility = View.GONE
            Toast.makeText(this@MainActivity, "Screen locked · tap video to unlock", Toast.LENGTH_SHORT).show()"""
if locked_hide_old in a:
    a = a.replace(locked_hide_old, locked_hide_new, 1)

# Resume automatically from the last saved position. Do not show a large modal
# with START OVER / RESUME buttons over the player.
resume_pattern = re.compile(r"    private fun offerWatchResume\\(mp: Media3Player, url: String\\) \\{.*?\\n    \\}\\n\\n    private val playerProgress", re.S)
resume_replacement = """    private fun offerWatchResume(mp: Media3Player, url: String) {
        val saved = savedWatchPosition(url)
        if (saved < 15_000L || suppressWatchPromptOnce) {
            suppressWatchPromptOnce = false
            return
        }
        if (media3Player !== mp) return
        // Automatically continue at the saved position; no oversized dialog/buttons.
        mp.time = if (mp.length > 0L) {
            saved.coerceAtMost((mp.length - 1L).coerceAtLeast(0L))
        } else saved
        playbackRequested = true
        updateKeepScreenOn()
        mp.play()
        playerPlayPause?.text = "Ⅱ"
        schedulePlayerControlsAutoHide()
    }

    private val playerProgress"""
a, resume_count = resume_pattern.subn(resume_replacement, a, count=1)
if resume_count != 1:
    raise SystemExit(f"automatic watch resume patch: expected one offerWatchResume block, found {resume_count}")

activity.write_text(a, encoding="utf-8")
print("Netflix-style native control styling and subtle PLAY MAX watermark applied; TextureView surface implementation preserved.")
