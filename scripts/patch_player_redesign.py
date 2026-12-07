#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'app/src/main/java/com/playmax/movies/MainActivity.kt'
s=p.read_text(encoding='utf-8')
start=s.find('        val controls = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), dp(4), dp(8), dp(6)); setBackgroundColor(0x99000000.toInt()) }')
end_marker='''        playerOverlay.addView(
            playerPlayPause,
            FrameLayout.LayoutParams(dp(64), dp(64), Gravity.CENTER)
        )'''
end=s.find(end_marker,start)
if start<0 or end<0: raise SystemExit('Netflix player control block anchors not found')
end += len(end_marker)
new=r"""        // Full Netflix-inspired chrome: title, central transport, red seek bar and action rail.
        val chrome = FrameLayout(this).apply { setBackgroundColor(Color.TRANSPARENT) }
        playerControlsContainer = chrome
        playerControlsVisible = true
        playerLocked = false
        playerControlsHideScheduled = false
        val topShade = View(this).apply {
            background = android.graphics.drawable.GradientDrawable(
                android.graphics.drawable.GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(0xCC000000.toInt(), 0x00000000)
            )
        }
        chrome.addView(topShade, FrameLayout.LayoutParams(-1, dp(82), Gravity.TOP))
        fun playerLabel(textValue: String, size: Float, bold: Boolean = false) = TextView(this).apply {
            text=textValue; setTextColor(Color.WHITE); textSize=size; gravity=Gravity.CENTER
            if (bold) typeface=android.graphics.Typeface.create("sans-serif", android.graphics.Typeface.BOLD)
            setShadowLayer(dp(2).toFloat(),0f,dp(1).toFloat(),Color.BLACK)
        }
        val top = LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER_VERTICAL; setPadding(dp(16),dp(6),dp(16),dp(6)) }
        top.addView(playerLabel("‹",38f).apply { setOnClickListener { handlePlayMaxBack() } },LinearLayout.LayoutParams(dp(48),dp(48)))
        top.addView(playerLabel(title,18f,true).apply {
            gravity=Gravity.CENTER_VERTICAL; maxLines=1; ellipsize=android.text.TextUtils.TruncateAt.END
        },LinearLayout.LayoutParams(0,-2,1f))
        top.addView(playerLabel("▣",24f).apply {
            setOnClickListener { Toast.makeText(this@MainActivity,"Cast is not available for this stream",Toast.LENGTH_SHORT).show() }
        },LinearLayout.LayoutParams(dp(48),dp(48)))
        chrome.addView(top,FrameLayout.LayoutParams(-1,dp(62),Gravity.TOP))
        val center=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER }
        fun transport(symbol:String, action:()->Unit) {
            center.addView(playerLabel(symbol,25f).apply { setOnClickListener { action() } },LinearLayout.LayoutParams(dp(82),dp(76)))
        }
        transport("↶ 10") { media3Player?.let { it.time=(it.time-10000).coerceAtLeast(0) } }
        playerPlayPause=TextView(this).apply {
            text="▶"; setTextColor(Color.WHITE); textSize=34f; gravity=Gravity.CENTER
            background=android.graphics.drawable.GradientDrawable().apply { shape=android.graphics.drawable.GradientDrawable.OVAL; setColor(0xFFE50914.toInt()) }
            elevation=dp(8).toFloat()
            setOnClickListener {
                if (restoringExternalDownloadPlayback) return@setOnClickListener
                media3Player?.let { mp ->
                    if (playbackRequested) { playbackRequested=false; updateKeepScreenOn(); mp.pause(); showPlayerControls() }
                    else { playbackRequested=true; updateKeepScreenOn(); mp.play(); schedulePlayerControlsAutoHide() }
                    text=if (playbackRequested) "Ⅱ" else "▶"
                }
            }
        }
        center.addView(playerPlayPause,LinearLayout.LayoutParams(dp(76),dp(76)).apply { leftMargin=dp(18); rightMargin=dp(18) })
        transport("↷ 10") { media3Player?.let { it.time=(it.time+10000).coerceAtMost(it.length) } }
        chrome.addView(center,FrameLayout.LayoutParams(-2,dp(88),Gravity.CENTER))
        val shade=View(this).apply {
            background=android.graphics.drawable.GradientDrawable(
                android.graphics.drawable.GradientDrawable.Orientation.BOTTOM_TOP,
                intArrayOf(0xE6000000.toInt(),0x00000000)
            )
        }
        chrome.addView(shade,FrameLayout.LayoutParams(-1,dp(126),Gravity.BOTTOM))
        val bottom=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(18),0,dp(18),dp(7)) }
        val seekRow=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER_VERTICAL }
        playerSeek=SeekBar(this).also { bar ->
            if (android.os.Build.VERSION.SDK_INT>=21) {
                bar.progressTintList=android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.thumbTintList=android.content.res.ColorStateList.valueOf(0xFFE50914.toInt())
                bar.progressBackgroundTintList=android.content.res.ColorStateList.valueOf(0x99FFFFFF.toInt())
            }
            bar.setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener {
                override fun onStartTrackingTouch(seekBar:SeekBar?) { seeking=true }
                override fun onStopTrackingTouch(seekBar:SeekBar?) { seekBar?.let { media3Player?.time=it.progress.toLong() }; seeking=false }
                override fun onProgressChanged(seekBar:SeekBar?,progress:Int,fromUser:Boolean) {}
            })
        }
        seekRow.addView(playerSeek,LinearLayout.LayoutParams(0,dp(34),1f))
        playerTime=playerLabel("00:00 / 00:00",13f).apply { setPadding(dp(10),0,0,0) }
        seekRow.addView(playerTime,LinearLayout.LayoutParams(-2,dp(34)))
        bottom.addView(seekRow)
        val actions=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER_VERTICAL }
        fun action(label:String, weight:Float=1f, click:()->Unit) {
            actions.addView(playerLabel(label,14f,true).apply {
                setPadding(dp(3),dp(8),dp(3),dp(8)); setOnClickListener { click() }
            },LinearLayout.LayoutParams(0,dp(43),weight))
        }
        action("▣  Lock") {
            playerLocked=true; playerControlsVisible=false
            playerControlsContainer?.visibility=View.GONE; playerPlayPause?.visibility=View.GONE
            Toast.makeText(this@MainActivity,"Locked · tap video to unlock",Toast.LENGTH_SHORT).show()
        }
        action("☷  Quality") { showQualityInfo() }
        action("▤  Audio & Subtitles") { showTrackPicker() }
        action("»  Next") { Toast.makeText(this@MainActivity,"Next episode is not available",Toast.LENGTH_SHORT).show() }
        bottom.addView(actions)
        chrome.addView(bottom,FrameLayout.LayoutParams(-1,-2,Gravity.BOTTOM))
        playerOverlay.addView(chrome,FrameLayout.LayoutParams(-1,-1))"""
s=s.slice(0,start)+new+s.slice(end);
p.write_text(s,encoding='utf-8')
print('Installed Netflix-style full-screen player controls')
