package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

class ProjectBundleTest {
    private val now = "2026-12-28T09:00:00Z"
    private val capture = CaptureSerializer.envelope("Synthetic", "JVM fixture", "13", 33, "test", listOf(JSONObject()
        .put("radio", "LTE").put("registered", true).put("connection_status", "primary").put("age_ms", 1500)
        .put("identity", JSONObject().put("cell_id", "1234"))
        .put("signal", JSONObject().put("rsrp", CaptureSerializer.quantity(-95, "dBm", -160, -20)))), 10000L, "complete", emptyList())
    private val captureId = capture.getString("capture_id")
    private val survey = MobileSurvey.addCapture(MobileSurvey.create("Site A", now), capture, now)
    private val walk = WalkSession.finish(WalkSession.create(now), "2026-12-28T09:05:00Z", "completed")
    private val items = listOf(
        ProjectBundle.Item("capture", captureId, capture.toString().toByteArray(), latest = true),
        ProjectBundle.Item("survey", survey.getString("survey_id"), survey.toString().toByteArray()),
        ProjectBundle.Item("walk", walk.getString("session_id"), walk.toString().toByteArray()))
    private val project = items.fold(MobileProject.create("Site A", now)) { p, item ->
        MobileProject.withItem(p, item.kind, item.id, MobileProject.sha256(item.bytes), now) }

    private fun bundle(scope: String = "project", projects: List<JSONObject> = listOf(project), list: List<ProjectBundle.Item> = items): ByteArray =
        ByteArrayOutputStream().also { ProjectBundle.write(it, scope, projects, list, "0.8.40-dev", now) }.toByteArray()

    private fun entries(zip: ByteArray): List<Pair<String, ByteArray>> = ZipInputStream(ByteArrayInputStream(zip)).use { input ->
        generateSequence { input.nextEntry }.map { it.name to input.readBytes() }.toList() }

    private fun rezip(parts: List<Pair<String, ByteArray>>): ByteArray = ByteArrayOutputStream().also { out ->
        ZipOutputStream(out).use { zip -> parts.forEach { (name, bytes) -> zip.putNextEntry(ZipEntry(name)); zip.write(bytes); zip.closeEntry() } } }.toByteArray()

    private fun withManifest(change: (JSONObject) -> Unit): ByteArray {
        val parts = entries(bundle()).toMutableList()
        val manifest = JSONObject(String(parts[0].second)); change(manifest)
        parts[0] = "manifest.json" to manifest.toString().toByteArray()
        return rezip(parts)
    }

    private fun rejected(zip: ByteArray): String = assertThrows(IllegalArgumentException::class.java) {
        ProjectBundle.read(ByteArrayInputStream(zip)) }.message!!

    @Test fun writeThenReadRoundTrips() {
        val zip = bundle()
        assertEquals(listOf("manifest.json", "items/capture-$captureId.json", "items/survey-${survey.getString("survey_id")}.json",
            "items/walk-${walk.getString("session_id")}.json"), entries(zip).map { it.first })
        val manifest = JSONObject(String(entries(zip)[0].second))
        assertEquals(ProjectBundle.FORMAT, manifest.getString("format")); assertEquals(1, manifest.getInt("format_version"))
        assertEquals("0.8.40-dev", manifest.getString("app_version")); assertEquals(now, manifest.getString("created_utc"))
        assertEquals("project", manifest.getString("scope"))
        val first = manifest.getJSONArray("items").getJSONObject(0)
        assertEquals(MobileProject.sha256(items[0].bytes), first.getString("sha256")); assertEquals(items[0].bytes.size, first.getInt("bytes"))
        assertEquals(true, first.getBoolean("latest")); assertEquals(false, manifest.getJSONArray("items").getJSONObject(1).getBoolean("latest"))
        val contents = ProjectBundle.read(ByteArrayInputStream(zip))
        assertEquals("project", contents.scope); assertEquals("0.8.40-dev", contents.appVersion); assertEquals(now, contents.createdUtc)
        assertEquals(project.toString(), contents.projects.single().toString())
        assertEquals(items.map { it.kind to it.id }, contents.items.map { it.kind to it.id })
        items.zip(contents.items).forEach { (a, b) -> assertArrayEquals(a.bytes, b.bytes); assertEquals(a.latest, b.latest) }
    }

    @Test fun readRejectsUnknownVersion() =
        assertEquals("This bundle uses format version 2, which this app cannot read.", rejected(withManifest { it.put("format_version", 2) }))

    @Test fun readRejectsOtherFormat() { rejected(withManifest { it.put("format", "veilbreaker.other") }) }

    @Test fun readRejectsHashMismatch() {
        val parts = entries(bundle()).toMutableList()
        val text = String(parts[3].second).replace("completed", "interrupted")
        parts[3] = parts[3].first to text.toByteArray()
        rejected(rezip(parts))
    }

    @Test fun readRejectsExtraEntry() =
        assertEquals("The bundle contains an unexpected file: notes.txt.", rejected(rezip(entries(bundle()) + ("notes.txt" to "hi".toByteArray()))))

    @Test fun readRejectsDuplicateEntry() {
        // ZipOutputStream refuses duplicate names, so write a same-length placeholder and rename it in the raw bytes.
        val parts = entries(bundle()); val name = parts[1].first; val placeholder = name.dropLast(1) + "X"
        val raw = String(rezip(parts + (placeholder to parts[1].second)), Charsets.ISO_8859_1).replace(placeholder, name)
        assertEquals("The bundle contains $name twice.", rejected(raw.toByteArray(Charsets.ISO_8859_1)))
    }

    @Test fun readRejectsPathTraversal() {
        val parts = entries(bundle()).toMutableList(); parts[1] = "../${parts[1].first}" to parts[1].second
        rejected(rezip(parts))
    }

    @Test fun readRejectsMissingItem() = assertTrue(rejected(rezip(entries(bundle()).dropLast(1))).startsWith("The bundle is missing"))

    @Test fun readStopsAtDeclaredBytes() {
        val parts = entries(bundle()).toMutableList()
        parts[3] = parts[3].first to (parts[3].second + java.util.Random(1).let { r -> ByteArray(5_000_000).also(r::nextBytes) })
        var read = 0L
        val counting = object : InputStream() {
            val inner = ByteArrayInputStream(rezip(parts))
            override fun read(): Int = inner.read().also { if (it >= 0) read++ }
            override fun read(b: ByteArray, off: Int, len: Int): Int = inner.read(b, off, len).also { if (it > 0) read += it }
        }
        assertThrows(IllegalArgumentException::class.java) { ProjectBundle.read(counting) }
        // Random padding does not compress, so reading it all would pull about 5 MB through the stream.
        assertTrue("read $read bytes", read < 1_000_000)
    }

    @Test fun readRejectsInvalidItem() {
        val broken = JSONObject(survey.toString()).put("lifecycle", "archived")
        val list = listOf(ProjectBundle.Item("survey", broken.getString("survey_id"), broken.toString().toByteArray()))
        val parts = entries(bundle(projects = listOf(MobileProject.create("Site", now)), list = items.take(1))).toMutableList()
        val manifest = JSONObject(String(parts[0].second))
        manifest.getJSONArray("items").put(0, JSONObject().put("kind", "survey").put("id", list[0].id)
            .put("file", "items/survey-${list[0].id}.json").put("sha256", MobileProject.sha256(list[0].bytes))
            .put("bytes", list[0].bytes.size).put("latest", false))
        rejected(rezip(listOf("manifest.json" to manifest.toString().toByteArray(), "items/survey-${list[0].id}.json" to list[0].bytes)))
    }

    @Test fun readRejectsArchiveAsSurvey() {
        val archive = MobileCaptureArchive.empty(now)
        assertThrows(IllegalArgumentException::class.java) {
            bundle(projects = listOf(MobileProject.create("Site", now)), list = listOf(ProjectBundle.Item("survey", MobileCaptureArchive.ID, archive.toString().toByteArray()))) }
        rejected(withManifest { it.getJSONArray("items").getJSONObject(1).put("id", MobileCaptureArchive.ID) })
    }

    @Test fun projectScopeNeedsExactlyOneProject() {
        assertThrows(IllegalArgumentException::class.java) { bundle(projects = emptyList()) }
        assertThrows(IllegalArgumentException::class.java) { bundle(projects = listOf(project, MobileProject.create("Other", now))) }
        rejected(withManifest { it.put("projects", JSONArray()) })
        assertEquals(0, ProjectBundle.read(ByteArrayInputStream(bundle(scope = "everything", projects = emptyList()))).projects.size)
    }

    @Test fun onlyOneLatestCapture() {
        assertThrows(IllegalArgumentException::class.java) {
            bundle(list = items + ProjectBundle.Item("capture", "other-id", capture.put("capture_id", "other-id").toString().toByteArray(), latest = true)) }
    }
}
