package com.veilbreaker.companion

import org.junit.Assert.*
import org.junit.Test

class WifiChannelExplorerModelTest {
    @Test fun channelCentersUseFiveMhzSpacing() {
        assertEquals(2412, WifiChannelExplorerModel.centerMhz(1))
        assertEquals(2437, WifiChannelExplorerModel.centerMhz(6))
        assertEquals(2462, WifiChannelExplorerModel.centerMhz(11))
        assertNull(WifiChannelExplorerModel.centerMhz(0))
        assertNull(WifiChannelExplorerModel.centerMhz(12))
    }

    @Test fun comparesOnlyNominalTwentyMhzIntervals() {
        assertEquals(20, WifiChannelExplorerModel.compare(6, 6)?.overlapMhz)
        assertEquals(15, WifiChannelExplorerModel.compare(1, 2)?.overlapMhz)
        assertEquals(0, WifiChannelExplorerModel.compare(1, 5)?.overlapMhz)
        assertEquals(0, WifiChannelExplorerModel.compare(1, 6)?.overlapMhz)
        assertEquals(5, WifiChannelExplorerModel.compare(1, 6)?.gapMhz)
        assertNull(WifiChannelExplorerModel.compare(1, 12))
        assertEquals(WifiChannelExplorerModel.compare(2, 7), WifiChannelExplorerModel.compare(7, 2))
    }
}
