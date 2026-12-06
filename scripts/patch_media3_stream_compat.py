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

s = facade.read_text(encoding="utf-8")
s = once(
    s,
    '            .setUserAgent("PLAY MAX Android")',
    '''            // StreamTG's existing /dl/ links are browser/VLC-compatible endpoints.
            // Use a normal Android Chrome UA and standard media request headers so
            // anti-hotlink/CDN rules do not reject the migrated Media3 client.
            .setUserAgent("Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
            .setDefaultRequestProperties(mapOf(
                "Accept" to "*/*",
                "Referer" to "https://streamtg.org/"
            ))''',
    "StreamTG HTTP compatibility headers"
)
s = once(s, 'import android.net.Uri\n', 'import android.net.Uri\nimport android.util.Log\n', "Log import")
s = once(
    s,
    'import androidx.media3.common.MediaItem\n',
    'import androidx.media3.common.MediaItem\nimport androidx.media3.common.PlaybackException\nimport androidx.media3.exoplayer.analytics.AnalyticsListener\n',
    "Media3 listener imports"
)
s = once(
    s,
    '    private val player = engine.createPlayer()\n    private val trackIds',
    '''    private val player = engine.createPlayer()

    /** Exposes real Media3 failures to the Activity instead of silently reverting the UI to Play. */
    var onPlaybackError: ((String) -> Unit)? = null

    init {
        player.addListener(object : Player.Listener {
            override fun onPlayerError(error: PlaybackException) {
                val detail = error.errorCodeName + ": " +
                    (error.message ?: error.cause?.message ?: "Unknown playback error")
                Log.e("PLAY_MAX_MEDIA3", "Media3 stream failure: " + detail, error)
                onPlaybackError?.invoke(detail)
            }

            override fun onPlaybackStateChanged(playbackState: Int) {
                Log.d("PLAY_MAX_MEDIA3", "Playback state changed: " + playbackState)
            }
        })
        player.addAnalyticsListener(object : AnalyticsListener {
            override fun onLoadCompleted(
                eventTime: AnalyticsListener.EventTime,
                loadEventInfo: androidx.media3.exoplayer.source.LoadEventInfo,
                mediaLoadData: androidx.media3.exoplayer.source.MediaLoadData
            ) {
                val headers = loadEventInfo.responseHeaders
                val selected = headers.filterKeys { key ->
                    key != null && key.lowercase() in setOf(
                        "content-type", "content-length", "content-range",
                        "accept-ranges", "content-disposition", "location"
                    )
                }
                Log.i(
                    "PLAY_MAX_HTTP",
                    "LOAD_OK uri=" + loadEventInfo.uri +
                        " bytes=" + loadEventInfo.bytesLoaded +
                        " elapsedMs=" + loadEventInfo.loadDurationMs +
                        " headers=" + selected
                )
            }

            override fun onLoadError(
                eventTime: AnalyticsListener.EventTime,
                loadEventInfo: androidx.media3.exoplayer.source.LoadEventInfo,
                mediaLoadData: androidx.media3.exoplayer.source.MediaLoadData,
                error: java.io.IOException,
                wasCanceled: Boolean
            ) {
                val headers = loadEventInfo.responseHeaders
                val selected = headers.filterKeys { key ->
                    key != null && key.lowercase() in setOf(
                        "content-type", "content-length", "content-range",
                        "accept-ranges", "content-disposition", "location"
                    )
                }
                Log.e(
                    "PLAY_MAX_HTTP",
                    "LOAD_ERROR uri=" + loadEventInfo.uri +
                        " bytes=" + loadEventInfo.bytesLoaded +
                        " canceled=" + wasCanceled +
                        " headers=" + selected +
                        " exception=" + error.javaClass.name + ": " + error.message,
                    error
                )
            }
        })
    }

    private val trackIds''',
    "Media3 playback error listener"
)
facade.write_text(s, encoding="utf-8")

a = activity.read_text(encoding="utf-8")

# Resolve StreamTG /dl/ HTML countdown pages to the direct media URL.
resolver = """    private fun resolveStreamTgDownloadUrl(pageUrl: String): String {
        val connection = URL(pageUrl).openConnection() as java.net.HttpURLConnection
        try {
            connection.instanceFollowRedirects = true
            connection.connectTimeout = 15_000
            connection.readTimeout = 20_000
            connection.requestMethod = "GET"
            connection.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36")
            connection.setRequestProperty("Accept", "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8")
            connection.setRequestProperty("Referer", "https://streamtg.org/")
            val status = connection.responseCode
            if (status !in 200..299) throw java.io.IOException("StreamTG HTTP $status")
            val html = connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val marker = "id=\\\"page-data\\\""
            val markerAt = html.indexOf(marker)
            if (markerAt < 0) throw java.io.IOException("StreamTG page-data JSON was not found")
            val contentStart = html.indexOf(">", markerAt) + 1
            val contentEnd = html.indexOf("</script>", contentStart)
            if (contentStart <= 0 || contentEnd <= contentStart) throw java.io.IOException("StreamTG page-data JSON is incomplete")
            val data = org.json.JSONObject(html.substring(contentStart, contentEnd).trim())
            val downloadUrl = data.optString("downloadUrl", "").trim()
            if (downloadUrl.isBlank()) throw java.io.IOException("StreamTG page has no downloadUrl")
            val absolute = URL(URL(pageUrl), downloadUrl).toString()
            val target = Uri.parse(absolute)
            if (target.scheme !in setOf("http", "https") || target.host.isNullOrBlank()) throw java.io.IOException("StreamTG returned an invalid media URL")
            return absolute
        } finally { connection.disconnect() }
    }
"""

method_anchor = """    private fun showInlineMedia3(url: String, title: String, x: Float, y: Float, width: Float, height: Float) {
        // Persist the previous movie under its own URL before switching to another movie.
"""
if a.count(method_anchor) != 1: raise SystemExit("StreamTG showInlineMedia3 insertion point missing")
method_replacement = resolver + """
    private fun showInlineMedia3(url: String, title: String, x: Float, y: Float, width: Float, height: Float) {
        // Resolve StreamTG HTML /dl/ pages before giving a URL to ExoPlayer.
        val sourceUri = Uri.parse(url)
        if (sourceUri.host.equals("streamtg.org", ignoreCase = true) && sourceUri.path.orEmpty().startsWith("/dl/")) {
            stopInlineMedia3()
            Toast.makeText(this, "Preparing StreamTG video…", Toast.LENGTH_SHORT).show()
            thread(name = "playmax-streamtg-resolve") {
                try {
                    val resolvedUrl = resolveStreamTgDownloadUrl(url)
                    runOnUiThread { if (!isFinishing && !isDestroyed && resolvedUrl != url) showInlineMedia3(resolvedUrl, title, x, y, width, height) }
                } catch (error: Exception) {
                    Log.e("PLAY_MAX_STREAMTG", "Could not resolve StreamTG media URL: " + url, error)
                    runOnUiThread { if (!isFinishing && !isDestroyed) Toast.makeText(this, "StreamTG link error: " + error.message, Toast.LENGTH_LONG).show() }
                }
            }
            return
        }
        // Persist the previous movie under its own URL before switching to another movie.
"""
a = a.replace(method_anchor, method_replacement, 1)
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
                            "Video stream error: " + detail,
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
    "wire Media3 errors into Activity"
)
activity.write_text(a, encoding="utf-8")
print("Media3 StreamTG compatibility headers and visible playback diagnostics applied.")
