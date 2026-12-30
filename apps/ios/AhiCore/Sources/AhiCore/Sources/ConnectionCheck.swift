import Foundation

/// What the server said to «would you accept an upload of this phone?».
public enum ServerAnswer: Equatable, Sendable { case ok, offline, rejected, down }

/// The links of the chain, in the order the data travels.
public enum CheckStep: String, CaseIterable, Sendable { case connected, watch, server, arrived }

public enum CheckMark: Equatable, Sendable {
    case ok
    /// The person (or the server) has something to fix here.
    case missing
    /// Nothing wrong: the next workout will tell.
    case waiting
    /// An earlier link is missing, so this one was not tried.
    case blocked
}

public enum CheckOutcome: Equatable, Sendable { case works, waiting, broken }

/// The result of «Test my connection»: every link tried for real, one by one. Port of Android `ConnectionCheck`.
public struct ConnectionCheck: Equatable, Sendable {
    public let marks: [CheckStep: CheckMark]
    public let verdict: WatchVerdict
    public let server: ServerAnswer?
    /// The newest workout the phone holds of the watch's app.
    public let lastApp: String?
    public let lastDate: Date?
    /// That workout is a run or walk without distance, so it is not counted.
    public let lastWithoutDistance: Bool
    public let arrivedApps: [String]

    /// `read` = nil without the workouts permission; `server` = nil when there was no connection to ask with.
    public init(connected: Bool, brand: RunSource?, read: TestRead?, server: ServerAnswer?, origins: [String]) {
        let ready = connected && read != nil
        // Judged without what arrived before: the question is whether the phone sees the watch today.
        verdict = WatchSetup.verdict(brand: brand, origins: [], read: read)
        self.server = server
        let arrived = WatchSetup.proven(source: brand, origins: origins)
        arrivedApps = arrived
        var newest: (app: String, date: Date)?
        if case .seen(let apps) = verdict {
            for app in apps { if let date = read?.latest[app], newest.map({ date > $0.date }) ?? true { newest = (app, date) } }
        }
        lastApp = newest?.app
        lastDate = newest?.date
        lastWithoutDistance = newest.map { read?.withoutDistance.contains($0.app) == true } ?? false
        var marks: [CheckStep: CheckMark] = [.connected: ready ? .ok : .missing]
        if read == nil { marks[.watch] = .blocked } else if case .seen = verdict, !lastWithoutDistance { marks[.watch] = .ok } else { marks[.watch] = .missing }
        marks[.server] = !connected ? .blocked : server == .ok ? .ok : .missing
        marks[.arrived] = !connected ? .blocked : arrived.isEmpty ? .waiting : .ok
        self.marks = marks
    }

    public var outcome: CheckOutcome {
        if marks.values.contains(.missing) { return .broken }
        return marks.values.contains(.waiting) ? .waiting : .works
    }
}
