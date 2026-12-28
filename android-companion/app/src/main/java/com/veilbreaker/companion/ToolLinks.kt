package com.veilbreaker.companion

import java.math.BigDecimal
import org.json.JSONObject

/** A calculator opened with values taken from saved evidence; [values] fill its fields in order. */
data class ToolLink(val toolId: String, val label: String, val values: List<String>, val source: String)

/** Calculators that a saved capture's own numbers can fill. Values are copied as recorded, never rounded. */
object ToolLinks {
    fun fromCapture(capture: JSONObject?): List<ToolLink> {
        val observations = capture?.optJSONArray("observations") ?: return emptyList()
        val source = "Filled from the saved capture of ${capture.optString("created_utc").ifBlank { "an unknown time" }}."
        val newestFirst = (0 until minOf(observations.length(), 4096)).mapNotNull { observations.optJSONObject(it) }
            .sortedByDescending { it.optLong("elapsed_realtime_ms", -1) }
        val links = mutableListOf<ToolLink>()
        newestFirst.asSequence().flatMap { obs ->
            val cells = obs.optJSONArray("cells")
            (0 until (cells?.length() ?: 0)).asSequence().mapNotNull { cells!!.optJSONObject(it) }
        }.filter { it.optBoolean("registered", false) && it.optString("radio") == "NR" }
            .mapNotNull { whole(it.optJSONObject("identity")?.opt("nrarfcn")) }.firstOrNull()?.let { arfcn ->
                links += ToolLink("nrchannel", "Convert NR-ARFCN $arfcn to frequency", listOf(arfcn), source)
            }
        newestFirst.firstNotNullOfOrNull { obs ->
            val location = obs.optJSONObject("location")
            if (GpsSpatialModel.fix(location) == null) null
            else listOf(plain(location!!.opt("latitude_deg")), plain(location.opt("longitude_deg")))
        }?.let { (lat, lon) ->
            links += ToolLink("distance", "Measure distance from the saved location", listOf(lat, lon, "", ""), source)
        }
        return links
    }

    private fun whole(value: Any?): String? = when (value) {
        is Int, is Long -> value.toString()
        else -> null
    }

    /** The recorded number in plain decimal digits (no exponent), with its precision unchanged. */
    private fun plain(value: Any?): String = BigDecimal(value.toString()).stripTrailingZeros().toPlainString()
}
