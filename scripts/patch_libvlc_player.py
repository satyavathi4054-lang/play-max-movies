#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
app = root / "app"
kt = app / "src/main/java/com/playmax/movies"
gradle = app / "build.gradle"
activity = kt / "MainActivity.kt"
facade = kt / "Media3PlaybackFacade.kt"
unused_controller = kt / "PlayMaxExoPlayerController.kt"

if not all(p.exists() for p in (gradle, activity, facade)):
    raise SystemExit("Media3 project files are incomplete")

g = gradle.read_text(encoding="utf-8")
if "org.videolan" in g.lower() or "libvlc" in g.lower():
    raise SystemExit("Legacy LibVLC dependency detected; remove it before building Media3")
required = [
    "androidx.media3:media3-exoplayer:",
    "androidx.media3:media3-ui:",
    "androidx.media3:media3-extractor:",
]
missing = [item for item in required if item not in g]
if missing:
    raise SystemExit("Required Media3 dependencies missing: " + ", ".join(missing))

f = facade.read_text(encoding="utf-8")
if "androidx.media3.exoplayer.ExoPlayer" not in f or "org.videolan" in f.lower() or "libvlc" in f.lower():
    raise SystemExit("Media3PlaybackFacade is not a clean AndroidX Media3 implementation")

# MainActivity uses the compatibility facade as its sole playback bridge.
# Remove the unused second controller so there is only one player architecture.
if unused_controller.exists():
    unused_controller.unlink()

a = activity.read_text(encoding="utf-8")

# Put the WebView UI first and the native Media3 video overlay above it.
old_stack = '''        rootFrame.addView(playerOverlay, FrameLayout.LayoutParams(1, 1))
        root.elevation = dp(1).toFloat()
        playerOverlay.elevation = 0f
        rootFrame.addView(root, FrameLayout.LayoutParams(-1, -1))'''
new_stack = '''        root.elevation = 0f
        rootFrame.addView(root, FrameLayout.LayoutParams(-1, -1))
        playerOverlay.elevation = dp(20).toFloat()
        rootFrame.addView(playerOverlay, FrameLayout.LayoutParams(1, 1))'''
if old_stack in a:
    a = a.replace(old_stack, new_stack, 1)
elif new_stack not in a:
    raise SystemExit("Player/WebView stacking anchor missing; refusing unsafe patch")

# Remove old VLC-specific command-line flags; Media3 uses its own data source and renderers.
a = a.replace(
    'arrayListOf("--network-caching=1200", "--avcodec-hw=any", "--no-spu", "--freetype-rel-fontsize=12")',
    'arrayListOf()'
)

# Give old VLC-named progress variables accurate Media3 names.
a = a.replace("lastVlcProgressAt", "lastMedia3ProgressAt")
a = a.replace("lastVlcTime", "lastMedia3ProgressTime")

# If Back released the player, the visible Play control can recreate Media3 from the saved URL.
old_toggle = '        @JavascriptInterface fun togglePause() { runOnUiThread { media3Player?.let { mp -> if (mp.isPlaying) { mp.pause(); playbackRequested=false } else { playbackRequested=true; mp.play() }; updateKeepScreenOn() } } }'
new_toggle = '''        @JavascriptInterface fun togglePause() {
            runOnUiThread {
                val current = media3Player
                if (current == null) {
                    if (lastPlaybackUrl.isNotBlank()) {
                        showInlineMedia3(lastPlaybackUrl, lastPlaybackTitle,
                            lastPlaybackX, lastPlaybackY, lastPlaybackWidth, lastPlaybackHeight)
                    }
                    return@runOnUiThread
                }
                if (current.isPlaying) {
                    current.pause()
                    playbackRequested = false
                } else {
                    playbackRequested = true
                    current.play()
                }
                updateKeepScreenOn()
            }
        }'''
if old_toggle in a:
    a = a.replace(old_toggle, new_toggle, 1)
elif "if (current == null)" not in a:
    raise SystemExit("Media3 Play/Pause bridge anchor missing; refusing unsafe patch")

activity.write_text(a, encoding="utf-8")
print("PLAY MAX: verified Media3-only dependencies, removed duplicate controller, and applied native overlay recovery.")
