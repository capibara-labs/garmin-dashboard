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
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.lifecycle.lifecycleScope
import com.ahilallevas.app.BarrasDelTema
import com.ahilallevas.app.IdiomaApp
import com.ahilallevas.app.Paleta
import com.ahilallevas.app.R
import com.ahilallevas.app.TemaApp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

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
 * «Connect your watch» (docs/PLAN_FUENTES.md, F4b): the permission checklist (one button for all, or one by one; a
 * local test read shows what arrives), and the sync status. Opened by `AhiApp.conectarReloj()` and by the
 * first-start offer ([EXTRA_OFFER]).
 */
class ConnectActivity : ComponentActivity() {
    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(IdiomaApp.envolver(newBase))

    private var availability by mutableStateOf(HcAvailability.UNAVAILABLE)
    private var connected by mutableStateOf(false)
    private var granted by mutableStateOf<Set<String>>(emptySet())
    private var snapshot by mutableStateOf(ConnectSnapshot(null, null, null, emptyList()))
    private var permissionMissing by mutableStateOf(false)
    /** First-start offer: the person said «yes, connect it» (false = the question is showing). */
    private var wantsConnect by mutableStateOf(false)
    /** Which watch, and what to turn on in its own app (first start, or from the steps button). */
    private var stage by mutableStateOf(SetupStage.PERMISSIONS)
    private var brand by mutableStateOf<WatchBrand?>(null)
    /** What arrives, judged against the watch's own app; without the workouts permission a read that finds nothing says nothing. */
    private val verdict: WatchVerdict
        get() = WatchSetup.verdict(RunSource.of(brand?.name), snapshot.origins, testRead.takeIf { Kind.SESSION.permission in granted })
    private var connecting by mutableStateOf(false)
    private var connectFailed by mutableStateOf(false)
    private var offer = false
    /** Signing out dropped a working connection: the offer asks to connect it again instead of asking whether there is a watch. */
    private var reconnect = false
    /** What the pending request asked for, and whether it was the «Give all» button. */
    private var asked: Set<String> = emptySet()
    private var askedAll = false
    /** First start: the checklist stays on screen until «Done». */
    private var reviewing by mutableStateOf(false)
    private var testRead by mutableStateOf<TestRead?>(null)
    private var readJob: Job? = null
    /** «Check now» is running, and it already ran once (the line then says it was just checked). */
    private var checking by mutableStateOf(false)
    private var checked by mutableStateOf(false)
    /** What the last «Test my connection» found, link by link (null = not run since the last change). */
    private var result by mutableStateOf<ConnectionCheck?>(null)

    private val requestPermissions =
        registerForActivityResult(PermissionController.createRequestPermissionResultContract()) { result -> onPermissions(result) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TemaApp.cargar(this)
        TemaApp.barras(this)
        offer = intent.getBooleanExtra(EXTRA_OFFER, false)
        brand = getPreferences(MODE_PRIVATE).getString(PREF_BRAND, null)?.let { name -> WatchBrand.entries.find { it.name == name } }
        reconnect = PrefsSyncStore(applicationContext).wasConnected
        if (offer) PrefsSyncStore(applicationContext).offered = true   // an offer is shown once, whatever the person does
        setContent { BarrasDelTema(this); Screen() }
    }

    override fun onResume() {
        super.onResume()
        refresh()   // coming back from Health Connect's settings or the Play Store
    }

    private fun refresh() {
        availability = HcAvailability.of(Sources.status(this))
        connected = Sources.isConnected(this)
        Sources.reportPermissions(this)   // also after every permission request and on return from Health Connect
        snapshot = ConnectSnapshot.of(PrefsSyncStore(applicationContext))
        readJob?.cancel()
        if (availability != HcAvailability.AVAILABLE) {
            granted = emptySet()
            testRead = null
            return
        }
        readJob = lifecycleScope.launch {
            granted = readGranted()
            testRead = withContext(Dispatchers.IO) {
                TestRead.run(HealthConnectSource(applicationContext), granted, Instant.now(), ZoneId.systemDefault())
            }
            reportSeen()
        }
    }

    private var reported = false

    /** Tells the server once per visit that the watch is there, so the person can leave the old GitHub way (the page asks on return). */
    private suspend fun reportSeen() {
        if (reported || !Sources.isConnected(this) || !WatchSetup.done(verdict)) return
        reported = withContext(Dispatchers.IO) { Sources.reportWatchSeen(applicationContext) }
        if (reported) DataRefresh.pending()
    }

    private suspend fun readGranted(): Set<String> = try {
        HealthConnectSource(applicationContext).granted()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        emptySet()
    }

    private fun ask(missing: Set<String>, all: Boolean = false) {
        testRead = null   // what is about to be granted has not been read yet
        result = null
        asked = missing
        askedAll = all
        connectFailed = false
        if (offer) reviewing = true
        requestPermissions.launch(missing)
    }

    /** The result only covers what was asked: read the real set again, then connect or sync with whatever is there. */
    private fun onPermissions(result: Set<String>) {
        lifecycleScope.launch {
            val now = readGranted() + result
            granted = now
            val nothingGiven = ConnectModel.shouldOpenSettings(asked, result)
            if (Sources.isConnected(this@ConnectActivity)) {
                permissionMissing = false
                if (nothingGiven) openHealthConnectSettings() else Sources.onAppOpen(this@ConnectActivity)
            } else if (ConnectModel.shouldConnect(now)) {
                permissionMissing = false
                connect()
            } else if (askedAll) {
                permissionMissing = true
                if (offer) wantsConnect = ConnectModel.wantsConnectAfter(now, wantsConnect)   // denied: back to the question
            } else if (nothingGiven) {
                openHealthConnectSettings()
            }
            refresh()
        }
    }

    private fun connect() {
        connecting = true
        connectFailed = false
        result = null
        if (offer) reviewing = true
        lifecycleScope.launch {
            val ok = withContext(Dispatchers.IO) { Sources.connectWithKey(applicationContext) }
            connecting = false
            if (!ok) { connectFailed = true; wantsConnect = false } else DataRefresh.pending()   // offline or signed out: back to the question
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

    /** Kept between visits: the status card judges what arrives against this watch's own app. */
    private fun pick(b: WatchBrand) {
        brand = b
        getPreferences(MODE_PRIVATE).edit().putString(PREF_BRAND, b.name).apply()
        stage = WatchSetup.afterPicking(b)
    }

    /** «Check now»: syncs and reads Health Connect again, on the person's request. */
    private fun check() {
        if (checking) return
        checking = true
        val started = Instant.now()
        if (connected) Sources.onAppOpen(this)
        refresh()
        lifecycleScope.launch {
            readJob?.join()
            // The sync runs apart: wait until it finishes (at most 8 s), so the result is about now and not about the run before.
            val store = PrefsSyncStore(applicationContext)
            var waits = 0
            while (store.connected && waits++ < 16 && store.lastSuccess?.isBefore(started) != false) delay(500)
            val server = withContext(Dispatchers.IO) { Sources.checkServer(applicationContext) }
            connected = Sources.isConnected(this@ConnectActivity)
            snapshot = ConnectSnapshot.of(PrefsSyncStore(applicationContext))
            result = ConnectionCheck.of(connected, RunSource.of(brand?.name), testRead.takeIf { Kind.SESSION.permission in granted }, server, snapshot.origins)
            checking = false
            checked = true
        }
    }

    @Composable
    private fun CheckButton() = OutlinedButton(onClick = { check() }, Modifier.fillMaxWidth().height(48.dp), enabled = !checking) {
        Text(stringResource(if (checking) R.string.reloj_checking else R.string.reloj_check), color = Paleta.acento, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    }

    private fun appNames(apps: List<String>): String = apps.map { ConnectModel.appLabel(it) }.distinct().joinToString(", ")

    private fun watchApp(brand: WatchBrand): Intent? = brand.pkg?.let { packageManager.getLaunchIntentForPackage(it) }

    private fun goBack() {
        when {
            stage == SetupStage.GUIDE -> stage = SetupStage.BRANDS
            offer -> wantsConnect = false
            else -> stage = SetupStage.PERMISSIONS
        }
    }

    private fun disconnect() {
        val key = Sources.currentKey(this)
        Sources.disconnect(this)
        result = null
        refresh()
        val c = applicationContext
        lifecycleScope.launch { withContext(Dispatchers.IO) { Sources.revokeKey(c, key) } }   // best effort
    }

    @Composable
    private fun Screen() {
        // The sync runs in the background: refresh the numbers while the screen is open.
        LaunchedEffect(Unit) {
            while (true) {
                delay(5_000)
                snapshot = ConnectSnapshot.of(PrefsSyncStore(applicationContext))
            }
        }
        val step = ConnectModel.step(availability, connected, granted)
        val offerScreen = if (offer) ConnectModel.offerScreen(if (reviewing) ConnectStep.INTRO else step, wantsConnect) else OfferScreen.STEPS
        if (offerScreen != OfferScreen.STEPS) {
            Column(
                Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                if (offerScreen == OfferScreen.QUESTION) Question() else Done()
            }
            return
        }
        if (stage != SetupStage.PERMISSIONS && availability == HcAvailability.AVAILABLE) {
            BackHandler { goBack() }
            Column(
                Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                TextButton(onClick = { goBack() }, contentPadding = PaddingValues(0.dp)) { Text("‹ " + stringResource(R.string.reloj_back), color = Paleta.acento) }
                val picked = brand
                if (stage == SetupStage.GUIDE && picked != null) Guide(picked) else BrandList()
            }
            return
        }
        Column(
            Modifier.fillMaxSize().background(Paleta.fondo).systemBarsPadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(stringResource(R.string.fuentes_titulo), color = Paleta.tinta, fontSize = 26.sp, fontWeight = FontWeight.Bold)
            when (step) {
                ConnectStep.UNSUPPORTED -> Body(stringResource(R.string.fuentes_sin_soporte))
                ConnectStep.INSTALL -> {
                    Body(stringResource(R.string.fuentes_instalar_texto))
                    Primary(stringResource(R.string.fuentes_instalar)) { openPlayStore() }
                }
                ConnectStep.INTRO, ConnectStep.NEEDS_BACKGROUND, ConnectStep.CONNECTED -> {
                    // Settings: the diagnosis first (what arrives, and «Check now»), then what can still be asked for.
                    if (!offer) Status()
                    if (offer) StepLabel(WatchSetup.permissionsPosition) else StepsButton()
                    Checklist(step)
                    if (offer && step != ConnectStep.INTRO) Status()
                    Help()
                    if (step != ConnectStep.INTRO) Disconnect()
                }
            }
            if (offer && step == ConnectStep.INTRO) {
                TextButton(onClick = { wantsConnect = false }, Modifier.fillMaxWidth()) { Text(stringResource(R.string.fuentes_ahora_no), color = Paleta.tinta2) }
            }
        }
    }

    /** «¿Tienes un reloj inteligente?» (first start only). */
    @Composable
    private fun Question() {
        Spacer(Modifier.height(24.dp))
        Text(stringResource(if (reconnect) R.string.fuentes_otra_vez_t else R.string.fuentes_pregunta_t), color = Paleta.tinta, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Body(stringResource(if (reconnect) R.string.fuentes_otra_vez_texto else R.string.fuentes_pregunta_texto))
        if (permissionMissing) Text(stringResource(R.string.fuentes_permiso_falta), color = Paleta.error, fontSize = 15.sp)
        if (connectFailed) Text(stringResource(R.string.fuentes_err_conectar), color = Paleta.error, fontSize = 15.sp)
        Primary(stringResource(if (reconnect) R.string.fuentes_conectar else R.string.fuentes_si_conectar)) {
            connectFailed = false
            stage = WatchSetup.offerStage(reconnect, brand)
            wantsConnect = true
            // The permissions of the last time are usually still there: then one tap is enough.
            if (stage == SetupStage.PERMISSIONS && availability == HcAvailability.AVAILABLE) {
                if (ConnectModel.shouldConnect(granted)) connect() else ask(Permissions.ALL - granted, all = true)
            }
        }
        OutlinedButton(onClick = { if (ConnectModel.noWatch(PrefsSyncStore(applicationContext))) finish() }, Modifier.fillMaxWidth().height(52.dp)) {
            Text(stringResource(if (reconnect) R.string.fuentes_ahora_no else R.string.fuentes_no_tengo), color = Paleta.tinta, fontSize = 16.sp)
        }
    }

    @Composable
    private fun BrandList() {
        Title(R.string.reloj_pick_title)
        Body(stringResource(R.string.reloj_pick_text))
        Column(Modifier.fillMaxWidth()) {
            for (b in WatchBrand.entries) {
                Row(
                    Modifier.fillMaxWidth().clickable { pick(b) }.heightIn(min = 52.dp),
                    horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(stringResource(brandName(b)), color = Paleta.tinta, fontSize = 17.sp)
                    Text("›", color = Paleta.acento, fontSize = 20.sp)
                }
                HorizontalDivider(color = Paleta.tinta2.copy(alpha = 0.2f))
            }
        }
    }

    /** What to turn on in the watch's own app: without that Health Connect never gets the workouts. */
    @Composable
    private fun Guide(b: WatchBrand) {
        if (offer && b.canConnect) StepLabel(SetupPosition(1, WatchSetup.testPosition.total))
        Title(brandName(b))
        if (b.canConnect) Body(stringResource(R.string.reloj_two))
        Card { Steps(brandSteps(b)) }
        val app = watchApp(b)
        if (app != null) {
            OutlinedButton(onClick = { startActivity(app) }, Modifier.fillMaxWidth().height(52.dp)) {
                Text(stringResource(R.string.reloj_open), color = Paleta.tinta, fontSize = 16.sp)
            }
        }
        if (b.canConnect) {
            Primary(stringResource(R.string.reloj_did)) { stage = SetupStage.PERMISSIONS }
            if (offer) {
                OutlinedButton(onClick = { if (ConnectModel.noWatch(PrefsSyncStore(applicationContext))) finish() }, Modifier.fillMaxWidth().height(48.dp)) {
                    Text(stringResource(R.string.reloj_nowatch), color = Paleta.tinta, fontSize = 15.sp)
                }
            }
        } else if (offer) Primary(stringResource(R.string.reloj_nowatch)) { if (ConnectModel.noWatch(PrefsSyncStore(applicationContext))) finish() }
    }

    /** The end of the first start: the test, or the proof once a workout arrived. Granted permissions alone prove nothing. */
    @Composable
    private fun Done() {
        var open by remember { mutableStateOf(false) }
        Spacer(Modifier.height(24.dp))
        val v = verdict
        if (v is WatchVerdict.Arrived) {
            Title(R.string.reloj_proven_title)
            Body(stringResource(R.string.reloj_proven_text, appNames(v.apps)))
        } else if (v is WatchVerdict.Seen) {
            Title(R.string.reloj_seen_title)
            Body(stringResource(R.string.reloj_seen_text, appNames(v.apps)))
        } else {
            StepLabel(WatchSetup.testPosition)
            Title(R.string.reloj_connected_title)
            Body(stringResource(R.string.reloj_connected_text))
            Card { Steps(R.string.reloj_test_steps) }
            if (v is WatchVerdict.OtherApps) Warning(stringResource(R.string.reloj_otherapps, appNames(v.apps)))
            else if (checked && !checking) Warning(stringResource(R.string.reloj_checked))
            CheckButton()
            Body(stringResource(R.string.reloj_test_later))
            brand?.let { b ->
                Card {
                    Row(Modifier.fillMaxWidth().clickable { open = !open }.padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(stringResource(R.string.reloj_again), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                        Text(if (open) "−" else "+", color = Paleta.acento, fontSize = 18.sp)
                    }
                    if (open) Steps(brandSteps(b))
                }
            }
        }
        Primary(stringResource(R.string.fuentes_seguir)) { finish() }
    }

    @Composable
    private fun StepsButton() = OutlinedButton(onClick = { stage = SetupStage.BRANDS }, Modifier.fillMaxWidth().height(48.dp)) {
        Text(stringResource(R.string.reloj_show), color = Paleta.tinta, fontSize = 15.sp)
    }

    @Composable
    private fun Warning(text: String) = Text(text, color = Paleta.tinta, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)

    @Composable
    private fun Title(text: Int) = Text(stringResource(text), color = Paleta.tinta, fontSize = 28.sp, lineHeight = 34.sp, fontWeight = FontWeight.Bold)

    @Composable
    private fun Steps(text: Int) = Text(stringResource(text), color = Paleta.tinta, fontSize = 16.sp, lineHeight = 25.sp)

    @Composable
    private fun StepLabel(at: SetupPosition) =
        Text(stringResource(R.string.reloj_step, at.step, at.total), color = Paleta.acento, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)

    private fun brandName(b: WatchBrand): Int = when (b) {
        WatchBrand.GARMIN -> R.string.reloj_garmin_name
        WatchBrand.SAMSUNG -> R.string.reloj_samsung_name
        WatchBrand.PIXEL -> R.string.reloj_pixel_name
        WatchBrand.HUAWEI -> R.string.reloj_huawei_name
        WatchBrand.XIAOMI -> R.string.reloj_xiaomi_name
        WatchBrand.SUUNTO -> R.string.reloj_suunto_name
        WatchBrand.AMAZFIT -> R.string.reloj_amazfit_name
        WatchBrand.POLAR -> R.string.reloj_polar_name
        WatchBrand.COROS -> R.string.reloj_coros_name
        WatchBrand.APPLE -> R.string.reloj_apple_name
        WatchBrand.OTHER -> R.string.reloj_other_name
    }

    private fun brandSteps(b: WatchBrand): Int = when (b) {
        WatchBrand.GARMIN -> R.string.reloj_garmin_steps
        WatchBrand.SAMSUNG -> R.string.reloj_samsung_steps
        WatchBrand.PIXEL -> R.string.reloj_pixel_steps
        WatchBrand.HUAWEI -> R.string.reloj_huawei_steps
        WatchBrand.XIAOMI -> R.string.reloj_xiaomi_steps
        WatchBrand.SUUNTO -> R.string.reloj_suunto_steps
        WatchBrand.AMAZFIT -> R.string.reloj_amazfit_steps
        WatchBrand.POLAR -> R.string.reloj_polar_steps
        WatchBrand.COROS -> R.string.reloj_coros_steps
        WatchBrand.APPLE -> R.string.reloj_apple_steps
        WatchBrand.OTHER -> R.string.reloj_other_steps
    }

    @Composable
    private fun Status() {
        val now = Instant.now()
        val s = snapshot
        Card {
            Text(stringResource(R.string.fuentes_estado_t), color = Paleta.acento, fontSize = 18.sp, fontWeight = FontWeight.SemiBold)
            if (connected) LastSync(s, now) else Warning(stringResource(R.string.fuentes_no_conectado))
            ConnectionTest()
        }
    }

    @Composable
    private fun LastSync(s: ConnectSnapshot, now: Instant) {
        s.connectedAt?.let { Body(stringResource(R.string.fuentes_desde, DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).format(it.atZone(ZoneId.systemDefault())))) }
        Body(s.lastSuccess?.let { stringResource(R.string.fuentes_ultima, agoText(ConnectModel.ago(now, it))) } ?: stringResource(R.string.fuentes_ultima_nunca))
        ConnectModel.errorKind(s.lastError)?.let { Text(stringResource(R.string.fuentes_error, errorText(it)), color = Paleta.error, fontSize = 15.sp) }
    }

    /** «Test my connection»: the four links are always on screen, with the same height before, during and after the test. */
    @Composable
    private fun ConnectionTest() {
        val r = result
        Text(
            stringResource(
                when {
                    checking -> R.string.prueba_running_text
                    r == null -> R.string.prueba_intro
                    r.outcome == CheckOutcome.WORKS -> R.string.prueba_works
                    r.outcome == CheckOutcome.WAITING -> R.string.prueba_waiting
                    else -> R.string.prueba_broken
                },
            ),
            color = Paleta.tinta, fontSize = 16.sp, lineHeight = 21.sp, fontWeight = FontWeight.SemiBold, minLines = 3, maxLines = 3,
        )
        Column(Modifier.fillMaxWidth()) {
            for (step in CheckStep.entries) {
                HorizontalDivider(color = Paleta.tinta2.copy(alpha = 0.2f))
                CheckRow(step, r.takeIf { !checking })
            }
        }
        Primary(stringResource(if (checking) R.string.prueba_running else if (r == null) R.string.prueba_run else R.string.prueba_again), enabled = !checking) { check() }
    }

    @Composable
    private fun CheckRow(step: CheckStep, r: ConnectionCheck?) {
        val mark = r?.marks?.get(step)
        val color = when (mark) {
            CheckMark.OK -> Paleta.acento
            CheckMark.MISSING -> Paleta.error
            else -> Paleta.tinta2
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            val filled = mark == CheckMark.OK || mark == CheckMark.MISSING
            Box(
                Modifier.size(28.dp).then(if (filled) Modifier.background(color, CircleShape) else Modifier.border(2.dp, color, CircleShape)).clearAndSetSemantics {},
                contentAlignment = Alignment.Center,
            ) {
                val sign = when (mark) {
                    CheckMark.OK -> "✓"
                    CheckMark.MISSING -> "!"
                    CheckMark.WAITING -> "…"
                    else -> ""
                }
                Text(sign, color = if (filled) Paleta.sobreAcento else color, fontSize = 16.sp, fontWeight = FontWeight.Bold)
            }
            Column(Modifier.weight(1f)) {
                Text(stringResource(stepName(step)), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Text(checkDetail(step, r), color = color, fontSize = 13.sp, lineHeight = 17.sp, minLines = 3, maxLines = 3, overflow = TextOverflow.Ellipsis)
            }
        }
    }

    private fun stepName(step: CheckStep): Int = when (step) {
        CheckStep.CONNECTED -> R.string.prueba_connected
        CheckStep.WATCH -> R.string.prueba_watch
        CheckStep.SERVER -> R.string.prueba_server
        CheckStep.ARRIVED -> R.string.prueba_arrived
    }

    @Composable
    private fun checkDetail(step: CheckStep, r: ConnectionCheck?): String {
        val mark = r?.marks?.get(step) ?: return stringResource(if (checking) R.string.prueba_running else R.string.prueba_untested)
        if (mark == CheckMark.BLOCKED) return stringResource(R.string.prueba_blocked)
        val ok = mark == CheckMark.OK
        return when (step) {
            CheckStep.CONNECTED -> stringResource(if (ok) R.string.prueba_connected_ok else R.string.prueba_connected_missing)
            CheckStep.WATCH -> {
                val v = r.verdict
                if (r.lastWithoutDistance) stringResource(R.string.prueba_watch_nodistance)
                else if (r.lastApp != null && r.lastDate != null) {
                    val date = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT).format(r.lastDate.atZone(ZoneId.systemDefault()))
                    stringResource(R.string.prueba_watch_ok, appNames(listOf(r.lastApp)), date)
                } else if (v is WatchVerdict.OtherApps) stringResource(R.string.reloj_otherapps_settings, appNames(v.apps))
                else stringResource(R.string.prueba_watch_missing)
            }
            CheckStep.SERVER -> stringResource(
                when (r.server) {
                    ServerAnswer.OK -> R.string.prueba_server_ok
                    ServerAnswer.OFFLINE -> R.string.prueba_server_offline
                    ServerAnswer.REJECTED -> R.string.prueba_server_rejected
                    ServerAnswer.DOWN, null -> R.string.prueba_server_down
                },
            )
            CheckStep.ARRIVED -> if (ok) stringResource(R.string.prueba_arrived_ok, appNames(r.arrivedApps)) else stringResource(R.string.prueba_arrived_waiting)
        }
    }

    @Composable
    private fun Disconnect() {
        OutlinedButton(onClick = { disconnect() }, Modifier.fillMaxWidth().height(48.dp)) { Text(stringResource(R.string.fuentes_desconectar), color = Paleta.tinta) }
        Text(stringResource(R.string.fuentes_desconectar_nota), color = Paleta.tinta2, fontSize = 13.sp)
    }

    /** «Give all», one row per permission group, and «Done». Nothing is all or nothing: what was given works. */
    @Composable
    private fun Checklist(step: ConnectStep) {
        Body(stringResource(R.string.fuentes_elige))
        if (permissionMissing) Text(stringResource(R.string.fuentes_permiso_falta), color = Paleta.error, fontSize = 15.sp)
        if (connectFailed) Text(stringResource(R.string.fuentes_err_conectar), color = Paleta.error, fontSize = 15.sp)
        val top = ConnectModel.topButton(connected, granted)
        val label = when {
            connecting -> R.string.fuentes_conectando
            top == TopButton.GIVE_ALL -> R.string.fuentes_dar_todos
            top == TopButton.CONNECT -> R.string.fuentes_conectar
            else -> R.string.fuentes_ya_todos
        }
        Primary(stringResource(label), enabled = !connecting && top != TopButton.ALL_GIVEN) {
            if (top == TopButton.CONNECT) connect() else ask(Permissions.ALL - granted, all = true)
        }
        Text(stringResource(R.string.fuentes_recomendado), Modifier.fillMaxWidth(), color = Paleta.tinta2, fontSize = 13.sp, textAlign = TextAlign.Center)
        Column(Modifier.fillMaxWidth()) {
            for (group in PermissionGroup.entries) {
                HorizontalDivider(color = Paleta.tinta2.copy(alpha = 0.2f))
                ChecklistRow(group)
            }
        }
        if (step == ConnectStep.INTRO) Text(stringResource(R.string.fuentes_leemos_solo), color = Paleta.tinta2, fontSize = 13.sp)
        else {
            OutlinedButton(onClick = { if (offer && step == ConnectStep.CONNECTED) reviewing = false else finish() }, Modifier.fillMaxWidth().height(48.dp)) {
                Text(stringResource(R.string.fuentes_hecho), color = Paleta.tinta, fontSize = 15.sp)
            }
            Text(stringResource(R.string.fuentes_cambiar), Modifier.fillMaxWidth(), color = Paleta.tinta2, fontSize = 13.sp, textAlign = TextAlign.Center)
        }
    }

    /** Same height in every state: the second line always takes two lines and the button keeps its place when hidden. */
    @Composable
    private fun ChecklistRow(group: PermissionGroup) {
        val state = PermissionChecklist.rowState(group, granted, testRead)
        val given = state.mark != RowMark.NOT_GIVEN
        Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
            Mark(state.mark)
            Column(Modifier.weight(1f)) {
                Text(stringResource(groupName(group)), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Text(
                    if (given) resultText(group, state) else stringResource(groupWhy(group)),
                    color = if (state.mark.isFound) Paleta.acento else Paleta.tinta2,
                    fontSize = 13.sp, lineHeight = 17.sp, minLines = 2, maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
            }
            OutlinedButton(
                onClick = { ask(group.missing(granted)) },
                enabled = !given,
                border = BorderStroke(1.dp, Paleta.acento),
                contentPadding = PaddingValues(horizontal = 12.dp),
                modifier = if (given) Modifier.alpha(0f).clearAndSetSemantics {} else Modifier,
            ) { Text(stringResource(R.string.fuentes_dar_permiso), color = Paleta.acento, fontSize = 13.sp) }
        }
    }

    @Composable
    private fun Mark(mark: RowMark) {
        val done = mark.isFound
        val shape = if (done) Modifier.background(Paleta.acento, CircleShape) else Modifier.border(2.dp, Paleta.tinta2, CircleShape)
        Box(Modifier.size(30.dp).then(shape), contentAlignment = Alignment.Center) {
            val sign = when (mark) {
                RowMark.FOUND, RowMark.FOUND_RESTING -> "✓"
                RowMark.NO_DATA, RowMark.NOT_SHARED -> "–"
                RowMark.NOT_GIVEN, RowMark.READING -> ""
            }
            Text(sign, color = if (done) Paleta.sobreAcento else Paleta.tinta2, fontSize = 16.sp, fontWeight = FontWeight.Bold)
        }
    }

    @Composable
    private fun resultText(group: PermissionGroup, state: RowState): String = when (state.mark) {
        RowMark.NOT_GIVEN -> ""
        RowMark.READING -> stringResource(R.string.fuentes_revisando)
        RowMark.NO_DATA -> stringResource(R.string.fuentes_sin_datos)
        RowMark.NOT_SHARED -> stringResource(R.string.fuentes_no_comparte)
        RowMark.FOUND_RESTING -> pluralStringResource(R.plurals.fuentes_hay_reposo, state.count, state.count)
        RowMark.FOUND -> when (group) {
            PermissionGroup.WORKOUTS -> pluralStringResource(R.plurals.fuentes_hay_entrenos, state.count, state.count)
            PermissionGroup.HEART_RATE -> pluralStringResource(R.plurals.fuentes_hay_pulso, state.total, state.count, state.total)
            PermissionGroup.SLEEP -> pluralStringResource(R.plurals.fuentes_hay_noches, state.count, state.count)
            PermissionGroup.HRV -> pluralStringResource(R.plurals.fuentes_hay_hrv, state.count, state.count)
            PermissionGroup.BACKGROUND -> stringResource(R.string.fuentes_activado)
        }
    }

    private fun groupName(group: PermissionGroup): Int = when (group) {
        PermissionGroup.WORKOUTS -> R.string.fuentes_grupo_entrenos
        PermissionGroup.HEART_RATE -> R.string.fuentes_grupo_pulso
        PermissionGroup.SLEEP -> R.string.fuentes_grupo_sueno
        PermissionGroup.HRV -> R.string.fuentes_grupo_hrv
        PermissionGroup.BACKGROUND -> R.string.fuentes_grupo_fondo
    }

    private fun groupWhy(group: PermissionGroup): Int = when (group) {
        PermissionGroup.WORKOUTS -> R.string.fuentes_porque_entrenos
        PermissionGroup.HEART_RATE -> R.string.fuentes_porque_pulso
        PermissionGroup.SLEEP -> R.string.fuentes_porque_sueno
        PermissionGroup.HRV -> R.string.fuentes_porque_hrv
        PermissionGroup.BACKGROUND -> R.string.fuentes_porque_fondo
    }

    /** «Your workouts do not show up?»: closed by default. */
    @Composable
    private fun Help() {
        var open by remember { mutableStateOf(false) }
        Card {
            Row(Modifier.fillMaxWidth().clickable { open = !open }.padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(stringResource(R.string.fuentes_ayuda_t), color = Paleta.tinta, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Text(if (open) "−" else "+", color = Paleta.acento, fontSize = 18.sp)
            }
            if (open) {
                HelpItem(R.string.fuentes_ayuda_samsung_t, R.string.fuentes_ayuda_samsung)
                HelpItem(R.string.fuentes_ayuda_pixel_t, R.string.fuentes_ayuda_pixel)
                OutlinedButton(onClick = { openHealthConnectSettings() }, Modifier.fillMaxWidth().height(48.dp)) {
                    Text(stringResource(R.string.fuentes_ayuda_hc_boton), color = Paleta.tinta)
                }
            }
        }
    }

    @Composable
    private fun HelpItem(title: Int, text: Int) {
        Text(stringResource(title), color = Paleta.tinta, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        Body(stringResource(text))
    }

    @Composable
    private fun agoText(a: Ago): String = when (a.unit) {
        Ago.Unit.NOW -> stringResource(R.string.fuentes_hace_ahora)
        Ago.Unit.MINUTES -> stringResource(R.string.fuentes_hace_min, a.n.toInt())
        Ago.Unit.HOURS -> stringResource(R.string.fuentes_hace_h, a.n.toInt())
        Ago.Unit.DAYS -> stringResource(R.string.fuentes_hace_d, a.n.toInt())
    }

    @Composable
    private fun errorText(k: ErrorKind): String = stringResource(
        when (k) {
            ErrorKind.NO_PERMISSION -> R.string.fuentes_err_permiso
            ErrorKind.HEALTH_CONNECT -> R.string.fuentes_err_hc
            ErrorKind.NETWORK -> R.string.fuentes_err_red
            ErrorKind.SESSION -> R.string.fuentes_err_sesion
            ErrorKind.LIMIT -> R.string.fuentes_err_limite
            ErrorKind.SERVER -> R.string.fuentes_err_servidor
            ErrorKind.REJECTED -> R.string.fuentes_err_rechazado
            ErrorKind.OTHER -> R.string.fuentes_err_otro
        },
    )

    @Composable
    private fun Body(text: String) = Text(text, color = Paleta.tinta2, fontSize = 15.sp)

    @Composable
    private fun Primary(text: String, enabled: Boolean = true, onClick: () -> Unit) = Button(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth().height(52.dp),
        colors = ButtonDefaults.buttonColors(containerColor = Paleta.acento, contentColor = Paleta.sobreAcento),
    ) { Text(text, fontSize = 16.sp, fontWeight = FontWeight.SemiBold) }

    @Composable
    private fun Card(content: @Composable () -> Unit) = Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Paleta.superficie).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) { content() }

    companion object {
        const val EXTRA_OFFER = "offer"
        private const val PREF_BRAND = "watch_brand"
        const val HEALTH_CONNECT_PACKAGE = "com.google.android.apps.healthdata"

        fun intent(context: Context, offer: Boolean = false): Intent =
            Intent(context, ConnectActivity::class.java).putExtra(EXTRA_OFFER, offer)
    }
}
