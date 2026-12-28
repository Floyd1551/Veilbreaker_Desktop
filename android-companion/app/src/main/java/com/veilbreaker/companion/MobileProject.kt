package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest
import java.time.Instant
import java.util.UUID

/** A site grouping that references captures, surveys and walks by id; it never holds or changes them. */
object MobileProject {
    const val FORMAT = "veilbreaker.mobile.project"
    private val RECORD_KEYS = setOf("format", "schema_version", "project_id", "name", "site_name", "location", "notes",
        "created_utc", "updated_utc", "items")
    const val MAX_ITEMS = 200
    const val MAX_BYTES = 1048576
    val KINDS = listOf("capture", "survey", "walk")
    private val hexPattern = Regex("[0-9a-f]{64}")
    private val capturePattern = Regex("[A-Za-z0-9_-]{1,128}")
    private val surveyPattern = Regex("[a-f0-9-]{36}")

    private fun uuid(value: String): Boolean = runCatching { UUID.fromString(value).toString() == value }.getOrDefault(false)

    /** Each kind keeps its own existing id rule: captures as MobileSurvey accepts them, surveys and walks as their stores do. */
    fun validId(kind: String, id: String): Boolean = when (kind) {
        "capture" -> capturePattern.matches(id)
        "survey" -> surveyPattern.matches(id)
        "walk" -> uuid(id)
        else -> false
    }

    private fun timestamp(value: Any?): String {
        val text = value as? String ?: throw IllegalArgumentException("Invalid timestamp.")
        require(text.length in 1..64 && text.endsWith("Z") && runCatching { Instant.parse(text) }.isSuccess) { "Invalid timestamp." }
        return text
    }

    private fun label(value: String, what: String): String {
        val trimmed = value.trim()
        require(trimmed.isNotEmpty() && trimmed.length <= 80 && trimmed.none { it.isISOControl() }) { "$what must contain 1–80 printable characters." }
        return trimmed
    }

    private fun notes(value: String): String {
        require(value.length <= 2000 && value.none { it.isISOControl() && it != '\n' }) { "Notes may hold up to 2000 characters; only line breaks are allowed as control characters." }
        return value
    }

    private fun coordinate(value: Any?, limit: Double, what: String): Double {
        val number = (value as? Number)?.toDouble() ?: throw IllegalArgumentException("$what is missing.")
        require(number.isFinite() && number in -limit..limit) { "$what must be between -$limit and $limit." }
        return number
    }

    fun create(name: String, now: String): JSONObject = validate(JSONObject()
        .put("format", FORMAT).put("schema_version", 1).put("project_id", UUID.randomUUID().toString())
        .put("name", label(name, "Project name")).put("site_name", JSONObject.NULL).put("location", JSONObject.NULL)
        .put("notes", "").put("created_utc", timestamp(now)).put("updated_utc", now).put("items", JSONArray()))

    fun operatorLocation(lat: Double, lon: Double, now: String): JSONObject = validLocation(JSONObject()
        .put("latitude", coordinate(lat, 90.0, "Latitude")).put("longitude", coordinate(lon, 180.0, "Longitude"))
        .put("source", "operator").put("entered_utc", timestamp(now)))

    /** The newest valid fix in the capture, with where it came from; null when the capture has no fix. */
    fun captureLocation(capture: JSONObject): JSONObject? {
        val observations = capture.optJSONArray("observations") ?: return null
        val id = capture.optString("capture_id").takeIf { capturePattern.matches(it) } ?: return null
        val newestFirst = (0 until minOf(observations.length(), 4096)).mapNotNull { observations.optJSONObject(it) }
            .sortedByDescending { it.optLong("elapsed_realtime_ms", -1) }
        val fix = newestFirst.firstNotNullOfOrNull { GpsSpatialModel.fix(it.optJSONObject("location")) } ?: return null
        return validLocation(JSONObject().put("latitude", fix.latitude).put("longitude", fix.longitude)
            .put("source", "capture").put("capture_id", id)
            .put("fix_utc", fix.fixUtc ?: JSONObject.NULL).put("mock", fix.mock ?: JSONObject.NULL))
    }

    private fun validLocation(location: JSONObject): JSONObject {
        coordinate(location.opt("latitude"), 90.0, "Latitude"); coordinate(location.opt("longitude"), 180.0, "Longitude")
        when (location.optString("source")) {
            "operator" -> { require(location.length() == 4) { "Invalid project location." }; timestamp(location.opt("entered_utc")) }
            "capture" -> {
                require(location.length() == 6 && capturePattern.matches(location.optString("capture_id"))) { "Invalid project location." }
                if (!location.isNull("fix_utc")) timestamp(location.opt("fix_utc"))
                require(location.isNull("mock") || location.opt("mock") is Boolean) { "Invalid project location." }
            }
            else -> throw IllegalArgumentException("Invalid project location source.")
        }
        return location
    }

    fun validate(project: JSONObject): JSONObject {
        require(project.opt("format") == FORMAT && project.opt("schema_version") == 1) { "Unsupported project record." }
        require(project.keys().asSequence().toSet() == RECORD_KEYS) { "Invalid project record fields." }
        require(uuid(project.opt("project_id") as? String ?: "")) { "Invalid project ID." }
        val name = project.opt("name") as? String ?: throw IllegalArgumentException("Invalid project name.")
        require(name == label(name, "Project name")) { "Invalid project name." }
        if (!project.isNull("site_name")) {
            val site = project.opt("site_name") as? String ?: throw IllegalArgumentException("Invalid site name.")
            require(site == label(site, "Site name")) { "Invalid site name." }
        }
        if (!project.isNull("location")) validLocation(project.optJSONObject("location") ?: throw IllegalArgumentException("Invalid project location."))
        notes(project.opt("notes") as? String ?: throw IllegalArgumentException("Invalid project notes."))
        timestamp(project.opt("created_utc")); timestamp(project.opt("updated_utc"))
        val items = project.optJSONArray("items") ?: throw IllegalArgumentException("Invalid project items.")
        require(items.length() <= MAX_ITEMS) { "A project holds up to $MAX_ITEMS items." }
        val seen = HashSet<String>()
        for (index in 0 until items.length()) {
            val item = items.optJSONObject(index) ?: throw IllegalArgumentException("Invalid project item.")
            val kind = item.opt("kind") as? String; val id = item.opt("id") as? String; val sha = item.opt("sha256_when_added") as? String
            require(item.length() == 4 && kind != null && id != null && sha != null && validId(kind, id) && hexPattern.matches(sha)) { "Invalid project item." }
            timestamp(item.opt("added_utc"))
            require(seen.add("$kind/$id")) { "Duplicate item in project." }
        }
        require(project.toString().toByteArray(Charsets.UTF_8).size <= MAX_BYTES) { "Project record exceeds 1 MiB." }
        return project
    }

    private fun copy(project: JSONObject) = JSONObject(validate(project).toString())

    fun edit(project: JSONObject, name: String, siteName: String?, notes: String, location: JSONObject?, now: String): JSONObject =
        validate(copy(project).put("name", label(name, "Project name"))
            .put("site_name", siteName?.let { label(it, "Site name") } ?: JSONObject.NULL)
            .put("notes", notes(notes)).put("location", location?.let { validLocation(JSONObject(it.toString())) } ?: JSONObject.NULL)
            .put("updated_utc", timestamp(now)))

    fun withItem(project: JSONObject, kind: String, id: String, sha256: String, now: String): JSONObject {
        require(validId(kind, id)) { "Invalid $kind ID." }
        require(hexPattern.matches(sha256)) { "Invalid item fingerprint." }
        val result = copy(project); val items = result.getJSONArray("items")
        require((0 until items.length()).none { items.getJSONObject(it).let { item -> item.getString("kind") == kind && item.getString("id") == id } }) {
            "This $kind is already in this project."
        }
        require(items.length() < MAX_ITEMS) { "A project holds up to $MAX_ITEMS items." }
        items.put(JSONObject().put("kind", kind).put("id", id).put("sha256_when_added", sha256).put("added_utc", timestamp(now)))
        return validate(result.put("updated_utc", now))
    }

    fun withoutItem(project: JSONObject, kind: String, id: String, now: String): JSONObject {
        val result = copy(project); val items = result.getJSONArray("items"); val kept = JSONArray()
        for (index in 0 until items.length()) items.getJSONObject(index).let { if (it.getString("kind") != kind || it.getString("id") != id) kept.put(it) }
        require(kept.length() < items.length()) { "This $kind is no longer in this project." }
        return validate(result.put("items", kept).put("updated_utc", timestamp(now)))
    }

    fun sha256(bytes: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
}
