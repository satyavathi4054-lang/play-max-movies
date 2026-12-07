#!/usr/bin/env python3
from pathlib import Path
import sys, re

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/playmax/movies"
facade, activity = base / "Media3PlaybackFacade.kt", base / "MainActivity.kt"

s = facade.read_text(encoding="utf-8")
s, n = re.subn(
    r"    data class TrackDescription\(val id: Int, val (?:name: String\?|language: String\?, val channelCount: Int)\)",
    "    data class TrackDescription(val id: Int, val language: String?, val channelCount: Int)",
    s, count=1)
if n != 1:
    raise SystemExit("TrackDescription declaration not found")

# Install a guarded fallback: if the selected multichannel track fails at the
# decoder/output stage, retry the same-language stereo track instead.
needle = "    private var nextTrackId = 1"
if needle not in s:
    raise SystemExit("Media3 track state insertion point not found")
if "pendingStereoFallbackId" not in s:
    s = s.replace(needle, needle + """
    private var pendingStereoFallbackId: Int? = null

    init {
        player.addListener(object : Player.Listener {
            override fun onPlayerError(error: androidx.media3.common.PlaybackException) {
                val fallbackId = pendingStereoFallbackId ?: return
                pendingStereoFallbackId = null
                val ref = trackRefs(C.TRACK_TYPE_AUDIO).firstOrNull { it.first == fallbackId }?.second ?: return
                val group = player.currentTracks.groups.getOrNull(ref.groupIndex) ?: return
                val params = player.trackSelectionParameters.buildUpon()
                    .setTrackTypeDisabled(C.TRACK_TYPE_AUDIO, false)
                    .setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, ref.trackIndex))
                    .build()
                player.trackSelectionParameters = params
                player.prepare()
                player.play()
            }
        })
    }
""", 1)

start = s.find("    private fun descriptions(type: Int)")
end = s.find("    private fun trackRefs(type: Int)", start)
if start < 0 or end < 0:
    raise SystemExit("Track description function not found")
s = s[:start] + """    private fun descriptions(type: Int): List<TrackDescription> = trackRefs(type).map { (id, ref) ->
        val format = player.currentTracks.groups.getOrNull(ref.groupIndex)?.getTrackFormat(ref.trackIndex)
        val language = format?.language?.takeIf {
            it.isNotBlank() && !it.equals("und", true) && !it.equals("unknown", true)
        }
        // Never expose format.label: it can contain uploader/channel names.
        TrackDescription(id, language, format?.channelCount ?: 0)
    }

""" + s[end:]

old = """    private fun selectTrack(type: Int, id: Int) {
        val builder = player.trackSelectionParameters.buildUpon()
        if (id < 0) {
            builder.setTrackTypeDisabled(type, true)
        } else {
            val ref = trackRefs(type).firstOrNull { entry -> entry.first == id }?.second ?: return
            val group = player.currentTracks.groups.getOrNull(ref.groupIndex) ?: return
            builder.setTrackTypeDisabled(type, false)
            builder.setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, ref.trackIndex))
        }
        player.trackSelectionParameters = builder.build()
    }"""
new = """    private fun selectTrack(type: Int, id: Int) {
        val refs = trackRefs(type)
        val selected = refs.firstOrNull { it.first == id }?.second
        val selectedGroup = selected?.let { player.currentTracks.groups.getOrNull(it.groupIndex) }
        val selectedFormat = selected?.let { ref ->
            player.currentTracks.groups.getOrNull(ref.groupIndex)?.getTrackFormat(ref.trackIndex)
        }
        if (type == C.TRACK_TYPE_AUDIO && id >= 0 && (selectedFormat?.channelCount ?: 0) > 2) {
            val wantedLanguage = selectedFormat?.language
            pendingStereoFallbackId = refs.firstOrNull { (candidateId, ref) ->
                val format = player.currentTracks.groups.getOrNull(ref.groupIndex)?.getTrackFormat(ref.trackIndex)
                candidateId != id && (format?.channelCount ?: 0) in 1..2 &&
                    (wantedLanguage.isNullOrBlank() || format?.language == wantedLanguage)
            }?.first
        } else {
            pendingStereoFallbackId = null
        }
        val builder = player.trackSelectionParameters.buildUpon()
        if (id < 0) {
            builder.setTrackTypeDisabled(type, true)
        } else {
            val ref = selected ?: return
            val group = selectedGroup ?: return
            builder.setTrackTypeDisabled(type, false)
            builder.setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, ref.trackIndex))
        }
        player.trackSelectionParameters = builder.build()
    }"""
if old not in s:
    raise SystemExit("Track selection method block mismatch")
s = s.replace(old, new, 1)
facade.write_text(s, encoding="utf-8")

a = activity.read_text(encoding="utf-8")
ss, se = a.find("    private fun showSubtitlePicker() {"), a.find("    private fun showQualityInfo()")
if ss < 0 or se < 0:
    raise SystemExit("Subtitle picker boundaries not found")
sub = """    private fun showSubtitlePicker() {
        val mp = media3Player ?: return
        try {
            val options = mutableListOf<Triple<Int, String, Boolean>>()
            options.add(Triple(-1, "Off", mp.spuTrack < 0))
            mp.spuTracks.forEach { track ->
                options.add(Triple(track.id, playMaxTrackLanguage(track.language, "Subtitle Track " + track.id), mp.spuTrack == track.id))
            }
            showCompactPlayerPopup("Subtitles", options) { id -> mp.setSpuTrack(id) }
        } catch (error: Exception) {
            Toast.makeText(this, "Subtitle selection is unavailable", Toast.LENGTH_SHORT).show()
        }
    }

"""
a = a[:ss] + sub + a[se:]
as_, ae = a.find("    private fun showTrackPicker() {"), a.find("    private fun applyFullscreenVideoSizing()")
if as_ < 0 or ae < 0:
    raise SystemExit("Audio picker boundaries not found")
new_methods = """    private fun playMaxTrackLanguage(languageTag: String?, fallback: String): String {
        val code = languageTag?.substringBefore('-')?.lowercase(Locale.ROOT)
        val language = when (code) {
            "te" -> "తెలుగు"; "ta" -> "தமிழ்"; "hi" -> "हिन्दी"; "en" -> "English"
            "ml" -> "മലയാളം"; "kn" -> "ಕನ್ನಡ"; "bn" -> "বাংলা"; "mr" -> "मराठी"
            "ur" -> "اردو"; "ja" -> "日本語"; "ko" -> "한국어"; "zh" -> "中文"
            "es" -> "Español"; "fr" -> "Français"; "de" -> "Deutsch"
            "it" -> "Italiano"; "pt" -> "Português"; "ru" -> "Русский"
            else -> null
        }
        return if (language == null) fallback else "PLAY MAX " + language
    }

    private fun showCompactPlayerPopup(title: String, options: List<Triple<Int, String, Boolean>>, onSelect: (Int) -> Unit) {
        if (!::playerOverlay.isInitialized) return
        playerOverlay.findViewWithTag<View>("playmax_compact_popup")?.let { playerOverlay.removeView(it) }
        val dim = FrameLayout(this).apply {
            tag = "playmax_compact_popup"; setBackgroundColor(0x66000000); isClickable = true
            setOnClickListener { playerOverlay.removeView(this) }
        }
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(dp(14), dp(8), dp(14), dp(8))
            background = android.graphics.drawable.GradientDrawable().apply {
                setColor(0xFF191B22.toInt()); cornerRadius = dp(16).toFloat(); setStroke(dp(1), 0xFF383B46.toInt())
            }
            elevation = dp(20).toFloat(); isClickable = true; setOnClickListener { }
        }
        val header = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        header.addView(TextView(this).apply {
            text = title; setTextColor(Color.WHITE); textSize = 15f
            setTypeface(null, android.graphics.Typeface.BOLD); gravity = Gravity.CENTER_VERTICAL
        }, LinearLayout.LayoutParams(0, dp(38), 1f))
        header.addView(TextView(this).apply {
            text = "×"; textSize = 24f; setTextColor(0xFFDDDEE3.toInt()); gravity = Gravity.CENTER
            setOnClickListener { playerOverlay.removeView(dim) }
        }, LinearLayout.LayoutParams(dp(34), dp(38)))
        panel.addView(header)
        panel.addView(View(this).apply { setBackgroundColor(0xFF393C46.toInt()) }, LinearLayout.LayoutParams(-1, dp(1)))
        val rows = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        options.forEachIndexed { index, option ->
            val (trackId, label, selected) = option
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
                minimumHeight = dp(42); setPadding(dp(8), dp(2), dp(8), dp(2))
                isClickable = true; isFocusable = true
                setOnClickListener {
                    runCatching { onSelect(trackId) }.onFailure {
                        Toast.makeText(this@MainActivity, "Could not change " + title.lowercase(), Toast.LENGTH_SHORT).show()
                    }
                    playerOverlay.removeView(dim)
                }
            }
            row.addView(TextView(this).apply {
                text = label; textSize = 14f
                setTextColor(if (selected) 0xFFFF5A64.toInt() else 0xFFF2F2F5.toInt())
                gravity = Gravity.CENTER_VERTICAL
            }, LinearLayout.LayoutParams(0, -2, 1f))
            row.addView(TextView(this).apply {
                text = if (selected) "✓" else ""; textSize = 17f
                setTypeface(null, android.graphics.Typeface.BOLD); setTextColor(0xFFFF5A64.toInt()); gravity = Gravity.CENTER
            }, LinearLayout.LayoutParams(dp(28), -2))
            rows.addView(row, LinearLayout.LayoutParams(-1, -2))
            if (index != options.lastIndex) rows.addView(View(this).apply {
                setBackgroundColor(0xFF30333C.toInt())
            }, LinearLayout.LayoutParams(-1, dp(1)))
        }
        val scroll = ScrollView(this).apply {
            isFillViewport = false; overScrollMode = View.OVER_SCROLL_IF_CONTENT_SCROLLS; addView(rows)
        }
        val contentHeight = dp((options.size * 43).coerceAtLeast(1))
        panel.addView(scroll, LinearLayout.LayoutParams(-1, contentHeight.coerceAtMost(dp(210))))
        val width = (resources.displayMetrics.widthPixels * 0.70f).toInt().coerceAtMost(dp(330))
        dim.addView(panel, FrameLayout.LayoutParams(width, -2, Gravity.CENTER))
        playerOverlay.addView(dim, FrameLayout.LayoutParams(-1, -1))
    }

    private fun showTrackPicker() {
        val mp = media3Player ?: return
        try {
            val tracks = mp.audioTracks
            if (tracks.isEmpty()) {
                Toast.makeText(this, "No alternate audio tracks available", Toast.LENGTH_SHORT).show()
                return
            }
            val options = tracks.map { track ->
                val language = playMaxTrackLanguage(track.language, "Audio Track " + track.id)
                val channel = when (track.channelCount) {
                    1 -> "Mono"; 2 -> "2.0"; 6 -> "5.1"; 8 -> "7.1"
                    else -> if (track.channelCount > 0) track.channelCount.toString() + " ch" else null
                }
                Triple(track.id, if (channel == null) language else language + " · " + channel, mp.audioTrack == track.id)
            }
            showCompactPlayerPopup("Audio", options) { id -> mp.setAudioTrack(id) }
        } catch (error: Exception) {
            Toast.makeText(this, "Audio track selection unavailable", Toast.LENGTH_SHORT).show()
        }
    }

"""
a = a[:as_] + new_methods + a[ae:]
activity.write_text(a, encoding="utf-8")
print("Patched compact popups to wrap content and retry stereo when multichannel playback errors.")
