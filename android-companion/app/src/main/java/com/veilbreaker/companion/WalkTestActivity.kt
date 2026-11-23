package com.veilbreaker.companion

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.location.LocationManager
import android.net.wifi.WifiManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.telephony.CellInfo
import android.telephony.SubscriptionManager
import android.telephony.TelephonyManager
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.concurrent.Executors

/** Foreground-only walk recording. A saved sample does not assert radio/location alignment. */
class WalkTestActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private lateinit var store: WalkSessionStore
    private lateinit var location: PhoneLocation
    private lateinit var body: LinearLayout
    private lateinit var status: TextView
    private lateinit var cellular: CheckBox
    private lateinit var wifi: CheckBox
    private lateinit var wifiScan: CheckBox
    private lateinit var sim: Spinner
    private lateinit var start: Button
    private lateinit var history: LinearLayout
    private var subscriptions: List<android.telephony.SubscriptionInfo> = emptyList()
    private var session: JSONObject? = null
    // Accessed only by the single IO executor; finalization follows queued samples.
    private var ioSession: JSONObject? = null
    private var pendingWrites = 0
    private var managing = false
    private var active = false
    private var generation = 0
    private var requestGeneration = 0
    private var next: Runnable? = null
    private var timeout: Runnable? = null
    private var stopTimer: Runnable? = null
    private var lastElapsed = -1L
    private var lastWifiScanAttempt: Long? = null
    private var exportId: String? = null
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun now() = Instant.now().toString()
    private fun label(parent: LinearLayout, value: String, size: Float = 14f, bold: Boolean = false) = TextView(this).apply {
        text = value; textSize = size; setTextColor(Color.parseColor(if (bold) "#edf5f8" else "#b4c8d1"))
        if (bold) setTypeface(null, android.graphics.Typeface.BOLD)
        setPadding(0, dp(5), 0, dp(5)); parent.addView(this)
    }
    private fun button(parent: LinearLayout, title: String, primary: Boolean = false, click: () -> Unit): Button = Button(this).apply {
        text = title; styleFieldButton(primary); setOnClickListener { click() }
        parent.addView(this, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(5) })
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        store = WalkSessionStore(this); location = PhoneLocation(this)
        exportId = state?.getString("walk_export_id")
        window.statusBarColor = Color.parseColor("#09141f"); window.navigationBarColor = Color.parseColor("#09141f")
        val scroll = ScrollView(this).apply { isFillViewport = true; setBackgroundColor(Color.parseColor("#09141f")) }
        body = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(16), dp(16), dp(24)) }
        scroll.addView(body); setContentView(scroll); SystemBarInsets.apply(scroll)
        button(body, "‹  Back to workspace") { finish() }
        label(body, "Walk test", 24f, true)
        label(body, "Record a foreground route with phone location, cellular and Wi-Fi observations. The screen stays awake while recording; leaving stops and saves the partial session.", 13f)
        label(body, "Wi-Fi reads cached Android results. Optional scan requests may be throttled or fail and do not guarantee new results. Cellular and Wi-Fi readings may be old or missing; timestamps and ages are saved, but position alignment is not verified.", 13f)
        label(body, "Sessions can contain precise locations, cell identifiers, network names and BSSIDs. They stay on this phone until you export them. Walk sessions are not yet survey points or heat maps.", 13f)
        button(body, "Grant phone and location permissions") {
            if (!active) requestPermissions(arrayOf(Manifest.permission.READ_PHONE_STATE, Manifest.permission.ACCESS_FINE_LOCATION), PERMISSIONS)
        }
        cellular = CheckBox(this).apply { text = "Cellular observations"; setTextColor(Color.WHITE); isChecked = true; body.addView(this) }
        wifi = CheckBox(this).apply { text = "Cached Wi-Fi observations"; setTextColor(Color.WHITE); isChecked = true; body.addView(this) }
        wifiScan = CheckBox(this).apply { text = "Request Wi-Fi scans (Android may throttle)"; setTextColor(Color.WHITE); isChecked = true; body.addView(this) }
        sim = Spinner(this).apply { contentDescription = "Choose SIM for walk test"; body.addView(this) }
        status = label(body, "Choose sources and a SIM if using cellular, then start.", 13f)
        start = button(body, "Start walk test", true) { if (active) stopSession("completed", "Stopped by operator.") else startSession() }
        label(body, "Saved walk sessions", 18f, true)
        button(body, "Refresh saved sessions") { loadHistory() }
        history = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; body.addView(this) }
        loadSims(); loadHistory()
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == PERMISSIONS) loadSims()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        exportId?.let { outState.putString("walk_export_id", it) }
        super.onSaveInstanceState(outState)
    }

    private fun loadSims() {
        subscriptions = try {
            if (checkSelfPermission(Manifest.permission.READ_PHONE_STATE) == PackageManager.PERMISSION_GRANTED)
                getSystemService(SubscriptionManager::class.java)?.activeSubscriptionInfoList.orEmpty() else emptyList()
        } catch (_: RuntimeException) { emptyList() }
        sim.adapter = FieldSpinnerAdapter(this, listOf("Choose a SIM") + subscriptions.map { "SIM ${it.simSlotIndex + 1} · ${it.displayName}" })
        sim.isEnabled = !active
    }

    private fun startSession() {
        if (active) return
        if (!cellular.isChecked && !wifi.isChecked) { status.text = "Choose cellular, Wi-Fi, or both."; return }
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            status.text = "Grant precise location permission before starting; location services may still be unavailable."; return
        }
        val id = if (cellular.isChecked) subscriptions.getOrNull(sim.selectedItemPosition - 1)?.subscriptionId else null
        if (cellular.isChecked && (id == null || checkSelfPermission(Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED)) {
            status.text = "Grant phone permission and choose an active SIM, or turn off cellular for a Wi-Fi-only walk."; return
        }
        if (pendingWrites != 0 || managing) { status.text = "Wait for the previous save to finish."; return }
        session = try { WalkSession.create(now()) } catch (_: Exception) { status.text = "Could not create a walk session."; return }
        if (!WalkSessionStore.reserve(session!!.getString("session_id"))) { status.text = "Unable to reserve walk storage."; session = null; return }
        active = true; lastElapsed = -1L; lastWifiScanAttempt = null; val token = ++generation
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        cellular.isEnabled = false; wifi.isEnabled = false; wifiScan.isEnabled = false; sim.isEnabled = false; start.text = "Stop and save walk"
        history.visibility = View.GONE
        try { location.start(true) } catch (_: RuntimeException) { /* A missing fix is stored as unavailable. */ }
        status.text = "Recording. Samples are saved locally; timestamps do not prove radio/location alignment."
        beginCheckpoint(session!!, token)
        stopTimer = Runnable { if (active && token == generation) stopSession("completed", "Thirty-minute limit reached.") }.also { handler.postDelayed(it, MAX_DURATION_MS) }
        collect(token, id)
    }

    @SuppressLint("MissingPermission")
    private fun collect(token: Int, subscriptionId: Int?) {
        next = null
        if (!active || token != generation) return
        val request = ++requestGeneration
        val started = SystemClock.elapsedRealtime()
        fun complete(cells: List<CellInfo>?, cellStatus: String) {
            if (!active || token != generation || request != requestGeneration) return
            requestGeneration++; timeout?.let(handler::removeCallbacks); timeout = null
            val elapsed = SystemClock.elapsedRealtime()
            if (elapsed <= lastElapsed) { scheduleNext(token, subscriptionId, started); return }
            lastElapsed = elapsed
            val receipt = now()
            val reports = JSONArray()
            cells.orEmpty().sortedByDescending { runCatching { it.isRegistered }.getOrDefault(false) }.take(24)
                .forEach { runCatching { CellularSnapshot.cell(it, elapsed) }.getOrNull()?.let(reports::put) }
            val normalizedCellStatus = if (cellStatus == "available" && reports.length() == 0) "unavailable" else cellStatus
            val cellPayload = JSONObject().put("status", normalizedCellStatus).put("source", "android_cell_info")
                .put("response_received_utc", receipt).put("timing_note", "Cell ages at response; position alignment not verified.")
                .put("subscription_id", subscriptionId ?: JSONObject.NULL)
                .put("sim_slot_index", subscriptions.firstOrNull { it.subscriptionId == subscriptionId }?.simSlotIndex?.takeIf { it >= 0 } ?: JSONObject.NULL)
            cellPayload.put("cells", reports).put("omitted_count", (cells.orEmpty().size - reports.length()).coerceAtLeast(0))
            val wifiPayload = readWifi(elapsed)
            val fix = try { location.atReceipt(elapsed) } catch (_: RuntimeException) { LocationEvidence.unavailable("unavailable") }
            val sample = JSONObject().put("received_utc", receipt).put("elapsed_realtime_ms", elapsed)
                .put("location", fix).put("cellular", cellPayload).put("wifi", wifiPayload)
            pendingWrites++
            io.execute {
                val result = runCatching {
                    val updated = WalkSession.append(ioSession ?: error("Walk session is unavailable."), sample)
                    store.save(updated); ioSession = updated; updated
                }
                handler.post {
                    pendingWrites--
                    if (isFinishing || isDestroyed) return@post
                    result.fold({ updated ->
                        session = updated
                        if (active && token == generation) {
                            val count = updated.optJSONArray("samples")?.length() ?: 0
                            status.text = "$count samples recorded · Location ${fix.optString("status")} · cellular $normalizedCellStatus · Wi-Fi ${wifiPayload.optString("status")}. Readings may be cached; position alignment is not verified."
                            if (count >= 1000) stopSession("completed", "Sample limit reached.") else scheduleNext(token, subscriptionId, started)
                        }
                    }, { if (active && token == generation) stopSession("interrupted", "Recording stopped because a sample could not be saved.") })
                    updateControls()
                }
            }
        }
        if (subscriptionId == null) { complete(null, "not_selected"); return }
        if (checkSelfPermission(Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED ||
            checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            complete(null, "unavailable"); return
        }
        val simPresent = try { getSystemService(SubscriptionManager::class.java)?.activeSubscriptionInfoList?.any { it.subscriptionId == subscriptionId } == true }
            catch (_: RuntimeException) { false }
        if (!simPresent) { complete(null, "unavailable"); return }
        timeout = Runnable { complete(null, "timeout") }.also { handler.postDelayed(it, TIMEOUT_MS) }
        try {
            val manager = getSystemService(TelephonyManager::class.java).createForSubscriptionId(subscriptionId)
            manager.requestCellInfoUpdate(mainExecutor, object : TelephonyManager.CellInfoCallback() {
                override fun onCellInfo(cellInfo: MutableList<CellInfo>) { complete(cellInfo, if (cellInfo.isEmpty()) "empty" else "available") }
                override fun onError(errorCode: Int, detail: Throwable?) { complete(null, "unavailable") }
            })
        } catch (_: RuntimeException) { complete(null, "unavailable") }
    }

    private fun scheduleNext(token: Int, id: Int?, started: Long) {
        if (!active || token != generation) return
        next = Runnable { collect(token, id) }.also { handler.postDelayed(it, (INTERVAL_MS - (SystemClock.elapsedRealtime() - started)).coerceAtLeast(1000)) }
    }

    @Suppress("DEPRECATION")
    private fun readWifi(elapsed: Long): JSONObject {
        val result = JSONObject().put("source", "cached_android_scan").put("timing_note", "Cached scans; position alignment not verified. A scan request being accepted does not mean results are fresh.")
        var rows = JSONArray()
        var requestOutcome = "not_requested"
        var state = "not_selected"
        if (wifi.isChecked) {
            state = try {
                val manager = applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
                if (manager == null || !manager.isWifiEnabled || getSystemService(LocationManager::class.java)?.isLocationEnabled != true) "unavailable"
                else {
                    val previous = lastWifiScanAttempt
                    if (wifiScan.isChecked && (previous == null || elapsed - previous >= 35_000L)) {
                        lastWifiScanAttempt = elapsed
                        result.put("request_elapsed_realtime_ms", elapsed)
                        requestOutcome = try { if (manager.startScan()) "accepted" else "rejected" } catch (_: RuntimeException) { "unavailable" }
                    }
                    val scans = manager.scanResults
                    result.put("reported_count", scans.size).put("omitted_count", (scans.size - 80).coerceAtLeast(0))
                    scans.sortedByDescending { it.level }.take(80).forEach { scan ->
                        val timestamp = scan.timestamp.takeIf { it > 0 && it / 1000 <= elapsed && !(it / 1000 == elapsed && it % 1000 != 0L) }
                        val age = timestamp?.let { elapsed - it / 1000 }
                        rows.put(JSONObject().put("ssid", WifiSnapshotFormat.ssid(scan.SSID) ?: JSONObject.NULL)
                            .put("bssid", WifiSnapshotFormat.bssid(scan.BSSID) ?: JSONObject.NULL)
                            .put("frequency_mhz", scan.frequency.takeIf { it in 1..100000 } ?: JSONObject.NULL)
                            .put("rssi_dbm", scan.level.takeIf { it in -160..0 } ?: JSONObject.NULL)
                            .put("scan_elapsed_realtime_us", timestamp ?: JSONObject.NULL).put("age_ms", age ?: JSONObject.NULL))
                    }
                    if (scans.isEmpty()) "empty" else "available"
                }
            } catch (_: RuntimeException) { rows = JSONArray(); "unavailable" }
        }
        return result.put("status", state).put("request_outcome", requestOutcome).put("results", rows)
    }

    private fun updateControls() {
        if (!::start.isInitialized) return
        start.isEnabled = active || (pendingWrites == 0 && !managing)
        history.visibility = if (active || pendingWrites != 0 || managing) View.GONE else View.VISIBLE
    }

    private fun beginCheckpoint(snapshot: JSONObject, token: Int) {
        val copy = JSONObject(snapshot.toString())
        pendingWrites++
        io.execute {
            val failure = runCatching { ioSession = copy; store.save(copy) }.exceptionOrNull()
            handler.post {
                pendingWrites--
                if (isFinishing || isDestroyed) return@post
                if (failure != null) {
                    if (active && token == generation) stopSession("interrupted", "Storage failed; the latest sample may not be saved.")
                    else status.text = "Could not save the walk session. Earlier checkpoints may still be available."
                }
                updateControls()
            }
        }
    }

    private fun stopSession(outcome: String, message: String) {
        if (!active) return
        active = false; generation++; requestGeneration++
        window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        next?.let(handler::removeCallbacks); timeout?.let(handler::removeCallbacks); stopTimer?.let(handler::removeCallbacks)
        next = null; timeout = null; stopTimer = null; location.stop()
        cellular.isEnabled = true; wifi.isEnabled = true; wifiScan.isEnabled = true; sim.isEnabled = true; start.text = "Start walk test"
        status.text = "$message Saving the recorded session."
        pendingWrites++; updateControls()
        val endedUtc = now()
        val recordingId = session?.optString("session_id")
        io.execute {
            val result = try { runCatching {
                val ended = WalkSession.finish(ioSession ?: error("Walk session is unavailable."), endedUtc, outcome)
                store.save(ended); ioSession = ended; ended
            } } finally { recordingId?.let(WalkSessionStore::release) }
            handler.post {
                pendingWrites--
                if (isFinishing || isDestroyed) return@post
                result.fold({ ended -> session = ended; status.text = "$message Session saved on this phone." }, {
                    status.text = "Could not finalize the walk. Earlier checkpoints may still be available."
                })
                updateControls(); loadHistory()
            }
        }
    }

    private fun loadHistory() {
        io.execute {
            val result = runCatching { store.list() }
            handler.post {
                if (isFinishing || isDestroyed) return@post
                result.fold({ sessions -> renderHistory(sessions) }, { status.text = "Could not read saved walk sessions; existing files were retained." })
            }
        }
    }

    private fun renderHistory(sessions: List<JSONObject>) {
        history.removeAllViews()
        if (sessions.isEmpty()) label(history, "No saved walk sessions yet.", 13f)
        sessions.forEach { entry ->
            val id = entry.optString("session_id")
            val count = entry.optJSONArray("samples")?.length() ?: 0
            val sessionStatus = entry.optString("status", "unknown")
            val reserved = WalkSessionStore.isReserved(id)
            val displayStatus = if (reserved && !active) "finishing · last checkpoint" else if (sessionStatus == "recording" && (!active || session?.optString("session_id") != id)) "interrupted · last checkpoint" else sessionStatus
            label(history, "${entry.optString("started_utc", "Time unavailable")} · $displayStatus · $count samples", 13f, true)
            button(history, "Review walk session") {
                showSelected(entry)
            }.isEnabled = !active && pendingWrites == 0 && !managing && !reserved
            button(history, "Export walk JSON…") {
                exportId = id
                try {
                    startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("application/json").putExtra(Intent.EXTRA_TITLE, "veilbreaker-walk-$id.json"), EXPORT)
                } catch (_: RuntimeException) { exportId = null; status.text = "No document picker available; session remains on this phone." }
            }.isEnabled = !active && pendingWrites == 0 && !managing && !reserved
            if (sessionStatus == "recording" && !reserved && (!active || session?.optString("session_id") != id)) {
                button(history, "Finalize interrupted checkpoint…") {
                    android.app.AlertDialog.Builder(this).setTitle("Finalize interrupted walk?")
                        .setMessage("Mark this checkpoint as interrupted so it can be managed. The last recorded sample time will be used; the actual stop time may be later.")
                        .setNegativeButton("Cancel", null).setPositiveButton("Finalize") { _, _ ->
                            manageSession {
                                val current = store.load(id)
                                val samples = current.getJSONArray("samples")
                                val endTime = if (samples.length() > 0) samples.getJSONObject(samples.length() - 1).getString("received_utc") else current.getString("started_utc")
                                store.recoverInterrupted(id, endTime)
                            }
                        }.show()
                }.isEnabled = !active && pendingWrites == 0 && !managing
            } else if (sessionStatus != "recording" && !reserved) {
                button(history, "Delete walk session…") {
                    android.app.AlertDialog.Builder(this).setTitle("Delete walk session?")
                        .setMessage("Permanently delete this phone's copy of the walk session? It may be the only copy. Other surveys and exports are unchanged; export first if you want to keep it.")
                        .setNegativeButton("Cancel", null).setPositiveButton("Delete") { _, _ -> manageSession { store.delete(id) } }.show()
                }.isEnabled = !active && pendingWrites == 0 && !managing
            }
        }
    }

    private fun manageSession(action: () -> Unit) {
        if (active || pendingWrites != 0 || managing) return
        managing = true; updateControls()
        io.execute {
            val result = runCatching(action)
            handler.post {
                if (isFinishing || isDestroyed) return@post
                managing = false
                status.text = if (result.isSuccess) "Walk session updated." else "Could not update the walk session; existing data was retained."
                updateControls(); loadHistory()
            }
        }
    }

    private fun showSelected(entry: JSONObject) {
        val samples = entry.optJSONArray("samples") ?: JSONArray()
        val seenFixes = mutableSetOf<Long>()
        val fixes = mutableListOf<GpsSpatialModel.Fix>()
        for (index in 0 until samples.length()) {
            val item = samples.optJSONObject(index) ?: continue
            val location = item.optJSONObject("location") ?: continue
            val timestamp = (location.opt("fix_elapsed_realtime_ms") as? Number)?.toLong() ?: continue
            val fix = GpsSpatialModel.fix(location, item.optString("received_utc")) ?: continue
            if (fix.mock == false && fix.ageAtReceiptMs != null && fix.ageAtReceiptMs <= 10_000 && seenFixes.add(timestamp)) fixes.add(fix)
        }
        val lines = mutableListOf("Saved walk · ${samples.length()} samples. Location and radio timestamps differ; alignment is not verified.")
        for (index in (samples.length() - 1) downTo maxOf(0, samples.length() - 20)) {
            val item = samples.optJSONObject(index) ?: continue
            val fix = item.optJSONObject("location")
            val cell = item.optJSONObject("cellular")
            val networks = item.optJSONObject("wifi")
            val locationText = fix?.let(LocationEvidence::describeCaptured) ?: "Location unavailable"
            val cellularText = if (cell?.optString("status") == "available") {
                val cells = cell.optJSONArray("cells") ?: JSONArray()
                val observation = JSONObject().put("cells", cells)
                val modern = MobileSurvey.signalSummary(JSONObject().put("observations", JSONArray().put(observation)))
                val legacy = (0 until cells.length()).mapNotNull { cells.optJSONObject(it) }.filter {
                    it.optBoolean("registered") && it.optString("radio") in setOf("GSM", "WCDMA", "TDSCDMA", "CDMA")
                }.take(4).map { radio ->
                    val measurements = radio.optJSONObject("signal")
                    val measurement = listOf("rscp", "rssi", "cdma_rssi").firstNotNullOfOrNull { key ->
                        measurements?.optJSONObject(key)?.let { metric ->
                            val value = metric.opt("value") as? Number
                            if (value == null) null else "$key $value ${metric.optString("unit")}"
                        }
                    } ?: "signal unavailable"
                    "${radio.optString("radio")} · $measurement"
                }
                val ages = (0 until cells.length()).mapNotNull { cells.optJSONObject(it) }.filter { it.optBoolean("registered") }.take(4).map { radio ->
                    val age = (radio.opt("age_ms") as? Number)?.let { "${it.toLong()} ms old at response" } ?: "age unavailable"
                    "${radio.optString("radio")} · $age"
                }
                (listOf(modern) + legacy + ages).joinToString("\n")
            } else "Cellular ${cell?.optString("status") ?: "unavailable"}"
            val wifiRows = networks?.optJSONArray("results") ?: JSONArray()
            val wifiText = (0 until minOf(wifiRows.length(), 3)).mapNotNull { wifiRows.optJSONObject(it) }.joinToString("; ") { row ->
                val name = (row.opt("ssid") as? String) ?: "Name unavailable"
                val bssid = (row.opt("bssid") as? String) ?: "BSSID unavailable"
                val signal = (row.opt("rssi_dbm") as? Number)?.let { "$it dBm" } ?: "signal unavailable"
                val age = (row.opt("age_ms") as? Number)?.let { "${it.toLong() / 1000}s old" } ?: "age unavailable"
                "$name · $bssid · $signal · $age"
            }.ifBlank { "Wi-Fi ${networks?.optString("status") ?: "unavailable"}" }
            lines.add("${item.optString("received_utc")}\n$locationText\n$cellularText\nCached Wi-Fi: $wifiText")
        }
        val container = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(8), dp(16), dp(8)) }
        label(container, "Coordinate plot · latest ${minOf(fixes.size, 100)} distinct, non-mock fixes no more than 10 seconds old at receipt. No basemap or radio heat map.", 12f)
        if (fixes.isNotEmpty()) container.addView(GpsPlotView(this).apply { setFixes(fixes.takeLast(100), null) }, LinearLayout.LayoutParams(-1, dp(220)))
        else label(container, "No fresh non-mock fixes are available for this plot.", 12f)
        label(container, lines.joinToString("\n\n") + if (samples.length() > 20) "\n\nShowing latest 20; export JSON for all samples." else "", 13f)
        android.app.AlertDialog.Builder(this).setTitle("Walk session review")
            .setView(ScrollView(this).apply { addView(container) })
            .setPositiveButton("Done", null).show()
    }

    @Deprecated("Document picker callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != EXPORT) return
        val id = exportId; exportId = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null || id == null) { status.text = "Export cancelled. Saved session is unchanged."; return }
        io.execute {
            val result = runCatching {
                val saved = store.load(id)
                contentResolver.openOutputStream(uri, "w")?.use { it.write(saved.toString(2).toByteArray(Charsets.UTF_8)) }
                    ?: error("Destination unavailable")
            }
            handler.post { if (!isFinishing && !isDestroyed) status.text = if (result.isSuccess) "Walk JSON exported." else "Export failed; check the destination. The saved session is unchanged." }
        }
    }

    override fun onStop() {
        if (active) stopSession("interrupted", "Walk stopped because the screen was left.")
        super.onStop()
    }
    override fun onDestroy() {
        if (active) stopSession("interrupted", "Walk stopped because the screen was closed.")
        io.shutdown(); super.onDestroy()
    }

    private companion object {
        const val PERMISSIONS = 41
        const val EXPORT = 42
        const val INTERVAL_MS = 8_000L
        const val TIMEOUT_MS = 7_000L
        const val MAX_DURATION_MS = 30 * 60 * 1000L
    }
}
