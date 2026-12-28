package com.veilbreaker.companion

import android.content.Context
import android.util.AtomicFile
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File

/** Reads the items a bundle carries from the phone's own stores, unchanged. */
object ProjectBundleSources {
    class Collected(val items: List<ProjectBundle.Item>, val leftOut: List<String>)

    internal fun latestCaptureBytes(context: Context): ByteArray? {
        val file = File(context.filesDir, "last-capture.json")
        if (!file.exists() && !File(file.path + ".bak").exists()) return null
        val bytes = AtomicFile(file).openRead().use { input ->
            val output = ByteArrayOutputStream(); val buffer = ByteArray(65536); var count = 0
            while (true) {
                val read = input.read(buffer); if (read < 0) break
                count += read; require(count <= MobileSurvey.MAX_BYTES) { "The latest capture exceeds 16 MiB." }
                output.write(buffer, 0, read)
            }
            output.toByteArray()
        }
        MobileSurvey.validateCapture(JSONObject(String(bytes, Charsets.UTF_8)))
        return bytes
    }

    private fun archived(context: Context): List<JSONObject> = MobileCaptureArchiveStore(context).list()

    /** The bytes an export would carry for this item now, or null when it is no longer on the phone. */
    private fun itemBytes(context: Context, kind: String, id: String): ByteArray? = runCatching {
        when (kind) {
            "capture" -> archived(context).firstOrNull { it.optString("capture_id") == id }?.toString()?.toByteArray(Charsets.UTF_8)
                ?: latestCaptureBytes(context)?.takeIf { JSONObject(String(it, Charsets.UTF_8)).optString("capture_id") == id }
            "survey" -> MobileSurveyStore(context).takeIf { id != MobileCaptureArchive.ID && it.exists(id) }?.readSource(id)
            "walk" -> WalkSessionStore(context).readSource(id)
            else -> null
        }
    }.getOrNull()

    fun currentSha(context: Context, kind: String, id: String): String? = itemBytes(context, kind, id)?.let { MobileProject.sha256(it) }

    fun forProject(context: Context, project: JSONObject): Collected {
        val references = MobileProject.validate(project).getJSONArray("items")
        val items = mutableListOf<ProjectBundle.Item>(); val leftOut = mutableListOf<String>()
        for (index in 0 until references.length()) {
            val reference = references.getJSONObject(index)
            val kind = reference.getString("kind"); val id = reference.getString("id")
            if (kind == "walk" && WalkSessionStore.isReserved(id)) { leftOut += "walk $id (still recording)"; continue }
            val bytes = itemBytes(context, kind, id)
            if (bytes == null) leftOut += "$kind $id (no longer on this phone)" else items += ProjectBundle.Item(kind, id, bytes)
        }
        return Collected(items, leftOut)
    }

    /** All projects, plus every capture, survey and walk on the phone, filed or not. */
    fun everything(context: Context): Pair<List<JSONObject>, Collected> {
        val items = mutableListOf<ProjectBundle.Item>(); val leftOut = mutableListOf<String>()
        val projects = runCatching { MobileProjectStore(context).list() }
            .onFailure { leftOut += "projects (could not be read)" }.getOrNull()
            ?.also { if (it.unavailable > 0) leftOut += "${it.unavailable} project(s) (could not be read)" }?.projects ?: emptyList()
        val archive = runCatching { archived(context) }.getOrElse { leftOut += "the capture archive (could not be read)"; emptyList() }
        val latest = runCatching { latestCaptureBytes(context) }.getOrElse { leftOut += "the latest capture (could not be read)"; null }
        val latestId = latest?.let { JSONObject(String(it, Charsets.UTF_8)).getString("capture_id") }
        if (latest != null && archive.none { it.optString("capture_id") == latestId }) items += ProjectBundle.Item("capture", latestId!!, latest, latest = true)
        // The latest capture is marked even when it is also archived, so a restore puts it back in both places.
        archive.forEach { val id = it.getString("capture_id"); items += ProjectBundle.Item("capture", id, it.toString().toByteArray(Charsets.UTF_8), latest = id == latestId) }
        val surveys = MobileSurveyStore(context).list()
        if (surveys.unavailable > 0) leftOut += "${surveys.unavailable} survey(s) (could not be read)"
        for (summary in surveys.surveys) {
            if (summary.id == MobileCaptureArchive.ID) continue
            runCatching { MobileSurveyStore(context).readSource(summary.id) }
                .onSuccess { items += ProjectBundle.Item("survey", summary.id, it) }.onFailure { leftOut += "survey ${summary.name} (could not be read)" }
        }
        val walks = WalkSessionStore(context).list()
        if (walks.unavailable > 0) leftOut += "${walks.unavailable} walk(s) (could not be read)"
        for (session in walks.sessions) {
            val id = session.getString("session_id")
            if (WalkSessionStore.isReserved(id)) { leftOut += "walk started ${session.optString("started_utc")} (still recording)"; continue }
            runCatching { WalkSessionStore(context).readSource(id) }
                .onSuccess { items += ProjectBundle.Item("walk", id, it) }.onFailure { leftOut += "walk started ${session.optString("started_utc")} (could not be read)" }
        }
        return projects to Collected(items, leftOut)
    }
}
