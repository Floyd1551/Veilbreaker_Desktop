package com.veilbreaker.companion

import org.junit.Assert.*
import org.junit.Test

/** Branding and licensing shown in the app, matching Desktop's owner and terms. */
class AppIdentityTest {
    @Test fun headerNamesTheProductNotAnOrganisation() {
        val subtitle = AppIdentity.headerSubtitle("0.8.40-dev")
        assertEquals("MOBILE  ·  0.8.40-dev", subtitle)
        assertFalse(subtitle.contains("OUTPOST", ignoreCase = true))
    }

    @Test fun aboutCarriesCopyrightTermsAndNotices() {
        val about = AppIdentity.aboutText("0.8.40-dev")
        assertTrue(about.startsWith("Veilbreaker Mobile 0.8.40-dev"))
        assertTrue(about.contains("Copyright © 2026 Jesse C. Floyd. All rights reserved."))
        assertTrue(about.contains("proprietary"))
        assertTrue(about.contains("Kotlin standard library"))
        assertTrue(about.contains("Apache License 2.0"))
        assertTrue(about.contains("© OpenStreetMap contributors"))
        assertTrue(about.contains("CC BY-SA 4.0"))
        assertTrue("states what the app sends and when", about.contains("only when you start them"))
        assertFalse(about.contains("OUTPOST", ignoreCase = true))
    }
}
