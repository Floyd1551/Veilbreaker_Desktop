package com.veilbreaker.companion.screens

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import android.util.AtomicFile
import com.veilbreaker.companion.CaptureSerializer
import com.veilbreaker.companion.GpsMapActivity
import com.veilbreaker.companion.MainActivity
import com.veilbreaker.companion.NetworkInventoryWorkspace
import com.veilbreaker.companion.NetworkTestWorkspace
import com.veilbreaker.companion.WalkTestActivity
import com.veilbreaker.companion.WifiSnapshotActivity
import com.veilbreaker.companion.plotCaption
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
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** What each screen shows in its empty, permission-denied state: enabled states, reasons, labels and styles. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreenStateTest {
    private val reviewReason = "No saved capture yet. Capture cellular evidence first."

    @After fun resetFontScale() { RuntimeEnvironment.setFontScale(1.0f) }

    private fun launch(page: WorkspacePage, section: Int = 0): MainActivity {
        val state = Bundle().apply { putInt("workspace_page", page.ordinal); putInt("diagnose_section", section) }
        val activity = Robolectric.buildActivity(MainActivity::class.java).setup(state).get()
        ScreenCapture.settle(activity)
        return activity
    }

    private fun root(activity: Activity): View = activity.window.decorView

    private fun allViews(view: View): List<View> =
        listOf(view) + if (view is ViewGroup) (0 until view.childCount).flatMap { allViews(view.getChildAt(it)) } else emptyList()

    private fun textViews(activity: Activity, text: String) =
        allViews(root(activity)).filterIsInstance<TextView>().filter { it !is Button && it.text.toString() == text }

    private fun visibleTexts(activity: Activity) =
        allViews(root(activity)).filterIsInstance<TextView>().filter { it !is Button && it.isShown }.map { it.text.toString() }

    private fun buttons(activity: Activity, text: String) =
        allViews(root(activity)).filterIsInstance<Button>().filter { it.text.toString() == text }

    private fun button(activity: Activity, text: String): Button = buttons(activity, text).single()

    @Test fun inputSettingsPointsAtTheButtonAbove() {
        val texts = visibleTexts(launch(WorkspacePage.DIAGNOSE, 0))
        assertTrue(texts.toString(), texts.none { it.endsWith("in Input settings.") })
        assertTrue(texts.toString(), "Tap Permissions and refresh SIMs above to grant phone permissions." in texts)
    }

    @Test fun overviewStillPointsToInputSettings() {
        val texts = visibleTexts(launch(WorkspacePage.LIVE))
        assertTrue(texts.toString(), "Grant the required phone permissions in Input settings." in texts)
    }

    @Test fun reviewButtonsExplainWhyDisabled() {
        val activity = launch(WorkspacePage.DIAGNOSE, 0)
        val review = buttons(activity, "Review latest saved capture")
        assertEquals(2, review.size)
        assertTrue(review.none { it.isEnabled })
        assertTrue(visibleTexts(activity).count { it == reviewReason } >= 2)
    }

    @Test fun browseCellsDisabledWithoutCapture() {
        assertFalse(button(launch(WorkspacePage.REPORTS), "Browse captured cells").isEnabled)
    }

    @Test fun stopDisabledWhileDisconnected() {
        assertFalse(button(launch(WorkspacePage.DIAGNOSE, 3), "Stop and disconnect").isEnabled)
    }

    @Test fun refusedConnectKeepsStopDisabled() {
        val activity = launch(WorkspacePage.DIAGNOSE, 3)
        button(activity, "Connect to Veilbreaker").performClick()
        ScreenCapture.settle(activity)
        assertFalse(button(activity, "Stop and disconnect").isEnabled)
        assertTrue(visibleTexts(activity).toString(), "Grant the required phone permissions in Input settings." in visibleTexts(activity))
    }

    @Test fun grantingPermissionsUpdatesReadiness() {
        val activity = launch(WorkspacePage.LIVE)
        val granted = arrayOf(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION)
        shadowOf(activity.application).grantPermissions(*granted)
        activity.onRequestPermissionsResult(1, granted, intArrayOf(PackageManager.PERMISSION_GRANTED, PackageManager.PERMISSION_GRANTED))
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(),
            "Choose a SIM in Input settings before capturing cellular data." in visibleTexts(activity))
    }

    @Test fun savedCaptureEnablesReviewAndBrowse() {
        val context = RuntimeEnvironment.getApplication()
        val capture = CaptureSerializer.envelope("Synthetic", "JVM fixture", "15", 35, "test", emptyList(), 10000L, "partial", emptyList())
        val file = AtomicFile(context.filesDir.resolve("last-capture.json"))
        val stream = file.startWrite(); stream.write(capture.toString().toByteArray()); file.finishWrite(stream)
        val diagnose = launch(WorkspacePage.DIAGNOSE, 0)
        assertTrue(buttons(diagnose, "Review latest saved capture").all { it.isEnabled })
        assertTrue(reviewReason !in visibleTexts(diagnose))
        assertTrue(button(launch(WorkspacePage.REPORTS), "Browse captured cells").isEnabled)
    }

    @Test fun simChooserIsNamed() {
        val spinners = allViews(root(launch(WorkspacePage.DIAGNOSE, 0))).filterIsInstance<Spinner>()
        assertTrue(spinners.map { it.contentDescription }.toString(), spinners.any { it.contentDescription == "Choose SIM for capture" })
    }

    @Test fun toolsCategoryStillFilters() {
        val activity = launch(WorkspacePage.TOOLS)
        val category = allViews(root(activity)).filterIsInstance<Spinner>().single { it.contentDescription == "Calculator category" }
        fun count() = visibleTexts(activity).single { it.endsWith("· tap to open") }
        val all = count()
        category.setSelection(1)
        ScreenCapture.settle(activity)
        assertEquals(category.getItemAtPosition(1).toString(), (category.selectedView as TextView).text.toString())
        assertTrue("$all then ${count()}", count() != all)
    }

    @Test fun mapKeyNamesMarkerShapes() {
        val activity = Robolectric.buildActivity(GpsMapActivity::class.java).setup().get()
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(),
            "Cyan circle: live · Purple square: saved. Rings show approximate location uncertainty, not coverage." in visibleTexts(activity))
    }

    private val primary = 0xFF62DCE8.toInt()
    private val secondary = 0xFF203843.toInt()
    private fun fill(button: Button) = button.backgroundTintList?.defaultColor

    @Test fun networkTestUsesFieldButtons() {
        val activity = launch(WorkspacePage.DIAGNOSE, 2)
        assertEquals(primary, fill(button(activity, "Run test")))
        assertEquals(secondary, fill(button(activity, "Cancel test")))
        assertEquals(secondary, fill(button(activity, "Refresh network interfaces")))
    }

    @Test fun usbRefreshIsAFieldButton() {
        assertEquals(secondary, fill(button(launch(WorkspacePage.DIAGNOSE, 4), "Refresh USB devices")))
    }

    @Test fun surveyButtonsUseFieldStyle() {
        val fills = allViews(root(launch(WorkspacePage.SURVEY))).filterIsInstance<Button>().filter { it.isShown }.map { it.text.toString() to fill(it) }
        assertTrue(fills.toString(), fills.any { it.second == primary })
        assertTrue(fills.toString(), fills.none { it.second == 0xFF78D8DB.toInt() || it.second == 0xFF1C374B.toInt() })
    }

    @Test fun sectionHeadingsAreTitleCase() {
        val texts = mutableSetOf<String>()
        for (page in WorkspacePage.entries) for (section in if (page == WorkspacePage.DIAGNOSE) 0..4 else 0..0)
            texts += allViews(root(launch(page, section))).filterIsInstance<TextView>().map { it.text.toString() }
        for (heading in listOf("Network test", "Network interfaces", "USB peripherals", "Cellular overview", "Cell inventory")) {
            assertTrue(heading, heading in texts)
            assertFalse(heading, heading.uppercase() in texts)
        }
    }

    @Test fun wifiPermissionIsPrimaryUntilGranted() {
        val activity = Robolectric.buildActivity(WifiSnapshotActivity::class.java).setup().get()
        ScreenCapture.settle(activity)
        assertEquals(primary, fill(button(activity, "Grant Wi-Fi permissions")))
        assertEquals(secondary, fill(button(activity, "Refresh cached results")))
        shadowOf(activity.application).grantPermissions(Manifest.permission.ACCESS_FINE_LOCATION)
        button(activity, "Refresh cached results").performClick()
        ScreenCapture.settle(activity)
        assertFalse(button(activity, "Grant Wi-Fi permissions").isShown)
        assertEquals(primary, fill(button(activity, "Refresh cached results")))
    }

    @Test fun streetMapOptInIsSecondary() {
        val activity = Robolectric.buildActivity(GpsMapActivity::class.java).setup().get()
        ScreenCapture.settle(activity)
        assertEquals(secondary, fill(button(activity, "Enable online street map")))
    }

    @Test fun plotCaptionIsSentenceCase() {
        assertEquals("Coordinate plot · no basemap", plotCaption(hasImage = false))
        assertEquals("Operator image · approximate", plotCaption(hasImage = true))
    }

    @Test fun networkCardsAreSpaced() {
        val views = allViews(root(launch(WorkspacePage.DIAGNOSE, 2)))
        val test = views.filterIsInstance<NetworkTestWorkspace>().single()
        val interfaces = views.filterIsInstance<NetworkInventoryWorkspace>().single()
        assertTrue("gap ${interfaces.top - test.bottom}px", interfaces.top - test.bottom >= (8 * test.resources.displayMetrics.density).toInt())
    }

    @Test fun urlFieldHasVisibleLabelAndShortHint() {
        val activity = launch(WorkspacePage.DIAGNOSE, 2)
        assertTrue("Test file URL (HTTPS)" in visibleTexts(activity))
        val field = allViews(root(activity)).filterIsInstance<EditText>().single { it.contentDescription == "HTTPS test URL" }
        assertEquals("https://…", field.hint.toString())
    }

    @Test fun archiveHasOneHeading() {
        val activity = launch(WorkspacePage.REPORTS)
        assertTrue("Capture archive" in visibleTexts(activity))
        assertTrue(textViews(activity, "Saved capture copies").isEmpty())
    }

    private val walkLimits = "Wi-Fi reads cached Android results. Optional scan requests may be throttled or fail and do not guarantee new results. Cellular and Wi-Fi readings may be old or missing; timestamps and ages are saved, but position alignment is not verified."

    @Test fun walkLimitsCollapsedUntilAsked() {
        val activity = Robolectric.buildActivity(WalkTestActivity::class.java).setup().get()
        ScreenCapture.settle(activity)
        assertFalse(walkLimits in visibleTexts(activity))
        button(activity, "About Wi-Fi and timing limits").performClick()
        assertTrue(walkLimits in visibleTexts(activity))
        button(activity, "Hide Wi-Fi and timing limits").performClick()
        assertFalse(walkLimits in visibleTexts(activity))
    }

    @Test fun walkLimitsStayOpenAfterRecreate() {
        val state = Bundle().apply { putBoolean("walk_limits_open", true) }
        val controller = Robolectric.buildActivity(WalkTestActivity::class.java).setup(state)
        val activity = controller.get()
        ScreenCapture.settle(activity)
        assertTrue(walkLimits in visibleTexts(activity))
        val saved = Bundle().also { controller.saveInstanceState(it) }
        assertTrue(saved.getBoolean("walk_limits_open"))
    }

    @Test fun permissionsGrantedElsewhereUpdateReadinessOnReturn() {
        val state = Bundle().apply { putInt("workspace_page", WorkspacePage.LIVE.ordinal) }
        val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state)
        val activity = controller.get()
        ScreenCapture.settle(activity)
        assertTrue("Grant the required phone permissions in Input settings." in visibleTexts(activity))
        controller.pause().stop()
        shadowOf(activity.application).grantPermissions(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION)
        controller.start().resume()
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Choose a SIM in Input settings before capturing cellular data." in visibleTexts(activity))
    }

    @Test fun connectIsDisabledWhileASessionIsOpen() {
        val controller = Robolectric.buildActivity(MainActivity::class.java)
            .setup(Bundle().apply { putInt("workspace_page", WorkspacePage.DIAGNOSE.ordinal); putInt("diagnose_section", 3) })
        val activity = controller.get()
        shadowOf(activity.application).grantPermissions(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION)
        val boxes = allViews(root(activity)).filterIsInstance<CheckBox>()
        boxes.single { it.text == "Cellular measurements" }.isChecked = false
        boxes.single { it.text == "Record phone location (GPS)" }.isChecked = true
        ScreenCapture.settle(activity)
        try {
            button(activity, "Connect to Veilbreaker").performClick()
            ScreenCapture.settle(activity)
            assertTrue(visibleTexts(activity).toString(), visibleTexts(activity).any { it.startsWith("Ready for Desktop") })
            assertTrue(button(activity, "Stop and disconnect").isEnabled)
            assertFalse(button(activity, "Connect to Veilbreaker").isEnabled)
            button(activity, "Stop and disconnect").performClick()
            ScreenCapture.settle(activity)
            assertTrue(button(activity, "Connect to Veilbreaker").isEnabled)
            assertFalse(button(activity, "Stop and disconnect").isEnabled)
        } finally {
            controller.pause().stop().destroy()
        }
    }
}
