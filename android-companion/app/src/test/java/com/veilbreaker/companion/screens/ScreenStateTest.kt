package com.veilbreaker.companion.screens

import com.veilbreaker.companion.MobileSurvey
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
}
