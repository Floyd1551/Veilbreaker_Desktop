package com.veilbreaker.companion

/** Rows for the Projects lists of saved surveys and walk sessions, newest first. */
object ProjectsLibrary {
    private fun plural(n: Int, word: String) = "$n $word${if (n == 1) "" else "s"}"
    private fun unreadable(n: Int) = "${plural(n, "saved item")} could not be read."

    fun surveyRows(listing: MobileSurveyStore.Listing): List<String> {
        val rows = listing.surveys.filter { it.id != MobileCaptureArchive.ID }.sortedByDescending { it.created }
            .map { "${it.name} · ${it.state} · ${plural(it.count, "point")} · created ${it.created.substringBefore('T')}" }
        return finish(rows, listing.unavailable, "No surveys saved.")
    }

    fun walkRows(listing: WalkSessionStore.Listing): List<String> {
        val rows = listing.sessions.sortedByDescending { it.optString("started_utc") }.map {
            val samples = it.optJSONArray("samples")?.length() ?: 0
            "${it.optString("started_utc").ifBlank { "Time unavailable" }} · ${it.optString("status").ifBlank { "unknown" }} · ${plural(samples, "sample")}"
        }
        return finish(rows, listing.unavailable, "No walk sessions saved.")
    }

    private fun finish(rows: List<String>, unavailable: Int, empty: String): List<String> = when {
        unavailable > 0 -> rows + unreadable(unavailable)
        rows.isEmpty() -> listOf(empty)
        else -> rows
    }
}
