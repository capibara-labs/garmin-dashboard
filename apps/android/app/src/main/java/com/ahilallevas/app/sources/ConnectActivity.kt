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
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.lifecycle.lifecycleScope
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R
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

    private var source by mutableStateOf<RunSource?>(null)
    /** «What do you run with?» is on screen. */
    private var asking by mutableStateOf(false)
    private var view by mutableStateOf<PathView?>(null)
    private var connected by mutableStateOf(false)
    private var connecting by mutableStateOf(false)
    /** Null until Health Connect answered. */
    private var granted by mutableStateOf<Set<String>?>(null)
    private var testRead by mutableStateOf<TestRead?>(null)
    private var snapshot by mutableStateOf(ConnectSnapshot(null, null, null, emptyList()))
    /** The person asked for the steps on this case. */
    private var stepsAsked by mutableStateOf(false)
    private var more by mutableStateOf(false)
    private var checking by mutableStateOf(false)
    /** What the last «Test my connection» found, link by link (null = not run since the last change). */
    private var result by mutableStateOf<ConnectionCheck?>(null)

    private var serverAnswer: ServerAnswer? = null
    /** The report got an answer: only what the server said counts as arrived. */
    private var serverAnswered = false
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
        source = memory.source ?: PathEntry.inferred(sync.connected, sync.origins)?.also { memory.source = it }
        asking = PathEntry.startsOnQuestion(offer, reconnect, source)
        // Connecting again: the app's own step was done the first time.
        if (offer && reconnect) source?.let { memory.claim(it, Instant.now()) }
        if (offer) sync.offered = true   // an offer is shown once, whatever the person does
        setContent { BarrasDelTema(this); Screen() }
    }

    override fun onResume() {
        super.onResume()
        visitSent = false
        if (Sources.isConnected(this)) Sources.onAppOpen(this)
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
        testRead = withContext(Dispatchers.IO) { PathReader.testRead(applicationContext, now, source) }
        update()
        reportSeen()
        if (Sources.isConnected(this)) serverAnswer = withContext(Dispatchers.IO) { Sources.serverState(applicationContext) }
        update()
    }

    /** The picture from what is known now. */
    private fun update() {
        connected = Sources.isConnected(this)
        val now = granted ?: return
        if (source == null) return
        view = PathView.of(PathReader.state(applicationContext, now, testRead, serverAnswer, serverAnswered))
    }

    /**
     * Tells the server where the path stands: a change, the first look of this visit (the answer says what arrived), or
     * [asked] by a button.
     */
    private fun report(asked: ReportReason? = null) {
        val now = view ?: return
        if (now.path.case == PathCase.CHECKING || (checking && asked == null)) return
        val signature = ConnectionReporter.signature(source, now.path)
        val reason = asked
            ?: ReportReason.CHANGE.takeIf { signature != memory.reported }
            ?: ReportReason.OPEN.takeIf { !visitSent }
            ?: return
        visitSent = true
        memory.reported = signature
        lifecycleScope.launch {
            if (ConnectionReporter.send(applicationContext, now.state, reason) is ReportReply.Sent) {
                serverAnswered = true
                update()
                report()   // what arrived can change the case
            }
        }
    }

    private var toldSeen = false

    /** Tells the server once per visit that the watch is there, so the person can leave the old GitHub way. */
    private suspend fun reportSeen() {
        val watch = source?.takeIf { it.isWatch } ?: return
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
                if (nothingGiven) openHealthConnectSettings() else Sources.onAppOpen(this@ConnectActivity)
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
            if (answer == ServerAnswer.OK) DataRefresh.pending()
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
        val app = source?.pkg?.let { packageManager.getLaunchIntentForPackage(it) }
        if (app != null) startActivity(app) else openHealthConnectSettings()
    }

    private fun pick(picked: RunSource) {
        source = picked
        memory.source = picked
        asking = false
        stepsAsked = false
        more = false
        result = null
        testRead = null
        view = null
        serverAnswered = false
        visitSent = false
        refresh()
    }

    /** The person says the app's own step is done. */
    private fun did() {
        source?.let { memory.claim(it, Instant.now()) }
        update()
        report()
    }

    private fun ran() {
        // Kept before reading again: only a run newer than these ends «I ran».
        memory.ran(Instant.now(), view?.let { PathGatherer.newestKnown(it.state) })
        check(ReportReason.RAN)
    }

    /** Syncs and reads again on the person's request; [reason] is what the report says when a button asks for one. */
    private fun check(reason: ReportReason? = null) {
        if (checking) return
        checking = true
        visitSent = false
        val started = Instant.now()
        if (connected) Sources.onAppOpen(this)
        readJob?.cancel()
        readJob = lifecycleScope.launch {
            // The sync runs apart: wait until it finishes (at most 8 s), so the result is about now and not about the run before.
            var waits = 0
            while (sync.connected && waits++ < 16 && sync.lastSuccess?.isBefore(started) != false) delay(500)
            read()
            snapshot = ConnectSnapshot.of(sync)
            val session = testRead.takeIf { Kind.SESSION.permission in granted.orEmpty() }
            result = ConnectionCheck.of(connected, source, session, serverAnswer, snapshot.origins)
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

    private fun main(now: PathView) {
        when (now.path.action) {
            PathAction.PICK, PathAction.CHANGE_SOURCE -> {
                val other = now.otherSource.takeIf { now.path.case == PathCase.OTHER_APP }
                if (other != null) pick(other) else asking = true
            }
            PathAction.RUN_WITH_US -> {
                startActivity(SalidaActivity.intentAbrir(this))
                finish()
            }
            PathAction.INSTALL_HEALTH -> openPlayStore()
            PathAction.OPEN_APP -> if (now.source.pkg != null) openApp() else did()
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
                PathCase.ARRIVED -> {
                    DataRefresh.pending()
                    finish()
                }
                PathCase.ARRIVED_NOT_COUNTED -> finish()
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
        val question = asking || source == null
        val scroll = key(question, source) { rememberScrollState() }
        Column(
            Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(scroll).padding(horizontal = 20.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (question) Question() else view?.let { Path(it) }
        }
    }

    @Composable
    private fun Question() {
        if (source != null && !offer) BackHandler { asking = false }
        val stillOn = remember { sync.connected && memory.source == null }
        PathQuestion(reconnect, stillOn, ::pick) {
            if (ConnectModel.noWatch(sync)) finish()
        }
    }

    @Composable
    private fun Path(now: PathView) {
        if (offer) BackHandler { asking = true }
        PathScreen(
            now, offer, stepsAsked,
            PathActions(
                change = { asking = true },
                main = { main(now) },
                did = ::did,
                ran = ::ran,
                openApp = ::openApp,
                showSteps = { stepsAsked = true },
            ),
        )
        // Without Health Connect there is nothing to ask for or test.
        if (now.state.health == PathHealth.OK) {
            FoldRow(stringResource(R.string.path_more), more, Paleta.tinta2) { more = !more }
            if (more) {
                MoreOptions(
                    now.source.label(this), now.source.appSteps(),
                    MoreState(connected, connecting, granted.orEmpty(), testRead, snapshot, result, checking),
                    MoreActions(
                        check = { check(ReportReason.TEST) },
                        ask = ::ask,
                        connect = ::connect,
                        openSettings = ::openHealthConnectSettings,
                        disconnect = ::disconnect,
                    ),
                )
            }
        }
        if (offer) {
            TextButton(onClick = { finish() }, Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                Text(
                    stringResource(if (now.path.case.isGood) R.string.fuentes_seguir else R.string.fuentes_ahora_no),
                    color = Paleta.tinta2, fontSize = 15.sp,
                )
            }
        }
    }

    companion object {
        const val EXTRA_OFFER = "offer"
        const val HEALTH_CONNECT_PACKAGE = "com.google.android.apps.healthdata"

        fun intent(context: Context, offer: Boolean = false): Intent =
            Intent(context, ConnectActivity::class.java).putExtra(EXTRA_OFFER, offer)
    }
}
