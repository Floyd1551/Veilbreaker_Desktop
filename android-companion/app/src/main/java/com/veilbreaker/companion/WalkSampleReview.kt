package com.veilbreaker.companion

import org.json.JSONObject

/** Human-readable raw observations. Timed independently; never an estimated radio position. */
internal object WalkSampleReview {
    private fun number(value: Any?): Number? = (value as? Number)?.takeIf { it.toDouble().isFinite() }
    private fun age(value: Any?): String = number(value)?.toLong()?.takeIf { it >= 0 }?.let { "$it ms old at receipt" } ?: "age unavailable"
    private fun safe(value: Any?): String? = (value as? String)?.takeIf { it.isNotBlank() && it != "null" }

    fun describe(sample: JSONObject): String {
        val lines = mutableListOf("Location and radio timing are independent; position alignment is not verified.")
        lines += "Sample received: ${safe(sample.opt("received_utc")) ?: "time unavailable"}"
        val fix = sample.optJSONObject("location")
        if (fix?.optString("status") == "available") {
            val lat = number(fix.opt("latitude_deg")); val lon = number(fix.opt("longitude_deg"))
            val coordinates = if (lat != null && lon != null) "$lat, $lon" else "coordinates unavailable"
            val accuracy = number(fix.opt("horizontal_accuracy_m"))?.let { "±$it m" } ?: "accuracy unavailable"
            val mock = when (fix.opt("mock")) { true -> "mock location"; false -> "not marked mock"; else -> "mock status unknown" }
            lines += "\nLocation: $coordinates · $accuracy\n${age(fix.opt("fix_age_ms"))} · $mock\nFix time: ${safe(fix.opt("fix_utc")) ?: "unavailable"} · provider: ${safe(fix.opt("provider")) ?: "unavailable"}"
        } else lines += "\nLocation unavailable${safe(fix?.opt("status"))?.let { " ($it)" } ?: ""}"

        val cell = sample.optJSONObject("cellular")
        val status = safe(cell?.opt("status")) ?: "unavailable"
        val cells = cell?.optJSONArray("cells")
        val registered = (0 until (cells?.length() ?: 0)).mapNotNull { cells?.optJSONObject(it) }.filter { it.optBoolean("registered", false) }
        val slot = number(cell?.opt("sim_slot_index"))?.toInt()?.takeIf { it >= 0 }?.let { " · SIM ${it + 1}" } ?: ""
        lines += "\nCellular $status$slot · response ${safe(cell?.opt("response_received_utc")) ?: "time unavailable"}"
        if (registered.isEmpty()) lines += "No registered cell in this sample."
        registered.take(24).forEach { radio ->
            val identity = radio.optJSONObject("identity")
            val signal = radio.optJSONObject("signal")
            val identifiers = listOf("operator_alpha_long" to "Operator", "mcc" to "MCC", "mnc" to "MNC", "pci" to "PCI", "earfcn" to "EARFCN", "nrarfcn" to "NR-ARFCN", "cell_id" to "Cell ID", "bands" to "Reported bands")
                .mapNotNull { (key, title) -> identity?.opt(key)?.takeIf { it != JSONObject.NULL }?.toString()?.let { "$title $it" } }
            val metrics = listOf("rsrp" to "RSRP", "rsrq" to "RSRQ", "rssnr" to "SINR", "ss_rsrp" to "SS-RSRP", "ss_rsrq" to "SS-RSRQ", "ss_sinr" to "SS-SINR", "rssi" to "RSSI", "rscp" to "RSCP", "cdma_rssi" to "CDMA RSSI")
                .mapNotNull { (key, title) ->
                    val quantity = signal?.optJSONObject(key) ?: return@mapNotNull null
                    val value = number(quantity.opt("value")) ?: return@mapNotNull null
                    val unit = safe(quantity.opt("unit")) ?: return@mapNotNull null
                    "$title $value $unit"
                }
            lines += listOf(safe(radio.opt("radio")) ?: "Radio unavailable", age(radio.opt("age_ms"))).joinToString(" · ")
            if (identifiers.isNotEmpty()) lines += identifiers.joinToString(" · ")
            lines += if (metrics.isEmpty()) "Signal metrics unavailable" else metrics.joinToString(" · ")
        }

        val wifi = sample.optJSONObject("wifi")
        val wifiStatus = safe(wifi?.opt("status")) ?: "unavailable"
        val rows = wifi?.optJSONArray("results")
        lines += "\nWi-Fi $wifiStatus · Android cached scans; not a verified location"
        if (rows == null || rows.length() == 0) lines += "No cached Wi-Fi results in this sample."
        else for (i in 0 until minOf(rows.length(), 80)) {
            val row = rows.optJSONObject(i) ?: continue
            val name = safe(row.opt("ssid")) ?: "SSID not exposed"
            val bssid = safe(row.opt("bssid")) ?: "BSSID not exposed"
            val signal = number(row.opt("rssi_dbm"))?.let { "$it dBm" } ?: "signal unavailable"
            val frequency = number(row.opt("frequency_mhz"))?.let { "$it MHz" } ?: "frequency unavailable"
            lines += "$name · $bssid\n$signal · $frequency · ${age(row.opt("age_ms"))}"
        }
        return lines.joinToString("\n")
    }
}
