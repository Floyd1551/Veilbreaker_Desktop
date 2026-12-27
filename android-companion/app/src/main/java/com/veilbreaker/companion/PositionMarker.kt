package com.veilbreaker.companion

import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint

/** Map position marker: live positions are circles, saved positions are squares, so shape alone tells them apart. */
internal object PositionMarker {
    fun draw(canvas: Canvas, x: Float, y: Float, saved: Boolean, color: Int, density: Float, paint: Paint) {
        val outer = 8f * density
        val inner = 6f * density
        paint.style = Paint.Style.FILL
        paint.alpha = 255
        paint.color = Color.BLACK
        if (saved) canvas.drawRect(x - outer, y - outer, x + outer, y + outer, paint) else canvas.drawCircle(x, y, outer, paint)
        paint.color = color
        if (saved) canvas.drawRect(x - inner, y - inner, x + inner, y + inner, paint) else canvas.drawCircle(x, y, inner, paint)
    }
}
