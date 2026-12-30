import Foundation

/*
 * The report of where the path stands (`POST /api/app/conexion/estado`, docs/PLAN_CONECTAR.md section 6), so a failure can be
 * debugged without asking the person. Never distance, exact time, route, heart rate, activity names or e-mail.
 * Twin of Android `ConnectionReport.kt`.
 */

/// Why it is sent.
public enum ReportReason: String, Sendable { case change = "cambio", ran = "corri", test = "prueba", open = "abrir" }

/// One entry of `fuentes`: the newest run or walk the server has of a source, however old.
public struct SourceArrival: Equatable, Sendable {
    public var source: RunSource
    public var llegada: Llegada
    public init(source: RunSource, llegada: Llegada) { self.source = source; self.llegada = llegada }
}

public enum ReportReply: Equatable, Sendable {
    /// What arrived of the reported source; `sources` = of every one (nil = an older server, which does not say).
    case sent(Llegada?, sources: [SourceArrival]? = nil)
    /// Network or server: try again later.
    case unreachable
    /// The session is not accepted: keep it for when there is one.
    case noSession
    /// An older server, or a body it will not take: forget it, silently.
    case refused
}

public struct ReportDevice: Sendable {
    public var app: String
    public var system: String
    public var model: String
    /// HealthKit background delivery of workouts is on.
    public var background: Bool
    public init(app: String, system: String, model: String, background: Bool) {
        self.app = app; self.system = system; self.model = model; self.background = background
    }
}

public enum ReportBody {
    public static func build(device: ReportDevice, state: PhoneState, path: ConnectionPath, reason: ReportReason,
                             timeline: [TimelineStep], lastError: String?, tree: [String] = []) -> [String: Any] {
        let facts = PathGatherer.facts(state)
        func ago(_ t: Date) -> Int { max(0, Int(state.now.timeIntervalSince(t) / 60)) }
        var data: [String: Any] = [
            "app": device.app, "sistema": String("iOS \(device.system)".prefix(80)), "ios": device.system, "marca": "Apple",
            "modelo": String(device.model.prefix(80)), "health": state.health.rawValue,
            "permisos": state.asked.map(\.rawValue).sorted(), "segundo_plano": device.background, "conectada": state.connected,
        ]
        if let t = state.claimedAt { data["dijo_listo_hace_min"] = ago(t) }
        if let t = state.connectedAt { data["conectada_hace_min"] = ago(t) }
        if let t = state.lastSuccess { data["ultimo_ok_hace_min"] = ago(t) }
        if let lastError { data["ultimo_error"] = String(lastError.replacingOccurrences(of: " ", with: "_").prefix(80)) }
        if let server = state.server { data["servidor"] = server.rawValue }
        if !tree.isEmpty { data["arbol"] = Array(tree.prefix(SourceTree.maxReported)) }
        if let read = state.read {
            // The identifier of Apple's own apps carries a device id: it is cut off.
            var apps: [String] = []
            for app in read.apps.map({ $0.hasPrefix("com.apple.health.") ? "com.apple.health" : $0 }) where !apps.contains(app) {
                apps.append(app)
            }
            data["lectura"] = ["entrenos": read.workouts, "apps": apps.prefix(10).map { String($0.prefix(100)) },
                               "solo_distancia": state.source.map(read.distanceOnly) ?? false] as [String: Any]
            if let failure = read.failure { data["excepcion"] = String(failure.replacingOccurrences(of: " ", with: "_").prefix(80)) }
        }
        if let own = facts.own {
            data["nueva"] = ["hace_min": own.minutes, "sin_distancia": own.noDistance, "despues_de_conectar": own.afterConnect] as [String: Any]
        }
        let history: [[Any]] = timeline.map { [max(0, Int(state.now.timeIntervalSince($0.at))), $0.pathCase] }
        return ["plataforma": "ios", "elegida": state.source?.rawValue ?? NSNull(), "caso": path.pathCase.rawValue,
                "primero": path.first.rawValue, "segundo": path.second.rawValue, "motivo": reason.rawValue, "datos": data, "linea": history]
    }
}

/// Sends a report after the ones that are waiting; `keep` puts it in the queue when the server cannot be reached.
public final class ReportSender: @unchecked Sendable {
    private static let lock = RunLock()
    private let store: PathStore
    private let post: (Data) async -> ReportReply
    private let now: () -> Date

    public init(store: PathStore, post: @escaping (Data) async -> ReportReply, now: @escaping () -> Date = { Date() }) {
        self.store = store; self.post = post; self.now = now
    }

    /// Sends what is waiting, oldest first. False = something is still there.
    @discardableResult
    public func flush() async -> Bool {
        await Self.lock.acquire()
        let done = await flushLocked()
        await Self.lock.release()
        return done
    }

    public func send(_ body: [String: Any], keep: Bool) async -> ReportReply {
        await Self.lock.acquire()
        let reply = await sendLocked(body, keep: keep)
        await Self.lock.release()
        return reply
    }

    private func flushLocked() async -> Bool {
        let account = store.generation
        while let item = store.queue.first {
            let reply: ReportReply
            if let data = aged(item) { reply = await post(data) } else { reply = .refused }
            if account != store.generation { return true }   // signed out meanwhile: nothing of the old account is touched
            if reply == .unreachable || reply == .noSession { return false }
            store.queue = Array(store.queue.dropFirst())
        }
        return true
    }

    private func sendLocked(_ body: [String: Any], keep: Bool) async -> ReportReply {
        guard let data = try? JSONSerialization.data(withJSONObject: body, options: [.sortedKeys]) else { return .refused }
        let account = store.generation
        var reply = ReportReply.unreachable
        if await flushLocked() {
            if account != store.generation { return .refused }
            reply = await post(data)
        }
        if account != store.generation { return .refused }
        if keep && (reply == .unreachable || reply == .noSession), let text = String(data: data, encoding: .utf8) {
            store.queue += [QueuedReport(at: now(), body: text)]
        }
        return reply
    }

    /// The history says «seconds ago»: a report that waited is that much older.
    private func aged(_ item: QueuedReport) -> Data? {
        guard var body = (try? JSONSerialization.jsonObject(with: Data(item.body.utf8))) as? [String: Any] else { return nil }
        let waited = max(0, Int(now().timeIntervalSince(item.at)))
        if let history = body["linea"] as? [[Any]] {
            body["linea"] = history.map { step -> [Any] in
                guard step.count == 2, let seconds = (step[0] as? NSNumber)?.intValue else { return step }
                return [seconds + waited, step[1]]
            }
        }
        return try? JSONSerialization.data(withJSONObject: body, options: [.sortedKeys])
    }
}

/// What makes a report and keeps what the server answers (twin of Android `ConnectionReporter`).
public final class ConnectionReporter: @unchecked Sendable {
    private let store: PathStore
    private let sender: ReportSender

    public init(store: PathStore, post: @escaping (Data) async -> ReportReply) {
        self.store = store
        sender = ReportSender(store: store, post: post)
    }

    /// Two reports with the same one say nothing new.
    public static func signature(_ source: RunSource?, _ path: ConnectionPath) -> String {
        "\(source?.rawValue ?? ""):\(path.pathCase.rawValue):\(path.first.rawValue):\(path.second.rawValue)"
    }

    /// Sends where one source of `state` stands, with the codes of the whole tree, and keeps what the server says it has.
    /// A change that cannot be sent waits in the queue.
    @discardableResult
    public func send(_ state: PhoneState, reason: ReportReason, device: ReportDevice, lastError: String?,
                     tree: [String] = []) async -> ReportReply {
        let path = ConnectionPath.of(PathGatherer.facts(state))
        let account = store.generation
        var timeline: [TimelineStep] = []
        if let source = state.source {
            timeline = store.timeline(source)
            if timeline.last?.pathCase != path.pathCase.rawValue { timeline += [TimelineStep(at: state.now, pathCase: path.pathCase.rawValue)] }
            store.setTimeline(source, timeline)
            store.setReported(source, Self.signature(source, path))
        }
        let body = ReportBody.build(device: device, state: state, path: path, reason: reason, timeline: timeline, lastError: lastError,
                                    tree: tree)
        let reply = await sender.send(body, keep: reason != .open)
        if account == store.generation, case .sent(let there, let sources) = reply {
            if let sources {
                for other in RunSource.allCases { store.setLlegada(other, sources.first { $0.source == other }?.llegada) }
            }
            if let source = state.source { store.setLlegada(source, there) }
        }
        return reply
    }

    public func flush() async { await sender.flush() }
}
