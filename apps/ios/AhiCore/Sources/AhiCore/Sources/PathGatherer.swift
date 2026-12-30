import Foundation

/// What was read on the phone, before it becomes `PathFacts`.
public struct PhoneState: Equatable {
    public var source: RunSource?
    public var now: Date
    public var health: PathHealth = .ok
    public var claimedAt: Date?
    /// The Health rows the system already asked about (it never says what was answered).
    public var asked: Set<PermissionRow> = []
    public var connected = false
    public var connectedAt: Date?
    /// The test read; nil = it has not answered.
    public var read: TestRead?
    /// What the last real exchange with the server said; nil = nothing is known.
    public var server: PathServer?
    /// What the server last said it has of the chosen app.
    public var llegada: Llegada?
    /// The server answered this time: then only what it said counts as arrived.
    public var serverAnswered = false
    /// The apps whose runs or walks this phone already uploaded.
    public var runOrigins: [String] = []
    public var lastSuccess: Date?
    public var ranAt: Date?
    /// The end of the newest run known when the person said it.
    public var ranNewest: Date?

    public init(source: RunSource?, now: Date) { self.source = source; self.now = now }
}

/// The pure step from what the phone holds to the facts of the path (twin of Android `PathGatherer`).
public enum PathGatherer {
    /// «I ran and it does not show» is forgotten after this.
    public static let ranFor: TimeInterval = 24 * 3600
    /// The server rounds to minutes: a run that ends this close to the one it has is the same one.
    static let sameRun: TimeInterval = 5 * 60

    /// Apple never says whether reading was refused: asked, until something can actually be read.
    public static func permission(asked: Set<PermissionRow>, read: TestRead?) -> PathPermission {
        guard asked.contains(.workouts) else { return .none }
        return (read?.workouts ?? 0) > 0 ? .ok : .asked
    }

    /// What the test of the connection answered, or else what the last sync failed with.
    public static func server(_ answer: ServerAnswer?, lastError: String?) -> PathServer? {
        switch answer {
        case .ok: return .ok
        case .offline: return .offline
        case .down: return .down
        case .rejected: return .rejected
        case nil:
            switch ConnectModel.errorKind(lastError) {
            case .network: return .offline
            case .session: return .session
            case .server, .limit: return .down
            default: return nil
            }
        }
    }

    /// The newest run or walk of the chosen app.
    public static func newest(_ source: RunSource, _ read: TestRead) -> (origin: String, run: RunSeen)? {
        read.runs.filter { source.counts($0.key) }.max { $0.value.end < $1.value.end }.map { ($0.key, $0.value) }
    }

    /// The newest run or walk of an app that is not the chosen one.
    public static func otherOrigin(_ source: RunSource, _ read: TestRead) -> String? {
        read.runs.filter { !source.counts($0.key) }.max { $0.value.end < $1.value.end }?.key
    }

    public static func facts(_ s: PhoneState) -> PathFacts {
        guard let source = s.source else { return PathFacts() }
        let run = s.read.flatMap { newest(source, $0)?.run }
        let own = run.map { run in
            OwnRun(afterConnect: s.connectedAt.map { run.end > $0 } ?? false, noDistance: run.withoutDistance,
                   minutes: max(0, Int(s.now.timeIntervalSince(run.end) / 60)))
        }
        let arrived = arrived(s, source, run, own)
        var f = PathFacts(source: source)
        f.health = s.health
        f.claimed = s.claimedAt != nil
        f.permission = permission(asked: s.asked, read: s.read)
        f.connected = s.connected
        f.read = s.read != nil
        f.own = own
        f.others = own == nil && s.read.map { otherOrigin(source, $0) != nil } == true
        f.distanceOnly = s.read?.distanceOnly == true
        f.server = s.server
        f.arrived = arrived
        f.ran = stillRan(s)
        return f
    }

    /// The end of the newest run of the chosen app known anywhere: on the phone or in the server.
    public static func newestKnown(_ s: PhoneState) -> Date? {
        let phone = s.source.flatMap { source in s.read.flatMap { newest(source, $0)?.run.end } }
        return [phone, s.llegada?.endedAt].compactMap { $0 }.max()
    }

    /// «I ran» ends after a day, or when a run newer than what was known then shows.
    private static func stillRan(_ s: PhoneState) -> Bool {
        guard let at = s.ranAt, s.now.timeIntervalSince(at) < ranFor else { return false }
        guard let newest = newestKnown(s) else { return true }
        return s.ranNewest.map { newest <= $0.addingTimeInterval(sameRun) } ?? false
    }

    private static func arrived(_ s: PhoneState, _ source: RunSource, _ run: RunSeen?, _ own: OwnRun?) -> Arrived? {
        let news = own?.afterConnect == true
        if let there = s.llegada {
            return Arrived(counts: there.counts, older: news && run!.end > there.endedAt.addingTimeInterval(sameRun))
        }
        // The server does not answer, but this phone did upload a run of this app.
        if s.serverAnswered || !s.runOrigins.contains(where: source.counts) { return nil }
        return Arrived(counts: true, older: news && s.lastSuccess.map { run!.end > $0 } == true)
    }
}

/// How the screen opens, from the web's settings row (`AhiApp.conectarReloj`) or the first start (twin of Android `PathEntry`).
public enum PathEntry {
    /// Someone connected by an older version never picked: when what they uploaded points to exactly one known app or watch,
    /// that is it. Nil = ask. Nothing about the connection changes either way.
    public static func inferred(connected: Bool, origins: [String]) -> RunSource? {
        connected ? RunSource.inferred(origins: origins) : nil
    }

    /// The question shows first on the first start (except when connecting again with a known choice) and whenever nothing is
    /// picked. From settings with a choice the screen opens straight on the picture.
    public static func startsOnQuestion(offer: Bool, reconnect: Bool, source: RunSource?) -> Bool {
        source == nil || (offer && !reconnect)
    }
}
