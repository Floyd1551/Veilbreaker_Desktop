package com.veilbreaker.companion

import org.junit.Assert.*
import org.junit.Test

class WalkSessionListingTest {
    @Test fun unreadableEntryDoesNotHideOtherSessions() {
        val loaded = mutableListOf<String>()
        val listing = WalkSessionListing.collect(listOf("old", "bad", "new"), { id ->
            loaded.add(id)
            if (id == "bad") throw IllegalArgumentException("Invalid saved data")
            if (id == "old") "2026-01-01" else "2026-03-01"
        }, { it })
        assertEquals(listOf("2026-03-01", "2026-01-01"), listing.sessions)
        assertEquals(1, listing.unavailable)
        assertEquals(listOf("old", "bad", "new"), loaded)
    }

    @Test fun allUnavailableAndEmptyDirectoryAreReportedAccurately() {
        val failed = WalkSessionListing.collect<String>(listOf("a", "b"), { throw IllegalArgumentException() }, { it })
        assertTrue(failed.sessions.isEmpty())
        assertEquals(2, failed.unavailable)
        val empty = WalkSessionListing.collect<String>(emptyList(), { fail("Unexpected load"); "" }, { it })
        assertTrue(empty.sessions.isEmpty())
        assertEquals(0, empty.unavailable)
    }
}
