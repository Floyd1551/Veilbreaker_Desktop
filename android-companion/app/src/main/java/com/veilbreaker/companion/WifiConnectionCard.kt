package com.veilbreaker.companion

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/** Analyze › Wi-Fi: the phone's current connection, read while the module is on screen. */
class WifiConnectionCard(context: Context, onInspect: () -> Unit) : LinearLayout(context) {
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun line(size: Float, tone: String, bold: Boolean = false) = TextView(context).apply {
        textSize = size; setTextColor(Color.parseColor(tone)); if (bold) setTypeface(null, Typeface.BOLD)
        setPadding(0, dp(2), 0, dp(2)); this@WifiConnectionCard.addView(this)
    }
    private val status: TextView
    private val name: TextView
    private val frequency: TextView
    private val values: List<TextView>
    private val checked: TextView
    private val monitor = WifiConnectionMonitor(context) { details, checkedText -> render(details, checkedText) }
    val inspectButton: Button

    init {
        orientation = VERTICAL
        styleFieldCard()
        addView(TextView(context).apply { text = "Current connection"; styleSectionHeading() })
        status = line(15f, "#edf5f8", true)
        name = line(13f, "#78d8db")
        frequency = line(12f, "#b4c8d1")
        values = listOf(line(13f, "#e0edf5"), line(13f, "#e0edf5"), line(13f, "#e0edf5"))
        line(12f, "#b4c9d4").text = "Channel is derived from frequency. Link rate is negotiated, not measured throughput; sample age is not exposed."
        checked = line(11f, "#a8bfcd").apply { visibility = View.GONE }
        line(12f, "#b4c8d1").text = "Inspect connected and cached nearby networks. Stop a Desktop session before opening."
        inspectButton = Button(context).apply { text = "Inspect nearby Wi-Fi"; styleFieldButton(); setOnClickListener { onInspect() } }
        addView(inspectButton)
        addView(Button(context).apply {
            text = "About Wi-Fi signal and RSSI"; styleFieldButton()
            setOnClickListener { WirelessReferenceLibrary.entries.firstOrNull { it.id == "wifi-rssi" }?.let { ReferenceReaderDialog(context, it).show() } }
        })
        render(LiveWifiSummary.details(false, false, false, false, null, null, null, null).copy(status = "Wi-Fi monitor inactive"), "")
    }

    private fun render(details: LiveWifiSummary.Details, checkedText: String) {
        status.text = details.status
        name.text = details.name
        frequency.text = "Frequency ${details.frequency}"
        listOf("Signal" to details.signal, "Channel" to details.channel, "Link rate" to details.linkRate)
            .forEachIndexed { i, (label, value) -> values[i].text = "$label: $value" }
        checked.text = checkedText; checked.visibility = if (checkedText.isEmpty()) View.GONE else View.VISIBLE
    }

    /** Re-reads after a permission decision. */
    fun refresh() = sync()
    private fun sync() { if (!isAttachedToWindow || !isShown || windowVisibility != View.VISIBLE) monitor.stop() else monitor.start() }
    override fun onAttachedToWindow() { super.onAttachedToWindow(); sync() }
    override fun onDetachedFromWindow() { monitor.stop(); super.onDetachedFromWindow() }
    override fun onWindowVisibilityChanged(visibility: Int) { super.onWindowVisibilityChanged(visibility); if (isAttachedToWindow) sync() }
    override fun onVisibilityChanged(changedView: View, visibility: Int) { super.onVisibilityChanged(changedView, visibility); if (isAttachedToWindow) sync() }
}
