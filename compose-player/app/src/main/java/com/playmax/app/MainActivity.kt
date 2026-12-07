package com.playmax.app

import android.content.pm.ActivityInfo
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.annotation.OptIn
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.C
import androidx.media3.common.Format
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.Tracks
import androidx.media3.common.TrackSelectionOverride
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.DefaultHttpDataSource
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import kotlinx.coroutines.delay
import java.util.Locale

private val Red = Color(0xFFE50914)
private val Black = Color(0xFF050505)
private val Muted = Color(0xFFB8B8B8)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        val url = intent.getStringExtra("url").orEmpty()
        val title = intent.getStringExtra("title") ?: "PLAY MAX"
        setContent {
            MaterialTheme(colorScheme = darkColorScheme(primary = Red, background = Black, surface = Black)) {
                PlayMaxPlayer(url, title) { finish() }
            }
        }
    }
}

private enum class Popup { NONE, QUALITY }

@OptIn(UnstableApi::class)
@Composable
private fun PlayMaxPlayer(url: String, title: String, onBack: () -> Unit) {
    val context = LocalContext.current
    val validUrl = url.startsWith("https://") || url.startsWith("http://")
    val player = remember(url) {
        val http = DefaultHttpDataSource.Factory()
            .setAllowCrossProtocolRedirects(true)
            .setConnectTimeoutMs(15_000).setReadTimeoutMs(30_000)
        ExoPlayer.Builder(context, DefaultRenderersFactory(context).setEnableDecoderFallback(true))
            .setMediaSourceFactory(DefaultMediaSourceFactory(http))
            .setSeekBackIncrementMs(10_000).setSeekForwardIncrementMs(10_000).build().apply {
                if (validUrl) {
                    setMediaItem(MediaItem.fromUri(url))
                    prepare()
                    playWhenReady = true
                }
            }
    }
    var playing by remember { mutableStateOf(player.isPlaying) }
    var tracks by remember { mutableStateOf(Tracks.EMPTY) }
    var position by remember { mutableLongStateOf(0L) }
    var duration by remember { mutableLongStateOf(0L) }
    var dragging by remember { mutableStateOf(false) }
    var slider by remember { mutableFloatStateOf(0f) }
    var locked by remember { mutableStateOf(false) }
    var controls by remember { mutableStateOf(true) }
    var popup by remember { mutableStateOf(Popup.NONE) }
    var quality by remember { mutableStateOf("Auto") }

    DisposableEffect(player) {
        val listener = object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) { playing = isPlaying }
            override fun onTracksChanged(currentTracks: Tracks) { tracks = currentTracks }
            override fun onPlaybackStateChanged(state: Int) {
                if (state == Player.STATE_READY || state == Player.STATE_ENDED)
                    duration = player.duration.coerceAtLeast(0L)
            }
        }
        player.addListener(listener)
        onDispose { player.removeListener(listener); player.release() }
    }
    LaunchedEffect(player) {
        while (true) {
            if (!dragging) position = player.currentPosition.coerceAtLeast(0L)
            if (player.duration > 0L) duration = player.duration
            delay(400)
        }
    }

    BoxWithConstraints(Modifier.fillMaxSize().background(Color(0xFF202020)).padding(12.dp)) {
        val videoHeight = maxHeight * 0.62f
        Column(Modifier.fillMaxSize().clip(RoundedCornerShape(18.dp)).background(Black).padding(9.dp)) {
            Box(Modifier.fillMaxWidth().height(videoHeight).clip(RoundedCornerShape(14.dp)).background(Color.Black)) {
                AndroidView(modifier = Modifier.fillMaxSize(), factory = { ctx ->
                    PlayerView(ctx).apply {
                        useController = false
                        resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
                        this.player = player
                        setShowBuffering(PlayerView.SHOW_BUFFERING_WHEN_PLAYING)
                        setKeepContentOnPlayerReset(true)
                    }
                }, update = { it.player = player })

                Text("PLAY MAX", Modifier.align(Alignment.TopEnd).padding(12.dp)
                    .background(Color(0x66000000), RoundedCornerShape(5.dp)).padding(horizontal = 7.dp, vertical = 3.dp),
                    color = Color.White.copy(alpha = .75f), fontSize = 11.sp, fontWeight = FontWeight.Bold)

                if (!validUrl) {
                    Text("Video URL not supplied\nOpen this player with Intent extra: url",
                        Modifier.align(Alignment.Center).padding(16.dp),
                        color = Color.White, fontSize = 16.sp)
                }

                if (controls && !locked) {
                    Row(Modifier.align(Alignment.TopCenter).fillMaxWidth()
                        .background(Color(0xCC000000)).padding(horizontal = 10.dp, vertical = 3.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        IconButton(onClick = onBack) { Icon(Icons.Default.ArrowBack, "Back", tint = Color.White) }
                        Text(title, color = Color.White, fontSize = 17.sp, maxLines = 1)
                        Spacer(Modifier.weight(1f))
                    }
                    Row(Modifier.align(Alignment.Center), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(38.dp)) {
                        IconButton(onClick = { player.seekBack() }, modifier = Modifier.size(58.dp)) {
                            Icon(Icons.Default.Replay10, "Back 10 seconds", tint = Color.White, modifier = Modifier.size(42.dp))
                        }
                        Box(Modifier.size(82.dp).clip(CircleShape).background(Red).clickable {
                            if (player.isPlaying) player.pause() else player.play()
                        }, contentAlignment = Alignment.Center) {
                            Icon(if (playing) Icons.Default.Pause else Icons.Default.PlayArrow,
                                if (playing) "Pause" else "Play", tint = Color.White, modifier = Modifier.size(52.dp))
                        }
                        IconButton(onClick = { player.seekForward() }, modifier = Modifier.size(58.dp)) {
                            Icon(Icons.Default.Forward10, "Forward 10 seconds", tint = Color.White, modifier = Modifier.size(42.dp))
                        }
                    }
                    Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth()
                        .background(Color(0xF0000000)).padding(horizontal = 14.dp, vertical = 6.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Slider(modifier = Modifier.weight(1f).height(28.dp),
                                value = if (dragging) slider else progress(position, duration),
                                onValueChange = { dragging = true; slider = it },
                                onValueChangeFinished = {
                                    if (duration > 0) player.seekTo((slider * duration).toLong())
                                    dragging = false
                                },
                                colors = SliderDefaults.colors(thumbColor = Red, activeTrackColor = Red,
                                    inactiveTrackColor = Color.DarkGray))
                            Spacer(Modifier.width(8.dp))
                            Text(fmt(position), color = Color.White, fontSize = 12.sp)
                            Text(" / " + fmt(duration), color = Muted, fontSize = 12.sp)
                        }
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically) {
                            Control(Icons.Default.Lock, "Lock") { locked = true; controls = false }
                            Control(Icons.Default.Tune, "Quality") { popup = Popup.QUALITY }
                            Control(Icons.Default.GraphicEq, "Audio") { /* Audio choices are shown in the Audio column below. */ }
                            Control(Icons.Default.Subtitles, "Subtitles") { /* Subtitle choices are shown in the Subtitles column below. */ }
                        }
                    }
                }
                if (locked) Box(Modifier.align(Alignment.BottomEnd).padding(12.dp).clip(CircleShape)
                    .background(Color(0xAA000000)).clickable { locked = false; controls = true }.padding(12.dp)) {
                    Icon(Icons.Default.LockOpen, "Unlock", tint = Color.White)
                }
            }
            Spacer(Modifier.height(8.dp))
            Row(Modifier.fillMaxWidth().weight(1f).clip(RoundedCornerShape(12.dp))
                .background(Color(0xFF000000)).padding(horizontal = 20.dp, vertical = 12.dp)) {
                AudioColumn(tracks, player, Modifier.weight(1f))
                Box(Modifier.fillMaxHeight().width(1.dp).background(Color(0xFF383838)))
                SubtitleColumn(tracks, player, Modifier.weight(1f))
            }
        }
        if (popup == Popup.QUALITY) {
            QualityPopup(quality, onSelect = { label, height ->
                quality = label
                player.trackSelectionParameters = player.trackSelectionParameters.buildUpon()
                    .setMaxVideoSize(Int.MAX_VALUE, height).build()
                popup = Popup.NONE
            }, onDismiss = { popup = Popup.NONE })
        }
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun AudioColumn(tracks: Tracks, player: ExoPlayer, modifier: Modifier = Modifier) {
    val groups = tracks.groups.filter { it.type == C.TRACK_TYPE_AUDIO }
    Column(modifier.fillMaxHeight().verticalScroll(rememberScrollState()).padding(end = 16.dp)) {
        Text("Audio", color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Medium)
        Spacer(Modifier.height(10.dp))
        groups.forEach { group -> for (i in 0 until group.length) if (group.isTrackSupported(i)) {
            val format = group.getTrackFormat(i)
            TrackOption(audioLabel(format), group.isTrackSelected(i)) {
                player.trackSelectionParameters = player.trackSelectionParameters.buildUpon()
                    .setTrackTypeDisabled(C.TRACK_TYPE_AUDIO, false)
                    .setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, i)).build()
            }
        } }
        if (groups.none { g -> (0 until g.length).any { g.isTrackSupported(it) } })
            Text("No audio tracks", color = Muted, fontSize = 14.sp)
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun SubtitleColumn(tracks: Tracks, player: ExoPlayer, modifier: Modifier = Modifier) {
    val groups = tracks.groups.filter { it.type == C.TRACK_TYPE_TEXT }
    val disabled = player.trackSelectionParameters.disabledTrackTypes.contains(C.TRACK_TYPE_TEXT)
    Column(modifier.fillMaxHeight().verticalScroll(rememberScrollState()).padding(start = 16.dp)) {
        Text("Subtitles", color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Medium)
        Spacer(Modifier.height(10.dp))
        TrackOption("Off", disabled || groups.none { it.isSelected }) {
            player.trackSelectionParameters = player.trackSelectionParameters.buildUpon()
                .setTrackTypeDisabled(C.TRACK_TYPE_TEXT, true).build()
        }
        groups.forEach { group -> for (i in 0 until group.length) if (group.isTrackSupported(i)) {
            val format = group.getTrackFormat(i)
            TrackOption(languageName(format.language), group.isTrackSelected(i) && !disabled) {
                player.trackSelectionParameters = player.trackSelectionParameters.buildUpon()
                    .setTrackTypeDisabled(C.TRACK_TYPE_TEXT, false)
                    .setOverrideForType(TrackSelectionOverride(group.mediaTrackGroup, i)).build()
            }
        } }
        if (groups.isEmpty()) Text("No subtitle tracks", color = Muted, fontSize = 14.sp)
    }
}

@Composable
private fun TrackOption(label: String, selected: Boolean, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp)).clickable(onClick = onClick)
        .padding(vertical = 8.dp, horizontal = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        if (selected) {
            Icon(Icons.Default.Check, "Selected", tint = Red, modifier = Modifier.size(21.dp))
            Spacer(Modifier.width(7.dp))
        } else Spacer(Modifier.width(28.dp))
        Text(label, color = if (selected) Color.White else Muted, fontSize = 15.sp, maxLines = 1)
    }
}

@Composable
private fun Control(icon: ImageVector, label: String, onClick: () -> Unit) {
    Row(Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = onClick)
        .padding(horizontal = 5.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, label, tint = Color.White, modifier = Modifier.size(21.dp))
        Spacer(Modifier.width(5.dp))
        Text(label, color = Color.White, fontSize = 13.sp, maxLines = 1)
    }
}

@Composable
private fun QualityPopup(selected: String, onSelect: (String, Int) -> Unit, onDismiss: () -> Unit) {
    Box(Modifier.fillMaxSize().background(Color(0x99000000)).clickable { onDismiss() },
        contentAlignment = Alignment.Center) {
        Column(Modifier.widthIn(max = 320.dp).fillMaxWidth(.72f).clip(RoundedCornerShape(16.dp))
            .background(Color(0xFF191919)).border(1.dp, Color(0xFF383838), RoundedCornerShape(16.dp))
            .clickable(enabled = false) {}.padding(18.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Quality", color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.weight(1f))
                IconButton(onClick = onDismiss) { Icon(Icons.Default.Close, "Close", tint = Color.White) }
            }
            listOf("Auto" to Int.MAX_VALUE, "1080p" to 1080, "720p" to 720, "480p" to 480, "360p" to 360)
                .forEach { (name, height) -> TrackOption(name, selected == name) { onSelect(name, height) } }
        }
    }
}

private fun audioLabel(format: Format): String {
    val ch = when (format.channelCount) {
        1 -> "Mono"; 2 -> "2.0"; 6 -> "5.1"; 8 -> "7.1"
        Format.NO_VALUE -> ""; else -> if (format.channelCount > 0) "${format.channelCount}ch" else ""
    }
    val lang = languageName(format.language)
    return if (ch.isBlank()) lang else "$lang $ch"
}

private fun languageName(tag: String?): String {
    if (tag.isNullOrBlank() || tag.equals("und", true)) return "Unknown language"
    val code = tag.substringBefore("-").lowercase(Locale.ROOT)
    return when (code) {
        "te" -> "Telugu"; "ta" -> "Tamil"; "hi" -> "Hindi"; "en" -> "English"
        "ml" -> "Malayalam"; "kn" -> "Kannada"; "bn" -> "Bengali"; "mr" -> "Marathi"
        "ur" -> "Urdu"; "ja" -> "Japanese"; "ko" -> "Korean"; "zh" -> "Chinese"
        "es" -> "Spanish"; "fr" -> "French"; "de" -> "German"; "it" -> "Italian"
        "pt" -> "Portuguese"; "ru" -> "Russian"
        else -> Locale.forLanguageTag(tag).getDisplayLanguage(Locale.ENGLISH).ifBlank { "Unknown language" }
    }
}
private fun progress(pos: Long, duration: Long) =
    if (duration <= 0L) 0f else (pos.toFloat() / duration.toFloat()).coerceIn(0f, 1f)
private fun fmt(ms: Long): String {
    val sec = (ms.coerceAtLeast(0L) / 1000L).toInt()
    val h = sec / 3600; val m = (sec % 3600) / 60; val s = sec % 60
    return if (h > 0) "%d:%02d:%02d".format(h, m, s) else "%d:%02d".format(m, s)
}
