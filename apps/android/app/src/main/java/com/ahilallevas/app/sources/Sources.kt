package com.ahilallevas.app.sources

import android.content.Context
import android.os.Build
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.ahilallevas.app.AlmacenSesion
import com.ahilallevas.app.ApiApp
import com.ahilallevas.app.BuildConfig
import com.ahilallevas.app.Resultado
import com.ahilallevas.app.SubidaActividades
import com.ahilallevas.app.TransporteHttp
import com.ahilallevas.app.Urls
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.time.Instant
import java.util.concurrent.TimeUnit

/**
 * The small API of the Health Connect sync (docs/PLAN_FUENTES.md, F4). The connect screen (F4b) uses:
 * - [status] / [isAvailable]: is Health Connect there (`HealthConnectClient.SDK_AVAILABLE` etc.)
 * - [Permissions.ALL]: the permissions to request (`PermissionController.createRequestPermissionResultContract()`)
 * - [connect] after the person granted them (starts from now, no history), [disconnect] to stop and forget the token, [isConnected]
 */
object Sources {
    private const val PERIODIC = "sources_hc_periodic"
    private const val ONCE = "sources_hc_once"
    private const val PERMISSIONS = "sources_hc_permissions"
    internal const val REPORT_ONLY = "report_only"

    fun isConnected(context: Context): Boolean = PrefsSyncStore(context.applicationContext).connected

    fun status(context: Context): Int = HealthConnectSource.status(context)

    fun isAvailable(context: Context): Boolean = HealthConnectSource(context.applicationContext).available()

    /** The app API with the signed-in session (null = signed out). Blocking calls: use from IO. */
    private fun api(c: Context): ApiApp? {
        val session = AlmacenSesion(c).leer() ?: return null
        return ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), session))
    }

    /**
     * Asks the server for this account's connection key, then starts reading. Blocking (network): call from IO.
     * Anything but OK = no key, and nothing is connected (offline, the server, or a session that ended).
     */
    fun connectAnswer(context: Context): ServerAnswer {
        val c = context.applicationContext
        return withKey(c) { connect(c, it) }
    }

    /** A new key for a phone that is already connected: what was read and sent stays as it is. Blocking: call from IO. */
    fun renewKey(context: Context): ServerAnswer {
        val c = context.applicationContext
        return withKey(c) {
            val store = PrefsSyncStore(c)
            store.connectionKey = it
            store.lastError = null
        }
    }

    private fun withKey(c: Context, use: (String) -> Unit): ServerAnswer =
        when (val answer = api(c)?.crearConexion()) {
            is Resultado.Ok -> {
                use(answer.valor)
                ServerAnswer.OK
            }
            Resultado.Red, Resultado.Tiempo -> ServerAnswer.OFFLINE
            Resultado.Limite, Resultado.Servidor -> ServerAnswer.DOWN
            Resultado.Invalido, null -> ServerAnswer.REJECTED
        }

    /** Starts reading from this moment on: a fresh token is taken by the first run. */
    fun connect(context: Context, key: String?) {
        val c = context.applicationContext
        val store = PrefsSyncStore(c)
        store.reset()
        store.connectionKey = key
        store.connected = true
        store.wasConnected = false
        store.connectedAt = Instant.now()
        schedule(c)
    }

    /** Best-effort: tells the server to drop this phone's key (needs the session still stored; read the key with [currentKey] before disconnecting). Blocking: call from IO. */
    fun revokeKey(context: Context, key: String?) {
        val c = context.applicationContext
        if (key == null) return
        try { api(c)?.revocarConexion(key) } catch (e: Exception) { /* best effort */ }
    }

    /** «Test my connection»: would the server take an upload of this phone right now? Null = not connected. Blocking: call from IO. */
    fun checkServer(context: Context): ServerAnswer? {
        val c = context.applicationContext
        val store = PrefsSyncStore(c)
        if (!store.connected) return null
        val key = store.connectionKey ?: return ServerAnswer.REJECTED
        return api(c)?.probarConexion(key) ?: ServerAnswer.REJECTED
    }

    /** The watch's workouts can be read here: the server then offers to disconnect the old GitHub way. False = not told. Blocking: call from IO. */
    fun reportWatchSeen(context: Context): Boolean {
        val c = context.applicationContext
        val store = PrefsSyncStore(c)
        val key = store.connectionKey
        if (!store.connected || key == null) return false
        return api(c)?.relojVisto(key) is Resultado.Ok
    }

    /** [checkServer] when there is a key to ask with; an older connection still gets one on its next sync. */
    fun serverState(context: Context): ServerAnswer? =
        if (PrefsSyncStore(context.applicationContext).connectionKey == null) null else checkServer(context)

    fun currentKey(context: Context): String? = PrefsSyncStore(context.applicationContext).connectionKey

    fun disconnect(context: Context) {
        val c = context.applicationContext
        ConnectionLifecycle.disconnect(PrefsSyncStore(c))
        cancelWork(c)
    }

    /** Logout: like [disconnect] and the next account is offered the connection again. */
    fun signOut(context: Context) {
        val c = context.applicationContext
        ConnectionLifecycle.signOut(PrefsSyncStore(c))
        cancelWork(c)
        ConnectionReporter.clearAccount(c)
    }

    private fun cancelWork(c: Context) {
        WorkManager.getInstance(c).cancelUniqueWork(PERIODIC)
        WorkManager.getInstance(c).cancelUniqueWork(ONCE)
        WorkManager.getInstance(c).cancelUniqueWork(PERMISSIONS)
    }

    /**
     * Every time the app opens: when connected, make sure the periodic work exists and run once now.
     * The connect screen passes [report] = false: it sends its own, and the daily one would replace its reason («I ran»).
     */
    fun onAppOpen(context: Context, report: Boolean = true) {
        val c = context.applicationContext
        if (PrefsSyncStore(c).connected) schedule(c)
        if (report) ConnectionReporter.onAppOpen(c)
    }

    /** The version check answered: keep the server's sync config and, when an order applies to this phone, sync right away. */
    fun rescanFromVersion(context: Context, body: String) {
        val c = context.applicationContext
        val store = PrefsSyncStore(c)
        val before = store.syncConfig.periodicMinutes
        val start = VersionOrders.fromVersionBody(store, body, Instant.now())
        followInterval(c, store, before)
        if (!start) return
        WorkManager.getInstance(c).enqueueUniqueWork(
            ONCE, ExistingWorkPolicy.APPEND_OR_REPLACE,
            OneTimeWorkRequestBuilder<SourcesWorker>()
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build(),
        )
    }

    /** On resume and after a permission request: tells the web if the granted permissions changed (no health data is read). */
    fun reportPermissions(context: Context) {
        val c = context.applicationContext
        if (!PrefsSyncStore(c).connected) return
        WorkManager.getInstance(c).enqueueUniqueWork(
            PERMISSIONS, ExistingWorkPolicy.APPEND_OR_REPLACE,
            OneTimeWorkRequestBuilder<SourcesWorker>().setInputData(workDataOf(REPORT_ONLY to true))
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()).build(),
        )
    }

    /** The periodic work follows `cada_min`: re-enqueued (UPDATE) only when the stored value changed since [before]. */
    internal fun followInterval(c: Context, store: SyncStore, before: Int) {
        if (!store.connected || store.syncConfig.periodicMinutes == before) return
        schedule(c, ExistingPeriodicWorkPolicy.UPDATE)
    }

    private fun schedule(c: Context, policy: ExistingPeriodicWorkPolicy = ExistingPeriodicWorkPolicy.KEEP) {
        val network = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
        val wm = WorkManager.getInstance(c)
        wm.enqueueUniquePeriodicWork(
            PERIODIC, policy,
            PeriodicWorkRequestBuilder<SourcesWorker>(c.let { PrefsSyncStore(it).syncConfig.periodicMinutes.toLong() }, TimeUnit.MINUTES).setConstraints(network).build(),
        )
        wm.enqueueUniqueWork(
            ONCE, ExistingWorkPolicy.KEEP,
            OneTimeWorkRequestBuilder<SourcesWorker>().setConstraints(network)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS).build(),
        )
    }
}

/** The periodic and «app opened» run: builds the real pieces around [SourceSync]. */
class SourcesWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val c = applicationContext
        val store = PrefsSyncStore(c)
        if (!store.connected) return@withContext Result.success()
        val session = AlmacenSesion(c).leer() ?: return@withContext Result.success()   // signed out: nothing to upload to
        val api = ApiApp(BuildConfig.BASE_URL, TransporteHttp(Urls.userAgent("Android", BuildConfig.VERSION_NAME), session))
        // Connected with an older version (no key yet): get one first; offline = try again next tick, upload nothing.
        val key = ConnectionLifecycle.ensureKey(store) { (api.crearConexion() as? Resultado.Ok)?.valor }
            ?: return@withContext Result.success()
        fun uploaderOf(post: (JSONObject) -> SubidaActividades) = Uploader { body ->
            when (val r = withContext(Dispatchers.IO) { post(body) }) {
                is SubidaActividades.Ok -> UploadResult.Ok(r.avisos.map { NewActivity(it.first, it.second) }, r.releer?.let { RescanRequest(it.first, it.second) }, r.config)
                is SubidaActividades.Reintentar -> UploadResult.Retry(r.codigo)
                is SubidaActividades.Rechazada -> UploadResult.Rejected(r.codigo)
                SubidaActividades.OtraCuenta -> UploadResult.OtherAccount
            }
        }
        val sync = SourceSync(
            HealthConnectSource(c), store, uploaderOf { api.subirActividades(it, key) }, ActivityNotifier(c),
            DeviceInfo(BuildConfig.VERSION_NAME, Build.VERSION.SDK_INT, Build.MODEL ?: ""),
            sleepUploader = uploaderOf { api.subirSueno(it, key) },
        )
        // A failed run is retried by the next periodic tick (15 min); no extra backoff needed.
        val reported = store.reportedPermissions
        val minutes = store.syncConfig.periodicMinutes
        val result = if (inputData.getBoolean(Sources.REPORT_ONLY, false)) sync.reportPermissions() else sync.run()
        Sources.followInterval(c, store, minutes)
        if (result is RunResult.OtherAccount) {   // the store is already cleared; stop the periodic work and forget the account
            Sources.disconnect(c)
            ConnectionReporter.clearAccount(c)
        }
        // New permissions change the page's warnings even when no data moved.
        if (store.reportedPermissions != reported) DataRefresh.listener?.invoke() else DataRefresh.afterRun(result)
        Result.success()
    }
}
