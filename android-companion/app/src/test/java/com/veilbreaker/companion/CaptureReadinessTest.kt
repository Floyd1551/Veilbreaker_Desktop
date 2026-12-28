package com.veilbreaker.companion

import com.veilbreaker.companion.ReadinessPlace.ANALYZE
import com.veilbreaker.companion.ReadinessPlace.HOME
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CaptureReadinessTest {
    private val ready = ReadinessInputs(desktopActive = false, capturing = false, cellular = true,
        location = false, permitted = true, simChosen = true)

    private fun both(inputs: ReadinessInputs, home: String, analyze: String) {
        assertEquals(home, CaptureReadiness.message(inputs, HOME))
        assertEquals(analyze, CaptureReadiness.message(inputs, ANALYZE))
    }

    @Test fun desktopSessionWins() = both(ready.copy(desktopActive = true, capturing = true, permitted = false),
        "Desktop session active.", "Desktop session active.")

    @Test fun captureInProgress() = both(ready.copy(capturing = true, permitted = false),
        "Capture in progress.", "Capture in progress.")

    @Test fun noInputChosen() = both(ready.copy(cellular = false, location = false, permitted = false),
        "Choose cellular or GPS in Analyze › Cellular.", "Choose cellular measurements or phone location above.")

    @Test fun permissionMissing() = both(ready.copy(permitted = false, simChosen = false),
        "Grant phone permissions in Analyze › Cellular.",
        "Tap Permissions and refresh SIMs above to grant phone permissions.")

    @Test fun simMissing() = both(ready.copy(simChosen = false),
        "Choose a SIM in Analyze › Cellular before capturing cellular data.",
        "Choose a SIM above before capturing cellular data.")

    @Test fun readyForCapture() = both(ready, "Inputs ready for capture.", "Inputs ready for capture.")

    @Test fun canCaptureMatchesTodaysRule() {
        assertTrue(CaptureReadiness.canCapture(ready))
        assertFalse(CaptureReadiness.canCapture(ready.copy(desktopActive = true)))
        assertFalse(CaptureReadiness.canCapture(ready.copy(capturing = true)))
        assertFalse(CaptureReadiness.canCapture(ready.copy(cellular = false, location = false)))
        assertFalse(CaptureReadiness.canCapture(ready.copy(permitted = false)))
        assertFalse(CaptureReadiness.canCapture(ready.copy(simChosen = false)))
        assertTrue(CaptureReadiness.canCapture(ready.copy(cellular = false, location = true, simChosen = false)))
    }
}
