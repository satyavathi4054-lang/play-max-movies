#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
facade = root / "app/src/main/java/com/playmax/movies/Media3PlaybackFacade.kt"
activity = root / "app/src/main/java/com/playmax/movies/MainActivity.kt"

def once(source, old, new, label):
    n = source.count(old)
    if n != 1:
        raise SystemExit(f"{label}: expected one match, found {n}")
    return source.replace(old, new, 1)

# Keep ordinary Media3 playback diagnostics only. No StreamTG-specific URL
# detection, resolver, request headers, loading text, or error text is added.
s = facade.read_text(encoding="utf-8")
s = once(s, 'import android.net.Uri\n', 'import android.net.Uri\nimport android.util.Log\n', "Log import")
s = once(
    s,
    'import androidx.media3.common.MediaItem\n',
    'import androidx.media3.common.MediaItem\nimport androidx.media3.common.PlaybackException\n',
    "Media3 error import"
)
s = once(
    s,
    '    private val player = engine.createPlayer()\n    private val trackIds',
    '''    private val player = engine.createPlayer()

    /** Exposes real Media3 failures to the Activity without provider-specific UI. */
    var onPlaybackError: ((String) -> Unit)? = null

    init {
        player.addListener(object : Player.Listener {
            override fun onPlayerError(error: PlaybackException) {
                val detail = error.errorCodeName + ": " +
                    (error.message ?: error.cause?.message ?: "Unknown playback error")
                Log.e("PLAY_MAX_MEDIA3", "Media3 playback failure: " + detail, error)
                onPlaybackError?.invoke(detail)
            }
        })
    }

    private val trackIds''',
    "Media3 playback error listener"
)
facade.write_text(s, encoding="utf-8")

a = activity.read_text(encoding="utf-8")
a = once(
    a,
    '            val mp = Media3Player(engine); media3Player = mp\n            mp.attachViews(video, null, false, false)',
    '''            val mp = Media3Player(engine); media3Player = mp
            mp.onPlaybackError = { detail ->
                runOnUiThread {
                    if (media3Player === mp) {
                        playbackRequested = false
                        updateKeepScreenOn()
                        playerPlayPause?.text = "▶"
                        Log.e("PLAY_MAX_MEDIA3", "Playback failed for " + url + ": " + detail)
                        Toast.makeText(
                            this@MainActivity,
                            "Unable to play this video. Please check the video link.",
                            Toast.LENGTH_LONG
                        ).show()
                        if (::webView.isInitialized) {
                            webView.evaluateJavascript(
                                "window.playMaxNativeProgress && window.playMaxNativeProgress(0, 0, false);",
                                null
                            )
                        }
                    }
                }
            }
            mp.attachViews(video, null, false, false)''',
    "wire generic Media3 error handling"
)
activity.write_text(a, encoding="utf-8")
print("Generic Media3 playback error handling applied; no StreamTG-specific code or display text.")
