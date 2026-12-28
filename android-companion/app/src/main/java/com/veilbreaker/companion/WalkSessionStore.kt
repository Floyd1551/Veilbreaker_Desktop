package com.veilbreaker.companion

import android.content.Context
import android.util.AtomicFile
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.UUID

/** Private atomic checkpoints. A recording checkpoint remains identifiable after interruption. */
class WalkSessionStore(context: Context) {
    data class Listing(val sessions: List<JSONObject>, val unavailable: Int)
    private val directory = File(context.filesDir, "walk-sessions")
    private val totalLimit = 64L * 1024 * 1024

    companion object {
        private val lock = Any()
        private val reservations = mutableSetOf<String>()
        private fun validId(id: String) = runCatching { UUID.fromString(id).toString() == id }.getOrDefault(false)

        /** A recorder owns its session until all queued checkpoints and finalization have finished. */
        fun reserve(id: String): Boolean = synchronized(lock) {
            require(validId(id)) { "Invalid walk session ID." }
            reservations.add(id)
        }
        fun release(id: String) = synchronized(lock) {
            require(validId(id)) { "Invalid walk session ID." }
            reservations.remove(id)
            Unit
        }
        fun isReserved(id: String): Boolean = synchronized(lock) {
            require(validId(id)) { "Invalid walk session ID." }
            id in reservations
        }
    }

    private fun file(id: String): File {
        require(validId(id)) { "Invalid walk session ID." }
        return File(directory, "$id.json")
    }

    /** The exact stored bytes, after the same checks [load] makes. */
    fun readSource(id: String): ByteArray = synchronized(lock) { rawBytes(id).also { parse(id, it) } }

    fun load(id: String): JSONObject = synchronized(lock) { parse(id, rawBytes(id)) }

    private fun rawBytes(id: String): ByteArray {
        val target = file(id)
        require(target.exists() || File(target.path + ".bak").exists()) { "Walk session unavailable." }
        val bytes = AtomicFile(target).openRead().use { input ->
            val output = ByteArrayOutputStream()
            val buffer = ByteArray(65536)
            var count = 0
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                count += read
                require(count <= WalkSession.MAX_BYTES) { "Walk session exceeds size limit." }
                output.write(buffer, 0, read)
            }
            output.toByteArray()
        }
        return bytes
    }

    private fun parse(id: String, bytes: ByteArray): JSONObject {
        val session = try { JSONObject(String(bytes, Charsets.UTF_8)) }
        catch (_: Exception) { throw IllegalArgumentException("Walk session data is invalid.") }
        require(session.optString("session_id") == id) { "Walk session identity mismatch." }
        return WalkSession.validate(session)
    }

    fun exists(id: String): Boolean = synchronized(lock) { val target = file(id); target.exists() || File(target.path + ".bak").exists() }

    /** Stores these exact bytes when no walk has this id; returns false, changing nothing, when one does. */
    fun saveNewSource(id: String, bytes: ByteArray): Boolean = synchronized(lock) {
        if (exists(id)) return@synchronized false
        parse(id, bytes); write(id, bytes); true
    }

    fun save(session: JSONObject) = synchronized(lock) {
        WalkSession.validate(session)
        write(session.getString("session_id"), session.toString().toByteArray(Charsets.UTF_8), session)
    }

    private fun write(id: String, data: ByteArray, session: JSONObject? = null) {
        val target = file(id)
        require(directory.isDirectory || directory.mkdirs()) { "Cannot create walk storage." }
        val files = directory.listFiles()?.filter { it.isFile && it.name.endsWith(".json") }
            ?: throw IllegalArgumentException("Cannot read walk storage.")
        require(target.exists() || File(target.path + ".bak").exists() || files.size < 100) { "Walk session limit reached." }
        require(files.sumOf { if (it.name == target.name) 0L else it.length() } + data.size <= totalLimit) { "Walk storage limit reached (64 MiB)." }
        if (session != null && (target.exists() || File(target.path + ".bak").exists())) {
            val previous = load(id)
            WalkCheckpointPolicy.validateReplacement(previous, session)
        }
        val atomic = AtomicFile(target)
        val stream = atomic.startWrite()
        try { stream.write(data); atomic.finishWrite(stream) } catch (error: Exception) { atomic.failWrite(stream); throw error }
    }

    /** Only a finished checkpoint may be deleted; recording checkpoints must first be interrupted. */
    fun delete(id: String) = synchronized(lock) {
        val target = file(id)
        require(id !in reservations) { "The walk is still being saved." }
        val saved = load(id)
        WalkCheckpointPolicy.requireDeletable(saved)
        AtomicFile(target).delete()
        require(!target.exists() && !File(target.path + ".bak").exists() && !File(target.path + ".new").exists()) { "Walk session could not be fully deleted." }
    }

    /** Atomically turn an abandoned recording checkpoint into a recoverable final session. */
    fun recoverInterrupted(id: String, now: String): JSONObject = synchronized(lock) {
        file(id)
        require(id !in reservations) { "The walk is still being saved." }
        val recovered = WalkSession.finish(load(id), now, "interrupted")
        save(recovered)
        recovered
    }

    /** Invalid entries remain on disk and are counted without hiding valid sessions. */
    fun list(): Listing = synchronized(lock) {
        if (!directory.exists()) return@synchronized Listing(emptyList(), 0)
        val files = directory.listFiles()?.filter {
            val base = it.name.removeSuffix(".bak")
            base.endsWith(".json") && runCatching { UUID.fromString(base.removeSuffix(".json")).toString() == base.removeSuffix(".json") }.getOrDefault(false)
        } ?: throw IllegalArgumentException("Cannot read walk storage.")
        val ids = files.map { it.name.removeSuffix(".bak").removeSuffix(".json") }.distinct()
        require(ids.size <= 100) { "Walk storage exceeds its session bound." }
        var loadedBytes = 0L
        val results = WalkSessionListing.collect(ids, { id ->
            val target = file(id)
            // AtomicFile restores its legacy backup before opening the base file.
            val backup = File(target.path + ".bak")
            val source = if (backup.exists()) backup else target
            val size = source.length()
            require(size <= WalkSession.MAX_BYTES && size <= totalLimit - loadedBytes) { "Walk listing exceeds its read limit." }
            loadedBytes += size
            load(id)
        }, { it.getString("started_utc") })
        Listing(results.sessions, results.unavailable)
    }
}
