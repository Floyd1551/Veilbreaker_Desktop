package com.veilbreaker.companion

/** Keep valid saved walks accessible when another entry cannot be read. */
internal object WalkSessionListing {
    data class Result<T>(val sessions: List<T>, val unavailable: Int)

    fun <T> collect(ids: List<String>, load: (String) -> T, sortKey: (T) -> String): Result<T> {
        val valid = mutableListOf<Pair<T, String>>()
        var unavailable = 0
        for (id in ids) {
            try {
                val session = load(id)
                valid.add(session to sortKey(session))
            } catch (_: Exception) {
                unavailable++
            }
        }
        return Result(valid.sortedByDescending { it.second }.map { it.first }, unavailable)
    }
}
