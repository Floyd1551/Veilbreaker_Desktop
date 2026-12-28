package com.veilbreaker.companion

import org.junit.Assert.*
import org.junit.Test

class WorkspaceNavigationTest {
    @Test fun legacyPageOrdinalsMapToDestinations() {
        assertEquals(listOf(Destination.HOME, Destination.ANALYZE, Destination.SURVEY, Destination.PROJECTS, Destination.TOOLS),
            (0..4).map { WorkspaceNavigation.restoreDestination(null, it) })
    }

    @Test fun savedNameWinsAndUnknownFallsBackToHome() {
        assertEquals(Destination.PROJECTS, WorkspaceNavigation.restoreDestination("PROJECTS", 1))
        assertEquals(Destination.HOME, WorkspaceNavigation.restoreDestination("REPORTS", null))
        assertEquals(Destination.HOME, WorkspaceNavigation.restoreDestination(null, 9))
        assertEquals(Destination.HOME, WorkspaceNavigation.restoreDestination(null, -1))
        assertEquals(Destination.HOME, WorkspaceNavigation.restoreDestination(null, null))
    }

    @Test fun legacySectionsMapToModules() {
        assertEquals(listOf(AnalyzeModule.CELLULAR, AnalyzeModule.WIFI, AnalyzeModule.NETWORK, AnalyzeModule.EQUIPMENT, AnalyzeModule.EQUIPMENT),
            (0..4).map { WorkspaceNavigation.restoreModule(null, it) })
        assertEquals(AnalyzeModule.NETWORK, WorkspaceNavigation.restoreModule("NETWORK", 0))
        assertEquals(AnalyzeModule.CELLULAR, WorkspaceNavigation.restoreModule("USB", -1))
        assertEquals(AnalyzeModule.CELLULAR, WorkspaceNavigation.restoreModule(null, null))
    }

    @Test fun navLabelsGrowWithTextButStopAt130Percent() {
        assertEquals(11f, WorkspaceNavigation.navLabelDp(0.85f), 0.001f)
        assertEquals(11f, WorkspaceNavigation.navLabelDp(1f), 0.001f)
        assertEquals(14.3f, WorkspaceNavigation.navLabelDp(1.3f), 0.001f)
        assertEquals(14.3f, WorkspaceNavigation.navLabelDp(2f), 0.001f)
    }

    @Test fun externalActivitiesAreBlockedWhileCapturingOrConnected() {
        assertTrue(WorkspaceNavigation.canOpenExternal(false, false))
        assertFalse(WorkspaceNavigation.canOpenExternal(true, false))
        assertFalse(WorkspaceNavigation.canOpenExternal(false, true))
        assertFalse(WorkspaceNavigation.canOpenExternal(true, true))
    }
}
