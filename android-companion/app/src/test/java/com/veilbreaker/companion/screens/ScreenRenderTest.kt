package com.veilbreaker.companion.screens

import android.app.Activity
import android.os.Bundle
import com.veilbreaker.companion.GpsMapActivity
import com.veilbreaker.companion.MainActivity
import com.veilbreaker.companion.WalkTestActivity
import com.veilbreaker.companion.WifiSnapshotActivity
import com.veilbreaker.companion.WorkspacePage
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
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

    private fun sectionsFor(page: WorkspacePage) = if (page == WorkspacePage.DIAGNOSE) (0..4).toList() else listOf(0)

    private fun render(activity: Activity, name: String, findings: MutableList<LayoutFinding>) {
        ShadowLooper.idleMainLooper()
        assertFalse(name, ScreenCapture.isBlank(ScreenCapture.save(activity, name)))
        findings += LayoutChecker.check(name, activity.window.decorView)
    }

    @Test fun everyMainPageRenders() {
        val findings = mutableListOf<LayoutFinding>()
        var count = 0
        for (scale in scales) for (page in WorkspacePage.entries) for (section in sectionsFor(page)) {
            RuntimeEnvironment.setFontScale(scale)
            val state = Bundle().apply { putInt("workspace_page", page.ordinal); putInt("diagnose_section", section) }
            val activity = Robolectric.buildActivity(MainActivity::class.java).setup(state).get()
            render(activity, "main-${page.name.lowercase()}-s$section-fs${(scale * 100).toInt()}", findings)
            count++
        }
        assertEquals(27, count)
        ScreenCapture.writeFindings("main", findings)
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
            val activity = Robolectric.buildActivity(type).setup().get()
            render(activity, "$name-fs${(scale * 100).toInt()}", findings)
        }
        ScreenCapture.writeFindings("secondary", findings)
    }

    @Test fun findingsReportHasHeader() {
        ScreenCapture.writeFindings("header-check", emptyList())
        val lines = ScreenCapture.findingsFile().readLines()
        assertEquals("screen\tkind\tviewId\ttext\tdetail", lines.first())
        assertTrue(ScreenCapture.findingsFile().exists())
    }
}
