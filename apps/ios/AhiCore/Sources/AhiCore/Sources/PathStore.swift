import Foundation

/// Values by name: `UserDefaults` on the phone, a dictionary in the tests.
public protocol KeyValue: AnyObject {
    func string(_ key: String) -> String?
    func set(_ value: String?, for key: String)
}

/// The newest run or walk of the chosen app the server has (`llegada` of the report answer).
public struct Llegada: Codable, Equatable, Sendable {
    public var app: String
    public var km: Double
    public var durationS: Int
    public var endedAt: Date
    public var counts: Bool
    public var reason: String?
    public init(app: String, km: Double, durationS: Int, endedAt: Date, counts: Bool, reason: String? = nil) {
        self.app = app; self.km = km; self.durationS = durationS; self.endedAt = endedAt; self.counts = counts; self.reason = reason
    }
}

public struct TimelineStep: Codable, Equatable, Sendable {
    public var at: Date
    public var pathCase: String
    public init(at: Date, pathCase: String) { self.at = at; self.pathCase = pathCase }
}

/// What the «connect» path remembers (twin of Android `PathStore`). The choice keeps the name it has had since the brand picker,
/// so what an installed app already stored is still there. Everything else belongs to the signed-in account.
public final class PathStore: @unchecked Sendable {
    public static let choiceKey = "watch.brand"
    public static let queueSize = 20
    public static let timelineSize = 10

    private let kv: KeyValue

    public init(_ kv: KeyValue) { self.kv = kv }

    public var source: RunSource? {
        get { kv.string(Self.choiceKey).flatMap(RunSource.init(rawValue:)) }
        set { kv.set(newValue?.rawValue, for: Self.choiceKey) }
    }

    public func claimedAt(_ source: RunSource) -> Date? { date("claimed_\(source.rawValue)") }
    public func claim(_ source: RunSource, at: Date) { set("claimed_\(source.rawValue)", at) }

    /// When the person said «I ran and it does not show».
    public var ranAt: Date? { get { date("ran_at") } set { set("ran_at", newValue) } }
    /// The end of the newest run known then: only a newer one ends it.
    public var ranNewest: Date? { get { date("ran_newest") } set { set("ran_newest", newValue) } }

    public func llegada(_ source: RunSource) -> Llegada? { decoded("llegada_\(source.rawValue)") }
    public func setLlegada(_ source: RunSource, _ value: Llegada?) { encode("llegada_\(source.rawValue)", value) }

    /// The cases this phone went through, oldest first.
    public var timeline: [TimelineStep] {
        get { decoded("timeline") ?? [] }
        set { encode("timeline", Array(newValue.suffix(Self.timelineSize))) }
    }

    /// Source, case and looks of the last report: a different one is a change.
    public var reported: String? { get { kv.string(name("reported")) } set { kv.set(newValue, for: name("reported")) } }

    public var dailyAt: Date? { get { date("daily_at") } set { set("daily_at", newValue) } }

    /// Reports that could not be sent, oldest first.
    public var queue: [QueuedReport] {
        get { decoded("queue") ?? [] }
        set { encode("queue", newValue.isEmpty ? nil : Array(newValue.suffix(Self.queueSize))) }
    }

    /// Grows at every sign out: a send that was in flight then must not write anything.
    public var generation: Int { Int(kv.string(name("generation")) ?? "") ?? 0 }

    /// Sign out: nothing of this account may reach the next one. The choice stays, to connect it again.
    public func clearAccount() {
        kv.set(String(generation + 1), for: name("generation"))
        for source in RunSource.allCases {
            kv.set(nil, for: name("claimed_\(source.rawValue)"))
            kv.set(nil, for: name("llegada_\(source.rawValue)"))
        }
        for key in ["ran_at", "ran_newest", "timeline", "reported", "daily_at", "queue"] { kv.set(nil, for: name(key)) }
    }

    private func name(_ key: String) -> String { "path.\(key)" }
    private func date(_ key: String) -> Date? { kv.string(name(key)).flatMap(Double.init).map(Date.init(timeIntervalSince1970:)) }
    private func set(_ key: String, _ value: Date?) { kv.set(value.map { String($0.timeIntervalSince1970) }, for: name(key)) }

    private func decoded<T: Decodable>(_ key: String) -> T? {
        kv.string(name(key)).flatMap { try? JSONDecoder().decode(T.self, from: Data($0.utf8)) }
    }

    private func encode<T: Encodable>(_ key: String, _ value: T?) {
        let data = value.flatMap { try? JSONEncoder().encode($0) }
        kv.set(data.flatMap { String(data: $0, encoding: .utf8) }, for: name(key))
    }
}

/// A report that waits for a connection; `body` is its JSON text.
public struct QueuedReport: Codable, Equatable, Sendable {
    public var at: Date
    public var body: String
    public init(at: Date, body: String) { self.at = at; self.body = body }
}
