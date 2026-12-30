package com.ahilallevas.app.sources

import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke

/* The line icons of the sample, on a 24 × 24 grid. */

enum class NodeIcon { RUNNER, WATCH, HEART }

fun DrawScope.heartIcon(color: Color) = icon(NodeIcon.HEART, color)

fun DrawScope.sourceIcon(source: RunSource, color: Color) = icon(if (source.isWatch) NodeIcon.WATCH else NodeIcon.RUNNER, color)

private fun DrawScope.icon(icon: NodeIcon, color: Color) {
    val u = size.width / 24f
    val pen = Stroke(1.75f * u, cap = StrokeCap.Round, join = StrokeJoin.Round)
    fun lines(vararg points: Float) {
        val path = Path().apply {
            moveTo(points[0] * u, points[1] * u)
            for (i in 2 until points.size step 2) lineTo(points[i] * u, points[i + 1] * u)
        }
        drawPath(path, color, style = pen)
    }
    when (icon) {
        NodeIcon.RUNNER -> {
            drawCircle(color, 1.9f * u, Offset(15f * u, 4.6f * u), style = pen)
            lines(13.4f, 8.6f, 10.6f, 13.6f, 14.2f, 16f, 13f, 20.6f)
            lines(10.6f, 13.6f, 8.4f, 17.4f, 5.2f, 18.4f)
            lines(13.4f, 8.6f, 17.2f, 11.4f, 18.8f, 9.6f)
            lines(13.2f, 9.2f, 9.6f, 10.8f, 7.6f, 9.2f)
        }
        NodeIcon.WATCH -> {
            drawRoundRect(color, Offset(6.5f * u, 6.5f * u), Size(11f * u, 11f * u), CornerRadius(3.2f * u), style = pen)
            lines(9f, 6.5f, 9.6f, 2.5f, 14.4f, 2.5f, 15f, 6.5f)
            lines(9f, 17.5f, 9.6f, 21.5f, 14.4f, 21.5f, 15f, 17.5f)
            lines(12f, 9.5f, 12f, 12f, 13.6f, 13f)
        }
        NodeIcon.HEART -> {
            val heart = Path().apply {
                moveTo(12f * u, 20f * u)
                cubicTo(8f * u, 17.5f * u, 3.5f * u, 13.5f * u, 3.5f * u, 8.9f * u)
                cubicTo(3.5f * u, 4.4f * u, 9.5f * u, 2.8f * u, 12f * u, 6.7f * u)
                cubicTo(14.5f * u, 2.8f * u, 20.5f * u, 4.4f * u, 20.5f * u, 8.9f * u)
                cubicTo(20.5f * u, 13.5f * u, 16f * u, 17.5f * u, 12f * u, 20f * u)
                close()
            }
            drawPath(heart, color, style = pen)
            lines(6.5f, 12f, 9.5f, 12f, 11f, 9.2f, 13f, 14.2f, 14.4f, 12f, 17.4f, 12f)
        }
    }
}
