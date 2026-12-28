package com.veilbreaker.companion

import android.content.res.ColorStateList
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView

private fun View.dp(value: Int) = (value * resources.displayMetrics.density).toInt()

/** Consistent field controls, including readable disabled states. */
internal fun Button.styleFieldButton(primary: Boolean = false) {
    val density = resources.displayMetrics.density
    val states = arrayOf(intArrayOf(-android.R.attr.state_enabled), intArrayOf())
    background = GradientDrawable().apply {
        setColor(Color.WHITE)
        cornerRadius = 9 * density
    }
    backgroundTintList = ColorStateList(states, intArrayOf(
        Color.parseColor("#1b2933"), Color.parseColor(if (primary) "#62dce8" else "#203843")))
    setTextColor(ColorStateList(states, intArrayOf(
        Color.parseColor("#91a5af"), Color.parseColor(if (primary) "#09272c" else "#edf5f8"))))
    isAllCaps = false
    minHeight = (48 * density).toInt()
    textSize = 13f
    elevation = 0f
}

/** Check box rows meet the 48 dp touch minimum. */
internal fun CheckBox.styleFieldCheckBox() {
    minHeight = dp(48)
    textSize = 14f
    setTextColor(Color.parseColor("#edf5f8"))
}

/** Text fields meet the 48 dp touch minimum; hints are muted so they never read as entered values. */
internal fun EditText.styleFieldInput() {
    minHeight = dp(48)
    // The view minimum too: a later single-line or number input type resets TextView's own minimum to one line.
    minimumHeight = dp(48)
    textSize = 14f
    setTextColor(Color.parseColor("#edf5f8"))
    setHintTextColor(Color.parseColor("#6f8591"))
}

/** Dropdowns draw their box and arrow together, with an accessible name and a 48 dp minimum. */
internal fun Spinner.styleFieldSpinner(description: String) {
    contentDescription = description
    minimumHeight = dp(48)
    val states = arrayOf(intArrayOf(-android.R.attr.state_enabled), intArrayOf())
    val box = GradientDrawable().apply {
        setColor(ColorStateList(states, intArrayOf(Color.parseColor("#1b2933"), Color.parseColor("#172a3b"))))
        setStroke(dp(1), Color.parseColor("#2a4051"))
        cornerRadius = dp(9).toFloat()
    }
    val arrowSize = dp(10)
    background = LayerDrawable(arrayOf(box, DropdownArrowDrawable(Color.parseColor("#9fc3cf"), arrowSize))).apply {
        setLayerGravity(1, Gravity.END or Gravity.CENTER_VERTICAL)
        setLayerSize(1, arrowSize, arrowSize / 2)
        setLayerInsetEnd(1, dp(14))
    }
}

/** Downward triangle used inside field dropdowns; dimmed when the dropdown is disabled. */
internal class DropdownArrowDrawable(color: Int, private val sizePx: Int) : Drawable() {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color; style = Paint.Style.FILL }
    override fun isStateful() = true
    override fun onStateChange(state: IntArray): Boolean {
        val alpha = if (android.R.attr.state_enabled in state) 255 else 110
        if (alpha == paint.alpha) return false
        paint.alpha = alpha; invalidateSelf(); return true
    }
    override fun getAlpha() = paint.alpha
    override fun draw(canvas: Canvas) {
        val b = bounds
        canvas.drawPath(Path().apply {
            moveTo(b.left.toFloat(), b.top.toFloat())
            lineTo(b.right.toFloat(), b.top.toFloat())
            lineTo(b.exactCenterX(), b.bottom.toFloat())
            close()
        }, paint)
    }
    override fun getIntrinsicWidth() = sizePx
    override fun getIntrinsicHeight() = sizePx / 2
    override fun setAlpha(alpha: Int) { paint.alpha = alpha }
    override fun setColorFilter(colorFilter: ColorFilter?) { paint.colorFilter = colorFilter }
    @Deprecated("Deprecated in Java")
    override fun getOpacity() = PixelFormat.TRANSLUCENT
}

/** The card surface used by every workspace section. */
internal fun View.styleFieldCard() {
    background = GradientDrawable().apply {
        setColor(Color.parseColor("#142532"))
        setStroke(dp(1), Color.parseColor("#263c49"))
        cornerRadius = dp(16).toFloat()
    }
    setPadding(dp(16), dp(14), dp(16), dp(16))
}

/** Section headings: title case, 16 sp, bold. */
internal fun TextView.styleSectionHeading() {
    textSize = 16f
    setTypeface(null, Typeface.BOLD)
    setTextColor(Color.parseColor("#edf5f8"))
}

/** Enables an action, or disables it and shows why next to it. */
internal fun showAvailability(button: Button, reason: TextView, enabled: Boolean, whyNot: String) {
    button.isEnabled = enabled
    reason.text = whyNot
    reason.visibility = if (enabled) View.GONE else View.VISIBLE
}
