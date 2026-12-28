package com.veilbreaker.companion.screens

import android.app.Activity
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.util.TypedValue
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.Spinner
import android.widget.LinearLayout
import android.widget.TextView
import com.veilbreaker.companion.DropdownArrowDrawable
import com.veilbreaker.companion.FieldSpinnerAdapter
import com.veilbreaker.companion.showAvailability
import com.veilbreaker.companion.styleFieldCard
import com.veilbreaker.companion.styleFieldCheckBox
import com.veilbreaker.companion.styleFieldInput
import com.veilbreaker.companion.styleFieldSpinner
import com.veilbreaker.companion.styleSectionHeading
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowLooper

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class FieldStyleTest {
    private val activity: Activity = Robolectric.buildActivity(Activity::class.java).setup().get()

    private fun dp(value: Int) = (value * activity.resources.displayMetrics.density).toInt()

    private fun measuredHeight(view: View): Int {
        view.measure(View.MeasureSpec.makeMeasureSpec(dp(411), View.MeasureSpec.EXACTLY),
            View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
        return view.measuredHeight
    }

    /** A single-line or number input type set after the style replaces TextView's line minimum; the 48 dp minimum must survive it. */
    @Test fun inputKeepsTouchHeightAfterInputTypeChanges() {
        for (type in listOf(android.text.InputType.TYPE_CLASS_NUMBER, android.text.InputType.TYPE_CLASS_TEXT)) {
            val input = EditText(activity).apply { styleFieldInput(); inputType = type; setSingleLine(true) }
            val box = LinearLayout(activity).apply { addView(input) }
            activity.setContentView(box); ShadowLooper.idleMainLooper()
            input.measure(View.MeasureSpec.makeMeasureSpec(dp(300), View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED))
            assertTrue("height ${input.measuredHeight} < ${dp(48)}", input.measuredHeight >= dp(48))
        }
    }

    @Test fun checkBoxIsAtLeast48dp() {
        val box = CheckBox(activity).apply { text = "Cellular measurements"; styleFieldCheckBox() }
        assertTrue(measuredHeight(box) >= dp(48))
    }

    @Test fun inputIsAtLeast48dpWithMutedHint() {
        val field = EditText(activity).apply { hint = "Search calculators"; styleFieldInput() }
        assertTrue(measuredHeight(field) >= dp(48))
        assertEquals(0xFF6F8591.toInt(), field.currentHintTextColor)
    }

    @Test fun spinnerArrowIsInsideItsBox() {
        val spinner = Spinner(activity).apply { styleFieldSpinner("Calculator category") }
        val background = spinner.background
        assertTrue(background is LayerDrawable)
        background as LayerDrawable
        assertEquals(2, background.numberOfLayers)
        assertTrue(background.getDrawable(1) is DropdownArrowDrawable)
        assertEquals("Calculator category", spinner.contentDescription)
        assertEquals(dp(48), spinner.minimumHeight)
        val selected = FieldSpinnerAdapter(activity, listOf("All categories")).getView(0, null, spinner)
        assertNull(selected.background)
    }

    @Test fun cardUsesFieldSurface() {
        val card = View(activity).apply { styleFieldCard() }
        assertTrue(card.background is GradientDrawable)
        assertEquals(dp(16), card.paddingLeft)
        assertEquals(dp(14), card.paddingTop)
    }

    @Test fun sectionHeadingKeepsTextAndIs16spBold() {
        val heading = TextView(activity).apply { text = "Network test"; styleSectionHeading() }
        assertEquals("Network test", heading.text.toString())
        val expected = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 16f, activity.resources.displayMetrics)
        assertEquals(expected, heading.textSize, 0.5f)
        assertTrue(heading.typeface.isBold)
    }

    @Test fun availabilityShowsReasonOnlyWhenDisabled() {
        val button = Button(activity)
        val reason = TextView(activity)
        showAvailability(button, reason, false, "No saved capture yet.")
        assertFalse(button.isEnabled)
        assertEquals("No saved capture yet.", reason.text.toString())
        assertEquals(View.VISIBLE, reason.visibility)
        showAvailability(button, reason, true, "No saved capture yet.")
        assertTrue(button.isEnabled)
        assertEquals(View.GONE, reason.visibility)
    }

    @Test fun disabledSpinnerLooksDisabled() {
        val spinner = Spinner(activity).apply { styleFieldSpinner("Choose SIM for capture"); adapter = FieldSpinnerAdapter(activity, listOf("Choose a SIM")) }
        activity.setContentView(LinearLayout(activity).apply { addView(spinner) })
        ShadowLooper.idleMainLooper()
        val box = (spinner.background as LayerDrawable).getDrawable(0) as GradientDrawable
        val arrow = (spinner.background as LayerDrawable).getDrawable(1)
        fun boxColour() = box.color!!.getColorForState(spinner.drawableState, 0)
        assertEquals(0xFF172A3B.toInt(), boxColour())
        assertEquals(0xFFE8F5FA.toInt(), (spinner.selectedView as TextView).currentTextColor)
        assertEquals(255, arrow.alpha)
        spinner.isEnabled = false
        ShadowLooper.idleMainLooper()
        assertEquals(0xFF1B2933.toInt(), boxColour())
        assertEquals(0xFF91A5AF.toInt(), (spinner.selectedView as TextView).currentTextColor)
        assertTrue(arrow.alpha < 255)
    }
}
