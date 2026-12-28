package com.veilbreaker.companion

/** Favourite calculator ids, newest first, kept as one comma-separated preference. */
object ToolFavourites {
    const val MAX = 12
    const val PREFERENCES = "engineering_tools"
    const val KEY = "favourite_tool_ids"

    /** Keeps only known ids, once each, in stored order; anything unreadable is dropped. */
    fun parse(raw: String?, known: Set<String>): List<String> =
        raw.orEmpty().split(',').map { it.trim() }.filter { it in known }.distinct().take(MAX)

    /** Removes a favourite, or adds it first and drops the oldest past [MAX]. */
    fun toggle(current: List<String>, id: String): List<String> =
        if (id in current) current - id else (listOf(id) + current.filter { it != id }).take(MAX)

    fun serialize(ids: List<String>): String = ids.joinToString(",")
}
