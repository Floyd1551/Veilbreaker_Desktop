package com.veilbreaker.companion

import org.junit.Assert.*
import org.junit.Test

/**
 * Calculators added to Desktop in December 2026, ported to Mobile. Expected values are the
 * Desktop results for the same inputs (geo_tools, radar_tools, rf_tools), so both apps agree.
 */
class DesktopParityCalculatorsTest {
    private fun calc(id: String, vararg values: Double): Double? =
        EngineeringToolCatalog.tools.single { it.id == id }.evaluate(values.toList())

    @Test fun greatCircleDistanceAndBearingMatchDesktop() {
        assertEquals(17.835735, calc("distance", 34.7302, -86.5861, 34.6, -86.7)!!, 1e-6)
        assertEquals(111.195080, calc("distance", 0.0, 0.0, 0.0, 1.0)!!, 1e-6)
        assertEquals(215.768230, calc("bearing", 34.7302, -86.5861, 34.6, -86.7)!!, 1e-6)
        assertEquals(35.703446, calc("bearing", 34.6, -86.7, 34.7302, -86.5861)!!, 1e-6)
        assertEquals(90.0, calc("bearing", 0.0, 0.0, 0.0, 1.0)!!, 1e-9)
        assertNull("coincident points have no bearing", calc("bearing", 34.0, -86.0, 34.0, -86.0))
        assertEquals(0.0, calc("distance", 34.0, -86.0, 34.0, -86.0)!!, 0.0)
        assertNull("latitude beyond 90°", calc("distance", 91.0, 0.0, 0.0, 0.0))
        assertNull("longitude beyond 180°", calc("bearing", 0.0, 181.0, 0.0, 0.0))
    }

    @Test fun dmsConvertsWithTheHemisphereSign() {
        assertEquals(-86.5861, calc("dms", 86.0, 35.0, 9.96, -1.0)!!, 1e-9)
        assertEquals(34.7302, calc("dms", 34.0, 43.0, 48.72, 1.0)!!, 1e-9)
        assertNull("hemisphere must be 1 or −1", calc("dms", 34.0, 43.0, 48.72, 0.0))
        assertNull("minutes below 60", calc("dms", 34.0, 60.0, 0.0, 1.0))
        assertNull("beyond 180°", calc("dms", 180.0, 0.0, 1.0, 1.0))
    }

    @Test fun downtiltAimsTheBeamAtTheTarget() {
        assertEquals(1.632488, calc("downtilt", 30.0, 1.5, 0.0, 1.0)!!, 1e-6)
        assertNull("antenna not above target", calc("downtilt", 1.0, 1.5, 0.0, 1.0))
        assertNull("zero distance", calc("downtilt", 30.0, 1.5, 0.0, 0.0))
    }

    @Test fun radarRadomeAndRangeResolutionMatchDesktop() {
        assertEquals(4.393477, calc("radome", 24.125, 2.0, 1.0)!!, 1e-6)
        assertEquals(6.213315, calc("radomespacing", 24.125, 1.0)!!, 1e-6)
        assertNull("order is a whole number", calc("radome", 24.125, 2.0, 1.5))
        assertNull("permittivity at least 1", calc("radome", 24.125, 0.5, 1.0))
        assertEquals(59.958492, calc("fmcw", 250.0)!!, 1e-6)
        assertNull(calc("fmcw", 0.0))
    }

    @Test fun receiverSensitivityAndApertureMatchDesktop() {
        assertEquals(-83.964887, calc("sensitivity", 20.0, 290.0, 5.0, 10.0, 2.0)!!, 1e-6)
        assertNull("bandwidth must be positive", calc("sensitivity", 0.0, 290.0, 5.0, 10.0, 2.0))
        assertNull("noise figure is not negative", calc("sensitivity", 20.0, 290.0, -1.0, 10.0, 2.0))
        assertEquals(0.0012416782, calc("aperture", 2400.0, 0.0)!!, 1e-10)
        assertNull(calc("aperture", 0.0, 0.0))
    }

    @Test fun newToolsAreSearchableAndLabelledAsCalculated() {
        assertTrue(EngineeringToolCatalog.search("bearing").any { it.id == "bearing" })
        assertTrue(EngineeringToolCatalog.search("downtilt").any { it.id == "downtilt" })
        assertTrue(EngineeringToolCatalog.search("radome").any { it.id == "radome" })
        assertTrue(EngineeringToolCatalog.search("FMCW").any { it.id == "fmcw" })
        val added = listOf("distance", "bearing", "dms", "downtilt", "radome", "radomespacing", "fmcw", "sensitivity", "aperture")
        added.forEach { id ->
            val tool = EngineeringToolCatalog.tools.single { it.id == id }
            assertTrue("$id names its model limits", tool.description.length > 60)
        }
        assertEquals(47, EngineeringToolCatalog.tools.size)
    }
}
