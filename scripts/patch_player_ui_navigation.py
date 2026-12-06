#!/usr/bin/env python3
from pathlib import Path
import re, sys

project = Path(sys.argv[1])
html_path = project / "app/src/main/assets/index.html"
kt_path = project / "app/src/main/java/com/playmax/movies/MainActivity.kt"
facade_path = project / "app/src/main/java/com/playmax/movies/Media3PlaybackFacade.kt"
html = html_path.read_text(encoding="utf-8")
kt = kt_path.read_text(encoding="utf-8")

# Replace the duplicate HTML/Netflix HUD with a geometry anchor and hidden bridge
# state. The actual picture and all playback controls are rendered natively.
start = html.find('  <!-- NETFLIX STYLE CINEMA PLAYER + EXOPLAYER INTENT -->')
end = html.find('  <div id="sheetBackdrop"', start)
if start < 0 or end < 0:
    raise SystemExit("Legacy HTML player container anchors not found")
minimal_player = '''  <!-- Native PLAY MAX player anchor. Video and controls are rendered by Android. -->
  <div id="playerView">
    <div class="player-box" id="playerBox">
      <video id="nfVideo" playsinline></video>
      <div class="player-bridge-state" hidden>
        <span id="nfTitle"></span><span id="nfPlayBtn"></span>
        <span id="nfCurTime"></span><span id="nfDurTime"></span>
        <input id="nfSlider" type="range" min="0" max="100" value="0">
        <span id="nfAudioLabel"></span><span id="nfQualLabel"></span>
        <span id="nfSpeedChip"></span><span id="nfCaption"></span>
      </div>
    </div>
  </div>

'''
html = html[:start] + minimal_player + html[end:]

# Keep the native player anchor inside Movie Details, not as a full-screen layer.
# The Android PlayerView measures this exact inline rectangle through getBoundingClientRect().
anchor = '  #playerView {'
idx = html.find(anchor)
if idx < 0:
    raise SystemExit("playerView CSS anchor not found")
css_end = html.find('\n  }', idx) + 4
html = html[:idx] + '''  #playerView {
    position: fixed; inset: 0; width: 100vw; height: 100vh;
    background: #000; z-index: 450; display: none;
    align-items: center; justify-content: center; overflow: hidden;
  }
  .player-box { position: relative; width: 100%; height: 100%; background: #000; }
  #nfVideo, .player-bridge-state { display: none !important; }
''' + html[css_end:]

# Keep playerView as its own full-screen page. Never move it into detailsView.
# Its fixed full-viewport bounds are measured by the native Media3 overlay.

# One navigation handler is shared by the Android hardware Back and the
# details-page Back control. Player Back closes the player first, then details.
nav_js = '''
window.playMaxHandleBack = function() {
  const player = document.getElementById("playerView");
  if (player && getComputedStyle(player).display !== "none") {
    player.style.display = "none";
    const video = document.getElementById("nfVideo");
    if (video) { try { video.pause(); } catch (_) {} }
    // The HTML back button must also release the Android-native Media3 overlay.
    if (window.PlayMaxPlayer && typeof window.PlayMaxPlayer.stop === "function") {
      try { window.PlayMaxPlayer.stop(); } catch (_) {}
    }
    return "player";
  }
  const details = document.getElementById("detailsView");
  if (details && getComputedStyle(details).display !== "none") {
    // Defensive cleanup: never leave a native surface alive behind Home.
    if (window.PlayMaxPlayer && typeof window.PlayMaxPlayer.stop === "function") {
      try { window.PlayMaxPlayer.stop(); } catch (_) {}
    }
    details.style.display = "none";
    return "details";
  }
  return "none";
};
'''
if 'window.playMaxHandleBack = function()' not in html:
    marker = re.search(r'function\s+openPlayer\s*\(', html)
    pos = marker.start() if marker else -1
    if pos < 0: raise SystemExit("openPlayer JS anchor not found")
    html = html[:pos] + nav_js + '\n' + html[pos:]

html = html.replace('onclick="document.getElementById(\'detailsView\').style.display=\'none\'"',
                    'onclick="window.playMaxHandleBack && window.playMaxHandleBack()"')
# Existing close helper must no longer show the removed legacy player HUD.
html = re.sub(r'function closeNfPlayer\(\)\s*\{.*?\n\}', 
              'function closeNfPlayer() { if (window.playMaxHandleBack) window.playMaxHandleBack(); }',
              html, count=1, flags=re.S)
html_path.write_text(html, encoding="utf-8")

# Add a native BACK action to the native control strip.
old = '        row.addView(control("−10") { media3Player?.let { it.time = (it.time - 10000).coerceAtLeast(0) } })'
new = '''        row.addView(control("BACK") { handlePlayMaxBack() })
        row.addView(control("−10") { media3Player?.let { it.time = (it.time - 10000).coerceAtLeast(0) } })'''
if old not in kt:
    raise SystemExit("Native seek control anchor not found")
kt = kt.replace(old, new, 1)

# The WebView root is added after playerOverlay and has a higher elevation.
# Without raising the native overlay, its visible Media3 controls sit underneath
# the WebView and taps on the Play/Pause control never reach Android.
old_overlay_elevation = "        playerOverlay.elevation = 0f"
new_overlay_elevation = "        playerOverlay.elevation = dp(30).toFloat()"
if old_overlay_elevation not in kt:
    raise SystemExit("Initial playerOverlay elevation anchor not found")
kt = kt.replace(old_overlay_elevation, new_overlay_elevation, 1)

old_visible = "        playerOverlay.visibility = View.VISIBLE"
new_visible = """        playerOverlay.visibility = View.VISIBLE
        playerOverlay.elevation = dp(30).toFloat()
        playerOverlay.bringToFront()"""
if old_visible not in kt:
    raise SystemExit("Player overlay visibility anchor not found")
kt = kt.replace(old_visible, new_visible, 1)

# The external-download resume path must measure the real player slot. The old
# .player-wrapper selector does not exist in this app and returned null every time.
old_download_bounds = "document.querySelector('.player-wrapper')"
new_download_bounds = "document.getElementById('playerBox') || document.getElementById('playerView')"
if old_download_bounds not in kt:
    raise SystemExit("External-download player bounds selector not found")
kt = kt.replace(old_download_bounds, new_download_bounds, 1)

# Route Android hardware Back through the same JS navigation state machine.
old_back = re.search(r'    @Deprecated\("Deprecated in Android"\)\s+override fun onBackPressed\(\)\s*\{.*?\n    \}', kt, re.S)
if not old_back:
    raise SystemExit("onBackPressed block not found")
new_back = '''    private fun handlePlayMaxBack() {
        if (!::webView.isInitialized) {
            if (::playerOverlay.isInitialized && playerOverlay.visibility == View.VISIBLE) stopInlineMedia3()
            return
        }
        webView.evaluateJavascript("window.playMaxHandleBack ? window.playMaxHandleBack() : 'none'") { result ->
            when (result?.trim('"')) {
                "player" -> stopInlineMedia3()
                "details" -> Unit
                else -> if (!isFinishing) super@MainActivity.onBackPressed()
            }
        }
    }

    @Deprecated("Deprecated in Android")
    override fun onBackPressed() {
        if (customView != null) {
            (window.decorView as? FrameLayout)?.removeView(customView)
            customView = null
            webView.visibility = View.VISIBLE
            window.clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN)
            requestedOrientation = previousRequestedOrientation
            customViewCallback?.onCustomViewHidden()
            customViewCallback = null
            return
        }
        handlePlayMaxBack()
    }'''
kt = kt[:old_back.start()] + new_back + kt[old_back.end():]
# Remove the abandoned second ExoPlayer controller only after confirming it is not
# referenced by any other Kotlin source. MainActivity uses Media3Player facade.
controller = project / "app/src/main/java/com/playmax/movies/PlayMaxExoPlayerController.kt"
if controller.exists():
    references = []
    for source in (project / "app/src/main/java").rglob("*.kt"):
        if source == controller:
            continue
        if "PlayMaxExoPlayerController" in source.read_text(encoding="utf-8"):
            references.append(str(source))
    if references:
        raise SystemExit("Duplicate controller is referenced; refusing removal: " + ", ".join(references))
    controller.unlink()

# Keep the native video surface centered and bounded by the measured player rectangle.
# PlayerView's FIT mode preserves aspect ratio and centers the picture in its viewport.
s = facade_path.read_text(encoding="utf-8")
s = s.replace(
    'class Media3VideoLayout(context: Context) : PlayerView(context) {\n    init { useController = false }\n}',
    '''class Media3VideoLayout(context: Context) : PlayerView(context) {
    init {
        useController = false
        resizeMode = androidx.media3.ui.AspectRatioFrameLayout.RESIZE_MODE_FIT
        setKeepContentOnPlayerReset(true)
    }
}'''
)
facade_path.write_text(s, encoding="utf-8")

kt = kt.replace(
    'playerOverlay.addView(video, FrameLayout.LayoutParams(-1, -1))',
    'playerOverlay.addView(video, FrameLayout.LayoutParams(-1, -1, Gravity.CENTER))',
    1
)
kt = kt.replace(
    'FrameLayout.LayoutParams(dp(64), dp(64), Gravity.CENTER)',
    'FrameLayout.LayoutParams(dp(64), dp(64), Gravity.CENTER)',
    1
)
kt_path.write_text(kt, encoding="utf-8")
print("Removed unused duplicate ExoPlayer controller; centered and bounded the single native Media3 surface.")

# Preserve the separate native Player Page when Android backgrounds PLAY MAX.
# Pause playback and detach only the video surface; do not release the player or
# remove its controls. On return, reattach the surface and expose the Play button.
kt = kt_path.read_text(encoding="utf-8")
old_lifecycle = """        } else {
            // App switch / Home: stop and release playback. The details page remains
            // in WebView; the user can press Play again after returning.
            stopInlineMedia3()
        }
        super.onPause()
"""
new_lifecycle = """        } else {
            // App switch / Home: pause and detach the video output, but preserve the
            // native PlayerView, controls, media item and current position.
            media3Player?.let { mp ->
                runCatching {
                    lifecycleWasPlaying = false
                    lifecyclePlaybackTime = mp.time.coerceAtLeast(0L)
                    saveWatchPosition(lastPlaybackUrl, lifecyclePlaybackTime, mp.length)
                    if (playbackRequested || mp.isPlaying) mp.pause()
                    playbackRequested = false
                    playerHandler.removeCallbacks(hidePlayerControlsRunnable)
                    playerControlsVisible = true
                    playerControlsContainer?.visibility = View.VISIBLE
                    playerPlayPause?.text = "▶"
                    mp.detachViews()
                    media3ViewsDetachedForPause = true
                    updateKeepScreenOn()
                }.onFailure { Log.w("PLAY_MAX", "Could not pause/detach player on app switch", it) }
            }
        }
        super.onPause()
"""
if old_lifecycle not in kt:
    raise SystemExit("App-switch lifecycle block not found; refusing unsafe recovery patch")
kt = kt.replace(old_lifecycle, new_lifecycle, 1)

old_resume = """                    if (media3ViewsDetachedForPause) {
                        mp.attachViews(video, null, false, false)
                        media3ViewsDetachedForPause = false
                    }
                    if (shouldResumePlayback) {
"""
new_resume = """                    if (media3ViewsDetachedForPause) {
                        mp.attachViews(video, null, false, false)
                        media3ViewsDetachedForPause = false
                    }
                    // Returning from another app is intentionally paused. Restore
                    // the native picture surface and make Play available immediately.
                    if (!shouldResumePlayback) {
                        playbackRequested = false
                        playerControlsVisible = true
                        playerControlsContainer?.visibility = View.VISIBLE
                        playerPlayPause?.text = "▶"
                        playerOverlay.bringToFront()
                        video.requestLayout()
                        video.invalidate()
                        updateKeepScreenOn()
                    }
                    if (shouldResumePlayback) {
"""
if old_resume not in kt:
    raise SystemExit("Player surface reattach block not found; refusing unsafe recovery patch")
kt = kt.replace(old_resume, new_resume, 1)
kt_path.write_text(kt, encoding="utf-8")
print("Preserved Media3 Player Page and Play controls across app switching.")
