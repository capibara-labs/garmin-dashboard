package com.ahilallevas.app.sources

/** What the screen shows of one source; [state] has it picked, except for the one screen before anything is found. */
data class PathView(val state: PhoneState, val facts: PathFacts, val path: ConnectionPath) {
    val source: RunSource get() = state.source!!

    /** The age of its newest run, on the server or on the phone. */
    val newestMinutes: Long? get() = listOfNotNull(facts.own?.minutes, facts.arrived?.minutes).minOrNull()

    fun inTree() = TreeSource(source, path.case, path.first, path.second, facts.arrived?.minutes)

    /** The runs are being looked for right after «I connected it», whatever is already known. */
    fun looking() = copy(path = ConnectionPath(PathCase.CHECKING, LinkLook.ASSUMED, LinkLook.ASSUMED, PathAction.NONE))

    companion object {
        fun of(state: PhoneState): PathView {
            val facts = PathGatherer.facts(state)
            return PathView(state, facts, ConnectionPath.of(facts))
        }
    }
}

/** The tree and the one of its sources that is chosen. */
data class TreeView(val views: List<PathView>, val focused: PathView, val look: TreeLook) {
    /** Nothing is being read (signed out or disconnected) and something had arrived: one tap brings them all back. */
    val paused: Boolean
        get() = !focused.state.connected && focused.path.case == PathCase.STEP2 && SourceWord.PAUSED in look.words.values

    /** «garmin:arrived» per source, for the report. */
    val codes: List<String> get() = views.map { "${it.source.id}:${it.path.case.id}" }

    fun view(source: RunSource): PathView = views.first { it.source == source }

    companion object {
        /** [focused] = the stored choice; the first one stands in when it is not in the tree. Null = the tree is empty. */
        fun of(views: List<PathView>, focused: RunSource?): TreeView? {
            val chosen = views.find { it.source == focused } ?: views.firstOrNull() ?: return null
            return TreeView(views, chosen, SourceTree.of(views.map { it.inTree() }, chosen.source))
        }
    }
}
