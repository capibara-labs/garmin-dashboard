package com.ahilallevas.app.sources

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R

/**
 * «What do you run with?»: the two phone apps, the three watches, the rest folded, and «only with Ahí la Llevas».
 * It shows when connecting found nothing, or to add another one. [present] are already in the tree; [back] returns to it
 * (null = there is none).
 */
@Composable
fun PathQuestion(present: List<RunSource>, pick: (RunSource) -> Unit, back: (() -> Unit)?, alone: () -> Unit) {
    var more by rememberSaveable { mutableStateOf(false) }
    val adding = present.isNotEmpty()
    if (back != null) BackLink(back)
    Text(
        stringResource(if (adding) R.string.path_q_more_title else R.string.path_q_title),
        color = Paleta.tinta, fontSize = 27.sp, lineHeight = 31.sp, fontWeight = FontWeight.Bold,
    )
    BodyText(stringResource(if (adding) R.string.path_q_more_text else R.string.path_q_text))
    @Composable
    fun options(sources: List<RunSource>) = Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (s in sources) Option(s, s in present, pick)
    }
    Heading(R.string.path_q_apps)
    options(RunSource.PHONE_APPS)
    Heading(R.string.path_q_watches)
    options(RunSource.MAIN_WATCHES)
    FoldRow(stringResource(R.string.path_q_more), more, Paleta.acento) { more = !more }
    if (more) options(RunSource.OTHER_WATCHES)
    if (!adding) OnlyUsLink(alone)
}

/** «I only run with Ahí la Llevas», the quiet way out. */
@Composable
fun OnlyUsLink(alone: () -> Unit) = TextButton(onClick = alone, Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
    Text(stringResource(R.string.path_q_alone), color = Paleta.tinta2, fontSize = 15.sp, textDecoration = TextDecoration.Underline)
}

/** Every source of the tree with its word, behind «+N». */
@Composable
fun SourceListScreen(tree: TreeView, choose: (RunSource) -> Unit, back: () -> Unit) {
    val context = LocalContext.current
    BackLink(back)
    Text(stringResource(R.string.path_list_t), color = Paleta.tinta, fontSize = 27.sp, lineHeight = 31.sp, fontWeight = FontWeight.Bold)
    BodyText(stringResource(R.string.path_list_l))
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        for (view in tree.views) {
            val word = tree.look.words.getValue(view.source)
            val tone = when (toneOf(word)) {
                WordTone.GOOD -> Paleta.bien
                WordTone.BAD -> Paleta.error
                WordTone.QUIET -> Paleta.tinta2
            }
            SourceRow(view.source, capitalized(view.source.label(context)), wordText(context, view, word), tone) { choose(view.source) }
        }
    }
}

@Composable
private fun BackLink(back: () -> Unit) = TextButton(onClick = back, contentPadding = PaddingValues(0.dp)) {
    Text(stringResource(R.string.path_back), color = Paleta.acento, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
}

@Composable
private fun Heading(text: Int) = Text(stringResource(text), color = Paleta.tinta2, fontSize = 14.sp, fontWeight = FontWeight.Medium)

@Composable
private fun Option(source: RunSource, there: Boolean, pick: (RunSource) -> Unit) = SourceRow(
    source, stringResource(source.listName()),
    // An Apple Watch only pairs with an iPhone.
    note = if (there) stringResource(R.string.path_q_there) else if (source == RunSource.APPLE) stringResource(R.string.path_q_iphone_only) else null,
    noteColor = if (there) Paleta.bien else Paleta.tinta2, enabled = !there,
) { pick(source) }

/** A source to tap: its icon, its name and a small note under it. */
@Composable
private fun SourceRow(source: RunSource, name: String, note: String?, noteColor: Color, enabled: Boolean = true, onClick: () -> Unit) = Row(
    Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Paleta.superficie).clickable(enabled, onClick = onClick)
        .heightIn(min = 60.dp).padding(horizontal = 14.dp, vertical = 8.dp),
    horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.CenterVertically,
) {
    val color = Paleta.acento
    Canvas(Modifier.size(30.dp)) { sourceIcon(source, color) }
    Column(Modifier.weight(1f)) {
        Text(name, color = Paleta.tinta, fontSize = 17.sp, fontWeight = FontWeight.Medium)
        if (note != null) Text(note, color = noteColor, fontSize = 13.sp)
    }
}
