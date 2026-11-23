package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class WalkSessionTest {
    private val now = "2026-11-23T12:00:00Z"
    private fun sample(elapsed: Long) = JSONObject().put("received_utc", now)
        .put("elapsed_realtime_ms", elapsed)
        .put("location", JSONObject().put("status", "unavailable").put("source", "phone").put("provider", "gnss"))
        .put("cellular", JSONObject().put("status", "empty").put("source", "android_cell_info")
            .put("response_received_utc", now).put("timing_note", "Cell age at receipt; position alignment not verified")
            .put("cells", JSONArray()))
        .put("wifi", JSONObject().put("status", "empty").put("source", "cached_android_scan")
            .put("timing_note", "Cached scans; position alignment not verified").put("results", JSONArray()))

    @Test fun checkpointsAndCompletionKeepEarlierSnapshotsUnchanged() {
        val created = WalkSession.create(now)
        val first = WalkSession.append(created, sample(1))
        val second = WalkSession.append(first, sample(2))
        val finished = WalkSession.finish(second, now, "completed")
        assertEquals(0, created.getJSONArray("samples").length())
        assertEquals(1, first.getJSONArray("samples").length())
        assertEquals(2, finished.getJSONArray("samples").length())
        assertEquals("completed", WalkSession.validate(JSONObject(finished.toString())).getString("status"))
        try { WalkSession.append(finished, sample(3)); fail("Completed session accepted sample") } catch (_: IllegalArgumentException) { }
    }

    @Test fun interruptedSessionRetainsEvidenceAndCannotResumeSilently() {
        val original = WalkSession.append(WalkSession.create(now), sample(1))
        val recovered = WalkSession.finish(original, now, "interrupted")
        assertEquals(1, recovered.getJSONArray("samples").length())
        assertEquals("interrupted", recovered.getString("status"))
        assertEquals("recording", original.getString("status"))
        try { WalkSession.append(recovered, sample(2)); fail("Interrupted session resumed") } catch (_: IllegalArgumentException) { }
    }

    @Test fun rejectsDuplicateOrOutOfOrderReceiptTimesAndMissingProvenance() {
        val session = WalkSession.append(WalkSession.create(now), sample(10))
        for (bad in listOf(sample(10), sample(9), sample(11).apply { getJSONObject("wifi").remove("source") },
            sample(11).apply { getJSONObject("cellular").put("response_received_utc", "bad") })) {
            val before = session.toString()
            try { WalkSession.append(session, bad); fail("Invalid sample accepted") } catch (_: IllegalArgumentException) { }
            assertEquals(before, session.toString())
        }
    }

    @Test fun retainsNullAndUnavailableWithoutInventingMeasurements() {
        val point = sample(1).put("cellular", JSONObject.NULL).put("wifi", JSONObject.NULL)
        val saved = WalkSession.append(WalkSession.create(now), point).getJSONArray("samples").getJSONObject(0)
        assertTrue(saved.isNull("cellular")); assertTrue(saved.isNull("wifi"))
        assertEquals("unavailable", saved.getJSONObject("location").getString("status"))
    }

    @Test fun cachedWifiRequiresConsistentOriginalScanAge() {
        val row = JSONObject().put("ssid", "test").put("bssid", JSONObject.NULL).put("frequency_mhz", 2412)
            .put("rssi_dbm", -65).put("scan_elapsed_realtime_us", 5000).put("age_ms", 5)
        val point = sample(10).apply { getJSONObject("wifi").put("status", "available").put("results", JSONArray().put(row)) }
        WalkSession.append(WalkSession.create(now), point)
        row.put("age_ms", 0)
        try { WalkSession.append(WalkSession.create(now), point); fail("Inconsistent cache age accepted") } catch (_: IllegalArgumentException) { }
    }

    @Test fun locationAgeMustMatchTheRecordedFixTime() {
        val location = JSONObject().put("status", "available").put("source", "phone").put("provider", "gps")
            .put("latitude_deg", 34.0).put("longitude_deg", -86.0).put("horizontal_accuracy_m", 5.0)
            .put("fix_utc", now).put("fix_elapsed_realtime_ms", 5).put("fix_age_ms", 5).put("mock", false)
        val point = sample(10).put("location", location)
        WalkSession.append(WalkSession.create(now), point)
        location.put("fix_age_ms", 0)
        try { WalkSession.append(WalkSession.create(now), point); fail("Inconsistent location age accepted") } catch (_: IllegalArgumentException) { }
    }

    @Test fun allowsThousandSamplesButEnforcesBound() {
        val session = WalkSession.create(now)
        repeat(WalkSession.MAX_SAMPLES) { session.getJSONArray("samples").put(sample(it.toLong() + 1)) }
        WalkSession.validate(session)
        assertEquals(1000, session.getJSONArray("samples").length())
        try { WalkSession.append(session, sample(1001)); fail("Limit exceeded") } catch (_: IllegalArgumentException) { }
    }

    @Test fun checkpointPolicyRejectsStaleOrChangedSamplesAndDeletionOfActiveWalk() {
        val empty = WalkSession.create(now)
        val first = WalkSession.append(empty, sample(1))
        val second = WalkSession.append(first, sample(2))
        WalkCheckpointPolicy.validateReplacement(first, second)
        val modified = JSONObject(second.toString()).apply { getJSONArray("samples").getJSONObject(0).put("wifi", JSONObject.NULL) }
        for ((before, after) in listOf(second to first, first to modified)) {
            try { WalkCheckpointPolicy.validateReplacement(before, after); fail("Stale or changed checkpoint accepted") }
            catch (_: IllegalArgumentException) { }
        }
        try { WalkCheckpointPolicy.requireDeletable(first); fail("Active walk could be deleted") } catch (_: IllegalArgumentException) { }
        val interrupted = WalkSession.finish(second, now, "interrupted")
        WalkCheckpointPolicy.requireDeletable(interrupted)
        try { WalkCheckpointPolicy.validateReplacement(interrupted, second); fail("Finalized session overwritten") } catch (_: IllegalArgumentException) { }
    }
}
