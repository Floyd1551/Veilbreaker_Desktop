package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class WalkSampleReviewTest {
    @Test fun missingInputsAreIdentifiedWithoutInventingMeasurements() {
        val text = WalkSampleReview.describe(JSONObject())
        assertTrue(text.contains("Location unavailable"))
        assertTrue(text.contains("Cellular unavailable"))
        assertTrue(text.contains("Wi-Fi unavailable"))
        assertTrue(text.contains("not verified"))
    }

    @Test fun keepsSeparateGpsModemAndWifiAgesAndReportedIdentities() {
        val location = JSONObject().put("status", "available").put("source", "phone").put("provider", "gnss")
            .put("latitude_deg", 34.0).put("longitude_deg", -86.0).put("horizontal_accuracy_m", 9.0)
            .put("fix_age_ms", 7000).put("fix_utc", "2026-01-01T00:00:00Z").put("mock", false)
        val cell = JSONObject().put("radio", "LTE").put("registered", true).put("age_ms", 11000)
            .put("identity", JSONObject().put("pci", 42).put("earfcn", 5230))
            .put("signal", JSONObject().put("rsrp", JSONObject().put("value", -104).put("unit", "dBm")))
        val wifi = JSONObject().put("ssid", "Lab").put("bssid", "01:23:45:67:89:ab")
            .put("frequency_mhz", 2412).put("rssi_dbm", -62).put("age_ms", 39000)
        val sample = JSONObject().put("received_utc", "2026-01-01T00:00:08Z").put("location", location)
            .put("cellular", JSONObject().put("status", "available").put("cells", JSONArray().put(cell)))
            .put("wifi", JSONObject().put("status", "available").put("results", JSONArray().put(wifi)))
        val before = sample.toString()
        val text = WalkSampleReview.describe(sample)
        assertTrue(text.contains("7000 ms"))
        assertTrue(text.contains("11000 ms"))
        assertTrue(text.contains("39000 ms"))
        assertTrue(text.contains("PCI 42"))
        assertTrue(text.contains("5230"))
        assertTrue(text.contains("-104 dBm"))
        assertTrue(text.contains("01:23:45:67:89:ab"))
        assertTrue(text.contains("-62 dBm"))
        assertEquals(before, sample.toString())
    }

    @Test fun noRegisteredCellOrWifiIdentityIsFabricated() {
        val sample = JSONObject().put("cellular", JSONObject().put("status", "available")
            .put("cells", JSONArray().put(JSONObject().put("registered", false).put("radio", "LTE"))))
            .put("wifi", JSONObject().put("status", "available").put("results", JSONArray().put(JSONObject())))
        val text = WalkSampleReview.describe(sample)
        assertTrue(text.contains("No registered cell"))
        assertTrue(text.contains("SSID not exposed"))
        assertTrue(text.contains("BSSID not exposed"))
        assertTrue(text.contains("age unavailable"))
    }
}
