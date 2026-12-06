#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
facade = root / "app/src/main/java/com/playmax/movies/Media3PlaybackFacade.kt"
activity = root / "app/src/main/java/com/playmax/movies/MainActivity.kt"

s = facade.read_text(encoding="utf-8")
old = "    data class TrackDescription(val id: Int, val name: String?)"
new = "    data class TrackDescription(val id: Int, val language: String?, val channelCount: Int)"
if s.count(old) != 1:
    raise SystemExit("TrackDescription declaration mismatch")
s = s.replace(old, new, 1)

old = """        val label = format?.label?.takeIf { it.isNotBlank() }
            ?: format?.language?.takeIf { it.isNotBlank() }
            ?: "Track $id"
        TrackDescription(id, label)"""
new = """        // Never expose container/uploader labels (often values such as @channel).
        // Use only actual language and channel metadata supplied by Media3.
        val language = format?.language?.takeIf {
            it.isNotBlank() && it != "und" && it != "unknown"
        }
        TrackDescription(id, language, format?.channelCount ?: 0)"""
if s.count(old) != 1:
    raise SystemExit("Track description metadata block mismatch")
s = s.replace(old, new, 1)
facade.write_text(s, encoding="utf-8")

a = activity.read_text(encoding="utf-8")
old = """                val originalTrackName = track.name.orEmpty()
                // Show PLAY MAX branding instead of the source/provider label.
                // Preserve the language in square brackets when it exists.
                val languageName = Regex("\\[([^\\]]+)]").find(originalTrackName)
                    ?.groupValues?.get(1)?.trim()
                    ?: originalTrackName.substringAfterLast(" - ", originalTrackName).trim()
                        .takeIf { it.isNotBlank() && !it.contains(".") }
                    ?: "Audio Track $trackId"
                items.addView(TextView(this).apply {
                    text = "PLAY MAX - [$languageName]" + if (selected) "   ✓" else ""
                    setTextColor(if (selected) 0xFF53D6B0.toInt() else Color.WHITE)
                    textSize = 13f
                    minHeight = dp(38)
                    setPadding(dp(10), dp(7), dp(6), dp(7))
                    setOnClickListener {
                        mp.setAudioTrack(trackId)
                        playerOverlay.removeView(dim)
                    }
                }, LinearLayout.LayoutParams(-1, -2))"""
new = """                val languageName = track.language?.let {
                    java.util.Locale.forLanguageTag(it).getDisplayLanguage(java.util.Locale.ENGLISH)
                        .takeIf { display -> display.isNotBlank() }
                } ?: "Audio Track $trackId"
                val channelLabel = when (track.channelCount) {
                    1 -> "Mono"
                    2 -> "2.0"
                    6 -> "5.1"
                    8 -> "7.1"
                    else -> if (track.channelCount > 0) "${track.channelCount} ch" else null
                }
                val displayName = buildString {
                    append(languageName)
                    if (channelLabel != null) append(" · ").append(channelLabel)
                    append(" · Track ").append(trackId)
                    if (selected) append("   ✓")
                }
                items.addView(TextView(this).apply {
                    text = displayName
                    setTextColor(if (selected) 0xFF53D6B0.toInt() else Color.WHITE)
                    textSize = 14f
                    minHeight = dp(42)
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(dp(12), dp(7), dp(8), dp(7))
                    setOnClickListener {
                        mp.setAudioTrack(trackId)
                        playerOverlay.removeView(dim)
                    }
                }, LinearLayout.LayoutParams(-1, -2))"""
if a.count(old) != 1:
    raise SystemExit("Audio picker row block mismatch")
a = a.replace(old, new, 1)
activity.write_text(a, encoding="utf-8")
print("Audio picker now uses Media3 language/channel metadata only; uploader labels are never displayed.")
