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
    static let store = PathStore(DefaultsKeyValue())
    private static let reporter = ConnectionReporter(store: store, post: post)

    private static func post(_ body: Data) async -> ReportReply {
        guard let session = SessionStore.read() else { return .noSession }
        let api = AppAPI(base: AppConfig.baseURL,
                         transport: URLSessionTransport(userAgent: AppURLs.applicationName(version: AppConfig.version), session: session))
        return await api.reportConnection(body: body, connection: Sources.currentKey)
    }

    /// The connect screen is showing: it reports for itself.
    @MainActor static var screenOpen = false

    /// The stored choice; someone connected by an older version gets it from what already arrived (nothing is reset).
    static func source() -> RunSource? {
        if let picked = store.source { return picked }
        let found = PathEntry.inferred(connected: Sources.isConnected, origins: Sources.origins)
        if let found { store.source = found }
        return found
    }

    /// What is stored now; `read`, `asked` and `answer` are what this visit found.
    static func state(source: RunSource?, asked: Set<PermissionRow>, read: TestRead?, answer: ServerAnswer?, serverAnswered: Bool) -> PhoneState {
        var s = PhoneState(source: source, now: Date())
        s.health = Sources.status() == .available ? .ok : .unsupported
        s.claimedAt = source.flatMap(store.claimedAt)
        s.asked = asked
        s.connected = Sources.isConnected
        s.connectedAt = Sources.connectedAt
        s.read = read
        s.server = PathGatherer.server(answer, lastError: Sources.lastError)
        s.llegada = source.flatMap(store.llegada)
        s.serverAnswered = serverAnswered
        s.runOrigins = Sources.runOrigins
        s.lastSuccess = Sources.lastSuccess
        s.ranAt = store.ranAt
        s.ranNewest = store.ranNewest
        // A newer run, or a day, ends the «I ran and it does not show».
        if s.ranAt != nil && read != nil && !PathGatherer.facts(s).ran {
            store.ranAt = nil
            store.ranNewest = nil
        }
        return s
    }

    @discardableResult
    static func report(_ state: PhoneState, reason: ReportReason) async -> ReportReply {
        let background = Sources.backgroundDelivery
        let (version, system) = await MainActor.run { (AppConfig.version, UIDevice.current.systemVersion) }
        let device = ReportDevice(app: version, system: system, model: machine(), background: background)
        return await reporter.send(state, reason: reason, device: device, lastError: Sources.lastError)
    }

    static func flush() async {
        guard SessionStore.read() != nil, !store.queue.isEmpty else { return }
        await reporter.flush()
    }

    /// Once a day, on opening the app, when the path of the chosen app or watch is not fine.
    static func onAppOpen() async {
        await flush()
        if await screenOpen { return }
        guard SessionStore.read() != nil, let source = source() else { return }
        if let last = store.dailyAt, Date().timeIntervalSince(last) < 86400 { return }
        let asked = await Sources.askedRows()
        let read = await Sources.testRead(asked, source: source)
        let state = state(source: source, asked: asked, read: read, answer: nil, serverAnswered: false)
        if ConnectionPath.of(PathGatherer.facts(state)).pathCase.isGood { return }
        if case .sent = await report(state, reason: .open) { store.dailyAt = Date() }
    }

    /// The hardware identifier (`iPhone15,2`), never the name the person gave the phone.
    private static func machine() -> String {
        var info = utsname()
        uname(&info)
        return withUnsafeBytes(of: &info.machine) { String(decoding: $0.prefix { $0 != 0 }, as: UTF8.self) }
    }
}
