package com.veilbreaker.companion

import org.junit.Assert.*
import org.junit.Test
import java.util.UUID

class WalkSessionReservationTest {
    @Test fun oneRecorderOwnsSessionUntilQueuedWritesReleaseIt() {
        val id = UUID.randomUUID().toString()
        try {
            assertTrue(WalkSessionStore.reserve(id))
            assertTrue(WalkSessionStore.isReserved(id))
            assertFalse(WalkSessionStore.reserve(id))
            WalkSessionStore.release(id)
            assertFalse(WalkSessionStore.isReserved(id))
            assertTrue(WalkSessionStore.reserve(id))
        } finally { WalkSessionStore.release(id) }
    }

    @Test fun rejectsPathLikeAndNoncanonicalIds() {
        for (id in listOf("../other", "", "NOT-A-UUID", UUID.randomUUID().toString().uppercase())) {
            try { WalkSessionStore.reserve(id); fail("Invalid ID accepted") } catch (_: IllegalArgumentException) { }
        }
    }
}
