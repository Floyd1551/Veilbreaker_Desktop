package com.veilbreaker.companion

import android.content.Context
import android.util.AtomicFile
import org.json.JSONObject
import java.io.File

/** Adds a verified bundle's items and projects to the phone. Nothing already on the phone is replaced. */
object ProjectBundleRestore {
    data class Report(val restored: Int, val alreadyPresent: Int, val keptOnPhone: List<String>, val notRestored: List<String>,
                      val projectsRestored: Int, val projectsKept: Int)

    private enum class Outcome { RESTORED, PRESENT, KEPT }

    private fun label(kind: String, value: JSONObject): String = when (kind) {
        "survey" -> "survey ${value.optString("name")}"
        "walk" -> "walk started ${value.optString("started_utc")}"
        else -> "capture of ${value.optString("created_utc")}"
    }

    private fun compare(phone: ByteArray, bundle: ByteArray) = if (phone.contentEquals(bundle)) Outcome.PRESENT else Outcome.KEPT

    private fun restoreCapture(context: Context, item: ProjectBundle.Item): Outcome = MobileSurveyTransactions.locked {
        val archive = MobileCaptureArchiveStore(context)
        val archived = archive.list()
        archived.firstOrNull { it.optString("capture_id") == item.id }?.let { return@locked compare(it.toString().toByteArray(Charsets.UTF_8), item.bytes) }
        val latest = AtomicFile(File(context.filesDir, "last-capture.json"))
        val latestBytes = if (latest.baseFile.exists() || File(latest.baseFile.path + ".bak").exists()) latest.readFully() else null
        if (latestBytes != null && runCatching { JSONObject(String(latestBytes, Charsets.UTF_8)).optString("capture_id") }.getOrNull() == item.id)
            return@locked compare(latestBytes, item.bytes)
        if (item.latest && latestBytes == null) {
            val output = latest.startWrite()
            try { output.write(item.bytes); latest.finishWrite(output) } catch (e: Exception) { latest.failWrite(output); throw e }
            return@locked Outcome.RESTORED
        }
        require(archived.size < MobileSurvey.MAX_POINTS) { "the capture archive is full" }
        archive.add(JSONObject(String(item.bytes, Charsets.UTF_8)))
        Outcome.RESTORED
    }

    fun apply(context: Context, contents: ProjectBundle.Contents, now: String): Report {
        var restored = 0; var present = 0
        val kept = mutableListOf<String>(); val failed = mutableListOf<String>()
        val surveys = MobileSurveyStore(context); val walks = WalkSessionStore(context)
        for (item in contents.items) {
            val value = JSONObject(String(item.bytes, Charsets.UTF_8))
            val outcome = try {
                when (item.kind) {
                    "survey" -> if (surveys.saveNewSource(item.id, item.bytes)) Outcome.RESTORED else compare(surveys.readSource(item.id), item.bytes)
                    "walk" -> if (walks.saveNewSource(item.id, item.bytes)) Outcome.RESTORED else compare(walks.readSource(item.id), item.bytes)
                    else -> restoreCapture(context, item)
                }
            } catch (e: Exception) {
                failed += "${label(item.kind, value)} (${e.message ?: "could not be saved"})"; continue
            }
            when (outcome) {
                Outcome.RESTORED -> restored++
                Outcome.PRESENT -> present++
                Outcome.KEPT -> kept += label(item.kind,
                    if (item.kind == "survey") runCatching { surveys.load(item.id) }.getOrDefault(value) else value)
            }
        }
        var projectsRestored = 0; var projectsKept = 0
        val projects = MobileProjectStore(context)
        for (project in contents.projects) {
            try { if (projects.saveNew(project)) projectsRestored++ else projectsKept++ }
            catch (e: Exception) { failed += "project ${project.optString("name")} (${e.message ?: "could not be saved"})" }
        }
        return Report(restored, present, kept, failed, projectsRestored, projectsKept)
    }

    private fun count(n: Int, one: String, many: String) = "$n ${if (n == 1) one else many}"

    fun summary(report: Report): String = buildList {
        add("Restored ${count(report.restored, "item", "items")} and ${count(report.projectsRestored, "project", "projects")}.")
        if (report.alreadyPresent > 0) add("${report.alreadyPresent} ${if (report.alreadyPresent == 1) "was" else "were"} already on this phone.")
        if (report.keptOnPhone.isNotEmpty()) add(if (report.keptOnPhone.size == 1)
            "1 was kept as it is on this phone because it differs: ${report.keptOnPhone.single()}."
            else "${report.keptOnPhone.size} were kept as they are on this phone because they differ: ${report.keptOnPhone.joinToString(", ")}.")
        if (report.projectsKept > 0) add(if (report.projectsKept == 1) "1 project was kept as it is on this phone."
            else "${report.projectsKept} projects were kept as they are on this phone.")
        if (report.notRestored.isNotEmpty()) add("${report.notRestored.size} could not be restored: ${report.notRestored.joinToString("; ")}.")
    }.joinToString(" ")
}
