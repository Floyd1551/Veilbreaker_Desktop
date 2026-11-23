package com.veilbreaker.companion

import org.json.JSONObject

/** Protect durable samples against stale callbacks and interrupted writers. */
internal object WalkCheckpointPolicy {
    fun validateReplacement(previous: JSONObject, next: JSONObject) {
        WalkSession.validate(previous); WalkSession.validate(next)
        require(previous.getString("session_id") == next.getString("session_id") &&
            previous.getString("started_utc") == next.getString("started_utc")) { "Walk identity mismatch." }
        require(previous.getString("status") == "recording" || previous.toString() == next.toString()) { "A finished walk cannot be overwritten." }
        val before = previous.getJSONArray("samples")
        val after = next.getJSONArray("samples")
        require(before.length() <= after.length()) { "A newer checkpoint cannot be replaced by an older one." }
        for (i in 0 until before.length())
            require(before.getJSONObject(i).toString() == after.getJSONObject(i).toString()) { "Saved walk samples cannot be replaced." }
    }

    fun requireDeletable(saved: JSONObject) {
        WalkSession.validate(saved)
        require(saved.getString("status") != "recording") { "Stop or recover this walk before deleting it." }
    }
}
