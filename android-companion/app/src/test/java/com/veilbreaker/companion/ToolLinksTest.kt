package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class ToolLinksTest {
    private val created = "2026-12-27T10:15:00Z"
    private fun cell(radio: String, registered: Boolean, identity: JSONObject) =
        JSONObject().put("radio", radio).put("registered", registered).put("identity", identity)
    private fun location(lat: Double, lon: Double) = JSONObject().put("status", "available")
        .put("latitude_deg", lat).put("longitude_deg", lon).put("horizontal_accuracy_m", 8.5)
    private fun capture(cells: List<JSONObject>, location: JSONObject? = null) = JSONObject().put("created_utc", created)
        .put("observations", JSONArray().put(JSONObject().put("elapsed_realtime_ms", 100).put("cells", JSONArray(cells))
            .apply { if (location != null) put("location", location) }))

    @Test fun registeredNrGivesChannelLink() {
        val links = ToolLinks.fromCapture(capture(listOf(cell("NR", true, JSONObject().put("nrarfcn", 632628)))))
        assertEquals(listOf(ToolLink("nrchannel", "Convert NR-ARFCN 632628 to frequency", listOf("632628"),
            "Filled from the saved capture of $created.")), links)
    }

    @Test fun locationGivesDistanceLinkWithUnroundedValues() {
        val link = ToolLinks.fromCapture(capture(emptyList(), location(51.4778912345678, -0.0014))).single()
        assertEquals("distance", link.toolId)
        assertEquals("Measure distance from the saved location", link.label)
        assertEquals(listOf("51.4778912345678", "-0.0014", "", ""), link.values)
        val fields = EngineeringToolCatalog.tools.single { it.id == "distance" }.fields
        assertTrue(fields.toString(), fields[0].startsWith("Point 1 latitude") && fields[1].startsWith("Point 1 longitude"))
    }

    @Test fun tinyCoordinatesStayPlainDecimals() =
        assertEquals(listOf("0.0001", "-0.00005", "", ""), ToolLinks.fromCapture(capture(emptyList(), location(0.0001, -0.00005))).single().values)

    @Test fun nothingToLinkWithoutNrOrLocation() {
        assertEquals(emptyList<ToolLink>(), ToolLinks.fromCapture(null))
        assertEquals(emptyList<ToolLink>(), ToolLinks.fromCapture(capture(listOf(
            cell("LTE", true, JSONObject().put("earfcn", 5230)),
            cell("NR", false, JSONObject().put("nrarfcn", 632628)),
            cell("NR", true, JSONObject().put("nrarfcn", JSONObject.NULL))),
            JSONObject().put("status", "unavailable"))))
    }
}
