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

    /// The focused source of the tree; until several could be added, the only one.
    public var source: RunSource? {
        get { kv.string(Self.choiceKey).flatMap(RunSource.init(rawValue:)) }
        set { kv.set(newValue?.rawValue, for: Self.choiceKey) }
    }

    /// The sources added by hand, oldest first. They stay through a sign out, like the choice.
    public private(set) var added: [RunSource] {
        get { (kv.string(name("sources")) ?? "").split(separator: ",").compactMap { RunSource(rawValue: String($0)) } }
        set { kv.set(newValue.map(\.rawValue).joined(separator: ","), for: name("sources")) }
    }

    /// Adds it (one that cannot connect here never enters the tree) and leaves it focused.
    public func add(_ value: RunSource) {
        if value.canConnect && !added.contains(value) { added += [value] }
        set("removed_\(value.rawValue)", nil)
        source = value
    }

    /// Tapping a source of the tree: a detected one does not become an added one.
    public func focus(_ value: RunSource) {
        added = added   // written down first, so that the next launch does not take the focused one for added
        source = value
    }

    /// When it was taken off the tree: only a run newer than that brings it back.
    public func removedAt(_ source: RunSource) -> Date? { date("removed_\(source.rawValue)") }

    /// «Take it off the tree»: nothing is disconnected.
    public func remove(_ value: RunSource, at: Date) {
        added = added.filter { $0 != value }
        if source == value { source = added.first }
        // What arrived stays: it says when a newer one does.
        for key in ["claimed", "ran_at", "ran_newest", "timeline", "reported"] { kv.set(nil, for: name("\(key)_\(value.rawValue)")) }
        set("removed_\(value.rawValue)", at)
    }

    /// Once, on the first launch of this version: what an older one kept for its only source becomes an added one, with its
    /// history. Connected, a watch opens as it was.
    public func migrate(connected: Bool, now: Date) {
        guard let old = source, kv.string(name("sources")) == nil else { return }
        added = old.canConnect ? [old] : []
        // A phone app may have been picked without ever doing its step: the runs of another one kept the phone connected.
        if connected && !old.isPhoneApp && claimedAt(old) == nil { claim(old, at: now) }
        for key in ["ran_at", "ran_newest", "timeline", "reported"] {
            guard let value = kv.string(name(key)) else { continue }
            kv.set(value, for: name("\(key)_\(old.rawValue)"))
            kv.set(nil, for: name(key))
        }
    }

    private static let sourceKeys = ["removed", "claimed", "llegada", "ran_at", "ran_newest", "timeline", "reported"]

    public func claimedAt(_ source: RunSource) -> Date? { date("claimed_\(source.rawValue)") }
    public func claim(_ source: RunSource, at: Date) { set("claimed_\(source.rawValue)", at) }

    /// When the person said «I ran and it does not show».
    public func ranAt(_ source: RunSource) -> Date? { date("ran_at_\(source.rawValue)") }
    /// The end of the newest run known then: only a newer one ends it.
    public func ranNewest(_ source: RunSource) -> Date? { date("ran_newest_\(source.rawValue)") }
    public func setRan(_ source: RunSource, at: Date?, newest: Date?) {
        set("ran_at_\(source.rawValue)", at)
        set("ran_newest_\(source.rawValue)", newest)
    }

    public func llegada(_ source: RunSource) -> Llegada? { decoded("llegada_\(source.rawValue)") }
    public func setLlegada(_ source: RunSource, _ value: Llegada?) { encode("llegada_\(source.rawValue)", value) }

    /// The cases this source went through, oldest first.
    public func timeline(_ source: RunSource) -> [TimelineStep] { decoded("timeline_\(source.rawValue)") ?? [] }
    public func setTimeline(_ source: RunSource, _ value: [TimelineStep]) {
        encode("timeline_\(source.rawValue)", Array(value.suffix(Self.timelineSize)))
    }

    /// Source, case and looks of its last report: a different one is a change.
    public func reported(_ source: RunSource) -> String? { kv.string(name("reported_\(source.rawValue)")) }
    public func setReported(_ source: RunSource, _ value: String?) { kv.set(value, for: name("reported_\(source.rawValue)")) }

    public var dailyAt: Date? { get { date("daily_at") } set { set("daily_at", newValue) } }

    /// Reports that could not be sent, oldest first.
    public var queue: [QueuedReport] {
        get { decoded("queue") ?? [] }
        set { encode("queue", newValue.isEmpty ? nil : Array(newValue.suffix(Self.queueSize))) }
    }

    /// Grows at every sign out: a send that was in flight then must not write anything.
    public var generation: Int { Int(kv.string(name("generation")) ?? "") ?? 0 }

    /// Sign out: nothing of this account may reach the next one. The sources and the choice stay, to connect them again.
    public func clearAccount() {
        kv.set(String(generation + 1), for: name("generation"))
        for source in RunSource.allCases {
            for key in Self.sourceKeys { kv.set(nil, for: name("\(key)_\(source.rawValue)")) }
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
