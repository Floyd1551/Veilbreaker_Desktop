package com.veilbreaker.companion

import kotlin.math.abs

/** Nominal 20 MHz intervals, not measured energy or a regulatory determination. */
internal object WifiChannelExplorerModel {
    data class Comparison(val overlapMhz: Int, val gapMhz: Int)

    fun centerMhz(channel: Int): Int? = if (channel in 1..11) 2407 + 5 * channel else null

    fun compare(first: Int, second: Int): Comparison? {
        val a = centerMhz(first) ?: return null
        val b = centerMhz(second) ?: return null
        val separation = abs(a - b)
        return Comparison((20 - separation).coerceAtLeast(0), (separation - 20).coerceAtLeast(0))
    }
}
