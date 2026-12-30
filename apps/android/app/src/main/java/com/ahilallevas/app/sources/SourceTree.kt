package com.ahilallevas.app.sources

/*
 * The tree of several sources (docs/PLAN_ARBOL.md section 3). Pure; the authority is apps/shared/connection_tree.json,
 * shared with iOS.
 */

/** One source as the tree sees it; [minutes] is the age of its newest arrived run (null = none). */
data class TreeSource(val source: RunSource, val case: PathCase, val first: LinkLook, val second: LinkLook, val minutes: Long? = null) {
    /** Its runs get to the server as far as anyone knows: a run stuck on the way is not good. */
    val isGood: Boolean get() = first.isGreen && second != LinkLook.BROKEN
}

/** The word under each source. */
enum class SourceWord { CONNECTED, ON_THE_WAY, LOOKING, PAUSED, TO_CONNECT, STUCK, ARRIVES, OLD, CUT, RUN }

val LinkLook.isGreen: Boolean get() = this == LinkLook.OK || this == LinkLook.LIVE

/**
 * [visible] get a column; [more] do not fit, and [hiddenPending] says one of those is not good. [trunk] is the one link
 * Health -> Ahí la Llevas.
 */
data class TreeLook(
    val visible: List<RunSource>,
    val more: Int,
    val hiddenPending: Boolean,
    val trunk: LinkLook,
    val words: Map<RunSource, SourceWord>,
)

object SourceTree {
    const val MAX_SHOWN = 3

    private val TO_CONNECT = setOf(
        PathCase.STEP1, PathCase.STEP2, PathCase.CONNECT_FAILED, PathCase.PERMISSION_DENIED, PathCase.PERMISSION_DISTANCE,
        PathCase.CHOOSE, PathCase.CONNECT_HEALTH, PathCase.HEALTH_UNSUPPORTED, PathCase.HEALTH_MISSING,
    )

    fun word(s: TreeSource): SourceWord = when {
        s.case == PathCase.OLD -> SourceWord.OLD
        s.case == PathCase.READY -> SourceWord.CONNECTED
        s.case == PathCase.ON_THE_WAY -> SourceWord.ON_THE_WAY
        s.case == PathCase.CHECKING -> SourceWord.LOOKING
        // It arrived before: signing out or disconnecting stopped the reading for all of them.
        s.case == PathCase.STEP2 && s.minutes != null -> SourceWord.PAUSED
        s.case in TO_CONNECT -> SourceWord.TO_CONNECT
        s.first.isGreen && s.second == LinkLook.BROKEN -> SourceWord.STUCK
        s.first.isGreen -> SourceWord.ARRIVES
        s.first == LinkLook.BROKEN -> SourceWord.CUT
        else -> SourceWord.RUN
    }

    /** [sources] in the order of the tree; [focused] is one of them (else the first one counts as focused). */
    fun of(sources: List<TreeSource>, focused: RunSource?): TreeLook {
        val ids = sources.map { it.source }
        // An old one is neither good nor something left to do.
        val pending = sources.filterNot { it.isGood || it.case == PathCase.OLD }.map { it.source }
        val chosen = sources.find { it.source == focused } ?: sources.firstOrNull()
        var visible = ids
        if (ids.size > MAX_SHOWN && chosen != null) {
            var other = chosen.source
            if (other == ids[0]) other = pending.firstOrNull { it != ids[0] } ?: ids[1]
            visible = listOf(ids[0], other)
        }
        var trunk = chosen?.second ?: LinkLook.OFF
        if (trunk == LinkLook.OFF || trunk == LinkLook.ASSUMED) {
            val seen = sources.map { it.second }.filter { it.isGreen }
            if (seen.isNotEmpty()) trunk = if (LinkLook.LIVE in seen) LinkLook.LIVE else LinkLook.OK
        }
        return TreeLook(
            visible, ids.size - visible.size, pending.any { it !in visible }, trunk, sources.associate { it.source to word(it) },
        )
    }
}
