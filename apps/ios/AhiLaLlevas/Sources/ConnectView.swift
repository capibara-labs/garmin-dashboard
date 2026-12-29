import SwiftUI
import AhiCore

/// State of the «Connect your watch» screen, read from the stored sync state (port of Android `ConnectActivity`).
@MainActor
final class ConnectViewModel: ObservableObject {
    @Published var availability: HkAvailability = .unavailable
    @Published var connected = false
    @Published var connectedAt: Date?
    @Published var lastSuccess: Date?
    @Published var lastError: String?
    @Published var origins: [String] = []
    @Published var busy = false
    /// The checklist rows the system already asked about, and what the test read found (nil = still reading).
    @Published var asked: Set<PermissionRow> = []
    @Published var read: TestRead?
    /// First-start offer: the checklist stays on screen until «Done».
    @Published var reviewing = false
    /// Which watch, and what to turn on in its own app (first start, or from the steps button).
    @Published var stage = SetupStage.permissions
    /// Kept between visits: the status card judges what arrives against this watch's own app.
    @Published var brand: WatchBrand? = UserDefaults.standard.string(forKey: ConnectViewModel.brandKey).flatMap(WatchBrand.init(rawValue:)) {
        didSet { UserDefaults.standard.set(brand?.rawValue, forKey: Self.brandKey) }
    }
    private static let brandKey = "watch.brand"
    private var readNumber = 0
    /// «Check now» is running, and it already ran once (the line then says it was just checked).
    @Published var checking = false
    @Published var checked = false
    /// What the last «Test my connection» found, link by link (nil = not run in this visit).
    @Published var result: ConnectionCheck?
    /// First-start offer: the person said «yes, connect it» (false = the question is showing).
    @Published var wantsConnect = false
    /// The last connect attempt did not go through (denied, offline or signed out).
    @Published var connectFailed = false
    /// Signing out dropped a working connection: the offer asks to connect it again instead of asking whether there is a watch.
    let reconnect = Sources.wasConnected

    var step: ConnectStep { ConnectModel.step(availability: availability, connected: connected, lastError: lastError) }

    /// Without the workouts row asked, a read that finds nothing says nothing.
    var verdict: WatchVerdict { WatchSetup.verdict(brand: brand, origins: origins, read: asked.contains(.workouts) ? read : nil) }

    func refresh() {
        availability = HkAvailability.of(healthDataAvailable: Sources.status() == .available)
        connected = Sources.isConnected
        connectedAt = Sources.connectedAt
        lastSuccess = Sources.lastSuccess
        lastError = Sources.lastError
        origins = Sources.origins
    }

    /// Which rows were asked and what arrives for them. Runs on open, on return to the app and after a grant.
    func testRead() {
        readNumber += 1
        let number = readNumber
        Task {
            let rows = await Sources.askedRows()
            guard number == readNumber else { return }   // a newer read is on the way
            asked = rows
            let found = await Sources.testRead(rows)
            if number == readNumber { read = found; await reportSeen() }
        }
    }

    /// Asks for these rows (none = only connect); whatever was granted works.
    func grant(_ rows: Set<PermissionRow>, offer: Bool) {
        guard !busy else { return }
        if offer { reviewing = true }
        busy = true
        connectFailed = false
        Task {
            if !rows.subtracting(asked).isEmpty { read = nil }
            if !(await Sources.grant(rows)) { connectFailed = true }   // offline or signed out
            busy = false
            result = nil   // tested before this change
            refresh()
            testRead()
        }
    }

    /// «Check now»: syncs and reads Apple Health again, on the person's request.
    func check() {
        guard !checking else { return }
        checking = true
        readNumber += 1   // an older read must not overwrite this one
        Task {
            await Sources.runOnce(reason: "check")
            refresh()
            let rows = await Sources.askedRows()
            asked = rows
            let found = await Sources.testRead(rows)
            read = found
            let server = await Sources.checkServer()
            refresh()
            result = ConnectionCheck(connected: connected, brand: brand, read: rows.contains(.workouts) ? found : nil, server: server, origins: origins)
            checking = false
            checked = true
            await reportSeen()
        }
    }

    private var reported = false

    /// Tells the server once per visit that the watch is there, so the person can leave the old GitHub way.
    private func reportSeen() async {
        refresh()
        guard connected, !reported, WatchSetup.done(verdict) else { return }
        reported = await Sources.reportWatchSeen()
    }

    func disconnect() {
        Sources.disconnect()
        result = nil
        refresh()
    }
}

struct ConnectView: View {
    @ObservedObject private var settings = AppSettings.shared
    @StateObject private var model = ConnectViewModel()
    @State private var helpOpen = false
    @State private var stepsOpen = false
    /// Opened by the first-start offer: «¿Tienes un reloj inteligente?» first, «¡Listo!» + «Seguir» at the end.
    var offer = false
    let close: () -> Void
    // The sync runs in the background: refresh the numbers while the screen is open.
    private let ticker = Timer.publish(every: 5, on: .main, in: .common).autoconnect()

    private var p: UIPalette { UIPalette(settings.palette) }
    private func tr(_ key: String) -> String { settings.tr(key) }

    private var offerScreen: OfferScreen {
        offer ? ConnectModel.offerScreen(step: model.reviewing ? .intro : model.step, wantsConnect: model.wantsConnect || model.reviewing)
            : .steps
    }

    var body: some View {
        ZStack {
            p.background.ignoresSafeArea()
            ScrollView {
                if offerScreen != .steps { offerBody } else if model.stage != .permissions && model.step != .unsupported { setupBody } else {
                VStack(alignment: .leading, spacing: 16) {
                    HStack {
                        Text(tr("connect.title")).font(.system(size: 26, weight: .bold)).foregroundStyle(p.ink)
                            .accessibilityIdentifier("connect.title")
                        Spacer()
                        Button(tr("connect.close"), action: close).foregroundStyle(p.accent).accessibilityIdentifier("connect.close")
                    }
                    if model.step == .unsupported {
                        body2(tr("connect.unsupported"))
                    } else {
                        if offer, let brand = model.brand { stepLabel(WatchSetup.permissionsPosition(brand)) }
                        // Settings: the diagnosis first (what arrives, and «Check now»), then what can still be asked for.
                        if !offer { status }
                        checklist
                        if offer && model.step != .intro { status }
                        help
                        if model.step != .intro { disconnectBlock }
                    }
                }
                .padding(.horizontal, 24).padding(.vertical, 16)
                .frame(maxWidth: .infinity, alignment: .leading)
                }
            }
        }
        .preferredColorScheme(settings.colorScheme)
        .onAppear { model.refresh(); model.testRead() }
        .onReceive(ticker) { _ in model.refresh() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.willEnterForegroundNotification)) { _ in model.refresh(); model.testRead() }
    }

    /// The first-start offer: the question, or «¡Listo!» once connected.
    @ViewBuilder private var offerBody: some View {
        VStack(alignment: .leading, spacing: 16) {
            Spacer().frame(height: 24)
            if offerScreen == .done {
                testOrProof
                primary(tr("connect.next"), action: close).accessibilityIdentifier("connect.next")
            } else {
                Text(tr(model.reconnect ? "connect.again.title" : "connect.question.title")).font(.system(size: 28, weight: .bold)).foregroundStyle(p.ink)
                body2(tr(model.reconnect ? "connect.again.text" : "connect.question.text"))
                primary(tr(model.reconnect ? "connect.connect" : "connect.yes")) {
                    model.stage = WatchSetup.offerStage(reconnect: model.reconnect, brand: model.brand)
                    model.wantsConnect = true
                    if model.stage == .permissions { model.grant(PermissionChecklist.missing(asked: model.asked), offer: true) }
                }.accessibilityIdentifier("connect.yes")
                Button { if Sources.noWatch() { close() } } label: {
                    Text(tr(model.reconnect ? "connect.later" : "connect.no")).font(.system(size: 16)).foregroundStyle(p.ink)
                        .frame(maxWidth: .infinity, minHeight: 52)
                        .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.ink2, lineWidth: 1))
                }.accessibilityIdentifier("connect.no")
            }
        }
        .padding(.horizontal, 24).padding(.vertical, 16)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// The permission checklist: the same before and after connecting.
    @ViewBuilder private var checklist: some View {
        body2(tr("connect.lead"))
        if !offer { outlined("watch.show") { model.stage = .brands } }
        VStack(spacing: 8) {
            allButton
            note(tr("connect.all.hint")).frame(maxWidth: .infinity)
        }
        if model.connectFailed { Text(tr("connect.fail")).font(.system(size: 15)).foregroundStyle(p.error) }
        VStack(spacing: 0) {
            ForEach(PermissionRow.allCases, id: \.self) { row in
                Rectangle().fill(p.ink2.opacity(0.2)).frame(height: 1)
                permissionRow(row)
            }
        }
        note(tr("connect.reads.only"))
        Button {
            if offer && model.step == .connected { model.reviewing = false } else { close() }
        } label: {
            Text(tr("connect.finish")).font(.system(size: 16)).foregroundStyle(p.ink)
                .frame(maxWidth: .infinity, minHeight: 48)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.ink2, lineWidth: 1))
        }.accessibilityIdentifier("connect.finish")
        note(tr("connect.foot")).frame(maxWidth: .infinity)
    }

    private var allButton: some View {
        let action = PermissionChecklist.primaryAction(asked: model.asked, connected: model.connected)
        let title = model.busy ? tr("connect.connecting")
            : tr(action == .grantAll ? "connect.all" : action == .connect ? "connect.connect" : "connect.all.done")
        let off = model.busy || action == .allGiven
        return Button { model.grant(PermissionChecklist.missing(asked: model.asked), offer: offer) } label: {
            Text(title).font(.system(size: 16, weight: .semibold)).foregroundStyle(off ? p.ink2 : p.onAccent)
                .lineLimit(1).minimumScaleFactor(0.8)
                .frame(maxWidth: .infinity, minHeight: 52).background(off ? p.surface : p.accent, in: RoundedRectangle(cornerRadius: 12))
        }.disabled(off).accessibilityIdentifier("connect.all")
    }

    /// Fixed height in every state: two lines are reserved for the explanation or the result, and the button keeps its place.
    private func permissionRow(_ row: PermissionRow) -> some View {
        let state = PermissionChecklist.rowState(row, asked: model.asked.contains(row), read: model.read)
        return HStack(spacing: 10) {
            mark(state)
            VStack(alignment: .leading, spacing: 2) {
                Text(tr("connect.perms.\(row.rawValue)")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink).lineLimit(1)
                Text(detail(row, state)).font(.system(size: 13)).foregroundStyle(state.isFound ? p.accent : p.ink2)
                    .lineLimit(2, reservesSpace: true).minimumScaleFactor(0.85)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            rowButton(row, state)
        }
        .padding(.vertical, 12)
        .accessibilityIdentifier("connect.row.\(row.rawValue)")
    }

    private func mark(_ state: RowState) -> some View {
        ZStack {
            if state.isFound {
                Circle().fill(p.accent)
                Image(systemName: "checkmark").font(.system(size: 14, weight: .bold)).foregroundStyle(p.onAccent)
            } else {
                Circle().stroke(p.ink2, lineWidth: 2)
                if state == .noData || state == .notShared { Rectangle().fill(p.ink2).frame(width: 12, height: 2) }
            }
        }
        .frame(width: 28, height: 28)
    }

    /// «Give permission» while not asked, «Check in Health» when asked and nothing arrived; otherwise an empty slot.
    private func rowButton(_ row: PermissionRow, _ state: RowState) -> some View {
        let review = state == .noData || state == .notShared
        return Button {
            if review { openHealth() } else { model.grant([row], offer: offer) }
        } label: {
            Text(tr(review ? "connect.row.review" : "connect.row.give")).font(.system(size: 13, weight: .semibold))
                .foregroundStyle(p.accent).multilineTextAlignment(.center).lineLimit(2).minimumScaleFactor(0.85)
                .padding(.horizontal, 6).frame(width: 100, height: 44)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.accent, lineWidth: 1))
        }
        .opacity(review || state == .notAsked ? 1 : 0)
        .disabled(model.busy || !(review || state == .notAsked))
        .accessibilityHidden(!(review || state == .notAsked))
        .accessibilityIdentifier("connect.row.\(row.rawValue).button")
    }

    private func detail(_ row: PermissionRow, _ state: RowState) -> String {
        switch state {
        case .notAsked: return tr("connect.why.\(row.rawValue)")
        case .reading: return tr("connect.result.reading")
        case .noData: return tr("connect.result.none")
        case .notShared: return tr("connect.result.notshared")
        case .foundResting(let days): return counted("connect.result.resting", days)
        case .found(let n, let total):
            if let total { return String(format: tr(total == 1 ? "connect.result.heart.one" : "connect.result.heart"), n, total) }
            return counted("connect.result.\(row.rawValue)", n)
        }
    }

    private func counted(_ key: String, _ n: Int) -> String { n == 1 ? tr(key + ".one") : String(format: tr(key), n) }

    @ViewBuilder private var status: some View {
        card {
            Text(tr("connect.status.title")).font(.system(size: 18, weight: .semibold)).foregroundStyle(p.accent)
            if let at = model.connectedAt {
                body2(String(format: tr("connect.since"), at.formatted(date: .abbreviated, time: .omitted)))
            }
            if model.connected { lastSync } else { warning(tr("connect.off")) }
            connectionTest
        }
    }

    @ViewBuilder private var lastSync: some View {
        body2(model.lastSuccess.map { String(format: tr("connect.last"), agoText(ConnectModel.ago(now: Date(), then: $0))) } ?? tr("connect.last.never"))
        if let kind = ConnectModel.errorKind(model.lastError) {
            Text(String(format: tr("connect.error"), errorText(kind))).font(.system(size: 15)).foregroundStyle(p.error)
        }
    }

    @ViewBuilder private var disconnectBlock: some View {
        Button { model.disconnect() } label: {
            Text(tr("connect.disconnect")).foregroundStyle(p.ink).frame(maxWidth: .infinity, minHeight: 48)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(p.ink2, lineWidth: 1))
        }.accessibilityIdentifier("connect.disconnect")
        Text(tr("connect.disconnect.note")).font(.system(size: 13)).foregroundStyle(p.ink2)
    }

    private var checkButton: some View {
        Button { model.check() } label: {
            Text(tr(model.checking ? "connect.result.reading" : "watch.check")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.accent)
                .frame(maxWidth: .infinity, minHeight: 48).overlay(RoundedRectangle(cornerRadius: 12).stroke(p.accent, lineWidth: 1))
        }.disabled(model.checking).accessibilityIdentifier("watch.check")
    }

    /// «Test my connection»: the four links are always on screen, with the same height before, during and after the test.
    @ViewBuilder private var connectionTest: some View {
        Text(tr(model.checking ? "check.running.text" : model.result.map { "check.\($0.outcome)" } ?? "check.intro"))
            .font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink).lineLimit(3, reservesSpace: true).minimumScaleFactor(0.85)
            .accessibilityIdentifier("check.outcome")
        VStack(alignment: .leading, spacing: 0) {
            ForEach(CheckStep.allCases, id: \.self) { step in
                Rectangle().fill(p.ink2.opacity(0.2)).frame(height: 1)
                checkRow(step)
            }
        }
        Button { model.check() } label: {
            Text(tr(model.checking ? "check.running" : model.result == nil ? "check.run" : "check.again"))
                .font(.system(size: 16, weight: .semibold)).foregroundStyle(p.onAccent)
                .frame(maxWidth: .infinity, minHeight: 52).background(p.accent, in: RoundedRectangle(cornerRadius: 12))
        }.disabled(model.checking).accessibilityIdentifier("check.run")
    }

    private func checkRow(_ step: CheckStep) -> some View {
        let mark = model.checking ? nil : model.result?.marks[step]
        return HStack(alignment: .top, spacing: 10) {
            ZStack {
                if mark == .ok {
                    Circle().fill(p.accent)
                    Image(systemName: "checkmark").font(.system(size: 14, weight: .bold)).foregroundStyle(p.onAccent)
                } else if mark == .missing {
                    Circle().fill(p.error)
                    Text("!").font(.system(size: 17, weight: .bold)).foregroundStyle(p.surface)
                } else {
                    Circle().stroke(p.ink2, lineWidth: 2)
                    if mark == .waiting { Text("…").font(.system(size: 15, weight: .bold)).foregroundStyle(p.ink2).offset(y: -3) }
                }
            }
            .frame(width: 28, height: 28).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(tr("check.\(step.rawValue)")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink)
                Text(checkDetail(step, mark)).font(.system(size: 13)).foregroundStyle(mark == .ok ? p.accent : mark == .missing ? p.error : p.ink2)
                    .lineLimit(3, reservesSpace: true).minimumScaleFactor(0.85)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.vertical, 10)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("check.\(step.rawValue)")
    }

    private func checkDetail(_ step: CheckStep, _ mark: CheckMark?) -> String {
        guard let result = model.result, let mark else { return tr(model.checking ? "check.running" : "check.untested") }
        if mark == .blocked { return tr("check.blocked") }
        switch step {
        case .connected: return tr(mark == .ok ? "check.connected.ok" : "check.connected.missing")
        case .watch:
            if result.lastWithoutDistance { return tr("check.watch.nodistance") }
            if let app = result.lastApp, let date = result.lastDate {
                return String(format: tr("check.watch.ok"), names([app]), date.formatted(date: .abbreviated, time: .shortened))
            }
            if case .otherApps(let apps) = result.verdict { return String(format: tr("watch.otherapps.settings"), names(apps)) }
            return tr("check.watch.missing")
        case .server:
            switch result.server {
            case .ok: return tr("check.server.ok")
            case .offline: return tr("check.server.offline")
            case .rejected: return tr("check.server.rejected")
            case .down, nil: return tr("check.server.down")
            }
        case .arrived: return mark == .ok ? String(format: tr("check.arrived.ok"), names(result.arrivedApps)) : tr("check.arrived.waiting")
        }
    }

    private func names(_ apps: [String]) -> String {
        var seen = Set<String>()
        return apps.map(ConnectModel.appLabel).filter { seen.insert($0).inserted }.joined(separator: ", ")
    }

    private func warning(_ text: String) -> some View {
        Text(text).font(.system(size: 15, weight: .semibold)).foregroundStyle(p.ink).fixedSize(horizontal: false, vertical: true)
    }

    /// Which watch, then what to turn on in its own app: without that Apple Health never gets the workouts.
    @ViewBuilder private var setupBody: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Button("‹ " + tr("watch.back"), action: goBack).accessibilityIdentifier("watch.back")
                Spacer()
                if !offer { Button(tr("connect.close"), action: close) }
            }.foregroundStyle(p.accent)
            if model.stage == .guide, let brand = model.brand { guide(brand) } else { brandList }
        }
        .padding(.horizontal, 24).padding(.vertical, 16)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder private var brandList: some View {
        title("watch.pick.title")
        body2(tr("watch.pick.text"))
        VStack(spacing: 0) {
            ForEach(WatchBrand.allCases, id: \.self) { brand in
                Button {
                    model.brand = brand
                    model.stage = WatchSetup.afterPicking(brand)
                } label: {
                    HStack {
                        Text(tr("watch.\(brand.rawValue).name")).font(.system(size: 17)).foregroundStyle(p.ink)
                        Spacer()
                        Text("›").font(.system(size: 20)).foregroundStyle(p.accent)
                    }
                    .frame(minHeight: 52).contentShape(Rectangle())
                }.accessibilityIdentifier("watch.\(brand.rawValue)")
                Rectangle().fill(p.ink2.opacity(0.2)).frame(height: 1)
            }
        }
    }

    @ViewBuilder private func guide(_ brand: WatchBrand) -> some View {
        if offer && brand.canConnect { stepLabel(SetupPosition(1, WatchSetup.testPosition(brand).total)) }
        title("watch.\(brand.rawValue).name")
        if brand.canConnect { body2(tr("watch.two")) }
        card { steps("watch.\(brand.rawValue).steps") }
        if brand.canConnect {
            primary(tr("watch.did")) { model.stage = .permissions }.accessibilityIdentifier("watch.did")
            if offer { outlined("watch.nowatch") { if Sources.noWatch() { close() } } }
        } else if offer {
            primary(tr("watch.nowatch")) { if Sources.noWatch() { close() } }.accessibilityIdentifier("watch.nowatch")
        }
    }

    private func goBack() {
        if model.stage == .guide { model.stage = .brands } else if offer { model.wantsConnect = false } else { model.stage = .permissions }
    }

    /// The end of the first start: the test, or the proof once a workout arrived. Granted permissions alone prove nothing.
    @ViewBuilder private var testOrProof: some View {
        let brand = model.brand ?? .other
        let verdict = model.verdict
        if case .arrived(let apps) = verdict {
            title("watch.proven.title")
            body2(String(format: tr("watch.proven.text"), names(apps)))
        } else if case .seen(let apps) = verdict {
            title("watch.seen.title")
            body2(String(format: tr("watch.seen.text"), names(apps)))
        } else {
            stepLabel(WatchSetup.testPosition(brand))
            title("watch.connected.title")
            body2(tr("watch.connected.text"))
            card { steps(brand == .apple ? "watch.test.steps.apple" : "watch.test.steps") }
            if case .otherApps(let apps) = verdict { warning(String(format: tr("watch.otherapps"), names(apps))) } else if model.checked && !model.checking {
                warning(tr("watch.checked"))
            }
            checkButton
            body2(tr("watch.test.later"))
            if brand.needsOwnApp {
                card {
                    Button { stepsOpen.toggle() } label: {
                        HStack {
                            Text(tr("watch.again")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink)
                            Spacer()
                            Text(stepsOpen ? "−" : "+").font(.system(size: 18)).foregroundStyle(p.accent)
                        }
                    }
                    if stepsOpen { steps("watch.\(brand.rawValue).steps") }
                }
            }
        }
    }

    private func title(_ key: String) -> some View { Text(tr(key)).font(.system(size: 28, weight: .bold)).foregroundStyle(p.ink) }

    private func steps(_ key: String) -> some View {
        Text(tr(key)).font(.system(size: 16)).lineSpacing(5).foregroundStyle(p.ink).fixedSize(horizontal: false, vertical: true)
    }

    private func stepLabel(_ at: SetupPosition) -> some View {
        Text(String(format: tr("watch.step"), at.step, at.total)).font(.system(size: 14, weight: .semibold)).foregroundStyle(p.accent)
    }

    private func outlined(_ key: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(tr(key)).font(.system(size: 16)).foregroundStyle(p.ink).frame(maxWidth: .infinity, minHeight: 48)
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(p.ink2, lineWidth: 1))
        }.accessibilityIdentifier(key)
    }

    /// «Your workouts do not show up?»: closed by default.
    @ViewBuilder private var help: some View {
        card {
            Button { helpOpen.toggle() } label: {
                HStack {
                    Text(tr("connect.help.title")).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.ink)
                    Spacer()
                    Text(helpOpen ? "−" : "+").font(.system(size: 18)).foregroundStyle(p.accent)
                }
            }
            if helpOpen {
                body2(tr("connect.help.apple"))
            }
        }
    }

    private func agoText(_ a: Ago) -> String {
        switch a.unit {
        case .now: return tr("connect.ago.now")
        case .minutes: return String(format: tr("connect.ago.min"), a.n)
        case .hours: return String(format: tr("connect.ago.h"), a.n)
        case .days: return String(format: tr("connect.ago.d"), a.n)
        }
    }

    private func errorText(_ k: ConnectErrorKind) -> String {
        switch k {
        case .noPermission: return tr("connect.err.permission")
        case .health: return tr("connect.err.health")
        case .network: return tr("connect.err.network")
        case .session: return tr("connect.err.session")
        case .limit: return tr("connect.err.limit")
        case .server: return tr("connect.err.server")
        case .rejected: return tr("connect.err.rejected")
        case .other: return tr("connect.err.other")
        }
    }

    /// The Health app (its permissions live in Sharing > Apps); this app's settings page if the Health link is refused.
    private func openHealth() {
        guard let health = URL(string: "x-apple-health://") else { return }
        UIApplication.shared.open(health) { ok in
            if !ok, let s = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(s) }
        }
    }

    private func body2(_ text: String) -> some View { Text(text).font(.system(size: 15)).foregroundStyle(p.ink2).fixedSize(horizontal: false, vertical: true) }

    private func primary(_ text: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(text).font(.system(size: 16, weight: .semibold)).foregroundStyle(p.onAccent)
                .frame(maxWidth: .infinity, minHeight: 52).background(p.accent, in: RoundedRectangle(cornerRadius: 12))
        }
    }

    private func note(_ text: String) -> some View {
        Text(text).font(.system(size: 13)).foregroundStyle(p.ink2).multilineTextAlignment(.center)
            .fixedSize(horizontal: false, vertical: true)
    }

    private func card<C: View>(@ViewBuilder _ content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10, content: content)
            .padding(16).frame(maxWidth: .infinity, alignment: .leading)
            .background(p.surface, in: RoundedRectangle(cornerRadius: 14))
    }
}
