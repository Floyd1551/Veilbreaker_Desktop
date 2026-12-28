package com.veilbreaker.companion

import org.json.JSONObject

/** The short text summary of a saved capture, shown in Projects and in Analyze › Cellular. */
internal object CaptureSummaryText {
    fun lines(capture: JSONObject, plan: JSONObject?): List<String> {
        val observations = capture.getJSONArray("observations")
        val model = LiveOverviewModel.build(capture, plan)
        val count = observations.length()
        val lines = mutableListOf("$count observation${if (count == 1) "" else "s"} · ${capture.getJSONObject("collection").optString("outcome")}",
            "Captured ${capture.optString("created_utc", "Time unavailable")}")
        for (cell in model.cells.take(2)) {
            val metrics = cell.values.joinToString(" · ") { metric ->
                "${metric.label}: " + (metric.value?.let { "${it} ${metric.unit}" } ?: "Not exposed")
            }
            lines.add("${cell.title} · ${cell.band}\n$metrics")
        }
        if (model.cells.isEmpty()) lines.add("No registered LTE/NR cell reported.")
        model.gps?.let(lines::add)
        return lines
    }
}
