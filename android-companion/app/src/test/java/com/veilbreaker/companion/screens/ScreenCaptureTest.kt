package com.veilbreaker.companion.screens

import android.app.Activity
import android.os.Handler
import android.os.Looper
import android.widget.TextView
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreenCaptureTest {
    @Test fun settleWaitsForBackgroundWorkPostedToTheMainThread() {
        val activity = Robolectric.buildActivity(Activity::class.java).setup().get()
        val status = TextView(activity).apply { text = "Checking archive…" }
        activity.setContentView(status)
        Thread {
            Thread.sleep(300)
            Handler(Looper.getMainLooper()).post { status.text = "0 saved capture copies" }
        }.start()
        ScreenCapture.settle(activity)
        assertEquals("0 saved capture copies", status.text.toString())
    }

    @Test fun readmeMarksRendersAsOffDevice() {
        ScreenCapture.writeFindings("readme-check", emptyList())
        val readme = java.io.File("build/screens/README.txt").readText()
        assertTrue(readme.contains("not phone evidence"))
        assertTrue(readme.contains("no permissions, SIM, GPS fix, USB device or Desktop connection"))
    }
}
