package com.ahilallevas.app.sources

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.lifecycle.lifecycleScope
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.SalidaActivity
import com.ahilallevas.app.TemaApp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant

/** What the screen shows of the stored sync state (read from [PrefsSyncStore]). */
data class ConnectSnapshot(
    val connectedAt: Instant?,
    val lastSuccess: Instant?,
    val lastError: String?,
    val origins: List<String>,
) {
    companion object {
        fun of(store: SyncStore) = ConnectSnapshot(
            store.connectedAt,
            listOfNotNull(store.lastSuccess, store.sleepLastSuccess).maxOrNull(),
            store.lastError ?: store.sleepError,
            store.origins,
        )
    }
}

/**
 * «Connect» (docs/PLAN_CONECTAR.md): what you run with, the picture of the path with where it stands, and under «More options»
 * the permissions and the tools. Opened by `AhiApp.conectarReloj()` and by the first-start offer ([EXTRA_OFFER]).
 */
class ConnectActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    private val sync by lazy { PrefsSyncStore(applicationContext) }
    private val memory by lazy { PathReader.store(applicationContext) }

    private var offer = false
    /** Signing out dropped a working connection: the offer asks to connect it again. */
    private var reconnect = false

    /** «What do you run with?» is on screen. */
    private var asking by mutableStateOf(false)
    /** The list of every source, behind «+N». */
    private var listing by mutableStateOf(false)
    private var tree by mutableStateOf<TreeView?>(null)
    /** What shows while the tree is empty: connect Health, looking, or the question. */
    private var empty by mutableStateOf<PathView?>(null)
    /** The tree has just filled itself: it says what was found, until the person touches it. */
    private var found by mutableStateOf(false)
    /** The server answered (or failed to) once. Until then the question waits: it may not be needed. */
    private var serverAsked = false
    /** A source that does not work on this phone, picked while others are in the tree: shown by itself. */
    private var alone by mutableStateOf<RunSource?>(null)
    /** Its runs are being looked for, right after «I connected it». */
    private var looking by mutableStateOf<RunSource?>(null)
    private var connected by mutableStateOf(false)
    private var connecting by mutableStateOf(false)
    /** Null until Health Connect answered. */
    private var granted by mutableStateOf<Set<String>?>(null)
    private var testRead by mutableStateOf<TestRead?>(null)
    private var snapshot by mutableStateOf(ConnectSnapshot(null, null, null, emptyList()))
    private var more by mutableStateOf(false)
    private var checking by mutableStateOf(false)
    /** What the last «Test my connection» found, link by link (null = not run since the last change). */
    private var result by mutableStateOf<ConnectionCheck?>(null)

    private var serverAnswer: ServerAnswer? = null
    /** The sources the report got an answer about: only what the server said counts as arrived for them. */
    private val answered = mutableSetOf<RunSource>()
    private var allAnswered = false
    /** The report of this visit to the screen was sent. */
    private var visitSent = false
    private var seenSuccess: Instant? = null
    private var readJob: Job? = null
    /** What the pending permission request asked for, and whether it was everything. */
    private var asked: Set<String> = emptySet()
    private var askedAll = false

    private val requestPermissions =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { result -> onPermissions(result) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TemaApp.cargar(this)
        TemaApp.barras(this)
        offer = intent.getBooleanExtra(EXTRA_OFFER, false)
        reconnect = sync.wasConnected
        if (memory.source == null) {
            PathEntry.inferred(sync.connected, sync.origins)?.let {
                memory.add(it)
                memory.focus(it)
            }
        }
        found = memory.source == null
        // Connecting again: the apps' own steps were done the first time.
        if (reconnect) for (source in memory.added) memory.claim(source, Instant.now())
        if (offer) sync.offered = true   // an offer is shown once, whatever the person does
        setContent { BarrasDelTema(this); Screen() }
    }

    override fun onResume() {
        super.onResume()
        visitSent = false
        if (Sources.isConnected(this)) Sources.onAppOpen(this, report = false)
        refresh()   // coming back from the chosen app, Health Connect or the Play Store
    }

    /** Reads everything again: permissions, the test read and what the server says. */
    private fun refresh() {
        readJob?.cancel()
        snapshot = ConnectSnapshot.of(sync)
        Sources.reportPermissions(this)   // also after every permission request and on return from Health Connect
        readJob = lifecycleScope.launch {
            read()
            report()
        }
    }

    private suspend fun read() {
        val now = PathReader.granted(applicationContext)
        granted = now
        update()
        testRead = withContext(Dispatchers.IO) { PathReader.testRead(applicationContext, now, readFor()) }
        update()
        reportSeen()
        if (Sources.isConnected(this)) serverAnswer = withContext(Dispatchers.IO) { Sources.serverState(applicationContext) }
        update()
    }

    /** The sources the one test read answers for. */
    private fun readFor(): List<RunSource> = (memory.added + listOfNotNull(memory.source, alone)).distinct()

    private fun isAnswered(source: RunSource) = allAnswered || source in answered

    /** The tree from what is known now. */
    private fun update() {
        connected = Sources.isConnected(this)
        val now = granted ?: return
        val views = PathReader.states(applicationContext, now, testRead, serverAnswer, ::isAnswered, alone)
            .map { PathView.of(it) }
            .map { if (it.source == looking) it.looking() else it }
        tree = TreeView.of(views, memory.source)
        empty = if (tree != null) null else emptyView(now)
    }

    private fun emptyView(now: Set<String>): PathView {
        val view = PathView.of(PathReader.state(applicationContext, null, true, now, testRead, serverAnswer, false))
        // Not the question yet: the server may still know what arrived before.
        return if (view.path.case == PathCase.CHOOSE && !serverAsked) view.looking() else view
    }

    /**
     * Tells the server where each path stands: its changes, the first look of this visit at the chosen one (the answer says
     * what arrived), or [asked] by a button. It only needs the session, so it also goes while disconnected.
     */
    private fun report(asked: ReportReason? = null) {
        if (checking && asked == null) return
        val now = tree ?: return reportNothing()
        val due = now.views.mapNotNull { view ->
            if (view.path.case == PathCase.CHECKING) return@mapNotNull null
            val chosen = view.source == now.focused.source
            val signature = ConnectionReporter.signature(view.source, view.path)
            val reason = asked.takeIf { chosen }
                ?: ReportReason.CHANGE.takeIf { signature != memory.reported(view.source) }
                ?: ReportReason.OPEN.takeIf { chosen && !visitSent }
                ?: return@mapNotNull null
            if (chosen) visitSent = true
            memory.setReported(view.source, signature)
            view to reason
        }
        if (due.isEmpty()) return
        lifecycleScope.launch {
            var sent = false
            for ((view, reason) in due) sent = send(view.state, reason, now.codes) || sent
            if (!sent) return@launch
            update()
            report()   // what arrived can change the cases, and add sources
        }
    }

    /** With nothing in the tree yet, the server may still know what arrived before (another phone, a sign out). */
    private fun reportNothing() {
        val now = granted ?: return
        if (visitSent) return
        val state = PathReader.state(applicationContext, null, true, now, testRead, serverAnswer, false)
        if (ConnectionPath.of(PathGatherer.facts(state)).case == PathCase.CHECKING) return
        visitSent = true
        lifecycleScope.launch {
            val sent = send(state, ReportReason.OPEN, emptyList())
            update()
            if (sent) report()
        }
    }

    private suspend fun send(state: PhoneState, reason: ReportReason, codes: List<String>): Boolean {
        val answer = ConnectionReporter.send(applicationContext, state, reason, codes)
        serverAsked = true
        val reply = answer as? ReportReply.Sent ?: return false
        state.source?.let { answered += it }
        if (reply.fuentes != null) allAnswered = true
        return true
    }

    private var toldSeen = false

    /** Tells the server once per visit that the watch is there, so the person can leave the old GitHub way. */
    private suspend fun reportSeen() {
        val now = tree ?: return
        val watch = (listOf(now.focused) + now.views).firstOrNull { it.source.isWatch }?.source ?: return
        if (toldSeen || !Sources.isConnected(this)) return
        val read = testRead.takeIf { Kind.SESSION.permission in granted.orEmpty() }
        if (!WatchSetup.done(WatchSetup.verdict(watch, sync.origins, read))) return
        toldSeen = withContext(Dispatchers.IO) { Sources.reportWatchSeen(applicationContext) }
        if (toldSeen) DataRefresh.pending()
    }

    private fun ask(missing: Set<String>, all: Boolean) {
        testRead = null   // what is about to be granted has not been read yet
        result = null
        asked = missing
        askedAll = all
        requestPermissions.launch(missing)
    }

    /** The result only covers what was asked: read the real set again, then connect or sync with whatever is there. */
    private fun onPermissions(result: Set<String>) {
        lifecycleScope.launch {
            val now = PathReader.granted(applicationContext) + result
            granted = now
            if (Kind.SESSION.permission in now) memory.refused = false
            else if (Kind.SESSION.permission in asked) memory.refused = true
            val nothingGiven = ConnectModel.shouldOpenSettings(asked, result)
            if (Sources.isConnected(this@ConnectActivity)) {
                if (nothingGiven) openHealthConnectSettings() else Sources.onAppOpen(this@ConnectActivity, report = false)
            } else if (ConnectModel.shouldConnect(now)) {
                connect()
            } else if (nothingGiven && !askedAll) {
                openHealthConnectSettings()
            }
            refresh()
        }
    }

    /** The main button of «give permission»: what is missing for the runs, or just the connection when it is all there. */
    private fun allow() {
        val now = granted.orEmpty()
        val missingForRuns = Kind.SESSION.permission !in now || Kind.DISTANCE.permission !in now
        if (missingForRuns || connected) ask(Permissions.ALL - now, all = true) else connect()
    }

    private fun connect() {
        if (connecting) return
        connecting = true
        result = null
        lifecycleScope.launch {
            val answer = withContext(Dispatchers.IO) { Sources.connectAnswer(applicationContext) }
            serverAnswer = answer.takeIf { it != ServerAnswer.OK }
            connecting = false
            if (answer == ServerAnswer.OK) {
                DataRefresh.pending()
                found = true
                visitSent = false
                testRead = null   // looking again, now as a connected phone
            }
            refresh()
        }
    }

    /** The server no longer takes this phone's key: a new one, keeping everything else. */
    private fun renew() {
        if (!connected) return connect()
        if (connecting) return
        connecting = true
        lifecycleScope.launch {
            val answer = withContext(Dispatchers.IO) { Sources.renewKey(applicationContext) }
            connecting = false
            serverAnswer = answer
            if (answer == ServerAnswer.REJECTED) return@launch finish()   // the session ended: the app asks to sign in
            refresh()
        }
    }

    private fun openPlayStore() {
        val id = HEALTH_CONNECT_PACKAGE
        val market = Uri.parse("market://details?id=$id&url=healthconnect%3A%2F%2Fonboarding")
        val web = Uri.parse("https://play.google.com/store/apps/details?id=$id")
        for (uri in listOf(market, web)) {
            try { startActivity(Intent(Intent.ACTION_VIEW, uri)); return } catch (e: ActivityNotFoundException) { /* next */ }
        }
    }

    /** Health Connect's page for this app (permissions, incl. «read in the background»); the general settings if that page is missing. */
    private fun openHealthConnectSettings() {
        val manage = Intent(
            if (Build.VERSION.SDK_INT >= 34) "android.health.connect.action.MANAGE_HEALTH_PERMISSIONS" else "androidx.health.ACTION_MANAGE_HEALTH_PERMISSIONS",
        ).putExtra(Intent.EXTRA_PACKAGE_NAME, packageName)
        for (i in listOf(manage, Intent(HealthConnectClient.ACTION_HEALTH_CONNECT_SETTINGS))) {
            try { startActivity(i); return } catch (e: ActivityNotFoundException) { /* next */ }
        }
    }

    private fun openApp() {
        val app = tree?.focused?.source?.pkg?.let { packageManager.getLaunchIntentForPackage(it) }
        if (app != null) startActivity(app) else openHealthConnectSettings()
    }

    /** Another source of the tree: nothing is read again. */
    private fun choose(chosen: RunSource) {
        memory.focus(chosen)
        found = false
        listing = false
        result = null
        visitSent = false
        update()
        report()
    }

    /** From «What do you run with?»: it joins the tree and is the chosen one. */
    private fun pick(picked: RunSource) {
        found = false
        asking = false
        more = false
        result = null
        alone = null
        if (picked.worksOn(PathPlatform.ANDROID)) {
            memory.add(picked)
            memory.focus(picked)
        } else if (tree?.views?.any { it.source.worksOn(PathPlatform.ANDROID) } == true) {
            alone = picked
        } else {
            memory.focus(picked)
        }
        visitSent = false
        update()
        refresh()
    }

    private fun askWith() {
        found = false
        alone = null
        listing = false
        asking = true
        update()
    }

    private fun back() {
        asking = false
        listing = false
    }

    /** «Take it out of the picture»: only one added by hand that never arrived. Nothing is disconnected. */
    private fun remove(source: RunSource) {
        memory.remove(source, Instant.now())
        if (memory.source == source) memory.source = memory.added.firstOrNull()
        more = false
        result = null
        update()
        report()
    }

    /** The person says the app's own step is done: it shows that we are looking, at least for a second. */
    private fun did() {
        val source = tree?.focused?.source ?: return
        memory.claim(source, Instant.now())
        found = false
        looking = source
        update()
        val started = System.currentTimeMillis()
        readJob?.cancel()
        readJob = lifecycleScope.launch {
            try {
                read()
                delay(LOOKING_MS - (System.currentTimeMillis() - started))
            } finally {
                looking = null
            }
            update()
            report()
        }
    }

    private fun ran() {
        val view = tree?.focused ?: return
        // Kept before reading again: only a run newer than these ends «I ran».
        memory.ran(view.source, Instant.now(), PathGatherer.newestKnown(view.state))
        check(ReportReason.RAN)
    }

    /** Syncs and reads again on the person's request; [reason] is what the report says when a button asks for one. */
    private fun check(reason: ReportReason? = null) {
        if (checking) return
        checking = true
        visitSent = false
        val started = Instant.now()
        if (connected) Sources.onAppOpen(this, report = false)
        readJob?.cancel()
        readJob = lifecycleScope.launch {
            // The sync runs apart: wait until it finishes (at most 8 s), so the result is about now and not about the run before.
            var waits = 0
            while (sync.connected && waits++ < 16 && sync.lastSuccess?.isBefore(started) != false) delay(500)
            read()
            snapshot = ConnectSnapshot.of(sync)
            val session = testRead.takeIf { Kind.SESSION.permission in granted.orEmpty() }
            result = ConnectionCheck.of(connected, tree?.focused?.source, session, serverAnswer, snapshot.origins)
            checking = false
            report(reason)
        }
    }

    private fun disconnect() {
        val key = Sources.currentKey(this)
        Sources.disconnect(this)
        result = null
        serverAnswer = null
        refresh()
        val c = applicationContext
        lifecycleScope.launch { withContext(Dispatchers.IO) { Sources.revokeKey(c, key) } }   // best effort
    }

    /** «Listo, ir a la app». */
    private fun done() {
        DataRefresh.pending()
        finish()
    }

    private fun main(now: PathView) {
        when (now.path.action) {
            PathAction.PICK, PathAction.CHANGE_SOURCE -> askWith()
            PathAction.RUN_WITH_US -> {
                startActivity(SalidaActivity.intentAbrir(this))
                finish()
            }
            PathAction.INSTALL_HEALTH -> openPlayStore()
            PathAction.OPEN_APP -> did()
            PathAction.GIVE_PERMISSION -> allow()
            PathAction.RETRY -> if (connected) check() else connect()
            PathAction.HEALTH_SETTINGS -> openHealthConnectSettings()
            PathAction.STEPS -> when {
                now.path.case == PathCase.RUN_WITHOUT_DISTANCE -> openHealthConnectSettings()
                now.path.case == PathCase.DISTANCE_ONLY && now.source.pkg != null -> openApp()
                else -> check()
            }
            PathAction.RECONNECT -> renew()
            PathAction.GIVE_BACKGROUND -> ask(setOf(Permissions.BACKGROUND), all = false)
            PathAction.NONE -> when (now.path.case) {
                PathCase.ARRIVED, PathCase.ARRIVED_NOT_COUNTED, PathCase.OLD, PathCase.READY, PathCase.WAITING,
                PathCase.WAITING_UNCONFIRMED -> done()
                else -> check()
            }
        }
    }

    @Composable
    private fun Screen() {
        // The sync runs in the background: every few seconds look at what is stored.
        LaunchedEffect(Unit) {
            seenSuccess = sync.lastSuccess
            while (true) {
                delay(5_000)
                snapshot = ConnectSnapshot.of(sync)
                if (sync.lastSuccess != seenSuccess && !checking) {   // a sync finished: there may be something new
                    seenSuccess = sync.lastSuccess
                    visitSent = false
                    refresh()
                } else {
                    update()
                    report()
                }
            }
        }
        val screen = when {
            asking -> ConnectScreen.QUESTION
            tree == null -> if (empty?.path?.case == PathCase.CHOOSE) ConnectScreen.QUESTION else ConnectScreen.EMPTY
            listing -> ConnectScreen.LIST
            else -> ConnectScreen.TREE
        }
        val scroll = key(screen) { rememberScrollState() }
        ConnectPage(scroll) {
            when (screen) {
                ConnectScreen.QUESTION -> Question()
                ConnectScreen.EMPTY -> empty?.let { Empty(it) }
                ConnectScreen.LIST -> tree?.let { now ->
                    BackHandler { back() }
                    SourceListScreen(now, ::choose, ::back)
                }
                ConnectScreen.TREE -> tree?.let { Tree(it) }
            }
        }
    }

    @Composable
    private fun Question() {
        val present = tree?.views?.map { it.source }.orEmpty().filter { it.worksOn(PathPlatform.ANDROID) }
        val hasTree = tree != null
        if (hasTree) BackHandler { back() }
        PathQuestion(present, ::pick, back = if (hasTree) ::back else null, alone = ::onlyUs)
    }

    /** «I only run with Ahí la Llevas». */
    private fun onlyUs() {
        if (ConnectModel.noWatch(sync)) finish()
    }

    @Composable
    private fun Empty(view: PathView) {
        EmptyScreen(view) { main(view) }
        if (offer) OnlyUsLink(::onlyUs)
    }

    @Composable
    private fun Tree(now: TreeView) {
        val focused = now.focused.source
        // One added by hand with no run anywhere, or one not used for long: neither disconnects anything.
        val removable = focused.takeIf {
            val noRuns = now.focused.facts.own == null && now.focused.facts.arrived == null &&
                sync.runOrigins.none { o -> SourceList.detected(o) == it }
            now.focused.path.case == PathCase.OLD || (it in memory.added && noRuns)
        }
        PathBody(
            now, found, offer, more, onMore = { more = !more }, close = { finish() },
            actions = PathActions(
                choose = ::choose,
                list = { listing = true },
                add = ::askWith,
                main = { main(now.focused) },
                ran = ::ran,
                openApp = ::openApp,
            ),
        ) {
            MoreOptions(
                focused.label(this), focused.appSteps(),
                MoreState(connected, connecting, granted.orEmpty(), testRead, snapshot, result, checking),
                MoreActions(
                    check = { check(ReportReason.TEST) },
                    ask = ::ask,
                    connect = ::connect,
                    openSettings = ::openHealthConnectSettings,
                    disconnect = ::disconnect,
                    remove = removable?.let { source -> { remove(source) } },
                ),
            )
        }
    }

    private enum class ConnectScreen { QUESTION, EMPTY, LIST, TREE }

    companion object {
        const val EXTRA_OFFER = "offer"
        /** «Looking for runs of X» stays at least this long. */
        private const val LOOKING_MS = 1_000L
        const val HEALTH_CONNECT_PACKAGE = "com.google.android.apps.healthdata"

        fun intent(context: Context, offer: Boolean = false): Intent =
            Intent(context, ConnectActivity::class.java).putExtra(EXTRA_OFFER, offer)
    }
}
