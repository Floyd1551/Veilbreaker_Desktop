package com.veilbreaker.companion

import android.content.Context
import android.util.AtomicFile
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.UUID

/** Private project records, bounded and written atomically; items themselves live in their own stores. */
class MobileProjectStore(context: Context) {
    data class Listing(val projects: List<JSONObject>, val unavailable: Int)
    private val directory = File(context.filesDir, "mobile-projects")
    private val totalLimit = 16L * 1024 * 1024
    private val maxRecords = 100

    private fun validId(id: String) = runCatching { UUID.fromString(id).toString() == id }.getOrDefault(false)
    private fun file(id: String): File {
        require(validId(id)) { "Invalid project ID." }
        return File(directory, "$id.json")
    }
    private fun present(target: File) = target.exists() || File(target.path + ".bak").exists()

    fun exists(id: String): Boolean = MobileSurveyTransactions.locked { present(file(id)) }

    fun load(id: String): JSONObject = MobileSurveyTransactions.locked {
        val target = file(id)
        require(present(target)) { "Project is unavailable." }
        val bytes = AtomicFile(target).openRead().use { input ->
            val output = ByteArrayOutputStream(); val buffer = ByteArray(65536); var count = 0
            while (true) {
                val read = input.read(buffer); if (read < 0) break
                count += read; require(count <= MobileProject.MAX_BYTES) { "Project record exceeds 1 MiB." }
                output.write(buffer, 0, read)
            }
            output.toByteArray()
        }
        val project = try { JSONObject(String(bytes, Charsets.UTF_8)) } catch (_: Exception) { throw IllegalArgumentException("Project data is invalid.") }
        require(project.optString("project_id") == id) { "Project identity mismatch." }
        MobileProject.validate(project)
    }

    private fun records(): List<File> = directory.listFiles()?.filter {
        val base = it.name.removeSuffix(".bak"); base.endsWith(".json") && validId(base.removeSuffix(".json"))
    } ?: throw IllegalArgumentException("Cannot read project storage.")

    /** Saves the project only when no project has its id; returns false, changing nothing, when one does. */
    fun saveNew(project: JSONObject): Boolean = MobileSurveyTransactions.locked {
        if (exists(MobileProject.validate(project).getString("project_id"))) false else { save(project); true }
    }

    fun save(project: JSONObject) = MobileSurveyTransactions.locked {
        MobileProject.validate(project)
        val target = file(project.getString("project_id"))
        require(directory.isDirectory || directory.mkdirs()) { "Cannot create project storage." }
        val all = records()
        val ids = all.map { it.name.removeSuffix(".bak") }.distinct()
        require(present(target) || ids.size < maxRecords) { "The phone holds up to $maxRecords projects. Delete one before creating another." }
        val data = project.toString().toByteArray(Charsets.UTF_8)
        require(all.sumOf { if (it.name.removeSuffix(".bak") == target.name) 0L else it.length() } + data.size <= totalLimit) { "Project storage limit reached (16 MiB)." }
        val atomic = AtomicFile(target); val output = atomic.startWrite()
        try { output.write(data); atomic.finishWrite(output) } catch (e: Exception) { atomic.failWrite(output); throw e }
    }

    fun delete(id: String) = MobileSurveyTransactions.locked {
        val target = file(id)
        require(present(target)) { "Project is unavailable." }
        AtomicFile(target).delete()
        require(!present(target)) { "Project could not be fully deleted." }
    }

    fun list(): Listing = MobileSurveyTransactions.locked {
        if (!directory.exists()) return@locked Listing(emptyList(), 0)
        val files = records()
        val ids = files.map { it.name.removeSuffix(".bak").removeSuffix(".json") }.distinct()
        require(ids.size <= maxRecords && files.sumOf { it.length() } <= totalLimit) { "Project storage exceeds its bounds." }
        val projects = mutableListOf<JSONObject>(); var unavailable = 0
        for (id in ids) { try { projects.add(load(id)) } catch (_: Exception) { unavailable++ } }
        Listing(projects.sortedByDescending { it.getString("updated_utc") }, unavailable)
    }
}
