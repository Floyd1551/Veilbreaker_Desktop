package com.veilbreaker.companion

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale

/**
 * The phone's projects: named groups of captures, surveys and walks from one site.
 * A project holds references only; removing an item or deleting a project leaves the item on the phone.
 * Store reads and writes run on the caller's worker through [change] and [Snapshot.read].
 * Bundles are written to and read from a file the person picks; the app never chooses a location itself.
 */
class ProjectsWorkspace(
    private val activity: Activity,
    private val change: (work: () -> String) -> Unit,
) : LinearLayout(activity) {

    /** Everything the card shows, read together on the store worker. */
    class Snapshot(val projects: MobileProjectStore.Listing, val latestCapture: JSONObject?, val archived: List<JSONObject>,
                   val surveys: MobileSurveyStore.Listing, val walks: WalkSessionStore.Listing, val currentSha: Map<String, String?>) {
        companion object {
            fun read(context: android.content.Context): Snapshot {
                val projects = MobileProjectStore(context).list()
                val latest = runCatching { ProjectBundleSources.latestCaptureBytes(context)?.let { JSONObject(String(it, Charsets.UTF_8)) } }.getOrNull()
                val archived = runCatching { MobileCaptureArchiveStore(context).list() }.getOrDefault(emptyList())
                val surveys = runCatching { MobileSurveyStore(context).list() }.getOrDefault(MobileSurveyStore.Listing(emptyList(), 0))
                val walks = runCatching { WalkSessionStore(context).list() }.getOrDefault(WalkSessionStore.Listing(emptyList(), 0))
                val keys = projects.projects.flatMap { project ->
                    val items = project.getJSONArray("items")
                    (0 until items.length()).map { items.getJSONObject(it).let { item -> item.getString("kind") to item.getString("id") } }
                }.distinct()
                return Snapshot(projects, latest, archived, surveys, walks,
                    keys.associate { (kind, id) -> key(kind, id) to ProjectBundleSources.currentSha(context, kind, id) })
            }
        }
    }

    private var snapshot: Snapshot? = null
    private var readFailed = false
    private var openId: String? = null
    private var busyMessage: String? = null
    private var status = ""
    private var externalEnabled = true
    /** The project id to export, "" for everything, or null when no export picker is open. */
    private var pendingExport: String? = null

    init { orientation = VERTICAL; render() }

    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()

    fun show(snapshot: Snapshot) {
        this.snapshot = snapshot; readFailed = false
        if (snapshot.projects.projects.none { it.getString("project_id") == openId }) openId = null
        render()
    }

    /** A message while an export or restore runs; null when it is done. Actions are disabled while busy. */
    fun setBusy(message: String?) { busyMessage = message; render() }

    /** Export and restore open the file picker, so they are off during a capture or a Desktop session. */
    fun setExternalEnabled(enabled: Boolean) { if (externalEnabled != enabled) { externalEnabled = enabled; render() } }

    /** Called with the result of a [change]; the caller then reads a new [Snapshot]. */
    fun finish(message: String) { busyMessage = null; status = message; render() }

    /** The saved projects could not be read; whatever was shown before stays, and Export and Restore stay offered. */
    fun readFailed(message: String) {
        readFailed = true
        // Keep the result of the job that just finished (a restore summary, say) above the read failure.
        finish(when { status.isEmpty() -> message; status.endsWith(message) -> status; else -> "$status\n$message" })
    }

    /** Keeps the export target while the file picker is open, so a rotation or process restart does not lose it. */
    fun saveState(out: Bundle) { pendingExport?.let { out.putString(STATE_PENDING_EXPORT, it) } }

    fun restoreState(state: Bundle?) {
        pendingExport = state?.getString(STATE_PENDING_EXPORT) ?: return
        status = "Choose where to save the bundle."; render()
    }

    private fun text(parent: LinearLayout, value: String, size: Float = 13f, bold: Boolean = false) = TextView(context).apply {
        text = value; textSize = size; setTextColor(Color.parseColor(if (bold) "#edf5f8" else "#b4c8d1"))
        if (bold) setTypeface(null, Typeface.BOLD)
        setPadding(0, dp(4), 0, dp(4)); parent.addView(this)
    }

    private fun action(parent: LinearLayout, title: String, primary: Boolean = false, description: String? = null,
                       external: Boolean = false, click: () -> Unit) =
        Button(context).apply {
            text = title; styleFieldButton(primary); isEnabled = busyMessage == null && (!external || externalEnabled)
            if (description != null) contentDescription = description
            setOnClickListener { click() }
            parent.addView(this, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply { topMargin = dp(6) })
        }

    private fun render() {
        removeAllViews()
        (busyMessage ?: status.takeIf { it.isNotEmpty() })?.let { text(this, it) }
        val snap = snapshot ?: run {
            // A failed read must not take away Export everything and Restore: restoring is how data moves to a new install.
            if (readFailed && busyMessage == null) {
                action(this, "Export everything", external = true) { startExport(null) }
                action(this, "Restore from bundle…", external = true) { startRestore() }
            } else text(this, "Reading projects…")
            return
        }
        val open = snap.projects.projects.firstOrNull { it.getString("project_id") == openId }
        if (open != null) renderProject(snap, open) else renderList(snap)
    }

    private fun renderList(snap: Snapshot) {
        if (snap.projects.projects.isEmpty() && snap.projects.unavailable == 0)
            text(this, "No projects yet. Create one to group captures, surveys and walks from a site.")
        for (project in snap.projects.projects) {
            val label = row(project)
            addView(TextView(context).apply {
                text = label; textSize = 14f; setTextColor(Color.parseColor("#edf5f8"))
                minHeight = dp(48); setPadding(dp(12), dp(10), dp(12), dp(10)); isClickable = true; isFocusable = true
                contentDescription = "$label. Open project"
                background = GradientDrawable().apply { setColor(Color.parseColor("#1b2d39")); cornerRadius = dp(10).toFloat() }
                isEnabled = busyMessage == null
                setOnClickListener { openId = project.getString("project_id"); status = ""; render() }
            }, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.WRAP_CONTENT).apply { topMargin = dp(6) })
        }
        if (snap.projects.unavailable > 0) text(this, "${plural(snap.projects.unavailable, "saved project")} could not be read.")
        action(this, "New project", primary = true) { edit(null) }
        action(this, "Export everything", external = true) { startExport(null) }
        action(this, "Restore from bundle…", external = true) { startRestore() }
    }

    private fun renderProject(snap: Snapshot, project: JSONObject) {
        action(this, "‹  All projects") { openId = null; status = ""; render() }
        text(this, project.getString("name"), 16f, bold = true)
        if (!project.isNull("site_name")) text(this, "Site: ${project.getString("site_name")}")
        project.optString("notes").takeIf { it.isNotBlank() }?.let { text(this, it) }
        locationLines(snap, project.optJSONObject("location")).forEach { text(this, it, 12f) }
        text(this, "Items", 14f, bold = true)
        val items = project.getJSONArray("items")
        if (items.length() == 0) text(this, "No items yet. Add captures, surveys or walks from this phone.")
        for (index in 0 until items.length()) {
            val item = items.getJSONObject(index)
            val kind = item.getString("kind"); val id = item.getString("id")
            val label = itemLabel(snap, kind, id)
            text(this, label)
            val current = snap.currentSha[key(kind, id)]
            when {
                current == null -> text(this, "No longer on this phone", 12f)
                current != item.getString("sha256_when_added") -> text(this, "updated since it was added", 12f)
            }
            action(this, "Remove from project", description = "Remove $label from project") {
                store { MobileProjectStore(context).let { store ->
                    store.save(MobileProject.withoutItem(store.load(project.getString("project_id")), kind, id, Instant.now().toString()))
                }; "Removed $label from the project. It stays on this phone." }
            }
        }
        action(this, "Add items…", primary = true) { pick(snap, project) }
        action(this, "Edit") { edit(project) }
        action(this, "Export project", external = true) { startExport(project) }
        action(this, "Delete project") { delete(project) }
    }

    private fun store(busy: String = "Saving…", work: () -> String) { busyMessage = busy; render(); change(work) }

    private fun startExport(project: JSONObject?) {
        if (busyMessage != null || !externalEnabled) return
        val title = if (project == null) "veilbreaker-everything-${today()}.zip" else "veilbreaker-project-${slug(project.getString("name"))}-${today()}.zip"
        try {
            activity.startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE); type = "application/zip"; putExtra(Intent.EXTRA_TITLE, title)
            }, EXPORT_REQUEST)
            pendingExport = project?.getString("project_id") ?: ""
            status = "Choose where to save the bundle."
        } catch (_: Exception) { status = "Could not open the file picker. Nothing was written." }
        render()
    }

    private fun startRestore() {
        if (busyMessage != null || !externalEnabled) return
        try {
            activity.startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE); type = "*/*"
                putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("application/zip", "application/x-zip-compressed", "application/octet-stream"))
            }, RESTORE_REQUEST)
            status = "Choose a Veilbreaker project bundle to restore."
        } catch (_: Exception) { status = "Could not open the file picker. Nothing was changed." }
        render()
    }

    /** Handles the file picker's answer; returns false for requests that are not this workspace's. */
    fun onResult(request: Int, result: Int, data: Intent?): Boolean {
        val uri = data?.data
        when (request) {
            EXPORT_REQUEST -> {
                val target = pendingExport; pendingExport = null
                if (result != Activity.RESULT_OK || uri == null) { status = "Export cancelled. Nothing was written."; render(); return true }
                if (target == null) { status = "No export was waiting for the chosen file, so it was left empty. Choose Export again."; render(); return true }
                store("Writing the bundle…") { export(target, uri) }
            }
            RESTORE_REQUEST -> {
                if (result != Activity.RESULT_OK || uri == null) { status = "Restore cancelled. Nothing was changed."; render(); return true }
                store("Restoring the bundle…") { restore(uri) }
            }
            else -> return false
        }
        return true
    }

    /** Runs on the store worker. */
    private fun export(projectId: String, uri: Uri): String {
        val now = Instant.now().toString()
        val (scope, projects, collected) = if (projectId.isEmpty()) ProjectBundleSources.everything(activity).let { Triple("everything", it.first, it.second) }
            else MobileProjectStore(activity).load(projectId).let { Triple("project", listOf(it), ProjectBundleSources.forProject(activity, it)) }
        try {
            val output = activity.contentResolver.openOutputStream(uri, "w") ?: throw IllegalArgumentException("The chosen file could not be opened.")
            output.use { ProjectBundle.write(it, scope, projects, collected.items, BuildConfig.VERSION_NAME, now) }
        } catch (e: Exception) {
            return "The export failed: ${sentence(e.message ?: "the file could not be written")} The chosen file may be incomplete."
        }
        val what = if (scope == "everything") "everything: ${plural(collected.items.size, "item")} and ${plural(projects.size, "project")}"
            else "${projects.single().getString("name")}: ${plural(collected.items.size, "item")}"
        val left = collected.leftOut.takeIf { it.isNotEmpty() }?.let {
            " ${plural(it.size, "item")} ${if (it.size == 1) "was" else "were"} left out: ${it.joinToString("; ")}."
        } ?: ""
        return "Exported $what.$left"
    }

    /** Runs on the store worker. The bundle is fully checked before anything is written. */
    private fun restore(uri: Uri): String {
        val contents = try {
            val input = activity.contentResolver.openInputStream(uri) ?: throw IllegalArgumentException("The chosen file could not be opened.")
            input.use { ProjectBundle.read(it) }
        } catch (e: Exception) {
            return "This bundle could not be restored: ${sentence(e.message ?: "it could not be read")} Nothing was changed."
        }
        return ProjectBundleRestore.summary(ProjectBundleRestore.apply(activity, contents, Instant.now().toString()))
    }

    private fun locationLines(snap: Snapshot, location: JSONObject?): List<String> {
        if (location == null) return listOf("No location set.")
        val place = "Location ${coordinate(location.getDouble("latitude"))}, ${coordinate(location.getDouble("longitude"))}"
        if (location.getString("source") == "operator") return listOf(place, "Entered on this phone ${location.getString("entered_utc")}")
        val captureId = location.getString("capture_id")
        val created = captures(snap).firstOrNull { it.optString("capture_id") == captureId }?.optString("created_utc")
        val fix = if (location.isNull("fix_utc")) "time unknown" else location.getString("fix_utc")
        val source = if (created != null) "From capture of $created, fix $fix" else "From capture $captureId (no longer on this phone), fix $fix"
        return listOf(place, source + if (location.opt("mock") == true) " · mock location" else "")
    }

    private fun captures(snap: Snapshot) = snap.archived + listOfNotNull(snap.latestCapture)

    private fun itemLabel(snap: Snapshot, kind: String, id: String): String = when (kind) {
        "capture" -> snap.archived.firstOrNull { it.optString("capture_id") == id }?.let { "Capture of ${it.optString("created_utc")}" }
            ?: snap.latestCapture?.takeIf { it.optString("capture_id") == id }?.let { "Capture of ${it.optString("created_utc")} (latest)" }
            ?: "Capture $id"
        "survey" -> snap.surveys.surveys.firstOrNull { it.id == id }?.let(::surveyLabel) ?: "Survey $id"
        else -> snap.walks.sessions.firstOrNull { it.optString("session_id") == id }?.let(::walkLabel) ?: "Walk $id"
    }

    private fun surveyLabel(survey: MobileSurveyStore.Summary) = "Survey ${survey.name} · ${survey.state} · ${plural(survey.count, "point")}"
    private fun walkLabel(walk: JSONObject) = "Walk started ${walk.optString("started_utc")} · ${walk.optString("status")} · " +
        plural(walk.optJSONArray("samples")?.length() ?: 0, "sample")

    private fun field(parent: LinearLayout, name: String, value: String?, multiLine: Boolean = false) = EditText(context).apply {
        hint = name; contentDescription = name; setText(value ?: ""); styleFieldInput()
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES or
            if (multiLine) InputType.TYPE_TEXT_FLAG_MULTI_LINE else 0
        parent.addView(this)
    }

    private fun dialogBody(): Pair<ScrollView, LinearLayout> {
        val box = LinearLayout(context).apply { orientation = VERTICAL; setPadding(dp(20), dp(8), dp(20), dp(8)) }
        return ScrollView(context).apply { addView(box) } to box
    }

    private fun edit(project: JSONObject?) {
        val snap = snapshot ?: return
        val (scroll, box) = dialogBody()
        val name = field(box, "Project name", project?.getString("name"))
        val site = field(box, "Site name", project?.takeUnless { it.isNull("site_name") }?.getString("site_name"))
        val notes = field(box, "Notes", project?.optString("notes"), multiLine = true)
        text(box, "Location", 14f, bold = true)
        val choices = mutableListOf<() -> JSONObject?>()
        val group = RadioGroup(context).apply { orientation = RadioGroup.VERTICAL }
        fun option(label: String, location: () -> JSONObject?) = RadioButton(context).apply {
            id = View.generateViewId(); text = label; minHeight = dp(48); textSize = 14f; setTextColor(Color.parseColor("#edf5f8"))
            group.addView(this); choices += location
        }
        val current = project?.optJSONObject("location")
        val keep = current?.let { option("Keep the current location") { it } }
        val none = option("No location") { null }
        val coordinates = LinearLayout(context).apply { orientation = VERTICAL; visibility = View.GONE }
        val latitude = field(coordinates, "Latitude", null)
        val longitude = field(coordinates, "Longitude", null)
        listOf(latitude, longitude).forEach { it.inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL or InputType.TYPE_NUMBER_FLAG_SIGNED }
        val entered = option("Enter latitude and longitude") {
            val lat = latitude.text.toString().trim().toDoubleOrNull(); val lon = longitude.text.toString().trim().toDoubleOrNull()
            require(lat != null && lon != null) { "Enter latitude and longitude in decimal degrees." }
            MobileProject.operatorLocation(lat, lon, Instant.now().toString())
        }
        for (capture in captures(snap)) {
            val location = MobileProject.captureLocation(capture) ?: continue
            option("From capture of ${capture.optString("created_utc")}") { location }
        }
        (keep ?: none).isChecked = true
        group.setOnCheckedChangeListener { _, checked -> coordinates.visibility = if (checked == entered.id) View.VISIBLE else View.GONE }
        box.addView(group); box.addView(coordinates)
        val error = text(box, "").apply { setTextColor(Color.parseColor("#ffb4a8")) }
        val dialog = AlertDialog.Builder(context).setTitle(if (project == null) "New project" else "Edit project")
            .setView(scroll).setPositiveButton("Save", null).setNegativeButton("Cancel", null).show()
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            try {
                val now = Instant.now().toString()
                val checked = (0 until group.childCount).indexOfFirst { (group.getChildAt(it) as RadioButton).isChecked }
                val location = choices[checked]()
                val base = project ?: MobileProject.create(name.text.toString(), now)
                val updated = MobileProject.edit(base, name.text.toString(), site.text.toString().trim().ifEmpty { null },
                    notes.text.toString(), location, now)
                dialog.dismiss()
                openId = updated.getString("project_id")
                store { MobileProjectStore(context).save(updated); "Saved ${updated.getString("name")}." }
            } catch (e: IllegalArgumentException) {
                error.text = e.message ?: "Check the project details."
            }
        }
    }

    private fun pick(snap: Snapshot, project: JSONObject) {
        class Candidate(val kind: String, val id: String, val label: String, val latest: JSONObject? = null)
        val items = project.getJSONArray("items")
        val have = (0 until items.length()).map { items.getJSONObject(it).let { item -> key(item.getString("kind"), item.getString("id")) } }.toSet()
        val archivedIds = snap.archived.map { it.optString("capture_id") }.toSet()
        val candidates = buildList {
            snap.latestCapture?.takeIf { it.optString("capture_id") !in archivedIds }?.let {
                add(Candidate("capture", it.optString("capture_id"), "Capture of ${it.optString("created_utc")} (latest)", it)) }
            snap.archived.forEach { add(Candidate("capture", it.optString("capture_id"), "Capture of ${it.optString("created_utc")}")) }
            snap.surveys.surveys.filter { it.id != MobileCaptureArchive.ID }.forEach { add(Candidate("survey", it.id, surveyLabel(it))) }
            snap.walks.sessions.forEach { add(Candidate("walk", it.optString("session_id"), walkLabel(it))) }
        }.filter { key(it.kind, it.id) !in have && MobileProject.validId(it.kind, it.id) }
        if (candidates.isEmpty()) { status = "Everything on this phone is already in this project."; render(); return }
        val (scroll, box) = dialogBody()
        val boxes = candidates.map { candidate ->
            CheckBox(context).apply { text = candidate.label; styleFieldCheckBox(); box.addView(this) }.also {
                if (candidate.latest != null) text(box, "The latest capture will be copied into the capture archive so the project keeps it.", 12f)
            }
        }
        AlertDialog.Builder(context).setTitle("Add items to ${project.getString("name")}").setView(scroll)
            .setPositiveButton("Add") { _, _ ->
                val chosen = candidates.filterIndexed { index, _ -> boxes[index].isChecked }
                if (chosen.isEmpty()) return@setPositiveButton
                val projectId = project.getString("project_id")
                store {
                    val now = Instant.now().toString()
                    chosen.firstOrNull { it.latest != null }?.let { candidate ->
                        val archive = MobileCaptureArchiveStore(context)
                        if (archive.list().none { it.optString("capture_id") == candidate.id }) archive.add(candidate.latest!!)
                    }
                    val store = MobileProjectStore(context)
                    var updated = store.load(projectId)
                    for (candidate in chosen) {
                        val sha = ProjectBundleSources.currentSha(context, candidate.kind, candidate.id)
                            ?: throw IllegalArgumentException("${candidate.label} is no longer on this phone.")
                        updated = MobileProject.withItem(updated, candidate.kind, candidate.id, sha, now)
                    }
                    store.save(updated)
                    "Added ${plural(chosen.size, "item")} to ${updated.getString("name")}."
                }
            }.setNegativeButton("Cancel", null).show()
    }

    private fun delete(project: JSONObject) {
        val name = project.getString("name")
        AlertDialog.Builder(context).setTitle("Delete project")
            .setMessage("Delete the project $name? Its captures, surveys and walks stay on this phone.")
            .setPositiveButton("Delete") { _, _ ->
                openId = null
                store { MobileProjectStore(context).delete(project.getString("project_id")); "Deleted the project $name." }
            }.setNegativeButton("Cancel", null).show()
    }

    companion object {
        private const val STATE_PENDING_EXPORT = "projects_pending_export"
        const val EXPORT_REQUEST = 80
        const val RESTORE_REQUEST = 81
        internal fun key(kind: String, id: String) = "$kind/$id"
        private fun today() = LocalDate.now().format(DateTimeFormatter.BASIC_ISO_DATE)
        private fun sentence(text: String) = text.trim().let { if (it.endsWith(".")) it else "$it." }
        /** "Site A / North" → "site-a-north"; at most 40 characters. */
        internal fun slug(name: String) = name.lowercase(Locale.ROOT).replace(Regex("[^a-z0-9]+"), "-").trim('-').take(40).trim('-').ifEmpty { "project" }
        private fun plural(n: Int, word: String) = "$n $word${if (n == 1) "" else "s"}"
        private fun coordinate(value: Double) = String.format(Locale.ROOT, "%.5f", value)

        /** "Site A · Main St · 2 items · updated 2026-12-28" */
        fun row(project: JSONObject): String = listOfNotNull(project.getString("name"),
            project.takeUnless { it.isNull("site_name") }?.getString("site_name"),
            plural(project.getJSONArray("items").length(), "item"),
            "updated ${project.getString("updated_utc").substringBefore('T')}").joinToString(" · ")
    }
}
