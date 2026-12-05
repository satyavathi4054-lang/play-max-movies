#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
app = root / "app"
kt = app / "src/main/java/com/playmax/movies"
facade = kt / "Media3PlaybackFacade.kt"
facade.write_text(r'''package com.playmax.movies

import android.content.Context
import android.net.Uri
import org.videolan.libvlc.LibVLC
import org.videolan.libvlc.MediaPlayer
import org.videolan.libvlc.Media as VlcMedia
import org.videolan.libvlc.util.VLCVideoLayout

/** Compatibility facade: existing PLAY MAX bridge and controls use native LibVLC. */
class Media3Engine(context: Context, options: ArrayList<String> = arrayListOf()) {
    internal val libVlc = LibVLC(context.applicationContext, options)
    fun createPlayer(): MediaPlayer = MediaPlayer(libVlc)
    fun release() { libVlc.release() }
}

class Media(private val engine: Media3Engine, val uri: Uri) {
    internal val vlcMedia: VlcMedia = VlcMedia(engine.libVlc, uri).apply {
        setHWDecoderEnabled(true, false)
        addOption(":network-caching=1500")
    }
    fun release() { vlcMedia.release() }
}

class Media3VideoLayout(context: Context) : VLCVideoLayout(context)

class Media3Player(private val engine: Media3Engine) {
    enum class ScaleType { SURFACE_BEST_FIT, SURFACE_FIT_SCREEN }
    data class TrackDescription(val id: Int, val name: String?)
    private val player = engine.createPlayer()
    private var attachedView: Media3VideoLayout? = null
    private var viewsReady = false
    private var playWhenAttached = false

    var media: Media? = null
        set(value) {
            field = value
            if (value != null) player.media = value.vlcMedia
        }

    var time: Long
        get() = player.time.coerceAtLeast(0L)
        set(value) { player.time = value.coerceAtLeast(0L) }

    val length: Long get() = player.length.coerceAtLeast(0L)
    val isPlaying: Boolean get() = player.isPlaying

    @set:JvmName("setRateProperty")
    var rate: Float
        get() = runCatching { player.rate }.getOrDefault(1.0f)
        set(value) { setRate(value) }

    @set:JvmName("setAudioTrackProperty")
    var audioTrack: Int
        get() = runCatching { player.audioTrack }.getOrDefault(-1)
        set(value) { setAudioTrack(value) }

    @set:JvmName("setSpuTrackProperty")
    var spuTrack: Int
        get() = runCatching { player.spuTrack }.getOrDefault(-1)
        set(value) { setSpuTrack(value) }

    val audioTracks: List<TrackDescription>
        get() = runCatching { player.audioTracks?.map { TrackDescription(it.id, it.name) } ?: emptyList() }.getOrDefault(emptyList())

    val spuTracks: List<TrackDescription>
        get() = runCatching { player.spuTracks?.map { TrackDescription(it.id, it.name) } ?: emptyList() }.getOrDefault(emptyList())

    fun attachViews(video: Media3VideoLayout, @Suppress("UNUSED_PARAMETER") subtitles: Any?, @Suppress("UNUSED_PARAMETER") useTextureView: Boolean, @Suppress("UNUSED_PARAMETER") flags: Boolean) {
        attachedView = video
        viewsReady = false
        video.post {
            fun attachWhenMeasured(attempt: Int) {
                if (attachedView !== video) return
                if (video.width <= 0 || video.height <= 0 || !video.isAttachedToWindow) {
                    if (attempt < 20) video.postDelayed({ attachWhenMeasured(attempt + 1) }, 50L)
                    return
                }
                runCatching {
                    player.attachViews(video, null, false, false)
                    viewsReady = true
                    if (playWhenAttached) {
                        playWhenAttached = false
                        player.play()
                    }
                }
            }
            attachWhenMeasured(0)
        }
    }

    fun detachViews() {
        viewsReady = false
        runCatching { player.detachViews() }
        attachedView = null
    }

    fun play() {
        if (viewsReady) player.play() else playWhenAttached = true
    }
    fun pause() { player.pause() }
    fun stop() { player.stop() }
    fun release() {
        detachViews()
        runCatching { player.stop() }
        player.release()
    }

    fun setRate(value: Float) {
        if (value in 0.25f..4.0f) player.rate = value
    }

    fun setVideoScale(scale: ScaleType) {
        player.scale = 0.0f
        if (scale == ScaleType.SURFACE_FIT_SCREEN) {
            val view = attachedView
            if (view != null && view.width > 0 && view.height > 0)
                player.aspectRatio = "${view.width}:${view.height}"
        } else player.aspectRatio = null
    }

    fun setAudioTrack(id: Int) { runCatching { player.setAudioTrack(id) } }
    fun setSpuTrack(id: Int) { runCatching { player.setSpuTrack(id) } }

    fun setPreferredAudioLanguage(languageTag: String?) {
        if (languageTag.isNullOrBlank()) return
        audioTracks.firstOrNull { it.name?.contains(languageTag, ignoreCase = true) == true }
            ?.let { setAudioTrack(it.id) }
    }

    fun setPreferredTextLanguage(languageTag: String?) {
        if (languageTag.isNullOrBlank()) { setSpuTrack(-1); return }
        spuTracks.firstOrNull { it.name?.contains(languageTag, ignoreCase = true) == true }
            ?.let { setSpuTrack(it.id) }
    }
}
''', encoding="utf-8")

gradle = app / "build.gradle"
s = gradle.read_text(encoding="utf-8")
if "org.videolan.android:libvlc-all:3.7.8" not in s:
    s = s.replace("dependencies {", "dependencies {\n    implementation 'org.videolan.android:libvlc-all:3.7.8'", 1)
gradle.write_text(s, encoding="utf-8")

activity = kt / "MainActivity.kt"
a = activity.read_text(encoding="utf-8")
a = a.replace('arrayListOf("--network-caching=1200", "--avcodec-hw=any", "--no-spu", "--freetype-rel-fontsize=12")',
              'arrayListOf("--no-drop-late-frames", "--no-skip-frames", "--freetype-rel-fontsize=12")')
a = a.replace("Media3 playback error:", "VLC playback error:")
a = a.replace(
    "val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x99000000.toInt()) }",
    "val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x66000000.toInt()) }", 1)
needle = """        playerSeek = SeekBar(this).also { bar ->
            bar.setOnSeekBarChangeListener"""
replacement = """        playerSeek = SeekBar(this).also { bar ->
            if (android.os.Build.VERSION.SDK_INT >= 21) {
                bar.progressTintList = android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.thumbTintList = android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.progressBackgroundTintList = android.content.res.ColorStateList.valueOf(0x66FFFFFF)
            }
            bar.setOnSeekBarChangeListener"""
a = a.replace(needle, replacement, 1)
old = """            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setColor(0x99000000.toInt())
                setStroke(dp(1), 0x66FFFFFF)
            }
            elevation = dp(8).toFloat()"""
a = a.replace(old, "            background = null\n            elevation = 0f", 1)
a = a.replace("FrameLayout.LayoutParams(dp(64), dp(64), Gravity.CENTER)",
              "FrameLayout.LayoutParams(dp(72), dp(72), Gravity.CENTER)", 1)
# Fix native video overlay stacking: the WebView root was elevated above the player overlay.
# Keep the app UI below, and the native video layer above it in the same FrameLayout.
old_stack = '''        rootFrame.addView(playerOverlay, FrameLayout.LayoutParams(1, 1))
        root.elevation = dp(1).toFloat()
        playerOverlay.elevation = 0f
        rootFrame.addView(root, FrameLayout.LayoutParams(-1, -1))'''
new_stack = '''        root.elevation = 0f
        rootFrame.addView(root, FrameLayout.LayoutParams(-1, -1))
        playerOverlay.elevation = dp(20).toFloat()
        rootFrame.addView(playerOverlay, FrameLayout.LayoutParams(1, 1))'''
if old_stack not in a:
    raise SystemExit("Expected rootFrame/playerOverlay stacking block was not found; refusing to patch.")
a = a.replace(old_stack, new_stack, 1)
# Correct Android Back ordering for SPA details and native player.
a = a.replace(
    """    @Deprecated("Deprecated in Android")
    override fun onBackPressed() {
        // PLAY MAX has only two navigation layers: Home and Movie Details.
        // When Movie Details is open, let its WebView history popstate handler
        // close the whole details page and stop the native Media3 overlay together.
        if (customView != null) {
            (window.decorView as? FrameLayout)?.removeView(customView)
            customView = null
            webView.visibility = View.VISIBLE
            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN)
            requestedOrientation = previousRequestedOrientation
            customViewCallback?.onCustomViewHidden()
            customViewCallback = null
        } else if (::webView.isInitialized && webView.canGoBack()) {
            webView.goBack()
        } else if (::playerOverlay.isInitialized && playerOverlay.visibility == View.VISIBLE) {
            stopInlineMedia3()
        } else {
            super.onBackPressed()
        }
    }""",
    """    @Deprecated("Deprecated in Android")
    override fun onBackPressed() {
        // Back order: fullscreen -> native player -> SPA Movie Details -> WebView history -> exit.
        if (customView != null) {
            (window.decorView as? FrameLayout)?.removeView(customView)
            customView = null
            webView.visibility = View.VISIBLE
            window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_FULLSCREEN)
            requestedOrientation = previousRequestedOrientation
            customViewCallback?.onCustomViewHidden()
            customViewCallback = null
            return
        }
        if (::playerOverlay.isInitialized && playerOverlay.visibility == View.VISIBLE) {
            stopInlineMedia3()
            return
        }
        if (::webView.isInitialized) {
            webView.evaluateJavascript(
                "(function(){var d=document.getElementById('detailsView');if(d&&getComputedStyle(d).display!=='none'){d.style.display='none';return true;}return false;})()"
            ) { result ->
                if (result != "true") {
                    if (webView.canGoBack()) webView.goBack() else super@MainActivity.onBackPressed()
                }
            }
            return
        }
        super.onBackPressed()
    }"""
)

# Recreate the native player when Android Back has released it but the WebView
# still exposes the Play control. Keep the last stream URL and measured player box.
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
if (a.count(old_toggle) != 1):
    raise SystemExit("togglePause bridge anchor missing or ambiguous; refusing to patch.")
a = a.replace(old_toggle, new_toggle, 1)

activity.write_text(a, encoding="utf-8")
print("LibVLC adapter + Back/Play recovery applied.")
