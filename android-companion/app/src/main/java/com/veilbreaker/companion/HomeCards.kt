package com.veilbreaker.companion

/** One active subscription as the phone reports it; slot is zero-based. */
data class HomeSim(val slot: Int, val name: String)

/** Wording for the Home cards. Values come from the phone's own reports and saved files; nothing here is measured. */
object HomeCards {
    fun simTitles(permitted: Boolean, sims: List<HomeSim>): List<String> =
        if (!permitted || sims.isEmpty()) listOf("Cellular") else sims.sortedBy { it.slot }.map { "SIM ${it.slot + 1} · ${it.name}" }

    fun simUnavailable(permitted: Boolean, sims: List<HomeSim>): String? = when {
        !permitted -> "Phone permission is needed to list SIMs."
        sims.isEmpty() -> "No active SIM reported by the phone."
        else -> null
    }

    fun networkLine(snapshot: NetworkInventoryFormat.Snapshot?): String {
        if (snapshot == null) return "No active network."
        val type = snapshot.transports.joinToString(" + ").ifEmpty { "Network type not exposed" }
        val v6 = snapshot.addresses.any { ':' in it.substringBefore('/') }
        val v4 = snapshot.addresses.any { ':' !in it.substringBefore('/') }
        val addresses = when {
            v4 && v6 -> "IPv4 and IPv6"
            v4 -> "IPv4 only"
            v6 -> "IPv6 only"
            else -> "addresses not exposed"
        }
        val dns = when (val count = snapshot.dns.size) {
            0 -> "DNS not exposed"
            1 -> "1 DNS server"
            else -> "$count DNS servers"
        }
        return "$type · $addresses · $dns"
    }

    fun surveyLine(surveys: MobileSurveyStore.Listing, walks: WalkSessionStore.Listing): String {
        val open = surveys.surveys.filter { it.id != MobileCaptureArchive.ID && it.state == "open" }
        val walkCount = walks.sessions.size
        val walkText = when (walkCount) {
            0 -> "No walk sessions saved."
            1 -> "1 walk session saved."
            else -> "$walkCount walk sessions saved."
        }
        val lines = mutableListOf<String>()
        if (open.isEmpty()) lines.add("No survey open. $walkText") else {
            val first = open.first()
            lines.add("Open survey: ${first.name} · ${first.count} point${if (first.count == 1) "" else "s"}")
            if (open.size > 1) lines.add("${open.size - 1} more open survey${if (open.size == 2) "" else "s"} in Survey.")
            lines.add(walkText)
        }
        // A walk still marked recording when this screen is shown was not finished; Walk / drive test shows its last checkpoint.
        if (walks.sessions.any { it.optString("status") == "recording" }) lines.add("Interrupted walk: open Walk / drive test to recover it.")
        val unreadable = surveys.unavailable + walks.unavailable
        if (unreadable > 0) lines.add("$unreadable saved item${if (unreadable == 1) "" else "s"} could not be read.")
        return lines.joinToString("\n")
    }

    fun equipmentLines(desktopConnected: Boolean, usbDevices: Int): List<String> = listOf(
        if (desktopConnected) "Desktop: session open" else "Desktop: not connected",
        when (usbDevices) { 0 -> "USB: no devices attached"; 1 -> "USB: 1 device attached"; else -> "USB: $usbDevices devices attached" }
    )
}
