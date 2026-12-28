package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class CaptureSummaryTextTest {
    @Test fun emptyCaptureSaysNoCellAndKeepsOutcomeAndTime() {
        val capture = JSONObject().put("created_utc", "2026-12-27T10:00:00Z")
            .put("collection", JSONObject().put("outcome", "partial")).put("observations", JSONArray())
        assertEquals(listOf("0 observations · partial", "Captured 2026-12-27T10:00:00Z", "No registered LTE/NR cell reported."),
            CaptureSummaryText.lines(capture, null))
    }

    @Test fun missingTimeIsSaidNotInvented() {
        val capture = JSONObject().put("collection", JSONObject().put("outcome", "complete"))
            .put("observations", JSONArray().put(JSONObject().put("cells", JSONArray())))
        val lines = CaptureSummaryText.lines(capture, null)
        assertEquals("1 observation · complete", lines[0])
        assertEquals("Captured Time unavailable", lines[1])
    }

    @Test fun registeredCellLineMatchesTheOverviewModel() {
        val cell = JSONObject().put("radio", "LTE").put("registered", true).put("signal", JSONObject().put("rsrp_dbm", -95))
            .put("identity", JSONObject().put("earfcn", 5230).put("pci", 12))
        val capture = JSONObject().put("created_utc", "2026-12-27T10:00:00Z").put("collection", JSONObject().put("outcome", "complete"))
            .put("observations", JSONArray().put(JSONObject().put("cells", JSONArray().put(cell))))
        val model = LiveOverviewModel.build(capture, null)
        val lines = CaptureSummaryText.lines(capture, null)
        if (model.cells.isEmpty()) assertTrue(lines.toString(), "No registered LTE/NR cell reported." in lines)
        else assertTrue(lines.toString(), lines[2].startsWith("${model.cells[0].title} · ${model.cells[0].band}\n"))
    }
}
