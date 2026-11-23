package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.UUID

/** A separate phone walk journal. Samples are observed independently, never interpolated. */
object WalkSession {
    const val MAX_SAMPLES = 1000
    const val MAX_BYTES = 16 * 1024 * 1024
    private const val MAX_SAMPLE_BYTES = 64 * 1024
    private val statuses = setOf("recording", "completed", "interrupted")

    private fun instant(value: Any?): String {
        require(value is String && value.length in 1..64 && runCatching { Instant.parse(value) }.isSuccess) { "Invalid walk timestamp." }
        return value
    }

    private fun integral(value: Any?, min: Long, max: Long): Boolean {
        if (value !is Number) return false
        val number = value.toDouble()
        return number.isFinite() && number >= min.toDouble() && number <= max.toDouble() && number == kotlin.math.floor(number)
    }

    private fun finiteTree(value: Any?, depth: Int = 0) {
        require(depth <= 18) { "Walk data is too deeply nested." }
        when (value) {
            null, JSONObject.NULL, is Boolean -> Unit
            is String -> require(value.length <= 8192 && value.none { it.isISOControl() && it != '\n' && it != '\t' }) { "Invalid walk text." }
            is Number -> require(value.toDouble().isFinite()) { "Non-finite walk value." }
            is JSONObject -> {
                require(value.length() <= 256) { "Too many walk fields." }
                val keys = value.keys()
                while (keys.hasNext()) {
                    val key = keys.next()
                    require(key.length in 1..128 && key.none(Char::isISOControl)) { "Invalid walk field name." }
                    finiteTree(value.opt(key), depth + 1)
                }
            }
            is JSONArray -> {
                require(value.length() <= 1000) { "Too many walk values." }
                for (i in 0 until value.length()) finiteTree(value.opt(i), depth + 1)
            }
            else -> throw IllegalArgumentException("Unsupported walk data.")
        }
    }

    private fun nullableObject(parent: JSONObject, key: String): JSONObject? {
        require(parent.has(key)) { "Missing $key observation." }
        if (parent.isNull(key)) return null
        return parent.optJSONObject(key) ?: throw IllegalArgumentException("Invalid $key observation.")
    }

    private fun location(value: JSONObject) {
        require(value.optString("status") in setOf("available", "unavailable", "disabled", "permission_denied")) { "Invalid location status." }
        require(value.optString("source") == "phone" && value.optString("provider").isNotBlank()) { "Missing location provenance." }
        if (value.optString("status") != "available") return
        fun number(key: String, low: Double, high: Double) {
            val v = value.opt(key) as? Number ?: throw IllegalArgumentException("Missing location $key.")
            require(v.toDouble().isFinite() && v.toDouble() in low..high) { "Invalid location $key." }
        }
        number("latitude_deg", -90.0, 90.0); number("longitude_deg", -180.0, 180.0)
        number("horizontal_accuracy_m", 0.0, 1e9)
        require(integral(value.opt("fix_age_ms"), 0, Long.MAX_VALUE) && integral(value.opt("fix_elapsed_realtime_ms"), 0, Long.MAX_VALUE)) { "Missing location age." }
        require(value.opt("mock") is Boolean) { "Missing mock-location flag." }
        instant(value.opt("fix_utc"))
    }

    private fun sample(value: JSONObject) {
        finiteTree(value)
        require(value.toString().toByteArray(Charsets.UTF_8).size <= MAX_SAMPLE_BYTES) { "Walk sample exceeds 64 KiB." }
        instant(value.opt("received_utc"))
        require(integral(value.opt("elapsed_realtime_ms"), 0, 1_000_000_000_000_000L)) { "Invalid monotonic receipt time." }
        val elapsed = value.getLong("elapsed_realtime_ms")
        nullableObject(value, "location")?.let { fix ->
            location(fix)
            if (fix.optString("status") == "available") {
                val fixElapsed = fix.getLong("fix_elapsed_realtime_ms")
                require(fixElapsed <= elapsed && fix.getLong("fix_age_ms") == elapsed - fixElapsed) { "Location age does not match its timestamp." }
            }
        }
        nullableObject(value, "cellular")?.let { cell ->
            val status = cell.optString("status")
            require(status in setOf("available", "empty", "timeout", "unavailable", "not_selected")) { "Invalid cellular status." }
            require(cell.optString("source") == "android_cell_info" && cell.optString("timing_note").isNotBlank()) { "Missing cellular provenance." }
            instant(cell.opt("response_received_utc"))
            val cells = cell.optJSONArray("cells") ?: throw IllegalArgumentException("Missing cellular observations.")
            require(cells.length() <= 256 && ((status == "available") == (cells.length() > 0))) { "Invalid cellular observations." }
            for (i in 0 until cells.length()) {
                val item = cells.optJSONObject(i) ?: throw IllegalArgumentException("Invalid cell observation.")
                require(item.optString("radio").isNotBlank() && item.optJSONObject("identity") != null && item.optJSONObject("signal") != null) { "Invalid cell data." }
                if (!item.isNull("age_ms")) require(integral(item.opt("age_ms"), 0, Long.MAX_VALUE)) { "Invalid modem age." }
            }
        }
        nullableObject(value, "wifi")?.let { wifi ->
            val status = wifi.optString("status")
            require(status in setOf("available", "empty", "unavailable", "not_selected")) { "Invalid Wi-Fi status." }
            require(wifi.optString("source") == "cached_android_scan" && wifi.optString("timing_note").isNotBlank()) { "Missing Wi-Fi provenance." }
            val scans = wifi.optJSONArray("results") ?: throw IllegalArgumentException("Missing Wi-Fi observations.")
            require(scans.length() <= 80 && ((status == "available") == (scans.length() > 0))) { "Invalid Wi-Fi observations." }
            for (i in 0 until scans.length()) {
                val scan = scans.optJSONObject(i) ?: throw IllegalArgumentException("Invalid Wi-Fi observation.")
                for (key in listOf("ssid", "bssid")) if (!scan.isNull(key)) {
                    val s = scan.opt(key) as? String ?: throw IllegalArgumentException("Invalid $key.")
                    require(s.length <= 256 && s.none(Char::isISOControl)) { "Invalid $key." }
                }
                if (!scan.isNull("frequency_mhz")) require(integral(scan.opt("frequency_mhz"), 1, 100000)) { "Invalid Wi-Fi frequency." }
                if (!scan.isNull("rssi_dbm")) require(integral(scan.opt("rssi_dbm"), -160, 0)) { "Invalid Wi-Fi signal." }
                val timestamp = scan.opt("scan_elapsed_realtime_us")
                if (!scan.isNull("scan_elapsed_realtime_us")) require(integral(timestamp, 0, elapsed * 1000)) { "Invalid Wi-Fi scan time." }
                if (!scan.isNull("age_ms")) {
                    require(!scan.isNull("scan_elapsed_realtime_us") && integral(scan.opt("age_ms"), 0, Long.MAX_VALUE)) { "Invalid Wi-Fi scan age." }
                    require(scan.getLong("age_ms") == elapsed - scan.getLong("scan_elapsed_realtime_us") / 1000) { "Wi-Fi scan age does not match its timestamp." }
                }
            }
        }
    }

    fun create(now: String): JSONObject = JSONObject().put("format", "veilbreaker.mobile.walk")
        .put("schema_version", 1).put("session_id", UUID.randomUUID().toString())
        .put("started_utc", instant(now)).put("status", "recording").put("samples", JSONArray())

    fun validate(session: JSONObject): JSONObject {
        finiteTree(session)
        require(session.optString("format") == "veilbreaker.mobile.walk" && session.optInt("schema_version", -1) == 1) { "Unsupported walk session." }
        val id = session.optString("session_id")
        require(runCatching { UUID.fromString(id).toString() == id }.getOrDefault(false)) { "Invalid walk session ID." }
        instant(session.opt("started_utc"))
        val status = session.optString("status")
        require(status in statuses) { "Invalid walk session status." }
        if (status == "recording") require(!session.has("ended_utc")) { "Recording session cannot have an end time." }
        else instant(session.opt("ended_utc"))
        val samples = session.optJSONArray("samples") ?: throw IllegalArgumentException("Missing walk samples.")
        require(samples.length() <= MAX_SAMPLES) { "Walk session reached its sample limit." }
        var previous = -1L
        for (i in 0 until samples.length()) {
            val point = samples.optJSONObject(i) ?: throw IllegalArgumentException("Invalid walk sample.")
            sample(point)
            val elapsed = point.getLong("elapsed_realtime_ms")
            require(elapsed > previous) { "Walk sample times must increase." }
            previous = elapsed
        }
        require(session.toString().toByteArray(Charsets.UTF_8).size <= MAX_BYTES) { "Walk session exceeds 16 MiB." }
        return session
    }

    fun append(session: JSONObject, point: JSONObject): JSONObject {
        validate(session)
        require(session.getString("status") == "recording") { "Walk session has ended." }
        val points = session.getJSONArray("samples")
        require(points.length() < MAX_SAMPLES) { "Walk session reached its sample limit." }
        sample(point)
        if (points.length() > 0) require(point.getLong("elapsed_realtime_ms") > points.getJSONObject(points.length() - 1).getLong("elapsed_realtime_ms")) { "Walk sample times must increase." }
        val copy = JSONObject(session.toString())
        copy.getJSONArray("samples").put(JSONObject(point.toString()))
        return validate(copy)
    }

    fun finish(session: JSONObject, now: String, status: String): JSONObject {
        validate(session)
        require(session.getString("status") == "recording" && status in setOf("completed", "interrupted")) { "Invalid walk finish." }
        return validate(JSONObject(session.toString()).put("status", status).put("ended_utc", instant(now)))
    }
}
