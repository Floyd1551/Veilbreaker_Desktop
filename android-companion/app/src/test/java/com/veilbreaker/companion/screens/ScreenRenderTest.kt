package com.veilbreaker.companion.screens

import android.app.Activity
import android.os.Bundle
import com.veilbreaker.companion.GpsMapActivity
import com.veilbreaker.companion.MainActivity
import com.veilbreaker.companion.MobileProject
import com.veilbreaker.companion.MobileProjectStore
import android.widget.TextView
import android.widget.Button
import com.veilbreaker.companion.WalkTestActivity
import com.veilbreaker.companion.WifiSnapshotActivity
import com.veilbreaker.companion.AnalyzeModule
import com.veilbreaker.companion.Destination
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.android.controller.ActivityController
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowLooper

/**
 * Off-device renders of every Mobile screen for the 1.0 screen audit.
 * These are not phone evidence: no permissions, SIM, GPS fix or USB device exist here.
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreenRenderTest {
    private val scales = listOf(1.0f, 1.3f, 2.0f)

    @After fun resetFontScale() { RuntimeEnvironment.setFontScale(1.0f) }

    private fun sectionsFor(page: Destination) = if (page == Destination.ANALYZE) AnalyzeModule.entries else listOf(AnalyzeModule.CELLULAR)

    private fun render(controller: ActivityController<out Activity>, name: String, findings: MutableList<LayoutFinding>) {
        val activity = controller.get()
        ScreenCapture.settle(activity)
        assertFalse(name, ScreenCapture.isBlank(ScreenCapture.save(activity, name)))
        findings += LayoutChecker.check(name, activity.window.decorView)
        controller.pause().stop().destroy()
        ShadowLooper.idleMainLooper()
        assertTrue("$name was not shut down", activity.isDestroyed)
    }

    /** Every control is at least 48 dp and named, and no text is cut off except deliberate ellipsis. */
    private fun assertTouchableAndNamed(findings: List<LayoutFinding>) {
        val bad = findings.filter { it.kind == "small-target" || it.kind == "unlabelled-control" }
        assertTrue(bad.joinToString("\n") { "${it.screen} ${it.kind} ${it.viewId} '${it.text}' ${it.detail}" }, bad.isEmpty())
        // Deliberately ellipsized previews (Tools list) are the only clipped text allowed.
        val clipped = findings.filter { it.kind == "clipped-text" && !it.detail.startsWith("ellipsized") }
        assertTrue(clipped.joinToString("\n") { "${it.screen} ${it.viewId} '${it.text}' ${it.detail}" }, clipped.isEmpty())
    }

    @Test fun everyMainPageRenders() {
        val findings = mutableListOf<LayoutFinding>()
        var count = 0
        for (scale in scales) for (page in Destination.entries) for (section in sectionsFor(page)) {
            RuntimeEnvironment.setFontScale(scale)
            val state = Bundle().apply { putString("destination", page.name); putString("analyze_module", section.name) }
            val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state)
            render(controller, "main-${page.name.lowercase()}-s${section.ordinal}-fs${(scale * 100).toInt()}", findings)
            count++
        }
        assertEquals(24, count)
        ScreenCapture.writeFindings("main", findings)
        assertTouchableAndNamed(findings)
    }

    /** Projects with one saved project, as a list and opened, at 100% and 200% text. */
    @Test fun projectsWithOneProjectRenders() {
        val findings = mutableListOf<LayoutFinding>()
        val now = "2026-12-28T09:00:00Z"
        val project = MobileProject.withItem(MobileProject.edit(MobileProject.create("Site A", now), "Site A", "Main St",
            "North roof access by ladder.", MobileProject.operatorLocation(45.0, -93.25, now), now),
            "survey", "11111111-1111-4111-8111-111111111111", "0".repeat(64), now)
        MobileProjectStore(RuntimeEnvironment.getApplication()).save(project)
        for (scale in scales) for (opened in listOf(false, true)) {
            RuntimeEnvironment.setFontScale(scale)
            val state = Bundle().apply { putString("destination", Destination.PROJECTS.name) }
            val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state)
            if (opened) {
                val activity = controller.get(); ScreenCapture.settle(activity)
                fun all(v: android.view.View): List<android.view.View> = listOf(v) + if (v is android.view.ViewGroup) (0 until v.childCount).flatMap { all(v.getChildAt(it)) } else emptyList()
                all(activity.window.decorView).filterIsInstance<TextView>().single { it !is Button && it.isClickable && it.text.startsWith("Site A · ") }.performClick()
            }
            render(controller, "main-projects-one${if (opened) "-open" else ""}-fs${(scale * 100).toInt()}", findings)
        }
        ScreenCapture.writeFindings("projects", findings)
        assertTouchableAndNamed(findings)
    }

    private fun allViews(v: android.view.View): List<android.view.View> = listOf(v) + if (v is android.view.ViewGroup) (0 until v.childCount).flatMap { allViews(v.getChildAt(it)) } else emptyList()
    private fun shownButton(activity: Activity, text: String) = allViews(activity.window.decorView).filterIsInstance<Button>().single { it.isShown && it.text == text }

    /** The New project editor, with every location choice, at each font size: targets, names and no clipping. */
    @Test fun projectEditorRenders() {
        val findings = mutableListOf<LayoutFinding>()
        for (scale in scales) {
            RuntimeEnvironment.setFontScale(scale)
            val state = Bundle().apply { putString("destination", Destination.PROJECTS.name) }
            val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state)
            val activity = controller.get(); ScreenCapture.settle(activity)
            shownButton(activity, "New project").performClick(); ShadowLooper.idleMainLooper()
            val dialog = org.robolectric.shadows.ShadowDialog.getLatestDialog()
            assertTrue("editor did not open", dialog != null && dialog.isShowing)
            val name = "main-projects-editor-fs${(scale * 100).toInt()}"
            // Choosing typed coordinates shows the latitude and longitude fields, so they are checked too.
            allViews(dialog.window!!.decorView).filterIsInstance<android.widget.RadioButton>().single { it.text == "Enter latitude and longitude" }.performClick()
            ShadowLooper.idleMainLooper()
            assertTrue(allViews(dialog.window!!.decorView).filterIsInstance<android.widget.EditText>().any { it.isShown && it.hint == "Latitude" })
            findings += LayoutChecker.check(name, dialog.window!!.decorView)
            dialog.dismiss()
            controller.pause().stop().destroy(); ShadowLooper.idleMainLooper()
        }
        ScreenCapture.writeFindings("projects-editor", findings)
        assertTouchableAndNamed(findings)
    }

    /** A long result (a restore that kept and left out items) wraps instead of being cut off, at each font size. */
    @Test fun projectResultTextRenders() {
        val findings = mutableListOf<LayoutFinding>()
        val long = "Restored 3 items and 1 project. Kept on this phone because they differ: capture 11111111-1111-4111-8111-111111111111, " +
            "survey 22222222-2222-4222-8222-222222222222. Left out: walks (could not be read), projects (could not be read).\nSaved projects could not be read."
        for (scale in scales) {
            RuntimeEnvironment.setFontScale(scale)
            val state = Bundle().apply { putString("destination", Destination.PROJECTS.name) }
            val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state)
            val activity = controller.get(); ScreenCapture.settle(activity)
            allViews(activity.window.decorView).filterIsInstance<com.veilbreaker.companion.ProjectsWorkspace>().single().finish(long)
            ScreenCapture.settle(activity)
            assertTrue(allViews(activity.window.decorView).filterIsInstance<TextView>().any { it.isShown && it.text.toString() == long })
            render(controller, "main-projects-result-fs${(scale * 100).toInt()}", findings)
        }
        ScreenCapture.writeFindings("projects-result", findings)
        assertTouchableAndNamed(findings)
    }

    @Test fun secondaryActivitiesRender() {
        val findings = mutableListOf<LayoutFinding>()
        val screens = listOf(
            "wifi" to WifiSnapshotActivity::class.java,
            "gps" to GpsMapActivity::class.java,
            "walk" to WalkTestActivity::class.java,
        )
        for (scale in scales) for ((name, type) in screens) {
            RuntimeEnvironment.setFontScale(scale)
            render(Robolectric.buildActivity(type).setup(), "$name-fs${(scale * 100).toInt()}", findings)
        }
        ScreenCapture.writeFindings("secondary", findings)
        assertTouchableAndNamed(findings)
    }

    /** Android 13 and earlier scale text linearly; Android 14+ compresses large sizes, so 200% is rendered on both. */
    @Test @Config(sdk = [33]) fun largeTextRendersOnAndroid13() {
        val findings = mutableListOf<LayoutFinding>()
        RuntimeEnvironment.setFontScale(2.0f)
        for (page in Destination.entries) for (section in sectionsFor(page)) {
            val state = Bundle().apply { putString("destination", page.name); putString("analyze_module", section.name) }
            render(Robolectric.buildActivity(MainActivity::class.java).setup(state), "main-${page.name.lowercase()}-s${section.ordinal}-fs200-api33", findings)
        }
        for ((name, type) in listOf("wifi" to WifiSnapshotActivity::class.java, "gps" to GpsMapActivity::class.java, "walk" to WalkTestActivity::class.java)) {
            render(Robolectric.buildActivity(type).setup(), "$name-fs200-api33", findings)
        }
        ScreenCapture.writeFindings("api33", findings)
        assertTouchableAndNamed(findings)
    }

    @Test fun findingsReportHasHeader() {
        ScreenCapture.writeFindings("header-check", emptyList())
        val lines = ScreenCapture.findingsFile().readLines()
        assertEquals("screen\tkind\tviewId\ttext\tdetail", lines.first())
        assertTrue(ScreenCapture.findingsFile().exists())
    }
}
