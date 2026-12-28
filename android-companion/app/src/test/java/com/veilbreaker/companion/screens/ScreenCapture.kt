package com.veilbreaker.companion.screens

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.Canvas
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import org.robolectric.shadows.ShadowLooper
import java.io.File

/** Writes off-device screen renders and layout findings to app/build/screens. */
object ScreenCapture {
    private const val HEADER = "screen\tkind\tviewId\ttext\tdetail"
    private val directory = File("build/screens")

    fun save(activity: Activity, name: String): File {
        val view = activity.window.decorView
        val bitmap = Bitmap.createBitmap(view.width.coerceAtLeast(1), view.height.coerceAtLeast(1), Bitmap.Config.ARGB_8888)
        view.draw(Canvas(bitmap))
        directory.mkdirs()
        val file = File(directory, "$name.png")
        file.outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        bitmap.recycle()
        return file
    }

    /**
     * Runs main-thread work until the screen stops changing, so background loaders that post
     * results back (archive, survey list, export state) finish before the render.
     * Stable means no change in text, enabled state or visibility for 500 ms; gives up after [maxWaitMs].
     */
    fun settle(activity: Activity, maxWaitMs: Long = 5000) {
        val deadline = System.currentTimeMillis() + maxWaitMs
        ShadowLooper.idleMainLooper()
        var last = signature(activity.window.decorView)
        var stableSince = System.currentTimeMillis()
        while (System.currentTimeMillis() < deadline) {
            Thread.sleep(50)
            ShadowLooper.idleMainLooper()
            val now = signature(activity.window.decorView)
            if (now != last) { last = now; stableSince = System.currentTimeMillis() }
            else if (System.currentTimeMillis() - stableSince >= 500 && !loading(activity.window.decorView)) return
        }
    }

    /** Placeholders that a store worker replaces; a screen showing one has not finished loading. */
    private val placeholders = setOf("Reading projects…", "Saving…", "Writing the bundle…", "Restoring the bundle…")
    private fun loading(view: View): Boolean = (view is TextView && view.isShown && view.text.toString() in placeholders) ||
        (view is ViewGroup && (0 until view.childCount).any { loading(view.getChildAt(it)) })

    private fun signature(view: View): String = buildString {
        append(view.visibility).append(view.isEnabled)
        if (view is TextView) append(view.text)
        if (view is ViewGroup) for (i in 0 until view.childCount) append('[').append(signature(view.getChildAt(i))).append(']')
    }

    /** True when every pixel equals the top-left pixel. */
    fun isBlank(file: File): Boolean {
        val bitmap = android.graphics.BitmapFactory.decodeFile(file.path) ?: return true
        try {
            val first = bitmap.getPixel(0, 0)
            for (y in 0 until bitmap.height) for (x in 0 until bitmap.width) if (bitmap.getPixel(x, y) != first) return false
            return true
        } finally {
            bitmap.recycle()
        }
    }

    fun findingsFile(): File = File(directory, "findings.tsv")

    /**
     * Records one test's findings as a part file, then rebuilds findings.tsv from every part,
     * so the report is whole whichever render test runs last.
     */
    fun writeFindings(part: String, findings: List<LayoutFinding>) {
        directory.mkdirs()
        File(directory, "findings-$part.part").writeText(findings.joinToString("") { row(it) + "\n" })
        val rows = directory.listFiles { f -> f.name.endsWith(".part") }.orEmpty()
            .flatMap { it.readLines() }.filter { it.isNotBlank() }
            .sortedWith(compareBy({ it.substringBefore('\t') }, { it.split('\t')[1] }))
        findingsFile().writeText((listOf(HEADER) + rows).joinToString("\n", postfix = "\n"))
        File(directory, "README.txt").writeText(README)
    }

    private val README = """
        Veilbreaker Mobile off-device screen renders
        These images and findings.tsv were made by Robolectric in unit tests, not on a phone.
        They are not phone evidence: there were no permissions, SIM, GPS fix, USB device or Desktop connection,
        so screens show their empty or permission-denied states. Each PNG is the first screenful only.
        Names: main-<page>-s<section>-fs<text size %>[-api33]; api33 renders use Android 13 text scaling.
    """.trimIndent() + "\n"

    private fun clean(value: String) = value.replace('\t', ' ').replace('\n', ' ')

    private fun row(f: LayoutFinding) =
        listOf(f.screen, f.kind, f.viewId, f.text, f.detail).joinToString("\t") { clean(it) }
}
