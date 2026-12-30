import Foundation
import HealthKit

/// The rows of the «Connect your watch» checklist, in screen order.
public enum PermissionRow: String, CaseIterable {
    case workouts, heart, sleep, hrv

    /// The workout sync kinds behind the row (sleep and HRV sync apart, see `SleepSync`).
    public var kinds: Set<HkKind> {
        switch self {
        case .workouts: return [.workout, .distance]
        case .heart: return [.heartRate, .resting]
        case .sleep, .hrv: return []
        }
    }
}

/// The newest run or walk one app saved.
public struct RunSeen: Equatable {
    public var end: Date
    /// Nil or 0 = no distance.
    public var meters: Double?
    public var seconds: Int
    public var withoutDistance: Bool
    public init(end: Date, meters: Double? = nil, seconds: Int = 0, withoutDistance: Bool = false) {
        self.end = end; self.meters = meters; self.seconds = seconds; self.withoutDistance = withoutDistance
    }
}

/// What the test read found in the last `days` days. It stays on the phone: nothing of it is uploaded.
public struct TestRead: Equatable {
    public static let days = 30
    /// How far back it looks only to know which apps save runs. Nothing of this is uploaded: the sync starts when connecting.
    public static let appDays = 90

    public var workouts: Int
    public var workoutsWithHeart: Int
    public var restingDays: Int
    public var nights: Int
    public var hrvNights: Int
    /// The apps that saved those workouts (source identifiers, first seen first): they tell whether the watch's own app writes here.
    public var apps: [String]

    /// The end of the newest workout of each of those apps.
    public var latest: [String: Date]
    /// The apps whose newest workout is a run or walk without distance: it is not counted (`StandardConverter`).
    public var withoutDistance: Set<String>
    /// The newest run or walk of each app: what the connect picture is judged by.
    public var runs: [String: RunSeen] = [:]
    /// The apps that saved distance samples: an app that is here but saved no workout shares only the distance.
    public var distanceApps: [String] = []
    /// The kind of error of the workouts read, without its message (nil = it went through).
    public var failure: String?

    public init(workouts: Int = 0, workoutsWithHeart: Int = 0, restingDays: Int = 0, nights: Int = 0, hrvNights: Int = 0, apps: [String] = [],
                latest: [String: Date] = [:], withoutDistance: Set<String> = []) {
        self.workouts = workouts; self.workoutsWithHeart = workoutsWithHeart; self.restingDays = restingDays
        self.nights = nights; self.hrvNights = hrvNights; self.apps = apps; self.latest = latest; self.withoutDistance = withoutDistance
    }

    /// The source's app saved distance but no workout at all. Only for an app that writes its own distance: the iPhone itself
    /// counts walking distance all day, so for the Apple Watch (or an unknown watch) it would say nothing.
    public func distanceOnly(_ source: RunSource) -> Bool {
        guard let app = source.app, app != .apple, !apps.contains(where: { ConnectModel.knownApp($0) == app }) else { return false }
        return distanceApps.contains { ConnectModel.knownApp($0) == app }
    }

    /// Reads only what the asked rows allow; a type that cannot be read counts as nothing found.
    public static func run(rows: Set<PermissionRow>, hk: HkGateway, sleep: SleepGateway, now: Date = Date(),
                           zone: TimeZone = .current) async -> TestRead {
        let from = now.addingTimeInterval(-Double(days) * 86400)
        var read = TestRead()
        var sessions: [HkSession] = []
        if rows.contains(.workouts) {
            let far = now.addingTimeInterval(-Double(appDays) * 86400)
            do { sessions = try await hk.sessionsModifiedSince(far, now: now, extras: []) } catch {
                read.failure = String(describing: type(of: error))
            }
        }
        // The counts of the checklist stay at `days`.
        let recent = sessions.filter { $0.end >= from }
        read.workouts = recent.count
        for s in sessions {
            if !read.apps.contains(s.origin) { read.apps.append(s.origin) }
            read.latest[s.origin] = max(read.latest[s.origin] ?? s.end, s.end)
        }
        for app in read.apps {
            guard let s = sessions.filter({ $0.origin == app }).max(by: { $0.end < $1.end }),
                  StandardConverter.needsDistance.contains(ExerciseTypes.typeKey(s.activityType)) else { continue }
            // A read that fails says nothing.
            do { if (try await hk.distanceM(s) ?? 0) <= 0 { read.withoutDistance.insert(app) } } catch {}
        }
        let onFoot = sessions.filter { StandardConverter.needsDistance.contains(ExerciseTypes.typeKey($0.activityType)) }
        for app in Set(onFoot.map(\.origin)) {
            guard let s = onFoot.filter({ $0.origin == app }).max(by: { $0.end < $1.end }) else { continue }
            var run = RunSeen(end: s.end, seconds: Int(s.activeDurationS ?? s.end.timeIntervalSince(s.start)))
            // A read that fails says nothing about the distance.
            do {
                run.meters = try await hk.distanceM(s)
                run.withoutDistance = (run.meters ?? 0) <= 0
            } catch {}
            read.runs[app] = run
        }
        if rows.contains(.workouts) { read.distanceApps = (try? await hk.distanceOrigins(from, now: now)) ?? [] }
        if rows.contains(.heart) {
            for s in recent where !((try? await hk.heartSamples(s)) ?? []).isEmpty { read.workoutsWithHeart += 1 }
            let resting = (try? await hk.restingSince(from, now: now)) ?? []
            read.restingDays = Set(resting.map { day($0.time, zone: zone) }).count
        }
        if rows.contains(.sleep) { read.nights = nights((try? await sleep.sleepSamples(from: from, to: now)) ?? [], zone: zone) }
        if rows.contains(.hrv) { read.hrvNights = hrvNights((try? await sleep.hrvSamples(from: from, to: now)) ?? [], zone: zone) }
        return read
    }

    /// Nights with sleep, with the server's rule (dashboard/metricas/noches.py): the night of the local date of start + 6 h,
    /// only for sleep that starts between 18:00 and 12:00 (the rest are naps).
    public static func nights(_ samples: [RawSleep], zone: TimeZone) -> Int {
        let asleep = samples.filter { s in
            guard let kind = SleepUpload.kind(s.value), kind != "cama", kind != "despierto", s.end > s.start else { return false }
            let hour = hourOf(s.start, zone: zone)
            return hour >= 18 || hour < 12
        }
        return Set(asleep.map { day($0.start.addingTimeInterval(6 * 3600), zone: zone) }).count
    }

    /// Nights with at least one HRV sample between 22:00 and 08:00.
    public static func hrvNights(_ samples: [HrvSample], zone: TimeZone) -> Int {
        let atNight = samples.filter { s in
            let hour = hourOf(s.time, zone: zone)
            return s.ms > 0 && (hour >= 22 || hour < 8)
        }
        return Set(atNight.map { day($0.time.addingTimeInterval(6 * 3600), zone: zone) }).count
    }

    private static func calendar(_ zone: TimeZone) -> Calendar {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = zone
        return c
    }

    private static func hourOf(_ date: Date, zone: TimeZone) -> Int { calendar(zone).component(.hour, from: date) }
    private static func day(_ date: Date, zone: TimeZone) -> Date { calendar(zone).startOfDay(for: date) }
}

/// What a row shows. iOS never says what was granted, only whether the person was asked.
public enum RowState: Equatable {
    /// Not asked yet: empty circle and «Give permission».
    case notAsked
    /// Asked, the test read is running.
    case reading
    /// Check mark with the count; `of` = workouts, for «heart rate in 9 of 9 workouts».
    case found(Int, of: Int? = nil)
    /// Heart rate only: no workouts to compare with, but resting days arrived.
    case foundResting(Int)
    /// Asked, nothing yet.
    case noData
    /// Asked, there are workouts but this kind has nothing: the watch does not share it.
    case notShared

    public var isFound: Bool {
        switch self {
        case .found, .foundResting: return true
        default: return false
        }
    }
}

/// The big button above the rows.
public enum PrimaryAction: Equatable {
    /// Ask for every row still missing, in one system sheet.
    case grantAll
    /// Everything was already asked (e.g. after «Disconnect»): only connect.
    case connect
    case allGiven
}

public enum PermissionChecklist {
    public static func rowState(_ row: PermissionRow, asked: Bool, read: TestRead?) -> RowState {
        guard asked else { return .notAsked }
        guard let read else { return .reading }
        let nothing: RowState = read.workouts > 0 ? .notShared : .noData
        switch row {
        case .workouts: return read.workouts > 0 ? .found(read.workouts) : .noData
        case .heart:
            if read.workoutsWithHeart > 0 { return .found(read.workoutsWithHeart, of: read.workouts) }
            if read.workouts > 0 { return .notShared }
            return read.restingDays > 0 ? .foundResting(read.restingDays) : .noData
        case .sleep: return read.nights > 0 ? .found(read.nights) : nothing
        case .hrv: return read.hrvNights > 0 ? .found(read.hrvNights) : nothing
        }
    }

    public static func missing(asked: Set<PermissionRow>) -> Set<PermissionRow> { Set(PermissionRow.allCases).subtracting(asked) }

    public static func primaryAction(asked: Set<PermissionRow>, connected: Bool) -> PrimaryAction {
        if !missing(asked: asked).isEmpty { return .grantAll }
        return connected ? .allGiven : .connect
    }

    /// The workout sync only queries what was asked: HealthKit fails on a type it never asked about.
    public static func kinds(asked: Set<PermissionRow>) -> Set<HkKind> { asked.reduce(into: []) { $0.formUnion($1.kinds) } }
}
