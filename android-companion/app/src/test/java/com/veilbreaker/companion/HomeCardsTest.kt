package com.veilbreaker.companion

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class HomeCardsTest {
    private val noSurveys = MobileSurveyStore.Listing(emptyList(), 0)
    private val noWalks = WalkSessionStore.Listing(emptyList(), 0)
    private fun survey(name: String, state: String, points: Int, created: String = "2026-12-27T10:00:00Z", id: String = "s-$name") =
        MobileSurveyStore.Summary(id, name, state, created, points)
    private fun walk(status: String) = JSONObject().put("status", status)

    @Test fun simsWithoutPermission() {
        assertEquals(listOf("Cellular"), HomeCards.simTitles(false, listOf(HomeSim(0, "Carrier A"))))
        assertEquals("Phone permission is needed to list SIMs.", HomeCards.simUnavailable(false, emptyList()))
    }

    @Test fun permittedWithoutSims() {
        assertEquals(listOf("Cellular"), HomeCards.simTitles(true, emptyList()))
        assertEquals("No active SIM reported by the phone.", HomeCards.simUnavailable(true, emptyList()))
    }

    @Test fun twoSimsOrderedBySlot() {
        val sims = listOf(HomeSim(1, "Carrier B"), HomeSim(0, "Carrier A"))
        assertEquals(listOf("SIM 1 · Carrier A", "SIM 2 · Carrier B"), HomeCards.simTitles(true, sims))
        assertNull(HomeCards.simUnavailable(true, sims))
    }

    @Test fun networkLine() {
        assertEquals("No active network.", HomeCards.networkLine(null))
        val wifi = NetworkInventoryFormat.Snapshot(active = true, transports = listOf("Wi-Fi"),
            addresses = listOf("192.168.1.20/24", "fe80::1/64"), dns = listOf("192.168.1.1", "1.1.1.1"))
        assertEquals("Wi-Fi · IPv4 and IPv6 · 2 DNS servers", HomeCards.networkLine(wifi))
        assertEquals("Cellular · IPv6 only · 1 DNS server",
            HomeCards.networkLine(NetworkInventoryFormat.Snapshot(transports = listOf("Cellular"), addresses = listOf("2001:db8::5/64"), dns = listOf("2001:db8::53"))))
        assertEquals("Network type not exposed · addresses not exposed · DNS not exposed", HomeCards.networkLine(NetworkInventoryFormat.Snapshot()))
    }

    @Test fun openSurveyLine() {
        val surveys = MobileSurveyStore.Listing(listOf(survey("Site A", "open", 3), survey("Old", "closed", 9, "2026-01-01T00:00:00Z")), 0)
        assertEquals("Open survey: Site A · 3 points\nNo walk sessions saved.", HomeCards.surveyLine(surveys, noWalks))
        assertEquals("Open survey: Site A · 1 point\n2 walk sessions saved.",
            HomeCards.surveyLine(MobileSurveyStore.Listing(listOf(survey("Site A", "open", 1)), 0),
                WalkSessionStore.Listing(listOf(walk("completed"), walk("interrupted")), 0)))
    }

    @Test fun nothingOpenNothingSaved() = assertEquals("No survey open. No walk sessions saved.", HomeCards.surveyLine(noSurveys, noWalks))

    @Test fun moreThanOneOpenSurveyIsSaid() {
        val surveys = MobileSurveyStore.Listing(listOf(survey("Site A", "open", 3), survey("Site B", "open", 2, "2026-12-01T00:00:00Z")), 0)
        assertEquals("Open survey: Site A · 3 points\n1 more open survey in Survey.\nNo walk sessions saved.", HomeCards.surveyLine(surveys, noWalks))
    }

    @Test fun interruptedWalkAndUnreadableItems() {
        val walks = WalkSessionStore.Listing(listOf(walk("recording")), 1)
        assertEquals("No survey open. 1 walk session saved.\nInterrupted walk: open Walk / drive test to recover it.\n3 saved items could not be read.",
            HomeCards.surveyLine(MobileSurveyStore.Listing(emptyList(), 2), walks))
        assertEquals("No survey open. No walk sessions saved.\n1 saved item could not be read.",
            HomeCards.surveyLine(MobileSurveyStore.Listing(emptyList(), 1), noWalks))
    }

    @Test fun captureArchiveIsNotASurvey() {
        val archive = MobileSurveyStore.Listing(listOf(survey("Capture archive", "open", 4, id = MobileCaptureArchive.ID)), 0)
        assertEquals("No survey open. No walk sessions saved.", HomeCards.surveyLine(archive, noWalks))
    }

    @Test fun equipmentLines() {
        assertEquals(listOf("Desktop: not connected", "USB: no devices attached"), HomeCards.equipmentLines(false, 0))
        assertEquals(listOf("Desktop: session open", "USB: 2 devices attached"), HomeCards.equipmentLines(true, 2))
        assertEquals("USB: 1 device attached", HomeCards.equipmentLines(false, 1)[1])
    }
}
