package com.veilbreaker.companion

/** The five places of the app, in bottom-bar order. */
enum class Destination { HOME, ANALYZE, SURVEY, TOOLS, PROJECTS }

/** The modules inside Analyze. */
enum class AnalyzeModule { CELLULAR, WIFI, NETWORK, EQUIPMENT }

object WorkspaceNavigation {
    /** Pages of 0.8.40 and earlier, by their stored ordinal: Overview, Diagnose, Survey, Reports, Tools. */
    private val legacyPages = listOf(Destination.HOME, Destination.ANALYZE, Destination.SURVEY, Destination.PROJECTS, Destination.TOOLS)
    /** Diagnose sections of 0.8.40 and earlier: Cellular, Wi-Fi, Network, Desktop, USB. */
    private val legacySections = listOf(AnalyzeModule.CELLULAR, AnalyzeModule.WIFI, AnalyzeModule.NETWORK, AnalyzeModule.EQUIPMENT, AnalyzeModule.EQUIPMENT)

    fun restoreDestination(saved: String?, legacyPage: Int?): Destination =
        Destination.entries.firstOrNull { it.name == saved }
            ?: legacyPage?.let { legacyPages.getOrNull(it) } ?: Destination.HOME

    fun restoreModule(saved: String?, legacySection: Int?): AnalyzeModule =
        AnalyzeModule.entries.firstOrNull { it.name == saved }
            ?: legacySection?.let { legacySections.getOrNull(it) } ?: AnalyzeModule.CELLULAR

    /** Bottom-bar labels follow the system text size up to 130%, so five fit on one row; long-press shows the full name. */
    fun navLabelDp(fontScale: Float): Float = 11f * fontScale.coerceIn(1f, 1.3f)

    fun canOpenExternal(connected: Boolean, pending: Boolean): Boolean = !connected && !pending
}
