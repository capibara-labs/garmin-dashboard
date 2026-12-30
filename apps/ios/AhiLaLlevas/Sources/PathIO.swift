import Foundation
import UIKit
import AhiCore

private final class DefaultsKeyValue: KeyValue {
    private let d = UserDefaults.standard
    func string(_ key: String) -> String? { d.string(forKey: key) }
    func set(_ value: String?, for key: String) {
        if let value { d.set(value, forKey: key) } else { d.removeObject(forKey: key) }
    }
}

/// The phone side of the «connect» path: reads what `PathGatherer` needs and sends the report. Nothing here blocks the screen.
enum PathIO {
    static let store: PathStore = {
        let store = PathStore(DefaultsKeyValue())
        store.migrate(connected: Sources.isConnected, now: Date())
        return store
    }()
    private static let reporter = ConnectionReporter(store: store, post: post)

    private static func post(_ body: Data) async -> ReportReply {
        guard let session = SessionStore.read() else { return .noSession }
        let api = AppAPI(base: AppConfig.baseURL,
                         transport: URLSessionTransport(userAgent: AppURLs.applicationName(version: AppConfig.version, build: AppConfig.build), session: session))
        return await api.reportConnection(body: body, connection: Sources.currentKey)
    }

    /// The connect screen is showing: it reports for itself.
    @MainActor static var screenOpen = false

    /// Someone connected by an older version may have no stored choice: it comes from what already arrived (nothing is reset).
    static func inferSource() {
        guard store.source == nil, let found = PathEntry.inferred(connected: Sources.isConnected, origins: Sources.origins) else { return }
        store.add(found)
    }

    /// What is stored now: what is true for the phone, and one state per source of the tree. `read`, `asked` and `answer` are
    /// what this visit found.
    static func states(asked: Set<PermissionRow>, read: TestRead?, answer: ServerAnswer?,
                       answered: (RunSource) -> Bool) -> (phone: PhoneState, sources: [PhoneState]) {
        var phone = PhoneState(source: nil, now: Date())
        phone.health = Sources.status() == .available ? .ok : .unsupported
        phone.asked = asked
        phone.connected = Sources.isConnected
        phone.connectedAt = Sources.connectedAt
        phone.read = read
        phone.server = PathGatherer.server(answer, lastError: Sources.lastError)
        phone.runOrigins = Sources.runOrigins
        phone.lastSuccess = Sources.lastSuccess
        let states = SourceList.states(store: store, phone: phone, answered: answered)
        // A newer run, or a day, ends the «I ran and it does not show».
        for state in states where state.ranAt != nil && read != nil && !PathGatherer.facts(state).ran {
            if let source = state.source { store.setRan(source, at: nil, newest: nil) }
        }
        return (phone, states)
    }

    @discardableResult
    static func report(_ state: PhoneState, reason: ReportReason, tree: [String]) async -> ReportReply {
        let background = Sources.backgroundDelivery
        let (version, system) = await MainActor.run { (AppConfig.version, UIDevice.current.systemVersion) }
        let device = ReportDevice(app: version, system: system, model: machine(), background: background)
        return await reporter.send(state, reason: reason, device: device, lastError: Sources.lastError, tree: tree)
    }

    static func flush() async {
        guard SessionStore.read() != nil, !store.queue.isEmpty else { return }
        await reporter.flush()
    }

    /// Once a day, on opening the app: the first source of the tree that is not fine.
    static func onAppOpen() async {
        await flush()
        if await screenOpen { return }
        guard SessionStore.read() != nil else { return }
        if let last = store.dailyAt, Date().timeIntervalSince(last) < 86400 { return }
        inferSource()
        let asked = await Sources.askedRows()
        let read = await Sources.testRead(asked)
        let states = states(asked: asked, read: read, answer: nil, answered: { _ in false }).sources
        guard let state = states.first(where: { !ConnectionPath.of(PathGatherer.facts($0)).pathCase.isGood }) else { return }
        if case .sent = await report(state, reason: .open, tree: SourceList.codes(states)) { store.dailyAt = Date() }
    }

    /// The hardware identifier (`iPhone15,2`), never the name the person gave the phone.
    private static func machine() -> String {
        var info = utsname()
        uname(&info)
        return withUnsafeBytes(of: &info.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
    }
}
