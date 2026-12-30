package com.ahilallevas.app.sources

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R

/**
 * «What do you run with?»: the two phone apps, the three watches, the rest folded, and «only with Ahí la Llevas».
 * [stillOn] = this phone is already connected and only the choice is missing.
 */
@Composable
fun PathQuestion(reconnect: Boolean, stillOn: Boolean, pick: (RunSource) -> Unit, alone: () -> Unit) {
    var more by rememberSaveable { mutableStateOf(false) }
    Text(
        stringResource(if (reconnect) R.string.fuentes_otra_vez_t else R.string.path_q_title),
        color = Paleta.tinta, fontSize = 27.sp, lineHeight = 31.sp, fontWeight = FontWeight.Bold,
    )
    BodyText(
        stringResource(
            when {
                stillOn -> R.string.path_q_still_on
                reconnect -> R.string.fuentes_otra_vez_texto
                else -> R.string.path_q_text
            },
        ),
    )
    Heading(R.string.path_q_apps)
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { for (s in RunSource.PHONE_APPS) Option(s, pick) }
    Heading(R.string.path_q_watches)
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { for (s in RunSource.MAIN_WATCHES) Option(s, pick) }
    FoldRow(stringResource(R.string.path_q_more), more, Paleta.acento) { more = !more }
    if (more) Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { for (s in RunSource.OTHER_WATCHES) Option(s, pick) }
    TextButton(onClick = alone, Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
        Text(stringResource(R.string.path_q_alone), color = Paleta.tinta2, fontSize = 15.sp, textDecoration = TextDecoration.Underline)
    }
}

@Composable
private fun Heading(text: Int) = Text(stringResource(text), color = Paleta.tinta2, fontSize = 14.sp, fontWeight = FontWeight.Medium)

@Composable
private fun Option(source: RunSource, pick: (RunSource) -> Unit) = Row(
    Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Paleta.superficie).clickable { pick(source) }
        .heightIn(min = 60.dp).padding(horizontal = 14.dp, vertical = 8.dp),
    horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.CenterVertically,
) {
    val color = Paleta.acento
    Canvas(Modifier.size(30.dp)) { sourceIcon(source, color) }
    Column(Modifier.weight(1f)) {
        Text(stringResource(source.listName()), color = Paleta.tinta, fontSize = 17.sp, fontWeight = FontWeight.Medium)
        // An Apple Watch only pairs with an iPhone.
        if (source == RunSource.APPLE) Text(stringResource(R.string.path_q_iphone_only), color = Paleta.tinta2, fontSize = 13.sp)
    }
}
