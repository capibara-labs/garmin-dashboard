package com.ahilallevas.app.sources

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta

/* The pieces the connect screens share. */

@Composable
fun BodyText(text: String) = Text(text, color = Paleta.tinta2, fontSize = 15.sp, lineHeight = 21.sp)

@Composable
fun MainButton(text: String, enabled: Boolean = true, onClick: () -> Unit) = Button(
    onClick = onClick,
    enabled = enabled,
    modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
    shape = RoundedCornerShape(16.dp),
    colors = ButtonDefaults.buttonColors(containerColor = Paleta.acento, contentColor = Paleta.sobreAcento),
) { Text(text, fontSize = 16.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center) }

/** The quiet second action under the main button. */
@Composable
fun LinkButton(text: String, onClick: () -> Unit) = TextButton(onClick = onClick, Modifier.fillMaxWidth().heightIn(min = 46.dp)) {
    Text(text, color = Paleta.acento, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, textAlign = TextAlign.Center)
}

@Composable
fun Panel(content: @Composable () -> Unit) = Column(
    Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Paleta.superficie).padding(16.dp),
    verticalArrangement = Arrangement.spacedBy(10.dp),
) { content() }

/** A row that opens and closes what is under it. */
@Composable
fun FoldRow(text: String, open: Boolean, color: Color = Paleta.tinta, onClick: () -> Unit) = Row(
    Modifier.fillMaxWidth().clickable(onClick = onClick).heightIn(min = 48.dp).padding(horizontal = 4.dp),
    horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically,
) {
    Text(text, Modifier.weight(1f), color = color, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
    Text(if (open) "−" else "+", color = Paleta.acento, fontSize = 20.sp)
}
