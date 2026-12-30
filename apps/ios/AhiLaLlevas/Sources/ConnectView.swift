import SwiftUI
import AhiCore

/// State of the «connect» screen: what the phone holds, judged by `ConnectionPath` (port of Android `ConnectActivity`).
@MainActor
final class ConnectViewModel: ObservableObject {
    @Published private(set) var state = PhoneState(source: nil, now: Date())
    /// The question «What do you run with?» is showing.
    @Published var asking = false
    @Published var stepsAsked = false
    @Published var connected = false
    @Published var connectedAt: Date?
    @Published var lastSuccess: Date?
    @Published var lastError: String?
    @Published var busy = false
    /// The checklist rows the system already asked about, and what the test read found (nil = still reading).
    @Published var asked: Set<PermissionRow> = []
    @Published var read: TestRead?
    /// «Check now» is running.
    @Published var checking = false
    /// What the last «Test my connection» found, link by link (nil = not run in this visit).
    @Published var result: ConnectionCheck?
    /// The last connect attempt did not go through (denied, offline or signed out).
    @Published var connectFailed = false
    @Published var reconnectFailed = false
    /// Opened by the first-start offer.
    let offer: Bool
    /// Signing out dropped a working connection.
    let reconnect = Sources.wasConnected

    /// What the server answered in this visit.
    private var answer: ServerAnswer?
    private var serverAnswered = false
    private var readNumber = 0
    private var loading = false
    private var reported = false
    private var visitSent = false
    /// A fixed state for the Debug screenshots: nothing is read, synced or sent.
    private var frozen = false

    init(offer: Bool) {
        self.offer = offer
        let source = PathIO.source()
        asking = PathEntry.startsOnQuestion(offer: offer, reconnect: reconnect, source: source)
        // Connecting again: the app's own step was done before signing out.
        if offer, reconnect, let source, PathIO.store.claimedAt(source) == nil { PathIO.store.claim(source, at: Date()) }
        publish()
    }

    var source: RunSource? { state.source }
    var path: ConnectionPath { ConnectionPath.of(PathGatherer.facts(state)) }
    /// The other app whose runs are there, the newest first.
    var otherOrigin: String? { source.flatMap { s in state.read.flatMap { PathGatherer.otherOrigin(s, $0) } } }
    var otherSource: RunSource? { otherOrigin.flatMap { RunSource.of(origin: $0) } }

    private func publish() {
        connected = Sources.isConnected
        connectedAt = Sources.connectedAt
        lastSuccess = Sources.lastSuccess
        lastError = Sources.lastError
        state = PathIO.state(source: PathIO.store.source, asked: asked, read: read,
                             answer: connected ? answer : Sources.lastConnectFailure, serverAnswered: serverAnswered)
    }

    /// Reads again, syncs, asks the server and reports. Runs on open, on return to the app and after every button.
    func reload(reason: ReportReason? = nil) {
        if frozen { return }
        readNumber += 1
        let number = readNumber
        loading = true
        publish()
        Task {
            defer { if number == readNumber { loading = false } }
            let rows = await Sources.askedRows()
            let found = await Sources.testRead(rows, source: PathIO.store.source)
            guard number == readNumber else { return }   // a newer read is on the way
            asked = rows
            read = found
            publish()
            if Sources.isConnected {
                await Sources.runOnce(reason: "screen")
                let server = await Sources.checkServer()
                guard number == readNumber else { return }
                answer = server
                publish()
            }
            await report(reason)
            await reportSeen()
        }
    }

    /// The 5 s refresh: only what is stored; a change of case is reported.
    func tick() {
        guard !loading, !frozen else { return }
        publish()
        guard read != nil, let source, PathIO.store.reported != ConnectionReporter.signature(source, path) else { return }
        Task { await report(.change) }
    }

    private func report(_ reason: ReportReason?) async {
        guard let source else { return }
        let changed = PathIO.store.reported != ConnectionReporter.signature(source, path)
        // A change, the first look of this visit (the answer says what arrived), or a button.
        if reason == nil && !changed && visitSent { return }
        visitSent = true
        guard case .sent = await PathIO.report(state, reason: reason ?? (changed ? .change : .open)) else { return }
        serverAnswered = true
        publish()
        // What the server has may move the case.
        if PathIO.store.reported != ConnectionReporter.signature(state.source, path) {
            await PathIO.report(state, reason: .change)
        }
    }

    /// Picking never disconnects or resets anything.
    func pick(_ source: RunSource) {
        if PathIO.store.source != source {
            PathIO.store.source = source
            PathIO.store.ranAt = nil
            PathIO.store.ranKnown = nil
        }
        stepsAsked = false
        result = nil
        read = nil
        asking = false
        reload()
    }

    /// The app's own step is done.
    func claim() {
        guard let source else { return }
        PathIO.store.claim(source, at: Date())
        reload()
    }

    /// «I ran and it does not show»: read and sync again, and show what to check.
    func ran() {
        // What is known now, before reading again: only a newer run ends it.
        let phone = source.flatMap { s in state.read.flatMap { PathGatherer.newest(s, $0)?.run.end } }
        PathIO.store.ranKnown = PathGatherer.newestEnd(phone: phone, server: state.llegada)
        PathIO.store.ranAt = Date()
        stepsAsked = true
        reload(reason: .ran)
    }

    /// Asks for these rows (none = only connect); whatever was granted works.
    func grant(_ rows: Set<PermissionRow>) {
        guard !busy else { return }
        busy = true
        connectFailed = false
        Task {
            if !rows.subtracting(asked).isEmpty { read = nil }
            if !(await Sources.grant(rows)) { connectFailed = true }   // offline or signed out
            busy = false
            result = nil   // tested before this change
            reload()
        }
    }

    /// The server no longer takes this phone: a new key, or connecting if there was no connection.
    func connectAgain() {
        reconnectFailed = false
        guard connected else { grant([]); return }
        guard !busy else { return }
        busy = true
        Task {
            reconnectFailed = !(await Sources.renewKey())
            busy = false
            reload()
        }
    }

    /// «Test my connection»: syncs and reads Apple Health again, on the person's request.
    func check() {
        guard !checking else { return }
        checking = true
        readNumber += 1   // an older read must not overwrite this one
        loading = false
        Task {
            await Sources.runOnce(reason: "check")
            let rows = await Sources.askedRows()
            let found = await Sources.testRead(rows, source: PathIO.store.source)
            let server = await Sources.checkServer()
            asked = rows
            read = found
            answer = server
            publish()
            result = ConnectionCheck(connected: connected, brand: source, read: rows.contains(.workouts) ? found : nil, server: server,
                                     origins: Sources.origins)
            checking = false
            await report(.test)
            await reportSeen()
        }
    }

    /// Tells the server once per visit that the watch is there, so the person can leave the old GitHub way.
    private func reportSeen() async {
        let verdict = WatchSetup.verdict(brand: source, origins: Sources.origins, read: asked.contains(.workouts) ? read : nil)
        guard Sources.isConnected, !reported, WatchSetup.done(verdict) else { return }
        reported = await Sources.reportWatchSeen()
    }

    func disconnect() {
        Sources.disconnect()
        result = nil
        answer = nil
        reload()
    }

    #if DEBUG
    func freeze(_ shot: PhoneState, asking: Bool) {
        frozen = true
        self.asking = asking
        state = shot
        connected = shot.connected
    }
    #endif

    /// The Health app (its permissions live in Sharing > Apps); this app's settings page if the Health link is refused.
    func openHealth() {
        guard let health = URL(string: "x-apple-health://") else { return }
        UIApplication.shared.open(health) { ok in
            if !ok, let s = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(s) }
        }
    }
}

struct ConnectView: View {
    @ObservedObject private var settings = AppSettings.shared
    @StateObject private var model: ConnectViewModel
    @State private var moreOpen = false
    private let close: () -> Void
    /// Leaves this screen for our own outing screen.
    private let run: () -> Void
    private var anchor = UnitPoint.top
    // The sync runs in the background: look again while the screen is open.
    private let ticker = Timer.publish(every: 5, on: .main, in: .common).autoconnect()

    /// `offer`: opened by the first start, with no «Close»: every way out is one of its own buttons.
    init(offer: Bool = false, close: @escaping () -> Void, run: @escaping () -> Void) {
        _model = StateObject(wrappedValue: ConnectViewModel(offer: offer))
        self.close = close
        self.run = run
    }

    #if DEBUG
    init(model: ConnectViewModel, bottom: Bool) {
        _model = StateObject(wrappedValue: model)
        anchor = bottom ? .bottom : .top
        close = {}
        run = {}
    }
    #endif

    private var style: ConnectStyle { ConnectStyle(settings: settings) }

    var body: some View {
        ZStack {
            style.p.background.ignoresSafeArea()
            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    topBar
                    if model.asking || model.source == nil {
                        PathQuestionView(style: style, reconnect: model.reconnect, stillOn: model.connected && model.source == nil,
                                         pick: model.pick, alone: leave)
                        if model.connected { options }
                    } else if let source = model.source {
                        PathScreenView(style: style, model: model, source: source, act: act)
                        if model.offer {
                            style.link(style.tr(model.connected ? "connect.next" : "path.skip"),
                                       id: model.connected ? "connect.next" : "watch.nowatch", action: leave)
                        }
                        options
                    }
                }
                .padding(.horizontal, 20).padding(.vertical, 12)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .defaultScrollAnchor(anchor)
        }
        .preferredColorScheme(settings.colorScheme)
        .onAppear { PathIO.screenOpen = true; model.reload() }
        .onDisappear { PathIO.screenOpen = false }
        .onReceive(ticker) { _ in model.tick() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willEnterForegroundNotification)) { _ in model.reload() }
    }

    private var topBar: some View {
        HStack {
            if !model.asking && model.source != nil {
                Button { model.asking = true } label: {
                    Text(style.tr("path.change")).font(.body.weight(.semibold)).frame(minHeight: 44)
                }.accessibilityIdentifier("connect.change")
            }
            Spacer()
            if !model.offer {
                Button(action: close) { Text(style.tr("connect.close")).font(.body).frame(minHeight: 44) }
                    .accessibilityIdentifier("connect.close")
            }
        }
        .foregroundStyle(style.p.accent)
        .frame(minHeight: 44)
    }

    @ViewBuilder private var options: some View {
        Rectangle().fill(style.p.ink2.opacity(0.25)).frame(height: 1).padding(.top, 8)
        style.fold(style.tr("path.more"), open: moreOpen, color: style.p.ink2, id: "connect.more") { moreOpen.toggle() }
        if moreOpen { ConnectOptionsView(style: style, model: model) }
    }

    /// Closes without connecting («only with Ahí la Llevas», «continue»): the first start is not offered again.
    private func leave() {
        if model.offer && !model.connected { _ = Sources.noWatch() }
        close()
    }

    /// The one main button.
    private func act() {
        let path = model.path
        switch path.action {
        case .pick: model.asking = true
        case .changeSource:
            if path.pathCase == .otherApp, let found = model.otherSource { model.pick(found) } else { model.asking = true }
        case .runWithUs:
            if model.offer { _ = Sources.noWatch() }
            run()
        case .openApp: model.claim()
        case .givePermission: model.grant(PermissionChecklist.missing(asked: model.asked))
        case .retry:
            if path.pathCase == .connectFailed { model.grant([]) } else { model.reload() }
        case .healthSettings, .installHealth, .giveBackground: model.openHealth()
        case .steps:
            if path.pathCase == .runWithoutDistance { model.openHealth() } else { model.reload() }
        case .reconnect: model.connectAgain()
        case .none:
            if path.pathCase == .arrived || path.pathCase == .arrivedNotCounted { leave() } else { model.reload() }
        }
    }
}
