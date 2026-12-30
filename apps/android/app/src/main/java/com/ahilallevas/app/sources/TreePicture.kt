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
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.PathMeasure
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R

/*
 * The picture: a column per app or watch, their branches joining into Health Connect, and the one trunk down to Ahí la
 * Llevas. The heights of the roads are fixed; texts have room for the same number of lines in every case.
 */

enum class WordTone { QUIET, GOOD, BAD }

/** One column; [said] is the whole sentence a screen reader says. */
data class TopSource(
    /** Null = the one dotted node that stands for «your apps and watches». */
    val source: RunSource?,
    val name: String,
    val word: String,
    val tone: WordTone,
    val look: LinkLook,
    val selected: Boolean,
    val said: String,
)

/** The «+N» column. */
data class TopMore(val count: Int, val label: String, val action: String, val pending: Boolean)

/** A branch or the trunk; [pill] = the distance that travels down it. */
data class Road(val look: LinkLook, val pill: String? = null)

private val BOX = 64.dp
private val BRANCHES = 72.dp
private val TRUNK = 52.dp
private val PILL_HEIGHT = 24.dp

/** The sample's gold and the dark of our own mark, the same in both themes. */
private val INK_ON_GOLD = Color(0xFF111A24)
private val MARK_DARK = Color(0xFF14202E)

@Composable
fun TreePicture(
    tops: List<TopSource>,
    more: TopMore?,
    branches: List<Road>,
    trunk: Road,
    hub: String,
    us: String,
    trunkSaid: String,
    pick: (RunSource) -> Unit,
    list: () -> Unit,
) {
    val travel = travel()
    Column(Modifier.fillMaxWidth()) {
        Columns(tops, more, pick, list)
        val moreRoad = more?.let { Road(if (it.pending) LinkLook.ASSUMED else LinkLook.OK) }
        Branches(branches, moreRoad, travel)
        Node(hub, border = if (trunk.look.isGreen) Paleta.bien else Paleta.linea, fill = Paleta.superficie) {
            val color = Paleta.acento
            Canvas(Modifier.size(36.dp)) { heartIcon(color) }
        }
        Trunk(trunk, trunkSaid, travel)
        Node(us, border = MARK_DARK, fill = MARK_DARK) {
            Image(painterResource(R.drawable.ic_marca), contentDescription = null, Modifier.size(54.dp))
        }
    }
}

/** 0 to 1 over and over; null when animations are removed in the system settings, or nothing travels. */
@Composable
private fun travel(): State<Float>? {
    val context = LocalContext.current
    val still = remember { Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f }
    if (still) return null
    return rememberInfiniteTransition(label = "runs").animateFloat(
        initialValue = 0f, targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(3_000, easing = LinearEasing), RepeatMode.Restart), label = "run",
    )
}

/** The size at which the longest word of [texts] still fits in [width] pixels: large text shrinks instead of breaking a word. */
private fun fitted(measurer: TextMeasurer, texts: List<String>, style: TextStyle, width: Float): TextUnit {
    val longest = texts.flatMap { it.split(' ') }.maxOfOrNull { measurer.measure(it, style).size.width } ?: 0
    return if (longest <= width) style.fontSize else style.fontSize * (width / longest)
}

@Composable
private fun Columns(tops: List<TopSource>, more: TopMore?, pick: (RunSource) -> Unit, list: () -> Unit) =
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val count = tops.size + if (more == null) 0 else 1
        val width = with(LocalDensity.current) { (maxWidth / maxOf(1, count) - 6.dp).toPx() }
        val measurer = rememberTextMeasurer()
        val nameStyle = TextStyle(fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
        val wordStyle = TextStyle(fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
        val nameSize = fitted(measurer, tops.map { it.name } + listOfNotNull(more?.label), nameStyle, width)
        val wordSize = fitted(measurer, tops.map { it.word } + listOfNotNull(more?.action), wordStyle, width)
        // With large text a word may need a second line: every column keeps room for it.
        val wordLines = if (LocalDensity.current.fontScale > 1.15f) 2 else 1
        Row(Modifier.fillMaxWidth()) {
            for (top in tops) {
                SourceColumn(
                    Modifier.weight(1f).clip(RoundedCornerShape(18.dp))
                        .background(if (top.selected) Paleta.superficie else Color.Transparent)
                        .then(top.source?.let { Modifier.selectable(top.selected, role = Role.Tab) { pick(it) } } ?: Modifier)
                        .semantics(mergeDescendants = true) { contentDescription = top.said },
                    top.name, top.word, top.tone, nameSize, wordSize, wordLines,
                ) {
                    val edge = when {
                        top.look.isGreen -> Paleta.bien
                        top.look == LinkLook.BROKEN -> Paleta.error
                        else -> Paleta.linea
                    }
                    val source = top.source
                    if (source == null) {
                        DashedBox { Canvas(Modifier.size(36.dp)) { sourceIcon(RunSource.GARMIN, edge) } }
                    } else {
                        Box(
                            Modifier.size(BOX).clip(RoundedCornerShape(21.dp)).background(Paleta.superficie)
                                .border(3.dp, edge, RoundedCornerShape(21.dp)),
                            contentAlignment = Alignment.Center,
                        ) {
                            val color = Paleta.acento
                            Canvas(Modifier.size(36.dp)) { sourceIcon(source, color) }
                        }
                    }
                }
            }
            if (more != null) {
                SourceColumn(
                    Modifier.weight(1f).clip(RoundedCornerShape(18.dp)).clickable(role = Role.Button, onClick = list)
                        .semantics(mergeDescendants = true) { contentDescription = "+${more.count} ${more.label}. ${more.action}" },
                    more.label, more.action, WordTone.QUIET, nameSize, wordSize, wordLines,
                ) {
                    DashedBox { Text("+${more.count}", color = Paleta.acento, fontSize = fixed(20.dp), fontWeight = FontWeight.Bold) }
                }
            }
        }
    }

@Composable
private fun DashedBox(content: @Composable () -> Unit) {
    val line = Paleta.linea
    Box(
        Modifier.size(BOX).clip(RoundedCornerShape(21.dp)).background(Paleta.superficie).drawBehind {
            drawRoundRect(
                line, style = Stroke(3.dp.toPx(), pathEffect = dashes(7.dp.toPx(), 6.dp.toPx())),
                topLeft = Offset(1.5.dp.toPx(), 1.5.dp.toPx()),
                size = Size(size.width - 3.dp.toPx(), size.height - 3.dp.toPx()), cornerRadius = CornerRadius(19.5.dp.toPx()),
            )
        },
        contentAlignment = Alignment.Center,
    ) { content() }
}

@Composable
private fun SourceColumn(
    modifier: Modifier,
    name: String,
    word: String,
    tone: WordTone,
    nameSize: TextUnit,
    wordSize: TextUnit,
    wordLines: Int,
    box: @Composable () -> Unit,
) = Column(modifier.padding(horizontal = 2.dp, vertical = 8.dp), horizontalAlignment = Alignment.CenterHorizontally) {
    Column(Modifier.fillMaxWidth().clearAndSetSemantics {}, horizontalAlignment = Alignment.CenterHorizontally) {
        box()
        Text(
            name, Modifier.padding(top = 6.dp), color = Paleta.tinta, fontSize = nameSize, lineHeight = nameSize * 1.2f,
            fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center, minLines = 2,
        )
        Text(
            word,
            color = when (tone) {
                WordTone.GOOD -> Paleta.bien
                WordTone.BAD -> Paleta.error
                WordTone.QUIET -> Paleta.tinta2
            },
            fontSize = wordSize, lineHeight = wordSize * 1.3f, fontWeight = if (tone == WordTone.QUIET) null else FontWeight.SemiBold,
            textAlign = TextAlign.Center, minLines = wordLines,
        )
    }
}

/** A size that does not follow the font setting: decoration inside a box of fixed size. */
@Composable
private fun fixed(size: Dp): TextUnit = with(LocalDensity.current) { size.toSp() }

private fun dashes(on: Float, off: Float) = PathEffect.dashPathEffect(floatArrayOf(on, off))

/** Everything a road is painted with. */
private class Paints(
    val green: Color, val gray: Color, val ink: Color, val bad: Color, val page: Color, val gold: Color,
    val measurer: TextMeasurer, val pillStyle: TextStyle,
)

@Composable
private fun paints(): Paints = Paints(
    Paleta.bien, Paleta.linea, Paleta.tinta2, Paleta.error, Paleta.fondo, Paleta.oro, rememberTextMeasurer(),
    TextStyle(color = INK_ON_GOLD, fontSize = fixed(12.5.dp), fontWeight = FontWeight.Bold),
)

/** The branches, one from each column to the centre. The words above say it all, so a screen reader skips them. */
@Composable
private fun Branches(roads: List<Road>, more: Road?, travel: State<Float>?) {
    val paints = paints()
    val phase = travel ?: remember { mutableFloatStateOf(0.5f) }
    Canvas(Modifier.fillMaxWidth().height(BRANCHES).clearAndSetSemantics {}) {
        val all = roads + listOfNotNull(more)
        val h = size.height / 92f
        val paths = all.indices.map { i ->
            val x = size.width * (i + 0.5f) / all.size
            Path().apply {
                moveTo(x, 0f)
                cubicTo(x, 58f * h, size.width / 2, 34f * h, size.width / 2, size.height)
            }
        }
        // The good ones last, so they stay on top where all of them join.
        for (i in all.indices.sortedBy { all[it].look.isGreen }) road(paths[i], all[i].look, paints)
        for ((i, road) in roads.withIndex()) {
            val x = size.width * (i + 0.5f) / all.size
            val middle = Offset((x + size.width / 2) / 2, 46f * h)
            if (road.pill == null || travel == null) mark(middle, road.look, paints)
        }
        if (travel != null) {
            for ((i, road) in roads.withIndex()) {
                val text = road.pill ?: continue
                pill(paths[i], (phase.value + i * 0.37f) % 1f, text, paints)
            }
        }
    }
}

/** Health Connect -> Ahí la Llevas: the one link a screen reader hears as a whole sentence. */
@Composable
private fun Trunk(road: Road, said: String, travel: State<Float>?) {
    val paints = paints()
    Canvas(Modifier.fillMaxWidth().height(TRUNK).semantics { contentDescription = said }) {
        val path = Path().apply {
            moveTo(size.width / 2, 0f)
            lineTo(size.width / 2, size.height)
        }
        road(path, road.look, paints)
        val text = road.pill.takeIf { travel != null }
        if (text == null) mark(Offset(size.width / 2, size.height / 2), road.look, paints)
        else {
            // the pill stays between the two nodes: its centre never gets closer than half its height to either
            val inset = PILL_HEIGHT.toPx() / 2
            val way = Path().apply {
                moveTo(size.width / 2, inset)
                lineTo(size.width / 2, size.height - inset)
            }
            pill(way, (travel!!.value + 0.5f) % 1f, text, paints)
        }
    }
}

/** Dashed (to do), dotted (not seen yet), solid green (checked) or cut. */
private fun DrawScope.road(path: Path, look: LinkLook, p: Paints) {
    when (look) {
        LinkLook.OFF -> drawPath(path, p.gray, style = Stroke(8.dp.toPx(), pathEffect = dashes(8.dp.toPx(), 9.dp.toPx())))
        LinkLook.ASSUMED -> drawPath(path, p.ink, style = Stroke(5.dp.toPx(), pathEffect = dashes(5.dp.toPx(), 9.dp.toPx())))
        LinkLook.OK, LinkLook.LIVE -> drawPath(path, p.green, style = Stroke(8.dp.toPx()))
        LinkLook.BROKEN -> {
            val measure = PathMeasure().apply { setPath(path, false) }
            val cut = Path()
            measure.getSegment(0f, measure.length * 0.3f, cut, true)
            measure.getSegment(measure.length * 0.7f, measure.length, cut, true)
            drawPath(cut, p.bad, style = Stroke(8.dp.toPx()))
        }
    }
}

/** A clock, a check or «!» in the middle of a road; nothing on one that is still to do. */
private fun DrawScope.mark(at: Offset, look: LinkLook, p: Paints) {
    if (look == LinkLook.OFF) return
    val radius = 13.dp.toPx()
    fun to(x: Float, y: Float) = at + Offset(x.dp.toPx(), y.dp.toPx())
    fun line(color: Color, from: Offset, to: Offset) = drawLine(color, from, to, 2.8.dp.toPx(), StrokeCap.Round)
    when (look) {
        LinkLook.ASSUMED -> {
            drawCircle(p.page, radius, at)
            drawCircle(p.ink, radius, at, style = Stroke(2.dp.toPx()))
            line(p.ink, to(0f, -5f), at)
            line(p.ink, at, to(4f, 2.5f))
        }
        LinkLook.BROKEN -> {
            drawCircle(p.bad, radius, at)
            line(p.page, to(0f, -6f), to(0f, 1f))
            drawCircle(p.page, 1.8.dp.toPx(), to(0f, 6f))
        }
        else -> {
            drawCircle(p.green, radius, at)
            val check = Path().apply {
                moveTo(to(-5f, 0f).x, to(-5f, 0f).y)
                lineTo(to(-1.5f, 3.5f).x, to(-1.5f, 3.5f).y)
                lineTo(to(5f, -4f).x, to(5f, -4f).y)
            }
            drawPath(check, p.page, style = Stroke(2.8.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round))
        }
    }
}

/** The distance on its way down [path]; it fades in and out at the ends. */
private fun DrawScope.pill(path: Path, progress: Float, text: String, p: Paints) {
    val measure = PathMeasure().apply { setPath(path, false) }
    val at = measure.getPosition(measure.length * progress)
    val alpha = minOf(1f, progress / 0.15f, (1f - progress) / 0.15f).coerceIn(0f, 1f)
    val label = p.measurer.measure(text, p.pillStyle)
    val size = Size(label.size.width + 14.dp.toPx(), PILL_HEIGHT.toPx())
    drawRoundRect(p.gold, at - Offset(size.width / 2, size.height / 2), size, CornerRadius(size.height / 2), alpha = alpha)
    drawText(label, topLeft = at - Offset(label.size.width / 2f, label.size.height / 2f), alpha = alpha)
}

/** Health Connect or Ahí la Llevas: the box in the middle and its name to the right. */
@Composable
private fun Node(name: String, border: Color, fill: Color, content: @Composable () -> Unit) = Row(
    Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically,
) {
    Spacer(Modifier.weight(1f))
    val shape = RoundedCornerShape(21.dp)
    Box(Modifier.size(BOX).clip(shape).background(fill).border(3.dp, border, shape), contentAlignment = Alignment.Center) { content() }
    Text(
        name, Modifier.weight(1f).clearAndSetSemantics {}, color = Paleta.tinta, fontSize = 15.sp, lineHeight = 19.sp,
        fontWeight = FontWeight.SemiBold,
    )
}
