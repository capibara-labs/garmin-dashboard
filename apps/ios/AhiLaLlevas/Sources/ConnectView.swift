import SwiftUI
import AhiCore

/// State of the «connect» screen: what the phone holds of every source, judged by `ConnectionPath` and drawn by `SourceTree`
/// (port of Android `ConnectActivity`).
@MainActor
final class ConnectViewModel: ObservableObject {
    /// One per source of the tree, in its order.
    @Published private(set) var states: [PhoneState] = []
    @Published private(set) var focused: RunSource?
    /// What is true for the phone, whatever the source: what shows while the tree is empty.
    @Published private(set) var phone = PhoneState(source: nil, now: Date())
    /// «Add another app or watch» was tapped.
    @Published var asking = false
    /// Health was just connected (or connected again): the apps are being looked for.
    @Published private(set) var searching = false
    /// The tree has just filled itself.
    @Published private(set) var found = false
    /// The list of all of them, behind «+N».
    @Published var showingAll = false
    /// One that cannot connect here was just picked: its explanation shows alone.
    @Published var peek: RunSource?
    /// «I already connected it» was just said: its runs are being looked for.
    @Published private(set) var looking: RunSource?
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
    private var answered: Set<RunSource> = []
    /// It spoke about every source.
    private var answeredAll = false
    private var readNumber = 0
    private var readDone = 0
    private var loading = false
    private var visitSent = false
    private var seenSent = false
    /// What was last reported while the tree was empty.
    private var reportedEmpty: String?
    /// A fixed state for the Debug screenshots: nothing is read, synced or sent.
    private var frozen = false

    /// How long «looking for your runs» stays at least, so that it can be read.
    private static let lookingFor: UInt64 = 1_000_000_000

    init(offer: Bool) {
        self.offer = offer
        PathIO.inferSource()
        // Connecting again: the apps' own steps were done before signing out.
        if offer, reconnect {
            for source in PathIO.store.added where PathIO.store.claimedAt(source) == nil { PathIO.store.claim(source, at: Date()) }
        }
        publish()
    }

    /// The sources of the tree.
    var sources: [RunSource] { states.compactMap(\.source) }
    /// The one the screen talks about.
    var source: RunSource? { peek ?? sources.first { $0 == focused } ?? sources.first }
    var state: PhoneState {
        if let found = states.first(where: { $0.source == source }) { return found }
        var alone = phone
        alone.source = source
        return alone
    }
    /// Connected, looked, and nothing found: only now is the person asked.
    var choosing: Bool { sources.isEmpty && peek == nil && !searching && path.pathCase == .choose }
    var path: ConnectionPath { path(of: state) }
    var paused: Bool { SourceList.isPaused(states) }

    /// What is drawn: the tree, or alone the one that cannot connect here.
    var drawn: [TreeSource] {
        let shown = peek == nil ? states : [state]
        return shown.compactMap { s in
            guard var found = SourceList.treeSource(s) else { return nil }
            if searching || s.source == looking { found = TreeSource(found.source, .looking, minutes: found.minutes) }
            return found
        }
    }

    var tree: SourceTree { SourceTree.of(drawn, focused: source) }

    func path(of s: PhoneState) -> ConnectionPath {
        searching || s.source != nil && s.source == looking ? .looking : ConnectionPath.of(PathGatherer.facts(s))
    }

    /// An old one, or one added by hand and nothing of it ever seen: it can be taken off the tree.
    var canRemove: Bool {
        guard peek == nil, !searching, let source else { return false }
        if path.pathCase == .old { return true }
        let s = state
        return PathIO.store.added.contains(source) && PathGatherer.there(s) == nil
            && !s.runOrigins.contains { source.counts($0, alone: s.alone) }
            && s.read.flatMap { PathGatherer.newest(source, $0, alone: s.alone) } == nil
    }

    private func publish() {
        connected = Sources.isConnected
        connectedAt = Sources.connectedAt
        lastSuccess = Sources.lastSuccess
        lastError = Sources.lastError
        focused = PathIO.store.source
        (phone, states) = PathIO.states(asked: asked, read: read, answer: connected ? answer : Sources.lastConnectFailure,
                                        answered: { answeredAll || answered.contains($0) })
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
            let found = await Sources.testRead(rows)
            guard number == readNumber else { return }   // a newer read is on the way
            asked = rows
            read = found
            readDone = number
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
        guard read != nil, (states.isEmpty ? [phone] : states).contains(where: changed) else { return }
        Task { await report(nil) }
    }

    private func changed(_ s: PhoneState) -> Bool {
        let signature = ConnectionReporter.signature(s.source, ConnectionPath.of(PathGatherer.facts(s)))
        guard let source = s.source else { return reportedEmpty != signature }
        return PathIO.store.reported(source) != signature
    }

    /// One report per source that changed; the one on screen also on the first look of this visit (the answer says what
    /// arrived, of every source) and after a button. What the server has may move a case: a second round says so.
    private func report(_ reason: ReportReason?) async {
        for round in 0..<2 {
            let onScreen = source
            let first = round == 0 && (reason != nil || !visitSent)
            let all = peek != nil ? [state] : states.isEmpty ? [phone] : states
            var pending = all.filter { changed($0) || (first && $0.source == onScreen) }
            // The one on screen goes first: its answer fills what the others are judged by.
            pending.sort { a, _ in a.source == onScreen }
            for next in pending {
                let current = states.first { $0.source == next.source } ?? next
                let why = next.source == onScreen && round == 0 ? reason : nil
                visitSent = true
                let signature = ConnectionReporter.signature(current.source, ConnectionPath.of(PathGatherer.facts(current)))
                let reply = await PathIO.report(current, reason: why ?? (changed(current) ? .change : .open),
                                                tree: SourceList.codes(states))
                guard case .sent(_, let arrivals) = reply else { return }
                if let found = next.source { answered.insert(found) } else { reportedEmpty = signature }
                if arrivals != nil { answeredAll = true }
                publish()
            }
        }
    }

    /// Picking never disconnects or resets anything.
    func pick(_ picked: RunSource) {
        asking = false
        found = false
        result = nil
        if picked.canConnect {
            peek = nil
            PathIO.store.add(picked)
        } else {
            peek = picked
            if !sources.contains(where: \.canConnect) { PathIO.store.add(picked) }   // nothing else: it stays chosen
        }
        reload()
    }

    /// A source of the drawing, or of the list, was tapped.
    func focus(_ tapped: RunSource) {
        showingAll = false
        found = false
        result = nil
        if !frozen { PathIO.store.focus(tapped) }
        focused = tapped
    }

    func back() {
        asking = false
        showingAll = false
        peek = nil
        publish()
    }

    /// «Connect» and «Connect again»: one permission for all; then the apps are looked for, and the tree fills itself.
    func connectHealth() {
        guard !busy else { return }
        busy = true
        searching = true
        found = false
        connectFailed = false
        let rows = PermissionChecklist.missing(asked: asked)
        Task {
            if !rows.subtracting(asked).isEmpty { read = nil }
            let ok = await Sources.grant(rows)
            connectFailed = !ok   // offline or signed out
            busy = false
            result = nil
            reload()
            await looked(readNumber)
            searching = false
            found = ok
            publish()
        }
    }

    /// Waits until the read asked for is in, and long enough for «looking» to be read.
    private func looked(_ number: Int) async {
        try? await Task.sleep(nanoseconds: Self.lookingFor)
        while readDone < number { try? await Task.sleep(nanoseconds: 100_000_000) }
    }

    /// The app's own step is done.
    func claim() {
        guard let source else { return }
        PathIO.store.claim(source, at: Date())
        looking = source
        found = false
        reload()
        let number = readNumber
        Task {
            await looked(number)
            if looking == source { looking = nil }
        }
    }

    /// «I ran and it does not show»: read and sync again, and show what to check.
    func ran() {
        guard let source else { return }
        found = false
        // What is known now, before reading again: only a newer run ends it.
        PathIO.store.setRan(source, at: Date(), newest: PathGatherer.newestKnown(state))
        reload(reason: .ran)
    }

    func remove() {
        guard let source, canRemove else { return }
        PathIO.store.remove(source, at: Date())
        result = nil
        found = false
        reload()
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
        readDone = readNumber
        loading = false
        Task {
            await Sources.runOnce(reason: "check")
            let rows = await Sources.askedRows()
            let found = await Sources.testRead(rows)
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
        guard Sources.isConnected, !seenSent, WatchSetup.done(verdict) else { return }
        seenSent = await Sources.reportWatchSeen()
    }

    func disconnect() {
        Sources.disconnect()
        result = nil
        answer = nil
        reload()
    }

    #if DEBUG
    func freeze(_ shot: [PhoneState], phone: PhoneState, focus: RunSource?, asking: Bool, all: Bool, looking: RunSource?,
                searching: Bool, found: Bool) {
        frozen = true
        self.asking = asking
        showingAll = all
        self.looking = looking
        self.searching = searching
        self.found = found
        self.phone = phone
        focused = focus
        states = shot
        connected = phone.connected
        read = phone.read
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
                    if model.asking || model.choosing {
                        PathQuestionView(style: style, stillOn: model.connected && model.sources.isEmpty, have: model.sources,
                                         nothing: model.choosing && !model.asking, unsure: model.path.second == .assumed,
                                         offer: model.offer, pick: model.pick, health: model.openHealth, alone: leave)
                        if model.connected { options }
                    } else if model.showingAll {
                        PathListView(style: style, model: model)
                    } else {
                        PathScreenView(style: style, model: model, act: act)
                        if model.offer { offerLink }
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

    private var canGoBack: Bool {
        if model.showingAll || model.peek != nil && model.sources.contains(where: \.canConnect) { return true }
        return model.asking && !model.sources.isEmpty
    }

    private var topBar: some View {
        HStack {
            if canGoBack {
                Button { model.back() } label: {
                    Text(style.tr("path.back")).font(.body.weight(.semibold)).frame(minHeight: 44)
                }.accessibilityIdentifier("connect.back")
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

    /// The way out of the first start, under the buttons.
    @ViewBuilder private var offerLink: some View {
        if model.source == nil {
            style.link(style.tr("path.q_alone"), id: "connect.no", action: leave)
        } else {
            // Hidden, not removed, when the main button already leaves: nothing below moves.
            let leaves = PathScreenView.leaves(model.path)
            style.link(style.tr(model.connected ? "connect.next" : "path.skip"), id: model.connected ? "connect.next" : "watch.nowatch",
                       action: leave)
                .opacity(leaves ? 0 : 1).disabled(leaves).accessibilityHidden(leaves)
        }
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
        case .pick, .changeSource: model.asking = true
        case .runWithUs:
            if model.offer { _ = Sources.noWatch() }
            run()
        case .openApp: model.claim()
        case .givePermission:
            if path.pathCase == .permissionDistance { model.grant(PermissionChecklist.missing(asked: model.asked)) }
            else { model.connectHealth() }
        case .retry:
            if path.pathCase == .connectFailed { model.connectHealth() } else { model.reload() }
        case .healthSettings, .installHealth, .giveBackground: model.openHealth()
        case .steps:
            if path.pathCase == .runWithoutDistance { model.openHealth() } else { model.reload() }
        case .reconnect: model.connectAgain()
        case .none:
            if PathScreenView.leaves(path) { leave() } else { model.reload() }
        }
    }
}
