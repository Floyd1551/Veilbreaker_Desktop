package com.veilbreaker.companion

import android.util.AtomicFile
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.After
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.ByteArrayInputStream
import java.io.File
import java.io.FileOutputStream

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ProjectBundleSourcesTest {
    private val context = RuntimeEnvironment.getApplication()
    private val now = "2026-12-28T09:00:00Z"
    private val reserved = mutableListOf<String>()
    @After fun release() = reserved.forEach { WalkSessionStore.release(it) }

    private fun capture(id: String? = null) = CaptureSerializer.envelope("Synthetic", "JVM fixture", "13", 33, "test", listOf(JSONObject()
        .put("radio", "LTE").put("registered", true).put("connection_status", "primary").put("age_ms", 1500)
        .put("identity", JSONObject().put("cell_id", "1234"))
        .put("signal", JSONObject().put("rsrp", CaptureSerializer.quantity(-95, "dBm", -160, -20)))), 10000L, "complete", emptyList())
        .apply { if (id != null) put("capture_id", id) }

    private fun saveLatest(capture: JSONObject): ByteArray {
        val bytes = capture.toString().toByteArray()
        val file = AtomicFile(File(context.filesDir, "last-capture.json")); val out = file.startWrite(); out.write(bytes); file.finishWrite(out)
        return bytes
    }

    private fun saveSurvey(name: String): JSONObject = MobileSurvey.addCapture(MobileSurvey.create(name, now), capture(), now).also { MobileSurveyStore(context).save(it) }
    private fun saveWalk(): JSONObject = WalkSession.finish(WalkSession.create(now), "2026-12-28T09:05:00Z", "completed").also { WalkSessionStore(context).save(it) }

    @Test fun forProjectUsesExactStoredBytes() {
        val survey = saveSurvey("Site A"); val walk = saveWalk()
        val surveyBytes = MobileSurveyStore(context).readSource(survey.getString("survey_id"))
        val walkBytes = WalkSessionStore(context).readSource(walk.getString("session_id"))
        val project = MobileProject.withItem(MobileProject.withItem(MobileProject.create("Site", now),
            "survey", survey.getString("survey_id"), MobileProject.sha256(surveyBytes), now), "walk", walk.getString("session_id"), MobileProject.sha256(walkBytes), now)
        val collected = ProjectBundleSources.forProject(context, project)
        assertEquals(emptyList<String>(), collected.leftOut)
        assertArrayEquals(surveyBytes, collected.items[0].bytes); assertArrayEquals(walkBytes, collected.items[1].bytes)
        assertEquals(MobileProject.sha256(surveyBytes), ProjectBundleSources.currentSha(context, "survey", survey.getString("survey_id")))
    }

    @Test fun archivedCaptureBytesAreArchiveSerialization() {
        val archived = MobileCaptureArchiveStore(context).add(capture()).single()
        val id = archived.getString("capture_id")
        val project = MobileProject.withItem(MobileProject.create("Site", now), "capture", id, "0".repeat(64), now)
        val item = ProjectBundleSources.forProject(context, project).items.single()
        assertArrayEquals(archived.toString().toByteArray(), item.bytes)
        assertEquals(false, item.latest)
    }

    @Test fun missingItemIsLeftOutAndNamed() {
        val survey = saveSurvey("Old site"); val id = survey.getString("survey_id")
        val project = MobileProject.withItem(MobileProject.create("Site", now), "survey", id, "0".repeat(64), now)
        MobileSurveyStore(context).delete(id)
        val collected = ProjectBundleSources.forProject(context, project)
        assertEquals(0, collected.items.size)
        assertEquals(listOf("survey $id (no longer on this phone)"), collected.leftOut)
        assertNull(ProjectBundleSources.currentSha(context, "survey", id))
    }

    @Test fun everythingIncludesUnfiledAndLatest() {
        val latest = saveLatest(capture()); val archived = MobileCaptureArchiveStore(context).add(capture()).single()
        val survey = saveSurvey("Site A"); val walk = saveWalk()
        val project = MobileProject.create("Site", now).also { MobileProjectStore(context).save(it) }
        val (projects, collected) = ProjectBundleSources.everything(context)
        assertEquals(listOf(project.getString("project_id")), projects.map { it.getString("project_id") })
        assertEquals(setOf("capture" to JSONObject(String(latest)).getString("capture_id"), "capture" to archived.getString("capture_id"),
            "survey" to survey.getString("survey_id"), "walk" to walk.getString("session_id")), collected.items.map { it.kind to it.id }.toSet())
        assertArrayEquals(latest, collected.items.single { it.latest }.bytes)
        assertTrue(collected.items.none { it.id == MobileCaptureArchive.ID })
    }

    @Test fun latestAlsoArchivedIsExportedOnceAsLatest() {
        val capture = capture(); saveLatest(capture); MobileCaptureArchiveStore(context).add(capture)
        val captures = ProjectBundleSources.everything(context).second.items.filter { it.kind == "capture" }
        assertEquals(1, captures.size); assertEquals(true, captures.single().latest)
    }

    @Test fun everythingWithUnreadableProjectStoreLeavesProjectsOut() {
        java.io.File(context.filesDir, "mobile-projects").writeText("not a folder")
        val (projects, collected) = ProjectBundleSources.everything(context)
        assertEquals(emptyList<JSONObject>(), projects)
        assertTrue(collected.leftOut.toString(), "projects (could not be read)" in collected.leftOut)
    }

    @Test fun recordingReservedWalkIsLeftOut() {
        val walk = WalkSession.create(now).also { WalkSessionStore(context).save(it) }
        val id = walk.getString("session_id"); WalkSessionStore.reserve(id); reserved += id
        val collected = ProjectBundleSources.everything(context).second
        assertTrue(collected.items.none { it.kind == "walk" })
        assertEquals(listOf("walk started $now (still recording)"), collected.leftOut)
    }

    @Test fun writesContractFixture() {
        val capture = MobileCaptureArchiveStore(context).add(capture()).single()
        val survey = saveSurvey("Site A"); val walk = saveWalk()
        var project = MobileProject.edit(MobileProject.create("Site A", now), "Site A", "Main St", "Contract fixture", MobileProject.operatorLocation(45.0, -93.25, now), now)
        for ((kind, id) in listOf("capture" to capture.getString("capture_id"), "survey" to survey.getString("survey_id"), "walk" to walk.getString("session_id")))
            project = MobileProject.withItem(project, kind, id, ProjectBundleSources.currentSha(context, kind, id)!!, now)
        val collected = ProjectBundleSources.forProject(context, project)
        val file = File("build/project-bundle-fixture.zip"); file.parentFile.mkdirs()
        FileOutputStream(file).use { ProjectBundle.write(it, "project", listOf(project), collected.items, "0.8.40-dev", now) }
        assertEquals(3, ProjectBundle.read(ByteArrayInputStream(file.readBytes())).items.size)
    }
}
