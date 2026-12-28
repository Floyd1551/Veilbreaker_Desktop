package com.veilbreaker.companion

import android.util.AtomicFile
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.File
import java.util.UUID

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ProjectBundleRestoreTest {
    private val context = RuntimeEnvironment.getApplication()
    private val now = "2026-12-28T09:00:00Z"
    private val latestFile get() = File(context.filesDir, "last-capture.json")

    private fun capture(id: String = UUID.randomUUID().toString()) = CaptureSerializer.envelope("Synthetic", "JVM fixture", "13", 33, "test", listOf(JSONObject()
        .put("radio", "LTE").put("registered", true).put("connection_status", "primary").put("age_ms", 1500)
        .put("identity", JSONObject().put("cell_id", "1234"))
        .put("signal", JSONObject().put("rsrp", CaptureSerializer.quantity(-95, "dBm", -160, -20)))), 10000L, "complete", emptyList())
        .put("capture_id", id)

    private fun item(kind: String, value: JSONObject, latest: Boolean = false): ProjectBundle.Item {
        val id = when (kind) { "capture" -> value.getString("capture_id"); "survey" -> value.getString("survey_id"); else -> value.getString("session_id") }
        return ProjectBundle.Item(kind, id, value.toString().toByteArray(), latest)
    }
    private fun survey(name: String) = MobileSurvey.addCapture(MobileSurvey.create(name, now), capture(), now)
    private fun walk() = WalkSession.finish(WalkSession.create(now), "2026-12-28T09:05:00Z", "completed")
    private fun contents(items: List<ProjectBundle.Item>, projects: List<JSONObject> = emptyList()) =
        ProjectBundle.Contents("everything", "0.8.40-dev", now, projects, items)
    private fun writeLatest(capture: JSONObject) {
        val file = AtomicFile(latestFile); val out = file.startWrite(); out.write(capture.toString().toByteArray()); file.finishWrite(out)
    }

    @Test fun restoresEverythingOntoEmptyPhone() {
        val site = survey("Site A"); val walk = walk(); val archived = capture(); val latest = capture()
        val project = MobileProject.withItem(MobileProject.create("Site A", now), "survey", site.getString("survey_id"), "0".repeat(64), now)
        val items = listOf(item("survey", site), item("walk", walk), item("capture", archived), item("capture", latest, latest = true))
        val report = ProjectBundleRestore.apply(context, contents(items, listOf(project)), now)
        assertEquals(4, report.restored); assertEquals(1, report.projectsRestored)
        assertEquals(emptyList<String>(), report.notRestored); assertEquals(emptyList<String>(), report.keptOnPhone)
        assertArrayEquals(items[0].bytes, MobileSurveyStore(context).readSource(site.getString("survey_id")))
        assertArrayEquals(items[1].bytes, WalkSessionStore(context).readSource(walk.getString("session_id")))
        assertEquals(setOf(archived.getString("capture_id"), latest.getString("capture_id")),
            MobileCaptureArchiveStore(context).list().map { it.getString("capture_id") }.toSet())
        assertArrayEquals(items[3].bytes, AtomicFile(latestFile).readFully())
        assertEquals(project.toString(), MobileProjectStore(context).load(project.getString("project_id")).toString())
    }

    @Test fun sameItemTwiceIsAlreadyPresent() {
        val items = listOf(item("survey", survey("Site A")), item("walk", walk()), item("capture", capture()))
        ProjectBundleRestore.apply(context, contents(items), now)
        val report = ProjectBundleRestore.apply(context, contents(items), now)
        assertEquals(0, report.restored); assertEquals(3, report.alreadyPresent); assertEquals(emptyList<String>(), report.keptOnPhone)
    }

    @Test fun differentSurveyWithSameIdIsKept() {
        val phone = survey("Site A"); MobileSurveyStore(context).save(phone)
        val onPhone = MobileSurveyStore(context).readSource(phone.getString("survey_id"))
        val changed = JSONObject(phone.toString()).put("name", "Site A renamed")
        val report = ProjectBundleRestore.apply(context, contents(listOf(item("survey", changed))), now)
        assertEquals(0, report.restored); assertEquals(listOf("survey Site A"), report.keptOnPhone)
        assertArrayEquals(onPhone, MobileSurveyStore(context).readSource(phone.getString("survey_id")))
    }

    @Test fun latestCaptureGoesToArchiveWhenPhoneHasOne() {
        val phoneLatest = capture(); writeLatest(phoneLatest)
        val bundled = capture()
        val report = ProjectBundleRestore.apply(context, contents(listOf(item("capture", bundled, latest = true))), now)
        assertEquals(1, report.restored)
        assertEquals(phoneLatest.toString(), String(AtomicFile(latestFile).readFully()))
        assertEquals(listOf(bundled.getString("capture_id")), MobileCaptureArchiveStore(context).list().map { it.getString("capture_id") })
    }

    private fun archivedIds() = MobileCaptureArchiveStore(context).list().map { it.getString("capture_id") }

    @Test fun latestCaptureRestoresSlotAndArchive() {
        val x = capture()
        val report = ProjectBundleRestore.apply(context, contents(listOf(item("capture", x, latest = true))), now)
        assertEquals(1, report.restored); assertEquals(emptyList<String>(), report.notRestored)
        assertArrayEquals(x.toString().toByteArray(), AtomicFile(latestFile).readFully())
        assertEquals(1, archivedIds().count { it == x.getString("capture_id") })
        val again = ProjectBundleRestore.apply(context, contents(listOf(item("capture", x, latest = true))), now)
        assertEquals(0, again.restored); assertEquals(1, again.alreadyPresent); assertEquals(emptyList<String>(), again.keptOnPhone)
    }

    @Test fun bundleFrom0840RestoresArchivedLatest() {
        val x = capture()
        val report = ProjectBundleRestore.apply(context, ProjectBundle.Contents("everything", "0.8.40-dev", now, emptyList(), listOf(item("capture", x))), now)
        assertEquals(1, report.restored); assertEquals(emptyList<String>(), report.notRestored)
        assertEquals(listOf(x.getString("capture_id")), archivedIds())
        assertFalse(latestFile.exists())
    }

    @Test fun archiveFullIsReportedNotRestored() {
        repeat(20) { MobileCaptureArchiveStore(context).add(capture()) }
        val extra = capture()
        val report = ProjectBundleRestore.apply(context, contents(listOf(item("capture", extra))), now)
        assertEquals(0, report.restored); assertEquals(1, report.notRestored.size)
        assertTrue(report.notRestored.single(), report.notRestored.single().contains("capture archive is full"))
        assertFalse(MobileCaptureArchiveStore(context).list().any { it.getString("capture_id") == extra.getString("capture_id") })
    }

    @Test fun existingProjectIsKept() {
        val phone = MobileProject.create("Site A", now); MobileProjectStore(context).save(phone)
        val changed = MobileProject.edit(phone, "Site B", null, "", null, "2026-12-28T10:00:00Z")
        val report = ProjectBundleRestore.apply(context, contents(emptyList(), listOf(changed)), now)
        assertEquals(0, report.projectsRestored); assertEquals(1, report.projectsKept)
        assertEquals("Site A", MobileProjectStore(context).load(phone.getString("project_id")).getString("name"))
    }

    @Test fun summaryWording() {
        assertEquals("Restored 5 items and 1 project. 2 were already on this phone. 1 was kept as it is on this phone because it differs: survey Site A.",
            ProjectBundleRestore.summary(ProjectBundleRestore.Report(5, 2, listOf("survey Site A"), emptyList(), 1, 0)))
        assertEquals("Restored 1 item and 0 projects. 1 was already on this phone. 2 were kept as they are on this phone because they differ: survey A, walk started $now. " +
            "1 project was kept as it is on this phone. 1 could not be restored: capture x (the capture archive is full).",
            ProjectBundleRestore.summary(ProjectBundleRestore.Report(1, 1, listOf("survey A", "walk started $now"), listOf("capture x (the capture archive is full)"), 0, 1)))
    }
}
