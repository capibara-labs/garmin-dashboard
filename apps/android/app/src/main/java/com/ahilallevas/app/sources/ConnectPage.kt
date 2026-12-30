package com.ahilallevas.app.sources

import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R

/* The layout of the connect screen, apart from the activity so the debug gallery shows exactly the same. */

@Composable
fun ConnectPage(scroll: ScrollState, content: @Composable ColumnScope.() -> Unit) = Column(
    Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(scroll).padding(horizontal = 20.dp, vertical = 16.dp),
    verticalArrangement = Arrangement.spacedBy(12.dp),
    content = content,
)

/** The tree and its buttons, then «More options» and, on the first start, the way out. */
@Composable
fun PathBody(
    tree: TreeView,
    found: Boolean,
    offer: Boolean,
    more: Boolean,
    onMore: () -> Unit,
    close: () -> Unit,
    actions: PathActions,
    moreOptions: @Composable () -> Unit,
) {
    PathScreen(tree, found, actions)
    // Without Health Connect there is nothing to ask for or test.
    if (tree.focused.state.health == PathHealth.OK) {
        HorizontalDivider(color = Paleta.linea)
        FoldRow(stringResource(R.string.path_more), more, Paleta.tinta2, onMore)
        if (more) moreOptions()
    }
    if (offer) {
        TextButton(onClick = close, Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
            Text(
                stringResource(if (tree.focused.path.case.isGood) R.string.fuentes_seguir else R.string.fuentes_ahora_no),
                color = Paleta.tinta2, fontSize = 15.sp,
            )
        }
    }
}
