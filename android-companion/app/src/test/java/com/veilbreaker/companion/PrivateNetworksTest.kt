package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.io.File

/** The same test and private PLMN rules as Desktop's plmn.py (ITU-T E.212, CBRS shared HNI 315-010). */
class PrivateNetworksTest {
    @Test fun labelsMatchDesktop() {
        assertEquals("test network (MCC 001)", PrivateNetworks.label("001", "01"))
        assertEquals("test network (MCC 001)", PrivateNetworks.label("1", "1"))
        assertEquals("private network (MCC 999, ITU-T E.212 internal use)", PrivateNetworks.label("999", "99"))
        for (mnc in listOf("010", "10")) assertEquals("CBRS shared HNI 315-010 (private network)", PrivateNetworks.label("315", mnc))
    }

    @Test fun publicAndUnknownNetworksHaveNoLabel() {
        assertNull(PrivateNetworks.label("310", "260"))
        assertNull(PrivateNetworks.label("315", "011"))
        assertNull(PrivateNetworks.label(null, null))
        assertNull(PrivateNetworks.label("abc", "01"))
        assertNull(PrivateNetworks.label("315", null))
        assertNull(PrivateNetworks.label("", ""))
    }

    @Test fun lookupIsNotSentForAPrivateNetwork() {
        val cbrs = OpenCellLookup.query("315", "010", "1", "2", "LTE")!!
        val message = OpenCellLookup.privateNetworkRefusal(cbrs)
        assertNotNull(message)
        assertTrue(message!!.contains("CBRS shared HNI 315-010"))
        assertTrue(message.contains("nothing was sent"))
        assertNull(OpenCellLookup.privateNetworkRefusal(OpenCellLookup.query("310", "260", "1", "2", "LTE")!!))
    }

    private fun plan() = JSONObject(File("../../src/veilbreaker/assets/cellular/channel-bands.json").readText())
    private fun capture(mcc: String, mnc: String): JSONObject {
        val serving = JSONObject("""{"radio":"LTE","registered":true,"connection_status":"primary","age_ms":5,"identity":{"mcc":"$mcc","mnc":"$mnc","cell_id":"123","pci":7,"tac":42},"signal":{"rsrp":{"value":-95,"unit":"dBm"}}}""")
        val observation = JSONObject().put("observation_id", "one").put("subscription_key", "sim-1").put("elapsed_realtime_ms", 10000)
            .put("received_utc", "2026-12-26T12:00:00Z").put("cells", JSONArray().put(serving))
        return JSONObject().put("observations", JSONArray().put(observation))
    }

    @Test fun cellViewsNameAPrivateNetwork() {
        val inventory = CellInventoryModel.build(capture("315", "010"), plan())
        assertTrue(inventory.cells.single().identity.contains("Network: CBRS shared HNI 315-010 (private network)"))
        assertTrue(CellularOverview.render(capture("001", "01"), plan()).contains("MCC/MNC 001/01 (test network (MCC 001))"))
    }

    @Test fun publicCellViewsAreUnchanged() {
        val inventory = CellInventoryModel.build(capture("310", "260"), plan())
        assertTrue(inventory.cells.single().identity.none { it.startsWith("Network:") })
        assertTrue(CellularOverview.render(capture("310", "260"), plan()).contains("MCC/MNC 310/260\n"))
    }
}
