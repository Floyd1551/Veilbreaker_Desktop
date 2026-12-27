package com.veilbreaker.companion.screens

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.Canvas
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
        return file
    }

    /** True when every pixel equals the top-left pixel. */
    fun isBlank(file: File): Boolean {
        val bitmap = android.graphics.BitmapFactory.decodeFile(file.path) ?: return true
        val first = bitmap.getPixel(0, 0)
        for (y in 0 until bitmap.height) for (x in 0 until bitmap.width) if (bitmap.getPixel(x, y) != first) return false
        return true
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
    }

    private fun clean(value: String) = value.replace('\t', ' ').replace('\n', ' ')

    private fun row(f: LayoutFinding) =
        listOf(f.screen, f.kind, f.viewId, f.text, f.detail).joinToString("\t") { clean(it) }
}
