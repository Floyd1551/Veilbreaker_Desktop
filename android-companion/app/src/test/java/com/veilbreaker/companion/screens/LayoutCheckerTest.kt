package com.veilbreaker.companion.screens

import android.app.Activity
import android.text.TextUtils
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextView
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import org.robolectric.shadows.ShadowLooper

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class LayoutCheckerTest {
    private val activity: Activity = Robolectric.buildActivity(Activity::class.java).setup().get()
    private val root = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }

    @After fun resetFontScale() { RuntimeEnvironment.setFontScale(1.0f) }

    private fun dp(value: Int) = (value * activity.resources.displayMetrics.density).toInt()

    private fun place(view: View, widthDp: Int, heightDp: Int): List<LayoutFinding> {
        root.addView(view, ViewGroup.LayoutParams(dp(widthDp), dp(heightDp)))
        activity.setContentView(root)
        ShadowLooper.idleMainLooper()
        return LayoutChecker.check("test", root)
    }

    private fun button(text: String) = Button(activity).apply {
        this.text = text
        minHeight = 0; minimumHeight = 0; minWidth = 0; minimumWidth = 0
        setPadding(0, 0, 0, 0)
    }

    @Test fun smallClickableViewIsReported() {
        val findings = place(button("Save"), 120, 32)
        assertEquals(listOf("small-target"), findings.map { it.kind })
        assertEquals("Save", findings.single().text)
    }

    @Test fun fortyEightDpButtonIsNotReported() {
        assertTrue(place(button("Save"), 120, 48).isEmpty())
    }

    @Test fun imageButtonWithoutDescriptionIsUnlabelled() {
        val findings = place(ImageButton(activity), 48, 48)
        assertEquals(listOf("unlabelled-control"), findings.map { it.kind })
    }

    @Test fun imageButtonWithDescriptionIsLabelled() {
        val findings = place(ImageButton(activity).apply { contentDescription = "Refresh" }, 48, 48)
        assertTrue(findings.isEmpty())
    }

    @Test fun ellipsizedTextIsClipped() {
        val text = TextView(activity).apply {
            this.text = "Serving cell reference signal received power"
            maxLines = 1
            ellipsize = TextUtils.TruncateAt.END
        }
        assertEquals(listOf("clipped-text"), place(text, 80, 48).map { it.kind })
    }

    @Test fun clippedTextIsReportedAtLargeFontScale() {
        RuntimeEnvironment.setFontScale(2.0f)
        val text = TextView(activity).apply { this.text = "Serving cell"; textSize = 14f }
        assertEquals(listOf("clipped-text"), place(text, 300, 24).map { it.kind })
    }

    @Test fun clippedHintIsReported() {
        RuntimeEnvironment.setFontScale(2.0f)
        val field = EditText(activity).apply { setSingleLine(true); hint = "Image source / attribution"; contentDescription = "Image source" }
        assertEquals(listOf("clipped-text"), place(field, 120, 96).map { it.kind })
    }

    @Test fun hintIsIgnoredWhenTextIsPresent() {
        RuntimeEnvironment.setFontScale(2.0f)
        val field = EditText(activity).apply { setSingleLine(true); hint = "Image source / attribution"; setText("Own") }
        assertTrue(place(field, 120, 96).isEmpty())
    }

    @Test fun hiddenViewsAreIgnored() {
        assertTrue(place(button("Save").apply { visibility = View.GONE }, 120, 20).isEmpty())
    }
}
