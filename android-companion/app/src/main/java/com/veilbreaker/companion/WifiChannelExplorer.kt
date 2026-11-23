package com.veilbreaker.companion

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.view.View
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView

/** Offline planning aid: two operator-selected channels, not a scan or a spectrum measurement. */
internal class WifiChannelExplorer(context: Context) : LinearLayout(context) {
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private var first = 1
    private var second = 6
    private val firstLabel = TextView(context)
    private val secondLabel = TextView(context)
    private val result = TextView(context)
    private val diagram = ChannelDiagram(context)

    init {
        orientation = VERTICAL
        setPadding(dp(12), dp(12), dp(12), dp(12))
        fun caption(value: String, bold: Boolean = false): TextView = TextView(context).apply {
            text = value; textSize = if (bold) 15f else 13f
            setTextColor(Color.parseColor(if (bold) "#edf5f8" else "#b4c8d1"))
            if (bold) setTypeface(null, Typeface.BOLD)
            setPadding(0, dp(4), 0, dp(4)); this@WifiChannelExplorer.addView(this)
        }
        caption("Interactive 2.4 GHz channel explorer", true)
        caption("Move either slider to compare two operator-selected channel centers and nominal 20 MHz widths.")
        fun slider(label: TextView, initial: Int, name: String, change: (Int) -> Unit) {
            label.textSize = 14f; label.setTextColor(Color.parseColor("#edf5f8")); addView(label)
            addView(SeekBar(context).apply {
                max = 11; min = 1; progress = initial; contentDescription = "$name channel, 1 to 11"
                setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                    override fun onProgressChanged(seekBar: SeekBar?, progress: Int, fromUser: Boolean) { change(progress); update() }
                    override fun onStartTrackingTouch(seekBar: SeekBar?) {}
                    override fun onStopTrackingTouch(seekBar: SeekBar?) {}
                })
            }, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT))
        }
        slider(firstLabel, first, "First", { first = it })
        slider(secondLabel, second, "Second", { second = it })
        caption("Blue: first channel · Teal: second channel")
        addView(diagram, LayoutParams(LayoutParams.MATCH_PARENT, dp(112)))
        result.textSize = 14f; result.setTextColor(Color.parseColor("#a8e4de")); result.setPadding(0, dp(6), 0, dp(6)); addView(result)
        caption("Illustrative channel intervals only. This is not measured spectrum, interference, channel utilization, a recommendation, or authorization. Adjacent energy and wider channels are not modeled. U.S. channels 1–11 shown; check local rules and survey conditions.")
        caption("Reference: Cisco Wireless RF Reference Guide, updated April 18, 2024. https://www.cisco.com/c/en/us/td/docs/wireless/controller/9800/technical-reference/wireless-rf-reference-guide.html")
        update()
    }

    private fun update() {
        val a = WifiChannelExplorerModel.centerMhz(first) ?: return
        val b = WifiChannelExplorerModel.centerMhz(second) ?: return
        val comparison = WifiChannelExplorerModel.compare(first, second) ?: return
        firstLabel.text = "First: channel $first · $a MHz"
        secondLabel.text = "Second: channel $second · $b MHz"
        result.text = when {
            first == second -> "Same nominal channel · 20 MHz interval shared."
            comparison.overlapMhz > 0 -> "Nominal 20 MHz intervals overlap by ${comparison.overlapMhz} MHz."
            comparison.gapMhz == 0 -> "Nominal 20 MHz interval edges touch."
            else -> "Nominal 20 MHz intervals have a ${comparison.gapMhz} MHz gap."
        }
        diagram.update(first, second)
    }

    private class ChannelDiagram(context: Context) : View(context) {
        private var first = 1
        private var second = 6
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        fun update(a: Int, b: Int) {
            first = a; second = b
            contentDescription = "Schematic nominal 20 megahertz intervals for channels $a and $b; exact values are in the text above."
            invalidate()
        }
        override fun onDraw(canvas: Canvas) {
            super.onDraw(canvas)
            if (width <= 0 || height <= 0) return
            val density = resources.displayMetrics.density
            val left = 8f * density; val right = width - left
            if (right <= left) return
            fun x(mhz: Int) = left + (mhz - 2402) / 70f * (right - left)
            fun bar(channel: Int, y: Float, color: Int) {
                val center = WifiChannelExplorerModel.centerMhz(channel) ?: return
                paint.color = color
                canvas.drawRoundRect(x(center - 10), y, x(center + 10), y + 22f * density, 7f * density, 7f * density, paint)
            }
            bar(first, 8f * density, Color.parseColor("#579ce5"))
            bar(second, 38f * density, Color.parseColor("#65cabb"))
            paint.color = Color.parseColor("#b4c8d1"); paint.textSize = 11f * resources.displayMetrics.scaledDensity
            canvas.drawText("2402 MHz", left, 85f * density, paint)
            val end = "2472 MHz"
            canvas.drawText(end, (right - paint.measureText(end)).coerceAtLeast(left), 85f * density, paint)
        }
    }
}
