package com.veilbreaker.companion

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

class ProjectsLibraryTest {
    private fun survey(name: String, state: String, points: Int, created: String, id: String = "s-$name") =
        MobileSurveyStore.Summary(id, name, state, created, points)
    private fun walk(started: String, status: String, samples: Int) = JSONObject().put("started_utc", started).put("status", status)
        .put("samples", JSONArray().apply { repeat(samples) { put(JSONObject()) } })

    @Test fun surveyRowsNewestFirstWithoutTheArchive() {
        val listing = MobileSurveyStore.Listing(listOf(
            survey("Old", "completed", 1, "2026-01-02T08:00:00Z"),
            survey("Capture archive", "open", 4, "2026-12-30T00:00:00Z", MobileCaptureArchive.ID),
            survey("Site A", "open", 3, "2026-12-27T10:00:00Z")), 0)
        assertEquals(listOf("Site A · open · 3 points · created 2026-12-27", "Old · completed · 1 point · created 2026-01-02"),
            ProjectsLibrary.surveyRows(listing))
    }

    @Test fun walkRowsNewestFirst() {
        val listing = WalkSessionStore.Listing(listOf(walk("2026-12-01T09:00:00Z", "completed", 1), walk("2026-12-20T09:00:00Z", "interrupted", 12)), 0)
        assertEquals(listOf("2026-12-20T09:00:00Z · interrupted · 12 samples", "2026-12-01T09:00:00Z · completed · 1 sample"),
            ProjectsLibrary.walkRows(listing))
    }

    @Test fun walkWithMissingFieldsSaysSo() =
        assertEquals(listOf("Time unavailable · unknown · 0 samples"), ProjectsLibrary.walkRows(WalkSessionStore.Listing(listOf(JSONObject()), 0)))

    @Test fun unavailableRowComesLast() {
        assertEquals(listOf("Site A · open · 3 points · created 2026-12-27", "2 saved items could not be read."),
            ProjectsLibrary.surveyRows(MobileSurveyStore.Listing(listOf(survey("Site A", "open", 3, "2026-12-27T10:00:00Z")), 2)))
        assertEquals(listOf("1 saved item could not be read."), ProjectsLibrary.walkRows(WalkSessionStore.Listing(emptyList(), 1)))
    }

    @Test fun emptyText() {
        assertEquals(listOf("No surveys saved."), ProjectsLibrary.surveyRows(MobileSurveyStore.Listing(emptyList(), 0)))
        assertEquals(listOf("No walk sessions saved."), ProjectsLibrary.walkRows(WalkSessionStore.Listing(emptyList(), 0)))
    }
}
