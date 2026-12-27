package com.veilbreaker.companion.screens

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import com.veilbreaker.companion.PositionMarker
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Live and saved positions differ in shape, not only colour, so they can be told apart without colour vision. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PositionMarkerTest {
    private val colour = Color.rgb(89, 220, 201)

    private fun draw(saved: Boolean): Bitmap {
        val bitmap = Bitmap.createBitmap(40, 40, Bitmap.Config.ARGB_8888)
        PositionMarker.draw(Canvas(bitmap), 20f, 20f, saved, colour, 1f, Paint(Paint.ANTI_ALIAS_FLAG))
        return bitmap
    }

    @Test fun liveMarkerIsACircle() {
        val bitmap = draw(saved = false)
        assertEquals(colour, bitmap.getPixel(20, 20))
        assertEquals(Color.BLACK, bitmap.getPixel(20, 13))
        assertEquals(0, Color.alpha(bitmap.getPixel(27, 27)))
    }

    @Test fun savedMarkerIsASquare() {
        val bitmap = draw(saved = true)
        assertEquals(colour, bitmap.getPixel(20, 20))
        assertEquals(colour, bitmap.getPixel(25, 25))
        assertEquals(Color.BLACK, bitmap.getPixel(27, 27))
        assertEquals(0, Color.alpha(bitmap.getPixel(29, 29)))
    }
}
