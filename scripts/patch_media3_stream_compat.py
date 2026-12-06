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

# Keep StreamTG /dl/ playback support internally, but never expose the provider
# name or provider-specific messages in the user interface.
s = facade.read_text(encoding="utf-8")
s = once(
    s,
    '            .setUserAgent("PLAY MAX Android")',
    '''            .setUserAgent("Mozilla/5.0 (Linux; Android 14; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36")
            .setDefaultRequestProperties(mapOf(
                "Accept" to "*/*",
                "Referer" to "https://streamtg.org/"
            ))''',
    "Media3 browser-compatible request headers"
)
facade.write_text(s, encoding="utf-8")

a = activity.read_text(encoding="utf-8")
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
            if (status !in 200..299) throw java.io.IOException("HTTP $status")
            val html = connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val marker = "id=\\\"page-data\\\""
            val markerAt = html.indexOf(marker)
            if (markerAt < 0) throw java.io.IOException("Video source data was not found")
            val contentStart = html.indexOf(">", markerAt) + 1
            val contentEnd = html.indexOf("</script>", contentStart)
            if (contentStart <= 0 || contentEnd <= contentStart) throw java.io.IOException("Video source data is incomplete")
            val data = org.json.JSONObject(html.substring(contentStart, contentEnd).trim())
            val downloadUrl = data.optString("downloadUrl", "").trim()
            if (downloadUrl.isBlank()) throw java.io.IOException("Direct video URL is unavailable")
            val absolute = URL(URL(pageUrl), downloadUrl).toString()
            val target = Uri.parse(absolute)
            if (target.scheme !in setOf("http", "https") || target.host.isNullOrBlank()) throw java.io.IOException("Invalid video URL")
            return absolute
        } finally { connection.disconnect() }
    }
"""
anchor = """    private fun showInlineMedia3(url: String, title: String, x: Float, y: Float, width: Float, height: Float) {
        // Persist the previous movie under its own URL before switching to another movie.
"""
if a.count(anchor) != 1:
    raise SystemExit("showInlineMedia3 insertion point missing; refusing unsafe change")
replacement = resolver + """
    private fun showInlineMedia3(url: String, title: String, x: Float, y: Float, width: Float, height: Float) {
        // Resolve provider landing pages internally; the player UI remains branded PLAY MAX.
        val sourceUri = Uri.parse(url)
        if (sourceUri.host.equals("streamtg.org", ignoreCase = true) && sourceUri.path.orEmpty().startsWith("/dl/")) {
            stopInlineMedia3()
            Toast.makeText(this, "Loading video…", Toast.LENGTH_SHORT).show()
            thread(name = "playmax-video-resolve") {
                try {
                    val resolvedUrl = resolveStreamTgDownloadUrl(url)
                    runOnUiThread {
                        if (!isFinishing && !isDestroyed && resolvedUrl != url)
                            showInlineMedia3(resolvedUrl, title, x, y, width, height)
                    }
                } catch (error: Exception) {
                    Log.e("PLAY_MAX_MEDIA3", "Video source resolution failed", error)
                    runOnUiThread {
                        if (!isFinishing && !isDestroyed)
                            Toast.makeText(this, "Unable to load this video. Please try another link.", Toast.LENGTH_LONG).show()
                    }
                }
            }
            return
        }
        // Persist the previous movie under its own URL before switching to another movie.
"""
a = a.replace(anchor, replacement, 1)
activity.write_text(a, encoding="utf-8")
print("StreamTG URL playback retained; provider name and provider-specific UI messages are hidden.")
