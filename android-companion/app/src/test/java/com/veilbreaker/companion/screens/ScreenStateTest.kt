package com.veilbreaker.companion.screens

import com.veilbreaker.companion.MobileSurvey
import com.veilbreaker.companion.MobileProject
import com.veilbreaker.companion.MobileProjectStore
import com.veilbreaker.companion.MobileCaptureArchiveStore
import com.veilbreaker.companion.ProjectBundleSources
import com.veilbreaker.companion.ProjectBundle
import com.veilbreaker.companion.ProjectsWorkspace
import android.content.Intent
import android.net.Uri
import java.io.File
import android.app.AlertDialog
import android.app.Dialog
import org.robolectric.shadows.ShadowDialog
import com.veilbreaker.companion.WalkSession
import com.veilbreaker.companion.MobileSurveyTransactions
import org.json.JSONObject
import android.net.ConnectivityManager
import com.veilbreaker.companion.WalkSessionStore
import com.veilbreaker.companion.MobileSurveyStore
import com.veilbreaker.companion.HomeSim
import com.veilbreaker.companion.LiveGpsWorkspace
import com.veilbreaker.companion.LiveDashboard
import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.os.Bundle
import android.telephony.SubscriptionManager
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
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
import com.veilbreaker.companion.AnalyzeModule
import com.veilbreaker.companion.Destination
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowSubscriptionManager

/** What each screen shows in its empty, permission-denied state: enabled states, reasons, labels and styles. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreenStateTest {
    private val reviewReason = "No saved capture yet. Capture cellular evidence first."

    @After fun resetFontScale() { RuntimeEnvironment.setFontScale(1.0f) }

    private fun state(destination: Destination, module: AnalyzeModule = AnalyzeModule.CELLULAR) =
        Bundle().apply { putString("destination", destination.name); putString("analyze_module", module.name) }

    private fun launch(state: Bundle): MainActivity {
        val activity = Robolectric.buildActivity(MainActivity::class.java).setup(state).get()
        ScreenCapture.settle(activity)
        return activity
    }

    private fun launch(destination: Destination, module: AnalyzeModule = AnalyzeModule.CELLULAR) = launch(state(destination, module))

    /** The bottom-bar entries, left to right. */
    private fun barItems(activity: Activity): List<View> {
        val names = listOf("Home", "Analyze", "Survey", "Tools", "Projects")
        return allViews(root(activity)).filter { v -> v is LinearLayout && v.isClickable &&
            names.any { v.contentDescription?.toString() == it || v.contentDescription?.toString() == "$it, selected" } }
            .sortedBy { IntArray(2).also(it::getLocationOnScreen)[0] }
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
    private fun shownButton(activity: Activity, text: String): Button = buttons(activity, text).single { it.isShown }

    private fun writeFixtureCapture() {
        val capture = CaptureSerializer.envelope("Synthetic", "JVM fixture", "15", 35, "test", emptyList(), 10000L, "partial", emptyList())
        val file = AtomicFile(RuntimeEnvironment.getApplication().filesDir.resolve("last-capture.json"))
        val stream = file.startWrite(); stream.write(capture.toString().toByteArray()); file.finishWrite(stream)
    }

    @Test fun analyzePointsAtTheButtonAbove() {
        val texts = visibleTexts(launch(Destination.ANALYZE, AnalyzeModule.CELLULAR))
        assertTrue(texts.toString(), texts.none { it.contains("in Analyze › Cellular") || it.contains("Input settings") })
        assertTrue(texts.toString(), "Tap Permissions and refresh SIMs above to grant phone permissions." in texts)
    }

    @Test fun homeReadinessPointsToAnalyze() {
        val activity = launch(Destination.HOME)
        assertTrue(visibleTexts(activity).toString(), "Grant phone permissions in Analyze › Cellular." in visibleTexts(activity))
        button(activity, "Open cellular").performClick()
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Phone inputs" in visibleTexts(activity))
        assertTrue(barItems(activity).any { it.contentDescription == "Analyze, selected" })
    }

    @Test fun noCaptureShowsReasonNotPanel() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        assertFalse(button(activity, "Show saved capture").isEnabled)
        assertTrue(visibleTexts(activity).toString(), reviewReason in visibleTexts(activity))
        assertFalse("Latest saved capture" in visibleTexts(activity))
    }

    @Test fun cellularModuleHasOneCaptureAction() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        val capture = allViews(root(activity)).filterIsInstance<Button>().filter { it.isShown && it.text.startsWith("Capture") }
        assertEquals(listOf("Capture"), capture.map { it.text.toString() })
        assertTrue(buttons(activity, "Take new snapshot").isEmpty())
        for (page in Destination.entries) for (module in if (page == Destination.ANALYZE) AnalyzeModule.entries else listOf(AnalyzeModule.CELLULAR)) {
            val texts = allViews(root(launch(page, module))).filterIsInstance<TextView>().map { it.text.toString() }
            assertTrue("$page $module", texts.none { it.contains("Input settings") })
        }
    }

    @Test fun locationOnlyCaptureStaysAvailable() {
        shadowOf(RuntimeEnvironment.getApplication()).grantPermissions(Manifest.permission.ACCESS_FINE_LOCATION)
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        val boxes = allViews(root(activity)).filterIsInstance<CheckBox>()
        boxes.single { it.text == "Cellular measurements" }.isChecked = false
        boxes.single { it.text == "Record phone location (GPS)" }.isChecked = true
        ScreenCapture.settle(activity)
        assertTrue(button(activity, "Capture").isEnabled)
        assertTrue(visibleTexts(activity).toString(), "Inputs ready for capture." in visibleTexts(activity))
    }

    @Test fun savedCaptureOpensInPlace() {
        writeFixtureCapture()
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        assertFalse("Latest saved capture" in visibleTexts(activity))
        button(activity, "Show saved capture").performClick()
        ScreenCapture.settle(activity)
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), "Latest saved capture" in texts && texts.any { it.startsWith("1 observation · partial") })
        assertTrue(barItems(activity).any { it.contentDescription == "Analyze, selected" })
        button(activity, "Hide saved capture").performClick()
        assertFalse("Latest saved capture" in visibleTexts(activity))
        button(activity, "Show saved capture").performClick()
        button(activity, "Export in Projects").performClick()
        ScreenCapture.settle(activity)
        assertTrue(barItems(activity).any { it.contentDescription == "Projects, selected" })
    }

    @Test fun browseCellsDisabledWithoutCapture() {
        assertFalse(button(launch(Destination.PROJECTS), "Browse captured cells").isEnabled)
    }

    @Test fun stopDisabledWhileDisconnected() {
        assertFalse(button(launch(Destination.ANALYZE, AnalyzeModule.EQUIPMENT), "Stop and disconnect").isEnabled)
    }

    @Test fun refusedConnectKeepsStopDisabled() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.EQUIPMENT)
        button(activity, "Connect to Veilbreaker").performClick()
        ScreenCapture.settle(activity)
        assertFalse(button(activity, "Stop and disconnect").isEnabled)
        assertTrue(visibleTexts(activity).toString(), "Grant phone permissions in Analyze › Cellular." in visibleTexts(activity))
    }

    @Test fun grantingPermissionsUpdatesReadiness() {
        val activity = launch(Destination.HOME)
        val granted = arrayOf(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION)
        shadowOf(activity.application).grantPermissions(*granted)
        activity.onRequestPermissionsResult(1, granted, intArrayOf(PackageManager.PERMISSION_GRANTED, PackageManager.PERMISSION_GRANTED))
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(),
            "Choose a SIM in Analyze › Cellular before capturing cellular data." in visibleTexts(activity))
    }

    @Test fun savedCaptureEnablesReviewAndBrowse() {
        writeFixtureCapture()
        val diagnose = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        assertTrue(button(diagnose, "Show saved capture").isEnabled)
        assertTrue(reviewReason !in visibleTexts(diagnose))
        assertTrue(button(launch(Destination.PROJECTS), "Browse captured cells").isEnabled)
    }

    @Test fun simChooserIsNamed() {
        val spinners = allViews(root(launch(Destination.ANALYZE, AnalyzeModule.CELLULAR))).filterIsInstance<Spinner>()
        assertTrue(spinners.map { it.contentDescription }.toString(), spinners.any { it.contentDescription == "Choose SIM for capture" })
    }

    private fun toolTiles(activity: Activity, title: String) =
        allViews(root(activity)).filter { it.isShown && it.contentDescription?.toString()?.startsWith("$title, ") == true }

    @Test fun favouriteAppearsAtTopOfTools() {
        val empty = "Open a calculator and tap Add to favourites to keep it here."
        val activity = launch(Destination.TOOLS)
        assertTrue(visibleTexts(activity).toString(), "Favourites" in visibleTexts(activity) && empty in visibleTexts(activity))
        toolTiles(activity, "Free-space path loss").first().performClick(); ScreenCapture.settle(activity)
        shownButton(activity, "Add to favourites").performClick(); ScreenCapture.settle(activity)
        shownButton(activity, "Remove from favourites")
        shownButton(activity, "‹  All calculators").performClick(); ScreenCapture.settle(activity)
        for (shown in listOf(activity, launch(Destination.TOOLS))) {
            val texts = visibleTexts(shown)
            assertTrue(texts.toString(), empty !in texts)
            val heading = texts.indexOf("Favourites")
            val count = texts.indexOfFirst { it.endsWith("· tap to open") }
            val first = texts.indexOf("Free-space path loss  ›")
            assertTrue(texts.toString(), heading in 0 until first && first < count)
            assertEquals(2, toolTiles(shown, "Free-space path loss").size)
        }
    }

    @Test fun favouritesHiddenWhileSearching() {
        val activity = launch(Destination.TOOLS)
        allViews(root(activity)).filterIsInstance<EditText>().single { it.contentDescription == "Search calculators" }.setText("path loss")
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Favourites" !in visibleTexts(activity))
        allViews(root(activity)).filterIsInstance<EditText>().single { it.contentDescription == "Search calculators" }.setText("")
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Favourites" in visibleTexts(activity))
        allViews(root(activity)).filterIsInstance<Spinner>().single { it.contentDescription == "Calculator category" }.setSelection(1)
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Favourites" !in visibleTexts(activity))
    }

    @Test fun savedCaptureOpensPrefilledCalculator() {
        val nr = JSONObject().put("radio", "NR").put("registered", true).put("identity", JSONObject().put("nrarfcn", 632628))
        val capture = CaptureSerializer.envelope("Synthetic", "JVM fixture", "15", 35, "test", listOf(nr), 10000L, "partial", emptyList())
        val file = AtomicFile(RuntimeEnvironment.getApplication().filesDir.resolve("last-capture.json"))
        val stream = file.startWrite(); stream.write(capture.toString().toByteArray()); file.finishWrite(stream)
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        button(activity, "Show saved capture").performClick(); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Related tools" in visibleTexts(activity))
        shownButton(activity, "Convert NR-ARFCN 632628 to frequency").performClick(); ScreenCapture.settle(activity)
        assertTrue(barItems(activity).any { it.contentDescription == "Tools, selected" })
        assertTrue(allViews(root(activity)).any { it.contentDescription == "Calculate tools, selected" })
        val texts = visibleTexts(activity)
        val source = texts.indexOf("Filled from the saved capture of ${capture.getString("created_utc")}.")
        assertTrue(texts.toString(), "NR-ARFCN to frequency" in texts && source >= 0 && source < texts.indexOf("NR-ARFCN (whole number)"))
        assertEquals("632628", allViews(root(activity)).filterIsInstance<EditText>().single { it.isShown && it.contentDescription == "NR-ARFCN (whole number)" }.text.toString())
    }

    @Test fun cellularModuleLinksToSignalReference() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        shownButton(activity, "About RSRP, RSRQ and SINR").performClick(); ScreenCapture.settle(activity)
        val dialog = ShadowDialog.getLatestDialog()
        assertTrue(dialog != null && dialog.isShowing)
        assertTrue(allViews(dialog!!.window!!.decorView).filterIsInstance<TextView>().any { it.text.toString() == "RSRP and SS-RSRP" })
    }

    private fun allowLiveGps(activity: Activity) {
        org.robolectric.Shadows.shadowOf(RuntimeEnvironment.getApplication()).grantPermissions(android.Manifest.permission.ACCESS_FINE_LOCATION)
        val locations = org.robolectric.Shadows.shadowOf(activity.getSystemService(android.location.LocationManager::class.java))
        locations.setLocationEnabled(true); locations.setProviderEnabled(android.location.LocationManager.GPS_PROVIDER, true)
    }

    @Test fun newCaptureKeepsLiveGpsRunningOnHome() {
        val activity = launch(Destination.HOME)
        allowLiveGps(activity)
        shownButton(activity, "Start live GPS").performClick(); ScreenCapture.settle(activity)
        shownButton(activity, "Stop live GPS")
        dashboard(activity).showCapture(null, null); ScreenCapture.settle(activity)
        shownButton(activity, "Stop live GPS")
    }

    @Test fun liveGpsPermissionPointsToAnalyze() {
        val activity = launch(Destination.HOME)
        shownButton(activity, "Start live GPS").performClick(); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Precise location permission is required. Grant it in Analyze › Cellular." in visibleTexts(activity))
    }

    @Test fun savedListsAreNotReadOnTheMainThread() {
        val activity = launch(Destination.HOME)
        val held = java.util.concurrent.CountDownLatch(1)
        val holder = Thread { MobileSurveyTransactions.locked { held.countDown(); Thread.sleep(3000) } }.apply { start() }
        held.await()
        val started = System.nanoTime()
        barItems(activity)[Destination.PROJECTS.ordinal].performClick(); org.robolectric.shadows.ShadowLooper.idleMainLooper()
        val tookMs = (System.nanoTime() - started) / 1_000_000
        holder.join(); ScreenCapture.settle(activity)
        assertTrue("Projects took $tookMs ms while survey storage was busy", tookMs < 1000)
        assertTrue(visibleTexts(activity).toString(), "No surveys saved." in visibleTexts(activity))
    }

    @Test fun projectsListsRefreshAfterReturningToTheApp() {
        val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state(Destination.PROJECTS))
        val activity = controller.get(); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "No walk sessions saved." in visibleTexts(activity))
        WalkSessionStore(activity).save(WalkSession.create("2026-12-27T10:00:00Z"))
        controller.pause().stop().start().resume(); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), visibleTexts(activity).any { it.startsWith("2026-12-27T10:00:00Z · ") })
    }

    @Test fun prefilledCalculatorKeepsItsSource() {
        val nr = JSONObject().put("radio", "NR").put("registered", true).put("identity", JSONObject().put("nrarfcn", 632628))
        val capture = CaptureSerializer.envelope("Synthetic", "JVM fixture", "15", 35, "test", listOf(nr), 10000L, "partial", emptyList())
        val file = AtomicFile(RuntimeEnvironment.getApplication().filesDir.resolve("last-capture.json"))
        val stream = file.startWrite(); stream.write(capture.toString().toByteArray()); file.finishWrite(stream)
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        button(activity, "Show saved capture").performClick(); ScreenCapture.settle(activity)
        shownButton(activity, "Convert NR-ARFCN 632628 to frequency").performClick(); ScreenCapture.settle(activity)
        val source = "Filled from the saved capture of ${capture.getString("created_utc")}."
        shownButton(activity, "‹  All calculators").performClick(); ScreenCapture.settle(activity)
        toolTiles(activity, "NR-ARFCN to frequency").first().performClick(); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), source in visibleTexts(activity))
        val field = allViews(root(activity)).filterIsInstance<EditText>().single { it.isShown && it.contentDescription == "NR-ARFCN (whole number)" }
        assertEquals("632628", field.text.toString())
        field.setText("632629"); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "$source Values edited since." in visibleTexts(activity))
    }

    @Test fun toolsCategoryStillFilters() {
        val activity = launch(Destination.TOOLS)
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
        val activity = launch(Destination.ANALYZE, AnalyzeModule.NETWORK)
        assertEquals(primary, fill(button(activity, "Run test")))
        assertEquals(secondary, fill(button(activity, "Cancel test")))
        assertEquals(secondary, fill(button(activity, "Refresh network interfaces")))
    }

    @Test fun usbRefreshIsAFieldButton() {
        assertEquals(secondary, fill(button(launch(Destination.ANALYZE, AnalyzeModule.EQUIPMENT), "Refresh USB devices")))
    }

    @Test fun surveyButtonsUseFieldStyle() {
        val fills = allViews(root(launch(Destination.SURVEY))).filterIsInstance<Button>().filter { it.isShown }.map { it.text.toString() to fill(it) }
        assertTrue(fills.toString(), fills.any { it.second == primary })
        assertTrue(fills.toString(), fills.none { it.second == 0xFF78D8DB.toInt() || it.second == 0xFF1C374B.toInt() })
    }

    @Test fun sectionHeadingsAreTitleCase() {
        val texts = mutableSetOf<String>()
        for (page in Destination.entries) for (module in if (page == Destination.ANALYZE) AnalyzeModule.entries else listOf(AnalyzeModule.CELLULAR))
            texts += allViews(root(launch(page, module))).filterIsInstance<TextView>().map { it.text.toString() }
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
        val views = allViews(root(launch(Destination.ANALYZE, AnalyzeModule.NETWORK)))
        val test = views.filterIsInstance<NetworkTestWorkspace>().single()
        val interfaces = views.filterIsInstance<NetworkInventoryWorkspace>().single()
        assertTrue("gap ${interfaces.top - test.bottom}px", interfaces.top - test.bottom >= (8 * test.resources.displayMetrics.density).toInt())
    }

    @Test fun urlFieldHasVisibleLabelAndShortHint() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.NETWORK)
        assertTrue("Test file URL (HTTPS)" in visibleTexts(activity))
        val field = allViews(root(activity)).filterIsInstance<EditText>().single { it.contentDescription == "HTTPS test URL" }
        assertEquals("https://…", field.hint.toString())
    }

    @Test fun archiveHasOneHeading() {
        val activity = launch(Destination.PROJECTS)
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
        val state = state(Destination.HOME)
        val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state)
        val activity = controller.get()
        ScreenCapture.settle(activity)
        assertTrue("Grant phone permissions in Analyze › Cellular." in visibleTexts(activity))
        controller.pause().stop()
        shadowOf(activity.application).grantPermissions(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION)
        controller.start().resume()
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Choose a SIM in Analyze › Cellular before capturing cellular data." in visibleTexts(activity))
    }

    @Test fun connectIsDisabledWhileASessionIsOpen() {
        val controller = Robolectric.buildActivity(MainActivity::class.java)
            .setup(state(Destination.ANALYZE, AnalyzeModule.EQUIPMENT))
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

    @Test fun legacyStateRestoresMatchingDestination() {
        val reports = visibleTexts(launch(Bundle().apply { putInt("workspace_page", 3) }))
        assertTrue(reports.toString(), "Projects" in reports)
        val usb = visibleTexts(launch(Bundle().apply { putInt("workspace_page", 1); putInt("diagnose_section", 4) }))
        assertTrue(usb.toString(), "USB peripherals" in usb && "Desktop connection" in usb)
    }

    @Test fun destinationIsSavedByName() {
        val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state(Destination.ANALYZE, AnalyzeModule.NETWORK))
        val saved = Bundle().also { controller.saveInstanceState(it) }
        assertEquals("ANALYZE", saved.getString("destination"))
        assertEquals("NETWORK", saved.getString("analyze_module"))
        assertFalse(saved.containsKey("workspace_page"))
    }

    @Test fun destinationOrderAndNamesInBar() {
        val items = barItems(launch(Destination.TOOLS))
        assertEquals(listOf("Home", "Analyze", "Survey", "Tools, selected", "Projects"), items.map { it.contentDescription.toString() })
    }

    @Test fun bottomBarIsOneRowAtLargeText() {
        RuntimeEnvironment.setFontScale(2f)
        val items = barItems(launch(Destination.HOME))
        assertEquals(5, items.size)
        assertEquals(1, items.map { IntArray(2).also(it::getLocationOnScreen)[1] }.distinct().size)
    }

    private fun dashboard(activity: Activity) = allViews(root(activity)).filterIsInstance<LiveDashboard>().single()
    private fun homeHeadings(activity: Activity) =
        allViews(dashboard(activity)).filterIsInstance<TextView>().filter { it.isAccessibilityHeading && it.isShown }.map { it.text.toString() }
    private fun selectedModule(activity: Activity) =
        allViews(root(activity)).filterIsInstance<TextView>().single { it.isShown && it.contentDescription?.endsWith("module, selected") == true }.text.toString()

    @Test fun homeCardsInFixedOrder() {
        assertEquals(listOf("Cellular", "Wi-Fi", "Network", "Survey and walks", "Location", "Equipment", "Recent captures"),
            homeHeadings(launch(Destination.HOME)))
        val texts = visibleTexts(launch(Destination.HOME))
        assertTrue(texts.toString(), "No recorded phone capture yet. Capture in Analyze › Cellular." in texts)
        assertTrue(texts.toString(), "No survey open. No walk sessions saved." in texts)
        assertTrue(texts.toString(), "Desktop: not connected" in texts && "USB: no devices attached" in texts)
    }

    @Test fun eachHomeCardOpensItsPlace() {
        val places = listOf("Open cellular" to "Cellular", "Open network" to "Network", "Open equipment" to "Equipment")
        for ((label, module) in places) {
            val activity = launch(Destination.HOME)
            button(activity, label).performClick(); ScreenCapture.settle(activity)
            assertTrue(label, barItems(activity).any { it.contentDescription == "Analyze, selected" })
            assertEquals(label, module, selectedModule(activity))
        }
        for ((label, destination) in listOf("Open Survey" to "Survey", "Open Projects" to "Projects")) {
            val activity = launch(Destination.HOME)
            shownButton(activity, label).performClick(); ScreenCapture.settle(activity)
            assertTrue(label, barItems(activity).any { it.contentDescription == "$destination, selected" })
        }
    }

    @Test fun homeUpdatesKeepLocationReading() {
        val activity = launch(Destination.HOME)
        val home = dashboard(activity)
        val gps = allViews(home).filterIsInstance<LiveGpsWorkspace>().single()
        home.showSims(true, listOf(HomeSim(0, "Carrier A")))
        home.showEquipment(true, 1)
        home.showSurveys(MobileSurveyStore.Listing(emptyList(), 0), WalkSessionStore.Listing(emptyList(), 0))
        home.showNetwork(null)
        button(activity, "Open network").performClick(); ScreenCapture.settle(activity)
        barItems(activity)[Destination.HOME.ordinal].performClick(); ScreenCapture.settle(activity)
        assertSame(gps, allViews(home).filterIsInstance<LiveGpsWorkspace>().single())
        assertEquals("SIM 1 · Carrier A", homeHeadings(activity).first())
        assertTrue(visibleTexts(activity).toString(), "Desktop: not connected" in visibleTexts(activity))
    }

    private val wifiStatus = "Location permission required for connection details"

    @Test fun wifiModuleShowsConnectionInline() {
        assertTrue(visibleTexts(launch(Destination.HOME)).contains(wifiStatus))
        val activity = launch(Destination.ANALYZE, AnalyzeModule.WIFI)
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), "Current connection" in texts && wifiStatus in texts)
        assertTrue(texts.toString(), texts.any { it.startsWith("Link rate is negotiated") || it.startsWith("Channel is derived from frequency") })
        assertTrue(button(activity, "Inspect nearby Wi-Fi").isShown)
        button(activity, "About Wi-Fi signal and RSSI").performClick(); ScreenCapture.settle(activity)
        val dialog = ShadowDialog.getLatestDialog()
        assertTrue(dialog != null && dialog.isShowing)
        assertTrue(allViews(dialog!!.window!!.decorView).filterIsInstance<TextView>().any { it.text.toString() == "Wi-Fi signal and RSSI" })
    }

    @Test fun wifiMonitorStopsWhenModuleHidden() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.WIFI)
        val connectivity = shadowOf(activity.getSystemService(ConnectivityManager::class.java))
        assertTrue(connectivity.networkCallbacks.isNotEmpty())
        allViews(root(activity)).filterIsInstance<TextView>().single { it.isShown && it.contentDescription == "Network module" }.performClick()
        ScreenCapture.settle(activity)
        assertTrue(connectivity.networkCallbacks.toString(), connectivity.networkCallbacks.isEmpty())
    }

    @Test fun projectsShowsFourGroups() {
        val activity = launch(Destination.PROJECTS)
        val texts = visibleTexts(activity)
        val at = listOf("Latest capture", "Capture archive", "Surveys", "Walks").map { texts.indexOf(it) }
        assertTrue(texts.toString(), at.all { it >= 0 } && at == at.sorted())
        assertTrue(texts.toString(), "No surveys saved." in texts && "No walk sessions saved." in texts)
        shownButton(activity, "Open walk test")
        shownButton(activity, "Open Survey").performClick(); ScreenCapture.settle(activity)
        assertTrue(barItems(activity).any { it.contentDescription == "Survey, selected" })
    }

    @Test fun projectsListsRefreshOnShow() {
        val activity = launch(Destination.HOME)
        MobileSurveyStore(activity).save(MobileSurvey.create("Site A", "2026-12-27T10:00:00Z"))
        barItems(activity)[Destination.PROJECTS.ordinal].performClick(); ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Site A · open · 0 points · created 2026-12-27" in visibleTexts(activity))
    }

    @Test fun analyzeHasFourModules() {
        val activity = launch(Destination.ANALYZE, AnalyzeModule.EQUIPMENT)
        val tabs = allViews(root(activity)).filterIsInstance<TextView>().filter { it !is Button && it.isClickable && it.isShown }.map { it.text.toString() }
        assertEquals(listOf("Cellular", "Wi-Fi", "Network", "Equipment"), tabs.filter { it in setOf("Cellular", "Wi-Fi", "Network", "Equipment", "Desktop", "USB") })
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), texts.indexOf("Desktop connection") in 0 until texts.indexOf("USB peripherals"))
    }

    @Test fun leavingAnalyzeStillStopsLiveCellular() {
        val app = RuntimeEnvironment.getApplication()
        shadowOf(app).grantPermissions(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION)
        shadowOf(app.getSystemService(SubscriptionManager::class.java)).setActiveSubscriptionInfoList(listOf(
            ShadowSubscriptionManager.SubscriptionInfoBuilder.newBuilder().setId(7).setSimSlotIndex(0).setDisplayName("Test SIM").buildSubscriptionInfo()))
        val activity = launch(Destination.ANALYZE, AnalyzeModule.CELLULAR)
        allViews(root(activity)).filterIsInstance<Spinner>().single { it.contentDescription == "Choose SIM for capture" }.setSelection(1)
        ScreenCapture.settle(activity)
        button(activity, "Start live cellular").performClick()
        assertTrue(buttons(activity, "Stop live cellular").isNotEmpty())
        barItems(activity).single { it.contentDescription.toString() == "Home" }.performClick()
        ScreenCapture.settle(activity)
        barItems(activity).single { it.contentDescription.toString() == "Analyze" }.performClick()
        ScreenCapture.settle(activity)
        assertTrue(visibleTexts(activity).toString(), "Live monitor stopped. No readings were saved." in visibleTexts(activity))
        assertTrue(button(activity, "Start live cellular").isShown)
    }

    // ---- Projects (Stage 3) ----
    private val projectNow = "2026-12-28T09:00:00Z"
    private val app get() = RuntimeEnvironment.getApplication()

    private fun dialog(): Dialog = ShadowDialog.getLatestDialog().also { assertTrue(it != null && it.isShowing) }!!
    private fun dialogViews(d: Dialog) = allViews(d.window!!.decorView)
    private fun dialogTexts(d: Dialog) = dialogViews(d).filterIsInstance<TextView>().filter { it !is Button && it.isShown }.map { it.text.toString() }
    private fun confirm(d: Dialog, activity: Activity) { (d as AlertDialog).getButton(AlertDialog.BUTTON_POSITIVE).performClick(); ScreenCapture.settle(activity) }
    private fun projectRow(activity: Activity, name: String) =
        allViews(root(activity)).filterIsInstance<TextView>().single { it !is Button && it.isClickable && it.isShown && it.text.startsWith("$name · ") }
    private fun openProject(activity: Activity, name: String) { projectRow(activity, name).performClick(); ScreenCapture.settle(activity) }
    private fun projectCapture(id: String? = null) = CaptureSerializer.envelope("Synthetic", "JVM fixture", "15", 35, "test", emptyList(), 10000L, "partial", emptyList())
        .apply { if (id != null) put("capture_id", id) }
    private fun saveProject(name: String, site: String? = null, items: List<Pair<String, String>> = emptyList(), location: JSONObject? = null): JSONObject {
        var project = MobileProject.edit(MobileProject.create(name, projectNow), name, site, "", location, projectNow)
        for ((kind, id) in items) project = MobileProject.withItem(project, kind, id,
            ProjectBundleSources.currentSha(app, kind, id) ?: "0".repeat(64), projectNow)
        MobileProjectStore(app).save(project); return project
    }

    @Test fun projectsCardListsProjects() {
        val texts = visibleTexts(launch(Destination.PROJECTS))
        val empty = "No projects yet. Create one to group captures, surveys and walks from a site."
        assertTrue(texts.toString(), texts.indexOf(empty) in 0 until texts.indexOf("Latest capture"))
        assertTrue(texts.toString(), texts.subList(0, texts.indexOf(empty)).count { it == "Projects" } >= 2)
        saveProject("Site A", "Main St", listOf("survey" to "11111111-1111-4111-8111-111111111111", "walk" to "22222222-2222-4222-8222-222222222222"))
        val activity = launch(Destination.PROJECTS)
        assertTrue(visibleTexts(activity).toString(), "Site A · Main St · 2 items · updated 2026-12-28" in visibleTexts(activity))
    }

    @Test fun newProjectSavesNameSiteNotes() {
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "New project").performClick(); ScreenCapture.settle(activity)
        val d = dialog()
        fun field(name: String) = dialogViews(d).filterIsInstance<EditText>().single { it.contentDescription == name }
        field("Project name").setText("Site A"); field("Site name").setText("Main St"); field("Notes").setText("North roof\nLadder needed")
        confirm(d, activity)
        val saved = MobileProjectStore(activity).list().projects.single()
        assertEquals(listOf("Site A", "Main St", "North roof\nLadder needed"), listOf("name", "site_name", "notes").map { saved.getString(it) })
        assertTrue(visibleTexts(activity).toString(), "Site A" in visibleTexts(activity) && "Site: Main St" in visibleTexts(activity))
    }

    @Test fun newProjectNeedsAName() {
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "New project").performClick(); ScreenCapture.settle(activity)
        val d = dialog(); confirm(d, activity)
        assertTrue(d.isShowing); assertTrue(dialogTexts(d).toString(), dialogTexts(d).any { it.startsWith("Project name") })
        assertEquals(0, MobileProjectStore(activity).list().projects.size)
    }

    @Test fun addItemsAddsReferences() {
        val survey = MobileSurvey.create("North roof", projectNow).also { MobileSurveyStore(app).save(it) }
        val walk = WalkSession.finish(WalkSession.create(projectNow), "2026-12-28T09:05:00Z", "completed").also { WalkSessionStore(app).save(it) }
        saveProject("Site A")
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        shownButton(activity, "Add items…").performClick(); ScreenCapture.settle(activity)
        val d = dialog()
        val boxes = dialogViews(d).filterIsInstance<CheckBox>()
        boxes.single { it.text.startsWith("Survey North roof") }.isChecked = true
        boxes.single { it.text.startsWith("Walk started $projectNow") }.isChecked = true
        confirm(d, activity)
        val items = MobileProjectStore(activity).list().projects.single().getJSONArray("items")
        assertEquals(setOf("survey" to survey.getString("survey_id"), "walk" to walk.getString("session_id")),
            (0 until items.length()).map { items.getJSONObject(it).let { i -> i.getString("kind") to i.getString("id") } }.toSet())
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), "Survey North roof · open · 0 points" in texts && "Walk started $projectNow · completed · 0 samples" in texts)
    }

    @Test fun addingLatestCaptureArchivesACopyFirst() {
        val capture = projectCapture()
        val file = AtomicFile(app.filesDir.resolve("last-capture.json"))
        val stream = file.startWrite(); stream.write(capture.toString().toByteArray()); file.finishWrite(stream)
        saveProject("Site A")
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        shownButton(activity, "Add items…").performClick(); ScreenCapture.settle(activity)
        val d = dialog()
        assertTrue(dialogTexts(d).toString(), "The latest capture will be copied into the capture archive so the project keeps it." in dialogTexts(d))
        dialogViews(d).filterIsInstance<CheckBox>().single { it.text == "Capture of ${capture.getString("created_utc")} (latest)" }.isChecked = true
        confirm(d, activity)
        assertEquals(listOf(capture.getString("capture_id")), MobileCaptureArchiveStore(activity).list().map { it.getString("capture_id") })
        val item = MobileProjectStore(activity).list().projects.single().getJSONArray("items").getJSONObject(0)
        assertEquals("capture" to capture.getString("capture_id"), item.getString("kind") to item.getString("id"))
    }

    @Test fun locationFromCaptureShowsSource() {
        val capture = MobileCaptureArchiveStore(app).add(projectCapture()).single()
        fun location(mock: Any) = JSONObject().put("latitude", 45.0).put("longitude", -93.25).put("source", "capture")
            .put("capture_id", capture.getString("capture_id")).put("fix_utc", "2026-12-28T08:59:58Z").put("mock", mock)
        saveProject("Site A", location = location(JSONObject.NULL)); saveProject("Site B", location = location(true))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        val source = "From capture of ${capture.getString("created_utc")}, fix 2026-12-28T08:59:58Z"
        assertTrue(visibleTexts(activity).toString(), source in visibleTexts(activity))
        shownButton(activity, "‹  All projects").performClick(); ScreenCapture.settle(activity)
        openProject(activity, "Site B")
        assertTrue(visibleTexts(activity).toString(), "$source · mock location" in visibleTexts(activity))
    }

    @Test fun changedItemIsMarked() {
        val survey = MobileSurvey.create("North roof", projectNow).also { MobileSurveyStore(app).save(it) }
        saveProject("Site A", items = listOf("survey" to survey.getString("survey_id")))
        MobileSurveyStore(app).save(JSONObject(survey.toString()).put("name", "North roof east"))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        assertTrue(visibleTexts(activity).toString(), "updated since it was added" in visibleTexts(activity))
    }

    @Test fun missingItemIsMarked() {
        saveProject("Site A", items = listOf("survey" to "33333333-3333-4333-8333-333333333333"))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        assertTrue(visibleTexts(activity).toString(), "No longer on this phone" in visibleTexts(activity))
    }

    @Test fun removeFromProjectKeepsItem() {
        val survey = MobileSurvey.create("North roof", projectNow).also { MobileSurveyStore(app).save(it) }
        saveProject("Site A", items = listOf("survey" to survey.getString("survey_id")))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        allViews(root(activity)).filterIsInstance<Button>().single { it.isShown && it.contentDescription == "Remove Survey North roof · open · 0 points from project" }.performClick()
        ScreenCapture.settle(activity)
        assertEquals(0, MobileProjectStore(activity).list().projects.single().getJSONArray("items").length())
        assertTrue(MobileSurveyStore(activity).exists(survey.getString("survey_id")))
    }

    @Test fun deleteProjectAsksAndKeepsItems() {
        val survey = MobileSurvey.create("North roof", projectNow).also { MobileSurveyStore(app).save(it) }
        saveProject("Site A", items = listOf("survey" to survey.getString("survey_id")))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        shownButton(activity, "Delete project").performClick(); ScreenCapture.settle(activity)
        val d = dialog()
        assertTrue(dialogTexts(d).toString(), "Delete the project Site A? Its captures, surveys and walks stay on this phone." in dialogTexts(d))
        confirm(d, activity)
        assertEquals(0, MobileProjectStore(activity).list().projects.size)
        assertTrue(MobileSurveyStore(activity).exists(survey.getString("survey_id")))
        assertTrue(visibleTexts(activity).toString(), "No projects yet. Create one to group captures, surveys and walks from a site." in visibleTexts(activity))
    }

    // ---- Project bundles through the file picker (Stage 3 Task 5) ----
    private val today get() = java.time.LocalDate.now().format(java.time.format.DateTimeFormatter.BASIC_ISO_DATE)

    /** Answers the picker the app just opened; returns the intent it opened with. */
    private fun answerPicker(activity: Activity, uri: Uri?, ok: Boolean = true): Intent {
        val started = shadowOf(activity).nextStartedActivityForResult
        assertTrue("no picker was opened", started != null)
        shadowOf(activity).receiveResult(started.intent, if (ok) Activity.RESULT_OK else Activity.RESULT_CANCELED, uri?.let { Intent().setData(it) })
        ScreenCapture.settle(activity)
        return started.intent
    }

    private fun bundleFile(name: String) = File(app.cacheDir, name).also { it.delete() }

    @Test fun exportProjectWritesBundleToChosenFile() {
        val survey = MobileSurvey.create("North roof", projectNow).also { MobileSurveyStore(app).save(it) }
        val walk = WalkSession.finish(WalkSession.create(projectNow), "2026-12-28T09:05:00Z", "completed").also { WalkSessionStore(app).save(it) }
        val capture = MobileCaptureArchiveStore(app).add(projectCapture()).single()
        saveProject("Site A", items = listOf("survey" to survey.getString("survey_id"), "walk" to walk.getString("session_id"), "capture" to capture.getString("capture_id")))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        shownButton(activity, "Export project").performClick(); ScreenCapture.settle(activity)
        val out = bundleFile("site-a.zip")
        val intent = answerPicker(activity, Uri.fromFile(out))
        assertEquals(Intent.ACTION_CREATE_DOCUMENT, intent.action); assertEquals("application/zip", intent.type)
        assertEquals("veilbreaker-project-site-a-$today.zip", intent.getStringExtra(Intent.EXTRA_TITLE))
        val contents = out.inputStream().use { ProjectBundle.read(it) }
        assertEquals("project", contents.scope); assertEquals(3, contents.items.size)
        assertEquals("Site A", contents.projects.single().getString("name"))
        assertTrue(visibleTexts(activity).toString(), "Exported Site A: 3 items." in visibleTexts(activity))
    }

    @Test fun exportSurvivesRecreationWhilePickerIsOpen() {
        val controller = Robolectric.buildActivity(MainActivity::class.java).setup(state(Destination.PROJECTS, AnalyzeModule.CELLULAR))
        ScreenCapture.settle(controller.get())
        shownButton(controller.get(), "Export everything").performClick(); ScreenCapture.settle(controller.get())
        assertTrue("no picker was opened", shadowOf(controller.get()).nextStartedActivityForResult != null)
        controller.recreate()
        val fresh = controller.get(); ScreenCapture.settle(fresh)
        val out = bundleFile("after-rotation.zip").also { it.writeBytes(ByteArray(0)) }
        shadowOf(fresh).callOnActivityResult(ProjectsWorkspace.EXPORT_REQUEST, Activity.RESULT_OK, Intent().setData(Uri.fromFile(out)))
        ScreenCapture.settle(fresh)
        assertEquals("everything", out.inputStream().use { ProjectBundle.read(it) }.scope)
        assertTrue(visibleTexts(fresh).toString(), "Exported everything: 0 items and 0 projects." in visibleTexts(fresh))
    }

    @Test fun pickerAnswerWithNoWaitingExportSaysFileIsEmpty() {
        val activity = launch(Destination.PROJECTS)
        val out = bundleFile("stray.zip").also { it.writeBytes(ByteArray(0)) }
        shadowOf(activity).callOnActivityResult(ProjectsWorkspace.EXPORT_REQUEST, Activity.RESULT_OK, Intent().setData(Uri.fromFile(out)))
        ScreenCapture.settle(activity)
        assertEquals(0L, out.length())
        assertTrue(visibleTexts(activity).toString(),
            "No export was waiting for the chosen file, so it was left empty. Choose Export again." in visibleTexts(activity))
    }

    @Test fun exportEverythingTitle() {
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "Export everything").performClick(); ScreenCapture.settle(activity)
        val out = bundleFile("everything.zip")
        val intent = answerPicker(activity, Uri.fromFile(out))
        assertEquals("veilbreaker-everything-$today.zip", intent.getStringExtra(Intent.EXTRA_TITLE))
        assertEquals("everything", out.inputStream().use { ProjectBundle.read(it) }.scope)
        assertTrue(visibleTexts(activity).toString(), "Exported everything: 0 items and 0 projects." in visibleTexts(activity))
    }

    @Test fun exportReportsLeftOut() {
        val missing = "33333333-3333-4333-8333-333333333333"
        saveProject("Site A", items = listOf("survey" to missing))
        val activity = launch(Destination.PROJECTS); openProject(activity, "Site A")
        shownButton(activity, "Export project").performClick(); ScreenCapture.settle(activity)
        answerPicker(activity, Uri.fromFile(bundleFile("left-out.zip")))
        assertTrue(visibleTexts(activity).toString(),
            "Exported Site A: 0 items. 1 item was left out: survey $missing (no longer on this phone)." in visibleTexts(activity))
    }

    private fun writeBundle(file: File): Pair<JSONObject, JSONObject> {
        val survey = MobileSurvey.create("North roof", projectNow)
        val bytes = survey.toString().toByteArray()
        val project = MobileProject.withItem(MobileProject.create("Site A", projectNow), "survey", survey.getString("survey_id"), MobileProject.sha256(bytes), projectNow)
        file.outputStream().use { ProjectBundle.write(it, "project", listOf(project), listOf(ProjectBundle.Item("survey", survey.getString("survey_id"), bytes)), "0.8.40-dev", projectNow) }
        return survey to project
    }

    @Test fun restoreReadsChosenBundle() {
        val file = bundleFile("restore.zip"); val (survey, project) = writeBundle(file)
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "Restore from bundle…").performClick(); ScreenCapture.settle(activity)
        val intent = answerPicker(activity, Uri.fromFile(file))
        assertEquals(Intent.ACTION_OPEN_DOCUMENT, intent.action)
        assertTrue(MobileSurveyStore(activity).exists(survey.getString("survey_id")))
        assertTrue(MobileProjectStore(activity).exists(project.getString("project_id")))
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), "Restored 1 item and 1 project." in texts && texts.any { it.startsWith("Site A · ") })
    }

    @Test fun restoredLatestCaptureShowsWithoutRestart() {
        val capture = projectCapture(); val bytes = capture.toString().toByteArray()
        val file = bundleFile("latest.zip")
        file.outputStream().use { ProjectBundle.write(it, "everything", emptyList(), listOf(ProjectBundle.Item("capture", capture.getString("capture_id"), bytes, latest = true)), "1.0.0", projectNow) }
        val activity = launch(Destination.PROJECTS)
        val empty = "No saved capture. Capture in Analyze › Cellular to create a report."
        assertTrue(visibleTexts(activity).toString(), empty in visibleTexts(activity))
        shownButton(activity, "Restore from bundle…").performClick(); ScreenCapture.settle(activity)
        answerPicker(activity, Uri.fromFile(file))
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), "Restored 1 item and 0 projects." in texts)
        assertFalse(texts.toString(), empty in texts)
    }

    @Test fun unreadableProjectsStillOffersExportAndRestore() {
        File(app.filesDir, "mobile-projects").writeText("not a folder")
        val activity = launch(Destination.PROJECTS)
        assertTrue(visibleTexts(activity).toString(), "Saved projects could not be read." in visibleTexts(activity))
        for (name in listOf("Export everything", "Restore from bundle…")) assertTrue(name, shownButton(activity, name).isEnabled)
        val file = bundleFile("after-failure.zip")
        val capture = projectCapture()
        file.outputStream().use { ProjectBundle.write(it, "everything", emptyList(), listOf(ProjectBundle.Item("capture", capture.getString("capture_id"), capture.toString().toByteArray())), "1.0.0", projectNow) }
        shownButton(activity, "Restore from bundle…").performClick(); ScreenCapture.settle(activity)
        answerPicker(activity, Uri.fromFile(file))
        val texts = visibleTexts(activity)
        assertTrue(texts.toString(), texts.any { it.startsWith("Restored 1 item and 0 projects.") && it.endsWith("Saved projects could not be read.") })
        assertTrue(MobileCaptureArchiveStore(app).list().any { it.getString("capture_id") == capture.getString("capture_id") })
    }

    @Test fun restoreRejectsBadBundleAndWritesNothing() {
        val good = bundleFile("good.zip"); val (survey, project) = writeBundle(good)
        val entries = java.util.zip.ZipInputStream(good.inputStream()).use { zip -> generateSequence { zip.nextEntry }.map { it.name to zip.readBytes() }.toList() }
        val bad = bundleFile("bad.zip")
        java.util.zip.ZipOutputStream(bad.outputStream()).use { zip -> entries.forEach { (name, bytes) ->
            zip.putNextEntry(java.util.zip.ZipEntry(name)); zip.write(if (name == "manifest.json") bytes else String(bytes).replace("North roof", "North roog").toByteArray()); zip.closeEntry() } }
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "Restore from bundle…").performClick(); ScreenCapture.settle(activity)
        answerPicker(activity, Uri.fromFile(bad))
        val status = visibleTexts(activity).single { it.startsWith("This bundle could not be restored: ") }
        assertTrue(status, status.endsWith(" does not match its fingerprint. Nothing was changed."))
        assertFalse(MobileSurveyStore(activity).exists(survey.getString("survey_id")))
        assertFalse(MobileProjectStore(activity).exists(project.getString("project_id")))
    }

    @Test fun cancelledPickerChangesNothing() {
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "Export everything").performClick(); ScreenCapture.settle(activity)
        answerPicker(activity, null, ok = false)
        assertTrue(visibleTexts(activity).toString(), "Export cancelled. Nothing was written." in visibleTexts(activity))
        shownButton(activity, "Restore from bundle…").performClick(); ScreenCapture.settle(activity)
        answerPicker(activity, null, ok = false)
        assertTrue(visibleTexts(activity).toString(), "Restore cancelled. Nothing was changed." in visibleTexts(activity))
        assertEquals(0, MobileProjectStore(activity).list().projects.size)
    }

    @Test fun actionsDisabledWhileBusy() {
        val file = bundleFile("busy.zip"); writeBundle(file)
        val activity = launch(Destination.PROJECTS)
        shownButton(activity, "Restore from bundle…").performClick(); ScreenCapture.settle(activity)
        val held = java.util.concurrent.CountDownLatch(1)
        val holder = Thread { MobileSurveyTransactions.locked { held.countDown(); Thread.sleep(2000) } }.apply { start() }
        held.await()
        val started = shadowOf(activity).nextStartedActivityForResult
        shadowOf(activity).receiveResult(started.intent, Activity.RESULT_OK, Intent().setData(Uri.fromFile(file)))
        org.robolectric.shadows.ShadowLooper.idleMainLooper()
        assertTrue(visibleTexts(activity).toString(), "Restoring the bundle…" in visibleTexts(activity))
        for (name in listOf("New project", "Export everything", "Restore from bundle…")) assertFalse(name, shownButton(activity, name).isEnabled)
        holder.join(); ScreenCapture.settle(activity)
        assertTrue(shownButton(activity, "Export everything").isEnabled)
    }
}
