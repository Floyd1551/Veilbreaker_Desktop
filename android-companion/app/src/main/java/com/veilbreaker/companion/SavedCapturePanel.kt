package com.veilbreaker.companion

import android.content.Context
import android.graphics.Color
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject

/** The latest saved capture, opened in place under the live cellular view. */
class SavedCapturePanel(context: Context, onExport: () -> Unit, private val onTool: (ToolLink) -> Unit) : LinearLayout(context) {
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private val summary = TextView(context)
    private val visuals = CellularVisuals(context)
    private val related = LinearLayout(context).apply { orientation = VERTICAL }
    private var capture: JSONObject? = null

    val isEmpty: Boolean get() = capture == null
    var expanded: Boolean = false
        set(value) { field = value && capture != null; visibility = if (field) View.VISIBLE else View.GONE }

    init {
        orientation = VERTICAL
        styleFieldCard()
        addView(TextView(context).apply { text = "Latest saved capture"; styleSectionHeading() })
        summary.apply { textSize = 13f; setTextColor(Color.parseColor("#b4c8d1")); setPadding(0, dp(4), 0, dp(6)) }
        addView(summary)
        addView(visuals)
        addView(related)
        addView(Button(context).apply { text = "Export in Projects"; styleFieldButton(); setOnClickListener { onExport() } })
        visibility = View.GONE
    }

    fun show(capture: JSONObject?, plan: JSONObject?) {
        this.capture = capture
        summary.text = capture?.let { runCatching { CaptureSummaryText.lines(it, plan).joinToString("\n") }.getOrDefault("Capture summary unavailable.") } ?: ""
        visuals.showCapture(capture, plan)
        related.removeAllViews()
        val links = runCatching { ToolLinks.fromCapture(capture) }.getOrDefault(emptyList())
        if (links.isNotEmpty()) {
            related.addView(TextView(context).apply { text = "Related tools"; textSize = 14f; setTextColor(Color.parseColor("#edf5f8")); setPadding(0, dp(6), 0, dp(2)) })
            links.forEach { link ->
                related.addView(Button(context).apply { text = link.label; styleFieldButton(); setOnClickListener { onTool(link) } })
            }
        }
        if (capture == null) expanded = false
    }
}
