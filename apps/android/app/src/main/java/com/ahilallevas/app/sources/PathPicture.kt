package com.ahilallevas.app.sources

import android.provider.Settings
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R

/*
 * The picture: app or watch, Health Connect, Ahí la Llevas, and the two links between them. Heights are minimums in sp, so
 * every case is the same height at a given font size and a large font grows instead of being cut.
 */

enum class NodeIcon { RUNNER, WATCH, HEART, US }

data class PictureNode(val icon: NodeIcon, val name: String, val note: String, val proven: Boolean)

/** [chips] replace the text: the real data of the run. [pill] = what travels down a live link; null = a dot. */
data class PictureLink(
    val look: LinkLook,
    val head: String,
    val text: String,
    val chips: List<String> = emptyList(),
    val pill: String? = null,
)

private val COLUMN = 72.dp

@Composable
fun PathPicture(nodes: List<PictureNode>, links: List<PictureLink>) {
    Column(Modifier.fillMaxWidth()) {
        NodeRow(nodes[0])
        LinkRow(links[0], nodes[0].name, nodes[1].name, late = false)
        NodeRow(nodes[1])
        LinkRow(links[1], nodes[1].name, nodes[2].name, late = true)
        NodeRow(nodes[2])
    }
}

@Composable
private fun NodeRow(node: PictureNode) {
    // The links say the whole sentence to a screen reader: the nodes stay quiet.
    Row(
        Modifier.fillMaxWidth().clearAndSetSemantics {},
        horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.CenterVertically,
    ) {
        val us = node.icon == NodeIcon.US
        val shape = RoundedCornerShape(23.dp)
        val dark = Color(0xFF14202E)
        val edge = if (node.proven) Paleta.bien else if (us) dark else Paleta.linea
        Box(
            Modifier.size(COLUMN).clip(shape).background(if (us) dark else Paleta.superficie).border(3.dp, edge, shape),
            contentAlignment = Alignment.Center,
        ) {
            if (us) {
                Image(painterResource(R.drawable.ic_marca), contentDescription = null, Modifier.size(56.dp))
            } else {
                val color = Paleta.acento
                Canvas(Modifier.size(40.dp)) { icon(node.icon, color) }
            }
        }
        Column(Modifier.weight(1f)) {
            Text(node.name, color = Paleta.tinta, fontSize = 17.sp, lineHeight = 21.sp, fontWeight = FontWeight.SemiBold)
            Text(node.note, color = Paleta.tinta2, fontSize = 14.sp, lineHeight = 18.sp)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun LinkRow(link: PictureLink, from: String, to: String, late: Boolean) {
    val height = with(LocalDensity.current) { maxOf(108.dp, 104.sp.toDp()) }
    val body = with(LocalDensity.current) { 56.sp.toDp() }
    val said = stringResource(
        R.string.path_a11y_link, from, to, link.head, if (link.chips.isEmpty()) link.text else link.chips.joinToString(", "),
    )
    Row(
        Modifier.fillMaxWidth().heightIn(min = height).clearAndSetSemantics { contentDescription = said },
        horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.CenterVertically,
    ) {
        Road(link.look, link.pill, late, height)
        Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
            val tone = when (link.look) {
                LinkLook.OK, LinkLook.LIVE -> Paleta.bien
                LinkLook.BROKEN -> Paleta.error
                else -> Paleta.tinta
            }
            Text(link.head, color = tone, fontSize = 15.sp, lineHeight = 19.sp, fontWeight = FontWeight.SemiBold)
            Box(Modifier.fillMaxWidth().heightIn(min = body)) {
                if (link.chips.isEmpty()) {
                    Text(link.text, color = Paleta.tinta2, fontSize = 14.sp, lineHeight = 18.sp)
                } else {
                    FlowRow(
                        Modifier.padding(top = 5.dp), horizontalArrangement = Arrangement.spacedBy(5.dp),
                        verticalArrangement = Arrangement.spacedBy(5.dp),
                    ) {
                        for (chip in link.chips) {
                            Text(
                                chip,
                                Modifier.clip(RoundedCornerShape(8.dp)).background(Paleta.bienSuave).padding(horizontal = 8.dp, vertical = 3.dp),
                                color = Paleta.tinta, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }
                }
            }
        }
    }
}

/** One link: dashed (to do), dotted with a clock (not seen yet), solid green (checked), with the run travelling, or cut. */
@Composable
private fun Road(look: LinkLook, pill: String?, late: Boolean, height: Dp) = Box(Modifier.size(COLUMN, height), contentAlignment = Alignment.TopCenter) {
    val context = LocalContext.current
    // «Remove animations» in the system settings: the run stays still in the middle.
    val still = remember { Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f }
    val travel = if (look == LinkLook.LIVE && !still) {
        val moving by rememberInfiniteTransition(label = "run").animateFloat(
            initialValue = 0f, targetValue = 1f,
            animationSpec = infiniteRepeatable(tween(2_800, easing = LinearEasing), RepeatMode.Restart), label = "fall",
        )
        if (late) (moving + 0.5f) % 1f else moving
    } else {
        0.5f
    }
    val green = Paleta.bien
    val gray = Paleta.linea
    val ink = Paleta.tinta2
    val bad = Paleta.error
    val page = Paleta.fondo
    val gold = Paleta.oro
    Canvas(Modifier.size(COLUMN, height)) {
        val x = size.width / 2
        val middle = Offset(x, size.height / 2)
        fun line(color: Color, width: Float, from: Float = 0f, to: Float = 1f, dash: PathEffect? = null) =
            drawLine(color, Offset(x, size.height * from), Offset(x, size.height * to), width, pathEffect = dash)
        val mark = 14.dp.toPx()
        val pen = Stroke(3.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
        when (look) {
            LinkLook.OFF -> line(gray, 8.dp.toPx(), dash = PathEffect.dashPathEffect(floatArrayOf(8.dp.toPx(), 9.dp.toPx())))
            LinkLook.ASSUMED -> {
                line(ink, 5.dp.toPx(), dash = PathEffect.dashPathEffect(floatArrayOf(5.dp.toPx(), 9.dp.toPx())))
                drawCircle(page, mark, middle)
                drawCircle(ink, mark, middle, style = Stroke(2.dp.toPx()))
                drawLine(ink, middle, middle - Offset(0f, 8.dp.toPx()), 2.5.dp.toPx(), StrokeCap.Round)
                drawLine(ink, middle, middle + Offset(6.dp.toPx(), 3.dp.toPx()), 2.5.dp.toPx(), StrokeCap.Round)
            }
            LinkLook.OK -> {
                line(green, 8.dp.toPx())
                drawCircle(green, mark, middle)
                val check = Path().apply {
                    moveTo(middle.x - 6.dp.toPx(), middle.y)
                    lineTo(middle.x - 2.dp.toPx(), middle.y + 4.dp.toPx())
                    lineTo(middle.x + 6.dp.toPx(), middle.y - 4.dp.toPx())
                }
                drawPath(check, page, style = pen)
            }
            LinkLook.LIVE -> {
                line(green, 8.dp.toPx())
                if (pill == null) {
                    val at = Offset(x, size.height * (0.08f + 0.84f * travel))
                    drawCircle(page, 13.dp.toPx(), at)
                    drawCircle(gold, 11.dp.toPx(), at)
                }
            }
            LinkLook.BROKEN -> {
                line(bad, 8.dp.toPx(), to = 0.3f)
                line(bad, 8.dp.toPx(), from = 0.7f)
                drawCircle(bad, mark, middle)
                drawLine(page, middle - Offset(0f, 7.dp.toPx()), middle + Offset(0f, 1.dp.toPx()), 3.dp.toPx(), StrokeCap.Round)
                drawCircle(page, 2.dp.toPx(), middle + Offset(0f, 7.dp.toPx()))
            }
        }
    }
    if (look == LinkLook.LIVE && pill != null) {
        // Decoration inside a fixed column, so its size does not follow the font setting; the chips say the same.
        val size = with(LocalDensity.current) { 12.dp.toSp() }
        val half = 12.dp
        Text(
            pill,
            Modifier.offset(y = (height - half * 2) * travel)
                .alpha(if (still) 1f else minOf(1f, travel / 0.15f, (1f - travel) / 0.15f))
                .clip(RoundedCornerShape(50)).background(gold).padding(horizontal = 7.dp, vertical = 4.dp),
            color = Color(0xFF111A24), fontSize = size, lineHeight = size, fontWeight = FontWeight.Bold, maxLines = 1, softWrap = false,
        )
    }
}

fun DrawScope.sourceIcon(source: RunSource, color: Color) = icon(if (source.isWatch) NodeIcon.WATCH else NodeIcon.RUNNER, color)

/** The line icons of the sample, on a 24 × 24 grid. */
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
        NodeIcon.US -> Unit
    }
}
