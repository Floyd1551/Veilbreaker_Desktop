package com.veilbreaker.companion.screens

import android.content.res.Resources
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.TextView

/** One measurable layout defect found in a rendered screen. */
data class LayoutFinding(val kind: String, val screen: String, val viewId: String, val text: String, val detail: String)

/** Checks a rendered view tree for small touch targets, unlabelled controls and clipped text. */
object LayoutChecker {
    private const val MIN_TARGET_DP = 48

    fun check(screen: String, root: View): List<LayoutFinding> {
        val findings = mutableListOf<LayoutFinding>()
        visit(screen, root, "0", findings)
        return findings
    }

    private fun visit(screen: String, view: View, path: String, out: MutableList<LayoutFinding>) {
        if (!view.isShown) return
        val density = view.resources.displayMetrics.density
        val id = idName(view, path)
        val label = (view as? TextView)?.text?.toString().orEmpty().take(60)
        if (view.isClickable) {
            val widthDp = view.width / density
            val heightDp = view.height / density
            if (widthDp < MIN_TARGET_DP || heightDp < MIN_TARGET_DP) {
                out += LayoutFinding("small-target", screen, id, label, "%.0fx%.0f dp".format(widthDp, heightDp))
            }
            val hasText = label.isNotBlank()
            if ((view is ImageView || !hasText) && view.contentDescription.isNullOrBlank()) {
                out += LayoutFinding("unlabelled-control", screen, id, label, view.javaClass.simpleName)
            }
        }
        if (view is TextView) clipped(view)?.let { out += LayoutFinding("clipped-text", screen, id, label, it) }
        if (view is ViewGroup) {
            for (i in 0 until view.childCount) visit(screen, view.getChildAt(i), "$path.$i", out)
        }
    }

    private fun clipped(view: TextView): String? {
        if (view.text.isNullOrEmpty() && !view.hint.isNullOrEmpty()) return clippedHint(view)
        val layout = view.layout ?: return null
        for (line in 0 until layout.lineCount) {
            if (layout.getEllipsisCount(line) > 0) return "ellipsized on line ${line + 1}"
        }
        val available = view.height - view.paddingTop - view.paddingBottom
        return if (layout.height > available + 1) "text ${layout.height}px in ${available}px" else null
    }

    /** Hint text is drawn from a separate layout, so it is measured here against the field's text area. */
    private fun clippedHint(view: TextView): String? {
        val hint = view.hint.toString()
        val width = view.width - view.totalPaddingLeft - view.totalPaddingRight
        val height = view.height - view.totalPaddingTop - view.totalPaddingBottom
        if (width <= 0) return null
        if (view.maxLines == 1) {
            val needed = view.paint.measureText(hint)
            return if (needed > width + 1) "hint ${needed.toInt()}px in ${width}px" else null
        }
        val layout = android.text.StaticLayout.Builder.obtain(hint, 0, hint.length, view.paint, width).build()
        return if (layout.height > height + 1) "hint ${layout.height}px in ${height}px" else null
    }

    private fun idName(view: View, path: String): String =
        if (view.id == View.NO_ID) "#$path"
        else try { view.resources.getResourceEntryName(view.id) } catch (_: Resources.NotFoundException) { "#$path" }
}
