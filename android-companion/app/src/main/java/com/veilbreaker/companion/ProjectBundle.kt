package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.time.Instant
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

/** One ZIP: a versioned manifest plus each item's exact bytes in its existing format. */
object ProjectBundle {
    const val FORMAT = "veilbreaker.mobile.project-bundle"
    const val VERSION = 1
    private const val MANIFEST = "manifest.json"
    private const val MAX_MANIFEST = 4 * 1024 * 1024
    private const val MAX_ITEM = 16 * 1024 * 1024
    private const val MAX_TOTAL = 256L * 1024 * 1024
    private const val MAX_ITEMS = 1000
    private const val MAX_PROJECTS = 100
    private const val ENTRY_TIME = 315_576_000_000L // 1980-01-01, so identical content writes identical entries
    private val hexPattern = Regex("[0-9a-f]{64}")

    class Item(val kind: String, val id: String, val bytes: ByteArray, val latest: Boolean = false)
    class Contents(val scope: String, val appVersion: String, val createdUtc: String, val projects: List<JSONObject>, val items: List<Item>)

    private fun fileName(kind: String, id: String) = "items/$kind-$id.json"

    private fun checkItems(items: List<Triple<String, String, Boolean>>, sizes: List<Long>) {
        require(items.size <= MAX_ITEMS) { "A bundle holds up to $MAX_ITEMS items." }
        val seen = HashSet<String>()
        items.forEachIndexed { index, (kind, id, latest) ->
            require(kind in MobileProject.KINDS && MobileProject.validId(kind, id)) { "Invalid $kind ID in the bundle." }
            require(!(kind == "survey" && id == MobileCaptureArchive.ID)) { "The capture archive is not a survey item." }
            require(!latest || kind == "capture") { "Only a capture can be the latest capture." }
            require(seen.add("$kind/$id")) { "The bundle lists the same $kind twice." }
            require(sizes[index] in 0..MAX_ITEM.toLong()) { "A bundle item exceeds 16 MiB." }
        }
        require(items.count { it.third } <= 1) { "A bundle has at most one latest capture." }
        require(sizes.sum() <= MAX_TOTAL) { "Too much to export in one bundle (over 256 MiB). Export projects one at a time." }
    }

    private fun checkScope(scope: String, projects: Int) {
        require(scope == "project" || scope == "everything") { "Invalid bundle scope." }
        require(projects <= MAX_PROJECTS) { "A bundle holds up to $MAX_PROJECTS projects." }
        require(scope != "project" || projects == 1) { "A project bundle holds exactly one project." }
    }

    fun write(out: OutputStream, scope: String, projects: List<JSONObject>, items: List<Item>, appVersion: String, now: String) {
        checkScope(scope, projects.size)
        projects.forEach { MobileProject.validate(it) }
        checkItems(items.map { Triple(it.kind, it.id, it.latest) }, items.map { it.bytes.size.toLong() })
        items.forEach { validateItem(it.kind, it.id, it.bytes) }
        val manifest = JSONObject().put("format", FORMAT).put("format_version", VERSION).put("app_version", appVersion)
            .put("created_utc", now).put("scope", scope).put("projects", JSONArray(projects.map { JSONObject(it.toString()) }))
            .put("items", JSONArray(items.map {
                JSONObject().put("kind", it.kind).put("id", it.id).put("file", fileName(it.kind, it.id))
                    .put("sha256", MobileProject.sha256(it.bytes)).put("bytes", it.bytes.size).put("latest", it.latest)
            }))
        val zip = ZipOutputStream(out)
        fun entry(name: String, bytes: ByteArray) {
            zip.putNextEntry(ZipEntry(name).apply { time = ENTRY_TIME }); zip.write(bytes); zip.closeEntry()
        }
        entry(MANIFEST, manifest.toString().toByteArray(Charsets.UTF_8))
        items.forEach { entry(fileName(it.kind, it.id), it.bytes) }
        zip.finish(); out.flush()
    }

    /** Checks the item's own format and that its id field matches the manifest. */
    private fun validateItem(kind: String, id: String, bytes: ByteArray) {
        val value = try { JSONObject(String(bytes, Charsets.UTF_8)) } catch (_: Exception) { throw IllegalArgumentException("The $kind $id is not valid JSON.") }
        val ownId = when (kind) {
            "capture" -> MobileSurvey.validateCapture(value)
            "survey" -> MobileSurvey.validate(value).getString("survey_id")
            else -> WalkSession.validate(value).getString("session_id")
        }
        require(ownId == id) { "The $kind $id does not match its own id." }
    }

    private fun readBounded(input: InputStream, limit: Long): ByteArray {
        val output = ByteArrayOutputStream(); val buffer = ByteArray(65536); var count = 0L
        while (true) {
            val read = input.read(buffer, 0, minOf(buffer.size.toLong(), limit + 1 - count).toInt().coerceAtLeast(1))
            if (read < 0) break
            count += read; output.write(buffer, 0, read)
            if (count > limit) break
        }
        return output.toByteArray()
    }

    private fun timestamp(value: Any?): String {
        val text = value as? String ?: throw IllegalArgumentException("Invalid bundle time.")
        require(text.length in 1..64 && runCatching { Instant.parse(text) }.isSuccess) { "Invalid bundle time." }
        return text
    }

    fun read(input: InputStream): Contents {
        val zip = ZipInputStream(input)
        val first = zip.nextEntry ?: throw IllegalArgumentException("The file is not a project bundle.")
        require(first.name == MANIFEST && !first.isDirectory) { "The file is not a project bundle." }
        val manifestBytes = readBounded(zip, MAX_MANIFEST.toLong())
        require(manifestBytes.size <= MAX_MANIFEST) { "The bundle manifest exceeds 4 MiB." }
        val manifest = try { JSONObject(String(manifestBytes, Charsets.UTF_8)) } catch (_: Exception) { throw IllegalArgumentException("The bundle manifest is not valid JSON.") }
        require(manifest.optString("format") == FORMAT) { "The file is not a project bundle." }
        val version = manifest.opt("format_version")
        require(version is Int) { "The bundle format version is missing." }
        require(version == VERSION) { "This bundle uses format version $version, which this app cannot read." }
        val appVersion = manifest.opt("app_version") as? String
        require(appVersion != null && appVersion.length in 1..64 && appVersion.none { it.isISOControl() }) { "Invalid app version in the bundle." }
        val created = timestamp(manifest.opt("created_utc"))
        val scope = manifest.optString("scope")
        val projectArray = manifest.optJSONArray("projects") ?: throw IllegalArgumentException("The bundle has no project list.")
        checkScope(scope, projectArray.length())
        val projects = (0 until projectArray.length()).map {
            MobileProject.validate(projectArray.optJSONObject(it) ?: throw IllegalArgumentException("Invalid project in the bundle."))
        }
        require(projects.map { it.getString("project_id") }.distinct().size == projects.size) { "The bundle lists the same project twice." }
        val itemArray = manifest.optJSONArray("items") ?: throw IllegalArgumentException("The bundle has no item list.")
        require(itemArray.length() <= MAX_ITEMS) { "A bundle holds up to $MAX_ITEMS items." }
        val declared = (0 until itemArray.length()).map { index ->
            val item = itemArray.optJSONObject(index) ?: throw IllegalArgumentException("Invalid item in the bundle.")
            val kind = item.optString("kind"); val id = item.optString("id"); val size = item.opt("bytes"); val latest = item.opt("latest")
            require(item.length() == 6 && item.optString("file") == fileName(kind, id) && hexPattern.matches(item.optString("sha256")) &&
                (size is Int) && latest is Boolean) { "Invalid item in the bundle." }
            item
        }
        checkItems(declared.map { Triple(it.getString("kind"), it.getString("id"), it.getBoolean("latest")) }, declared.map { it.getInt("bytes").toLong() })
        val byName = declared.associateBy { it.getString("file") }
        val found = HashMap<String, ByteArray>()
        while (true) {
            val entry = zip.nextEntry ?: break
            val expected = byName[entry.name]
            require(expected != null && !entry.isDirectory) { "The bundle contains an unexpected file: ${entry.name}." }
            require(entry.name !in found) { "The bundle contains ${entry.name} twice." }
            val size = expected.getInt("bytes")
            val bytes = readBounded(zip, size.toLong())
            require(bytes.size == size) { "${entry.name} is not the size the bundle declares." }
            require(MobileProject.sha256(bytes) == expected.getString("sha256")) { "${entry.name} does not match its fingerprint." }
            validateItem(expected.getString("kind"), expected.getString("id"), bytes)
            found[entry.name] = bytes
        }
        declared.firstOrNull { it.getString("file") !in found }?.let { throw IllegalArgumentException("The bundle is missing ${it.getString("file")}.") }
        return Contents(scope, appVersion, created, projects,
            declared.map { Item(it.getString("kind"), it.getString("id"), found.getValue(it.getString("file")), it.getBoolean("latest")) })
    }
}
